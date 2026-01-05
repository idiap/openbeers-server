#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import asyncio
import dataclasses
import datetime
import enum

import shutil
import os
import multiprocessing
import sys
import traceback
import time
from io import TextIOWrapper
import typing

import click
import sqlmodel
import tqdm

import citysim_slurm

from openbeers import config, database
from openbeers.citysim import citysim_simulation
from openbeers.models.simulation import Simulation, SimulationStatus
from openbeers.models.zone import Zone, ZoneStatus, ZoneType
from openbeers.scripts.import_time_series import (
    import_simulation_time_series,
    delete_simulation_time_series
)

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportArgumentType=false

# ---

@dataclasses.dataclass
class SimulationWorker:

    simulation_id: int
    process: multiprocessing.Process
    start_time: float
    done: bool

# ---

@enum.unique
class ZoneSimulationStatus(enum.Enum):

    created = 0
    processed = 1
    running = 2
    completed = 3
    error = 4

# ---

def reset_simulations_status() -> None:
    """Set existing running simulations to error."""
    print("-> resetting simulations statuses. ")
    with sqlmodel.Session(database.engine) as session:
        simulations = session.exec(
            sqlmodel.select(Simulation).where(
                sqlmodel.or_(
                    Simulation.status == SimulationStatus.running,
                    Simulation.status == SimulationStatus.processing,
                )
            )
        ).all()
        for simulation in simulations:
            simulation.status = SimulationStatus.error
            session.add(simulation)
        session.commit()
        session.flush()
    print("... done")

# ---

def set_simulation_status(simulation_id: int, status: SimulationStatus) -> None:
    """Set the status of a simulation in database."""
    with sqlmodel.Session(database.engine) as session:
        simulation: Simulation | None = session.exec(
            sqlmodel.select(Simulation).where(Simulation.id == simulation_id)
        ).first()
        if simulation is not None:
            simulation.status = status
            session.add(simulation)
            session.commit()

# ---

def get_simulation_status(simulation_id: int) -> SimulationStatus:
    """Get the status of a simulation in database."""
    with sqlmodel.Session(database.engine) as session:
        simulation: Simulation | None = session.exec(
            sqlmodel.select(Simulation).where(Simulation.id == simulation_id)
        ).first()
        if simulation is not None:
            return simulation.status
    raise RuntimeError(f"Cannot find simulation: {simulation_id}")

# ---

def get_zone_simulations_status(zone_id: int) -> ZoneSimulationStatus:
    """Return the zone's simulation status."""
    with sqlmodel.Session(database.engine) as session:
        zone = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is not None and zone.status == ZoneStatus.processed:
            simulations = session.exec(
                sqlmodel.select(Simulation)
                .where(Simulation.zone_id == zone_id)
            ).all()
            if len(simulations) == 0:
                if zone.status == ZoneStatus.processed:
                    return ZoneSimulationStatus.processed
                elif zone.status == ZoneStatus.created:
                    return ZoneSimulationStatus.created
                else:
                    return ZoneSimulationStatus.error
            num_completed: int = 0
            num_errors: int = 0
            for simulation in simulations:
                if simulation.status == SimulationStatus.running:
                    return ZoneSimulationStatus.running
                elif simulation.status == SimulationStatus.processing:
                    return ZoneSimulationStatus.running
                elif simulation.status == SimulationStatus.error:
                    num_errors += 1
                elif simulation.status == SimulationStatus.completed_citysim:
                    num_completed += 1
                elif simulation.status == SimulationStatus.completed_basopra:
                    num_completed += 1
            if num_errors > 0:
                return ZoneSimulationStatus.error
            if num_completed > 0:
                return ZoneSimulationStatus.completed
            return ZoneSimulationStatus.created
        else:
            return ZoneSimulationStatus.created

# ---

def get_zone_simulations_ids(
    zone_id: int | None
) -> list[int]:
    """Return simulation ids with ready flag."""
    with sqlmodel.Session(database.engine) as session:
        if zone_id is None:
            simulations_ids = session.exec(
                sqlmodel.select(Simulation.id).where(
                    sqlmodel.or_(
        Simulation.status == SimulationStatus.ready,
                        Simulation.status == SimulationStatus.completed_citysim,
                    )
                )
            ).all()
            return [
                simulation_id
                for simulation_id in simulations_ids
                if simulation_id is not None
            ]
        else:
            simulations_ids = session.exec(
                sqlmodel.select(Simulation.id)
                .where(
                    sqlmodel.or_(
        Simulation.status == SimulationStatus.ready,
                        Simulation.status == SimulationStatus.completed_citysim,
                    )
                )
                .where(Simulation.zone_id == zone_id)
            ).all()
            return [
                simulation_id
                for simulation_id in simulations_ids
                if simulation_id is not None
            ]

# ---

def worker_simulation(
    simulation_id: int,
    redirect_io: bool = True,
    dispose_engine: bool = False
) -> None:
    """Import zone data multiprocessing worker."""
    worker_stdout: TextIOWrapper = typing.cast(TextIOWrapper, sys.stdout)
    if redirect_io:
        log_file_dir = os.path.join(config.openbeers_config.data, "logs")
        if not os.path.exists(log_file_dir):
            os.mkdir(log_file_dir)
        now: datetime.datetime = datetime.datetime.now()
        now_str = now.strftime("%Y-%m-%d-%H-%M-%S")
        log_file_path = os.path.join(
            log_file_dir,
            f"worker-{now_str}-simulation-{simulation_id}-pid-{os.getpid()}.log",
        )
        worker_stdout = open(log_file_path, "w")
        sys.stdout = worker_stdout
        sys.stderr = worker_stdout
    try:
        simulation_status: SimulationStatus = get_simulation_status(simulation_id=simulation_id)
        if simulation_status == SimulationStatus.ready:
            print(f"-> Launching simulation: {simulation_id}")
            print("*****************************************************************")
            set_simulation_status(
                simulation_id=simulation_id, status=SimulationStatus.running
            )
            if redirect_io:
                citysim_simulation.run_citysim_simulation(
                    simulation_id=simulation_id,
                    stdout=worker_stdout,
                    stderr=worker_stdout,
                )
            else:
                citysim_simulation.run_citysim_simulation(
                    simulation_id=simulation_id,
                )
            citysim_simulation.delete_unnecessary_files(simulation_id=simulation_id)
            set_simulation_status(
                simulation_id=simulation_id, status=SimulationStatus.completed_citysim
            )
            print("*****************************************************************")
        simulation_status = get_simulation_status(simulation_id=simulation_id)
        if simulation_status == SimulationStatus.completed_citysim:
            set_simulation_status(
                simulation_id=simulation_id, status=SimulationStatus.processing
            )
            print(" -> Processing simulation results ")
            import_simulation_time_series(simulation_id=simulation_id)
            print("... done")
            set_simulation_status(
                simulation_id=simulation_id, status=SimulationStatus.completed_processing
            )
            print("*****************************************************************")
    except Exception as e:
        print("Error during zone simulation")
        print(e)
        print(traceback.format_exc())
        set_simulation_status(
            simulation_id=simulation_id, status=SimulationStatus.error
        )
    print(f"... simulation done: {simulation_id}")
    if dispose_engine:
        print("... closing database connection")
        database.engine.dispose()

# ---

def launch_simulation_workers(
    zone_id: int | None = None,
    max_errors: int = 10,
    num_workers: int | None = None
) -> None:
    """Launch zone data workers."""
    workers: list[SimulationWorker] = []
    worker_timeout: float = config.openbeers_config.simulation_worker_timeout
    if num_workers is None:
        num_workers = config.openbeers_config.simulation_workers
    simulation_ids: list[int] = get_zone_simulations_ids(zone_id=zone_id)
    num_errors: int = 0
    database.engine.dispose()  # avoid leaking engine to child processes
    while True:
        if len(workers) < num_workers:
            if len(simulation_ids) > 0 and num_errors < max_errors:
                next_simulation_id: int = simulation_ids.pop(0)
                process = multiprocessing.Process(
                    target=worker_simulation,
                    args=(next_simulation_id, True, True)
                )
                print(
                    f"-> Started simulation worker for simulation {next_simulation_id}"
                )
                start_time: float = time.time()
                process.start()
                worker: SimulationWorker = SimulationWorker(
                    simulation_id=next_simulation_id,
                    process=process,
                    start_time=start_time,
                    done=False,
                )
                workers.append(worker)
            else:
                if len(workers) == 0:
                    break
        time.sleep(1.0)
        for worker in workers:
            if worker.process.is_alive():
                run_time: float = time.time() - worker.start_time
                if run_time > worker_timeout:
                    print(
                        f"WARNING: worker timeout for simulation: {worker.simulation_id}"
                    )
                    try:
                        worker.process.kill()
                    except Exception as e:
                        print(f"ERROR: cannot kill simulation worker: {str(e)}")
                    worker.done = True
                    set_simulation_status(
                        simulation_id=worker.simulation_id,
                        status=SimulationStatus.error,
                    )
                    num_errors += 1
            else:
                worker.process.join()
                if worker.process.exitcode != 0:
                    num_errors += 1
                print(f"... worker for simulation {worker.simulation_id}: done")
                worker.done = True
        time.sleep(1.0)
        workers = [worker for worker in workers if not worker.done]
        time.sleep(1.0)

# ---

def run_zone_simulations(zone_id: int) -> None:
    print(f"-> Running simulations for zone: {zone_id}")
    launch_simulation_workers(zone_id=zone_id)
    print("... done")

# ---

def zone_has_buildings(zone_id: int) -> bool:
    buildings_ids = citysim_simulation.get_zone_buildings_ids(zone_id=zone_id)
    if len(buildings_ids) > 0:
        return True
    return False

# ---
@click.group(help='Simulation', chain=True)
@click.pass_context
def simulation(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@simulation.command(help="Create all simulation")
@click.option(
    '--ground',
    '-g',
    help='Include ground in simulations',
    is_flag=True
)
def create_all(
    ground: bool
) -> None:
    with sqlmodel.Session(database.engine) as session:
        zones = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.status == ZoneStatus.processed)
            .where(Zone.type == ZoneType.block)
        ).all()
        for zone in zones:
            if (
                len(zone.simulations) == 0
                and zone.id is not None
                and zone_has_buildings(zone_id=zone.id)
            ):
                print(f"--> Creating simulations for zone: {zone.name} ({zone.id})")
                citysim_simulation.citysim_create_zone_simulations(
                    zone_id=zone.id, include_ground=ground
                )

# ---

@simulation.command(help="Create simulation for zone")
@click.option(
    '--zone-id',
    '-z',
    help='Zone id',
    type=int,
    required=True
)
@click.option(
    '--ground',
    '-g',
    help='Include ground in simulations',
    is_flag=True
)
def create_zone(
    zone_id : int,
    ground: bool
) -> None:
    with sqlmodel.Session(database.engine) as session:
        zone: Zone | None = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.status == ZoneStatus.processed)
            .where(Zone.type == ZoneType.block)
            .where(Zone.id == zone_id)
        ).first()
        if zone is not None:
            if (
                len(zone.simulations) == 0
                and zone.id is not None
                and zone_has_buildings(zone_id=zone.id)
            ):
                print(f"--> Creating simulations for zone: {zone.name} ({zone.id})")
                citysim_simulation.citysim_create_zone_simulations(
                    zone_id=zone.id, include_ground=ground
                )
        else:
            raise RuntimeError(f"Cannot find zone: {zone_id}")

# ---

@simulation.command(help="Flag simulations")
@click.option(
    '--created',
    '-c',
    help='Flag created simulations',
    is_flag=True
)
@click.option(
    '--ready',
    '-r',
    help='Flag ready simulations',
    is_flag=True
)
@click.option(
    '--all',
    '-a',
    help='Flag all simulations',
    is_flag=True
)
def flag(
    created : bool,
    ready : bool,
    all : bool
) -> None:
    num_flagged: int = 0
    with sqlmodel.Session(bind=database.engine) as session:
        if created:
            simulations = session.exec(
                sqlmodel.select(Simulation)
                .where(Simulation.status == SimulationStatus.created)
            ).all()
            for simulation in tqdm.tqdm(simulations):
                simulation.status = SimulationStatus.error
                session.add(simulation)
                session.commit()
                num_flagged += 1
        if ready:
            simulations = session.exec(
                sqlmodel.select(Simulation)
                .where(Simulation.status == SimulationStatus.ready)
            ).all()
            for simulation in tqdm.tqdm(simulations):
                simulation.status = SimulationStatus.error
                session.add(simulation)
                session.commit()
                num_flagged += 1
        if all:
            simulations = session.exec(
                sqlmodel.select(Simulation)
            ).all()
            for simulation in tqdm.tqdm(simulations):
                simulation.status = SimulationStatus.error
                session.add(simulation)
                session.commit()
                num_flagged += 1
    if num_flagged > 0:
        print(f"Flagged {num_flagged} simulations")

# ---

@simulation.command(help="Delete simulations with error status")
def delete_error() -> None:
    print("-> Deleting simulations with error status")
    with sqlmodel.Session(database.engine) as session:
        simulations_ids = session.exec(
            sqlmodel.select(Simulation.id).where(
                Simulation.status == SimulationStatus.error
            )
        ).all()
        for simulation_id in tqdm.tqdm(simulations_ids):
            if simulation_id is not None:
                citysim_simulation.citysim_delete_simulation(
                    simulation_id=simulation_id
                )
    print("... done")

# ---

@simulation.command(help="Delete unnecessary files")
def delete_unnecessary_files() -> None:
    with sqlmodel.Session(database.engine) as session:
        simulations_ids = session.exec(sqlmodel.select(Simulation.id)).all()
        for simulation_id in simulations_ids:
            if simulation_id is not None:
                print(f"-> cleaning files for simulation: {simulation_id}")
                citysim_simulation.delete_unnecessary_files(simulation_id=simulation_id)

# ---

@simulation.command(help="Run zone simulations")
@click.option(
    '--zone-id',
    '-z',
    help='Zone id',
    type=int,
    default=config.openbeers_config.data_workers
)
@click.option(
    '--spawn',
    '-p',
    help='Ise spawn() instead of fork()',
    is_flag=True
)
def run_zone(
    zone_id : int,
    spawn : bool
) -> None:
    if spawn:
        multiprocessing.set_start_method("spawn")
    run_zone_simulations(zone_id=zone_id)

# ---

@simulation.command(help="Run all simulations")
@click.option(
    '--workers',
    '-w',
    help='Number of parallel workers',
    type=int,
    default=config.openbeers_config.data_workers
)
def run_all(
    workers : int
) -> None:
    print("-> Running all simulations")
    reset_simulations_status()
    launch_simulation_workers(num_workers=workers)
    print("... done")

# ---

@simulation.command(help="List simulations status")
def list_status() -> None:
    print("")
    print("List all status:")
    print("")
    with sqlmodel.Session(bind=database.engine) as session:
        simulations = session.exec(
            sqlmodel.select(Simulation)
        ).all()
        for simulation in simulations:
            click.echo(f"{simulation.id} - {simulation.name} - {simulation.status.name}")

# ---

@simulation.command(help="(Re)-import simulation time series")
@click.option(
    '--simulation-id',
    '-s',
    help='simulation_id for simulation',
    type=int
)
def import_data(
    simulation_id : int
) -> None:
    print(" -> Deleting simulation results")
    delete_simulation_time_series(simulation_id=simulation_id)
    print(" -> Processing simulation results")
    import_simulation_time_series(simulation_id=simulation_id)
    print(" -> Setting simulation status")
    set_simulation_status(
        simulation_id=simulation_id, 
        status=SimulationStatus.completed_processing
    )
    print("... done")

# ---

@simulation.command(help="Test remote compute server data share.")
def test_remote_data() -> None:
    if not config.openbeers_config.remote_enable:
        raise RuntimeError("Remote is not enabled")
    print(" -> Write test on remote")
    test_file_path = os.path.join(
        config.openbeers_config.remote_simulations_path,
        "test_remote.txt"
    )
    with open(test_file_path, "w") as f:
        _ = f.write("test")
    time.sleep(2)
    if not os.path.exists(test_file_path):
        raise RuntimeError("Cannot write to remote file")
    os.remove(test_file_path)
    time.sleep(2)
    if os.path.exists(test_file_path):
        raise RuntimeError("Cannot delete remote file")
    print("... done")

# ---

async def test_connection() -> None:
    configuration : citysim_slurm.Configuration = citysim_slurm.Configuration(
        host = config.openbeers_config.remote_citysim_slurm_host
    )
    async with citysim_slurm.ApiClient(configuration) as api_client:
        api_instance : citysim_slurm.DefaultApi = citysim_slurm.DefaultApi(api_client)
        api_response : str = await api_instance.version_health_get()
        print(f"response from server: {api_response}")

# ---

@simulation.command(help="Test remote compute server connection")
def test_remote_connection() -> None:
    if not config.openbeers_config.remote_enable:
        raise RuntimeError("Remote is not enabled")
    print(" -> Test compute server connection")
    asyncio.run(test_connection())
    print("... done")

# ---

@simulation.command(help="Copy simulation files to remote compute server.")
def copy_to_remote() -> None:
    print(" -> Copying simulations ")
    if not config.openbeers_config.remote_enable:
        raise RuntimeError("Remote is not enabled")
    with sqlmodel.Session(database.engine) as session:
        simulations_ready: list[Simulation] = list(session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.status == SimulationStatus.ready)
        ).all())
        for simulation in simulations_ready:
            if simulation.id is not None:
                print(f"--> Copying: {simulation.name}")
                local_simulation_directory: str = citysim_simulation.get_simulation_directory(
                    simulation_id=simulation.id,
                    create_if_missing=False
                )
                remote_simulation_directory = os.path.join(
                    config.openbeers_config.remote_simulations_path,
                    simulation.name
                )
                _ = shutil.copytree(
                    src=local_simulation_directory,
                    dst=remote_simulation_directory,
                    dirs_exist_ok=True
                )
    print("... done")

# ---

@simulation.command(help="Import output files from remote compute server.")
@click.option(
    '--workers',
    '-w',
    help='Number of parallel workers',
    type=int,
    default=config.openbeers_config.data_workers
)
def import_from_remote(
    workers : int
) -> None:
    print("-> Importing simulation outputs")
    if not config.openbeers_config.remote_enable:
        raise RuntimeError("Remote is not enabled")
    with sqlmodel.Session(database.engine) as session:
        for item in os.scandir(config.openbeers_config.remote_simulations_path):
            if (
                not item.is_dir() or 
                not os.path.exists(os.path.join(item.path, "simulation.xml")) or
                not os.path.exists(os.path.join(item.path, "slurm.job")) or
                not os.path.exists(os.path.join(item.path, "simulation.log")) or
                not os.path.exists(os.path.join(item.path, "simulation_TH.out"))
            ):
                continue
            print(f" --> Importing simulation: {item.name}")
            simulation: Simulation | None = session.exec(
                sqlmodel.select(Simulation)
                .where(Simulation.name == item.name)
                .where(Simulation.status == SimulationStatus.ready)
            ).first()
            if simulation is None or simulation.id is None:
                continue
            local_simulation_directory: str = citysim_simulation.get_simulation_directory(
                simulation_id=simulation.id,
                create_if_missing=False
            )
            remote_simulation_directory = os.path.join(
                config.openbeers_config.remote_simulations_path,
                simulation.name
            )
            _ = shutil.copyfile(
                src=os.path.join(remote_simulation_directory, "simulation_TH.out"),
                dst=os.path.join(local_simulation_directory, "simulation_TH.out")
            )
            _ = shutil.copyfile(
                src=os.path.join(remote_simulation_directory, "simulation.log"),
                dst=os.path.join(local_simulation_directory, "simulation.log")
            )
            #shutil.rmtree(path=remote_simulation_directory)
            set_simulation_status(
                simulation_id=simulation.id,
                status=SimulationStatus.completed_citysim
            )
    print("-> Processing simulation results")
    launch_simulation_workers(
        zone_id=None,
        num_workers=workers
    )
    print("... done")

# ---
