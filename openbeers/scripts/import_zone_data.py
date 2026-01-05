#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import datetime
import multiprocessing
import os

import sys
import time
import traceback

import rich
import sqlmodel
import tqdm

from openbeers import config
from openbeers import zones
from openbeers import database
from openbeers import geo_data
from openbeers import geometry
from openbeers import rasters

from openbeers.models.attribute import Attribute
from openbeers.models.building import Building
from openbeers.models.curve import Curve
from openbeers.models.object import Object
from openbeers.models.point import Point
from openbeers.models.raster import Raster
from openbeers.models.solid import Solid
from openbeers.models.surface import Surface
from openbeers.models.time_series import TimeSeries
from openbeers.models.zone import Zone, ZoneStatus, ZoneType
from openbeers.scripts.import_building_geometry import import_buildings_geometry
from openbeers.scripts.import_buildings import (
    delete_zone_buildings, 
    import_buildings, 
    import_buildings_information
)
from openbeers.scripts.import_features import import_features
from openbeers.scripts.import_mo import (
    fix_mo_ground_cover,
    fix_mo_land_plots
)
from openbeers.scripts.import_reg_bl_geo_api import import_reg_bl
from openbeers.scripts.import_ground import import_meshed_zone_ground_cover
from openbeers.zones import (
    get_zone_status, 
    set_zone_status
)

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportArgumentType=false
# pyright: reportImportCycles=false
# pyright: reportCallIssue=false

# ---

def import_zone_data(
    zone_id : int,
    io_lock : bool = False
) -> None:
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processing_data)
    zone_bounding_box = zones.get_zone_bounding_box(
        zone_id, 
        geometry.CoordinateSystem.LV95
    )
    features_ids: list[int] = import_features(
        zone_id=zone_id,
        download_assets=True,
        io_lock=io_lock
    )
    # rasters.import_raster_layer(
    #     layer_name="swissalti3d_0m5",
    #     zone_id=zone_id,
    #     bounding_box=zone_bounding_box
    # )
    rasters.import_raster_layer(
        layer_name="swissalti3d_2m0", 
        zone_id=zone_id,
        features_ids=features_ids
    )
    geo_data.import_geometry_layer(
        layer_name="land_register:ground_cover",
        zone_id=zone_id,
        features_ids=features_ids,
        bounding_box=zone_bounding_box
    )
    geo_data.import_geometry_layer(
        layer_name="land_register:land_plots",
        zone_id=zone_id,
        features_ids=features_ids,
        bounding_box=zone_bounding_box
    )
    geo_data.import_geometry_layer(
        layer_name="swissbuildings3d",
        zone_id=zone_id,
        features_ids=features_ids,
        bounding_box=zone_bounding_box
    )
    print(f"-> Meshing ground cover for zone: {zone_id}")
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.error)
    import_meshed_zone_ground_cover(
        zone_id=zone_id
    )
    print(f"... done meshing zone: {zone_id}")
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processing_data)
    import_reg_bl(zone_bounding_box, zone_id)
    fix_mo_land_plots(zone_id)
    fix_mo_ground_cover(zone_id)
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processed_data)

# ---

def delete_zone_data(
    zone_id : int,
    delete_global_zones : bool = False
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        zone = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            return
        if zone.type != ZoneType.block and not delete_global_zones:
            raise RuntimeError("Can only delete block zone")
        zone_objects_id = session.exec(
                sqlmodel.select(Object.id)
                .where(Object.zone_id == zone_id)
            ).all()
        print(f"-> zone.id={zone_id} -> buildings")
        session.exec( # type: ignore
            sqlmodel.delete(Building)
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> points")
        session.exec( # type: ignore
            sqlmodel.delete(Point)
            .where(sqlmodel.col(Point.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> curves")
        session.exec( # type: ignore
            sqlmodel.delete(Curve)
            .where(sqlmodel.col(Curve.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> surfaces")
        session.exec( # type: ignore
            sqlmodel.delete(Surface)
            .where(sqlmodel.col(Surface.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> solids")
        session.exec( # type: ignore
            sqlmodel.delete(Solid)
            .where(sqlmodel.col(Solid.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> rasters")
        session.exec( # type: ignore
            sqlmodel.delete(Raster)
            .where(sqlmodel.col(Raster.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> attributes")
        session.exec( # type: ignore
            sqlmodel.delete(Attribute)
            .where(sqlmodel.col(Attribute.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> time series")
        session.exec( # type: ignore
            sqlmodel.delete(TimeSeries)
            .where(sqlmodel.col(TimeSeries.object_id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> objects")
        session.exec( # type: ignore
            sqlmodel.delete(Object)
            .where(sqlmodel.col(Object.id).in_(zone_objects_id))
        )
        session.commit()
        print(f"-> zone.id={zone_id} -> setting status")
        set_zone_status(
            zone_id=zone_id,
            zone_status=ZoneStatus.created
        )

# ---

def worker_import_zone_data(
    zone_id : int,
    do_import_zone_data : bool = True,
    do_import_zone_buildings : bool = True,
    redirect_io : bool = True,
    dispose_engine : bool = False,
    io_lock : bool = False
) -> None:
    """ Import zone data multiprocessing worker. """
    if redirect_io:
        log_file_dir = os.path.join(
            config.openbeers_config.data,
            "logs"
        )
        if not os.path.exists(log_file_dir):
            os.mkdir(log_file_dir)
        now: datetime.datetime = datetime.datetime.now()
        now_str = now.strftime("%Y-%m-%d-%H-%M-%S")
        log_file_path = os.path.join(
            log_file_dir,
            f"data-worker-{now_str}-zone-{zone_id}-pid-{os.getpid()}.log"
        )
        sys.stdout = open(log_file_path, "w")
        sys.stderr = sys.stdout
    try:
        if not do_import_zone_data and do_import_zone_buildings:
            delete_zone_buildings(zone_id=zone_id)
        zone_status: ZoneStatus = get_zone_status(zone_id=zone_id)
        if (
            zone_status == ZoneStatus.processed or
            zone_status == ZoneStatus.error
        ):
            return
        if do_import_zone_data:
            if zone_status == ZoneStatus.created:
                print(f"-> Initializing zone data: {zone_id}")
                import_zone_data(
                    zone_id=zone_id,
                    io_lock=io_lock
                )
            zone_status = get_zone_status(zone_id=zone_id)
        if do_import_zone_buildings:
            if zone_status == ZoneStatus.processed_data:
                print(f"-> Initializing buildings: {zone_id}")
                import_buildings(zone_id=zone_id)
            zone_status = get_zone_status(zone_id=zone_id)
            if zone_status == ZoneStatus.processed_buildings:
                print(f"-> Initializing buildings geometry: {zone_id}")
                import_buildings_geometry(zone_id=zone_id)
            zone_status = get_zone_status(zone_id=zone_id)
            if zone_status == ZoneStatus.processed_geometry:
                print(f"-> Initializing buildings information: {zone_id}")
                import_buildings_information(zone_id=zone_id)
    except Exception as e:
        print("Error during processing zone")
        print(e)
        print(traceback.format_exc())
        set_zone_status(zone_id, ZoneStatus.error)
    print(f"... zone data import done: {zone_id}")
    if dispose_engine:
        print("... closing database connection")
        database.engine.dispose()

#---

def get_next_zone_id_to_import() -> int | None:
    """ Get the id of the next zone to import. """
    with sqlmodel.Session(bind=database.engine) as session:
        zone_id: int | None = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status != ZoneStatus.processed)
            .where(Zone.status != ZoneStatus.error)
            .where(Zone.id != None)  # noqa: E711
            .order_by(Zone.id) # type: ignore
        ).first()
        return zone_id

# ---

def get_zones_ids_to_import() -> list[int]:
    """ Get the ids of the zones to import. """
    with sqlmodel.Session(bind=database.engine) as session:
        zones_ids = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status != ZoneStatus.processed)
            .where(Zone.status != ZoneStatus.error)
            .order_by(Zone.id) # type: ignore
        ).all()
    return [
        zone_id
        for zone_id in zones_ids
        if zone_id is not None
    ]

# ---

def get_zones_ids_to_rebuild() -> list[int]:
    """ Get the ids of the zones to import. """
    with sqlmodel.Session(bind=database.engine) as session:
        zones_ids = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status == ZoneStatus.processed)
            .order_by(Zone.id) # type: ignore
        ).all()
    return [
        zone_id
        for zone_id in zones_ids
        if zone_id is not None
    ]

# ---

@dataclasses.dataclass
class ZoneDataWorker:

    zone_id : int 
    process : multiprocessing.Process
    start_time : float
    done : bool

# ---

def import_all_zones_workers(
    max_errors : int = 10,
    num_workers : int | None = None
) -> None:
    """ Launch zone data workers. """
    workers : list[ZoneDataWorker] = []
    worker_timeout : float = config.openbeers_config.data_worker_timeout
    if num_workers is None:
        num_workers = config.openbeers_config.data_workers
    zones_ids: list[int] = get_zones_ids_to_import()
    rich.print("-> Will import the following zones:")
    rich.print(zones_ids)
    num_errors : int = 0
    database.engine.dispose() # avoid leaking engine to child processes
    while True:
        if len(workers) < num_workers:
            if (
                len(zones_ids) > 0 and
                num_errors < max_errors
            ):
                next_zone_id: int = zones_ids.pop(0)
                process = multiprocessing.Process(
                    target=worker_import_zone_data,
                    args=(
                        next_zone_id,
                        True,
                        True,
                        True,
                        True,
                        True
                    )
                )
                print(f"-> Started data worker for zone {next_zone_id}")
                start_time: float = time.time()
                process.start()
                worker: ZoneDataWorker = ZoneDataWorker(
                    zone_id=next_zone_id,
                    process=process,
                    start_time=start_time,
                    done=False
                )
                workers.append(worker)
            else:
                if len(workers) == 0:
                    break
        time.sleep(1.)
        for worker in workers:
            if worker.process.is_alive():
                run_time : float = time.time() - worker.start_time
                if run_time > worker_timeout:
                    print(f"WARNING: data worker timeout for zone: {worker.zone_id}")
                    try:
                        worker.process.kill()
                    except Exception as e:
                        print(f"ERROR: cannot kill data worker: {str(e)}")
                    worker.done = True
                    set_zone_status(zone_id=worker.zone_id, zone_status=ZoneStatus.error)
                    num_errors += 1
            else:
                worker.process.join()
                if worker.process.exitcode != 0:
                    num_errors += 1
                print(f"... data worker for zone {worker.zone_id}: done")
                worker.done = True
        time.sleep(1.)
        workers = [
            worker
            for worker in workers
            if not worker.done
        ]
        time.sleep(1.)

# ---

def launch_zone_rebuild_workers(max_errors : int = 10) -> None:
    """ Launch zone data workers. """
    workers : list[ZoneDataWorker] = []
    worker_timeout : float = config.openbeers_config.data_worker_timeout
    num_workers : int = config.openbeers_config.data_workers
    zones_ids: list[int] = get_zones_ids_to_rebuild()
    num_errors : int = 0
    database.engine.dispose() # avoid leaking engine to child processes
    while True:
        if len(workers) < num_workers:
            if (
                len(zones_ids) > 0 and
                num_errors < max_errors
            ):
                next_zone_id: int = zones_ids.pop(0)
                process = multiprocessing.Process(
                    target=worker_import_zone_data,
                    args=(
                        next_zone_id,
                        False,
                        True,
                        True,
                        True,
                        False
                    )
                )
                print(f"-> Started data worker for zone {next_zone_id}")
                start_time: float = time.time()
                process.start()
                worker: ZoneDataWorker = ZoneDataWorker(
                    zone_id=next_zone_id,
                    process=process,
                    start_time=start_time,
                    done=False
                )
                workers.append(worker)
            else:
                if len(workers) == 0:
                    break
        time.sleep(1.)
        for worker in workers:
            if worker.process.is_alive():
                run_time : float = time.time() - worker.start_time
                if run_time > worker_timeout:
                    print(f"WARNING: data worker timeout for zone: {worker.zone_id}")
                    try:
                        worker.process.kill()
                    except Exception as e:
                        print(f"ERROR: cannot kill data worker: {str(e)}")
                    worker.done = True
                    set_zone_status(zone_id=worker.zone_id, zone_status=ZoneStatus.error)
                    num_errors += 1
            else:
                worker.process.join()
                if worker.process.exitcode != 0:
                    num_errors += 1
                print(f"... data worker for zone {worker.zone_id}: done")
                worker.done = True
        time.sleep(1.)
        workers = [
            worker
            for worker in workers
            if not worker.done
        ]
        time.sleep(1.)

# ---

def launch_single_zone_data_worker(
    zone_id : int,
    do_import_zone_data : bool = True,
    do_import_zone_buildings : bool = True,
) -> None:
    process = multiprocessing.Process(
        target=worker_import_zone_data,
        args=(
            zone_id,
            do_import_zone_data,
            do_import_zone_buildings,
            True,
            True,
            False
        )
    )
    print(f"-> Started data worker for zone {zone_id}")
    process.start()
    worker : ZoneDataWorker = ZoneDataWorker(
        zone_id=zone_id,
        process=process,
        start_time=time.time(),
        done=False
    )
    worker_timeout : float = config.openbeers_config.data_worker_timeout
    while True:
        time.sleep(1.)
        if worker.process.is_alive():
            run_time : float = time.time() - worker.start_time
            if run_time > worker_timeout:
                print(f"WARNING: data worker timeout for zone: {worker.zone_id}")
                try:
                    worker.process.kill()
                except Exception as e:
                    print(f"ERROR: cannot kill data worker: {str(e)}")
                worker.done = True
                set_zone_status(zone_id=worker.zone_id, zone_status=ZoneStatus.error)
        else:
            worker.process.join()
            print(f"... data worker for zone {worker.zone_id}: done")
            break

# ---

def import_all_zones_serial() -> None:
    """ import all zone data. """
    zone_id: int | None = get_next_zone_id_to_import()
    while zone_id is not None:
        worker_import_zone_data(
            zone_id=zone_id,
            do_import_zone_data=True,
            do_import_zone_buildings=True,
            redirect_io=False,
            dispose_engine=False,
            io_lock=False
        )
        zone_id = get_next_zone_id_to_import()

# ---

def set_processing_to_error() -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        zone_processing = session.exec(
            sqlmodel.select(Zone)
            .where(sqlmodel.or_(
                Zone.status == ZoneStatus.processing_data,
                Zone.status == ZoneStatus.processing_buildings,
                Zone.status == ZoneStatus.processing_geometry,
                Zone.status == ZoneStatus.processing_information
            ))
        ).all()
        for zone in zone_processing:
            zone.status = ZoneStatus.error
            session.add(zone)
        session.commit()
        session.flush()

# ---

def import_all_zones_data(
    serial : bool = False,
    num_workers : int | None = None
) -> None:
    """ 
        Data import background task.

        For each zone:

        1. If zone data imported, or error flag is True, skip zone

        2. Set the error flag to True

        3. Import zone data

        4. Import zone buildings

        5. Import zone buildings geometry

        6. Import zone buildings information

        7. Set error flag to False

        If the ```serial``` flag is set to ```True```, zones are imported
        one after the other.
    """
    print("-> Importing zone data...")
    set_processing_to_error()
    if get_next_zone_id_to_import() is not None:
        if serial:
            import_all_zones_serial()
        else:
            import_all_zones_workers(
                num_workers=num_workers
            )
    print("... all zone data imported.")

# ---

def import_all_zones_data_background(
    serial : bool = False
) -> None:
    """ Launch the data import workers from a server process. """
    print("-> Data import task started ...")
    import_data_process = multiprocessing.Process(
        target=import_all_zones_data,
        args=(serial, )
    )
    import_data_process.start()

# ---

def import_zone_data_background(zone_id : int) -> None:
    print("-> Zone data import task started ...")
    import_zone_data_process = multiprocessing.Process(
        target=launch_single_zone_data_worker,
        args=(
            zone_id,
            True,
            False
        )
    )
    import_zone_data_process.start()

# ---

def import_zone_buildings_background(zone_id : int) -> None:
    print("-> Building data import task started ...")
    import_zone_buildings_process = multiprocessing.Process(
        target=launch_single_zone_data_worker,
        args=(
            zone_id,
            False,
            True,
        )
    )
    import_zone_buildings_process.start()

# ---

def import_zones(
    rebuild : bool,
    serial : bool,
    spawn : bool,
    workers : int
) -> None:
    if serial:
        print("Importing data (serial)")
    else:
        print("Importing data (multiple workers)")
        if spawn:
            multiprocessing.set_start_method("spawn")
    if rebuild:
        launch_zone_rebuild_workers()
    else:
        import_all_zones_data(
            serial=serial,
            num_workers=workers
        )

# ---

def get_zones_ids_to_delete() -> list[int]:
    """ Get the ids of the zones to import. """
    with sqlmodel.Session(bind=database.engine) as session:
        zones_ids = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status != ZoneStatus.created)
            .where(Zone.status != ZoneStatus.processed)
            .order_by(Zone.id) # type: ignore
        ).all()
    return [
        zone_id
        for zone_id in zones_ids
        if zone_id is not None
    ]
    
# ---

def delete_zone_data_error() -> None:
    zones_ids_to_delete = get_zones_ids_to_delete()
    rich.print("-> deleting zone data for zones:")
    rich.print(zones_ids_to_delete)
    for zone_id in tqdm.tqdm(zones_ids_to_delete):
        delete_zone_data(zone_id=zone_id)

# ---

def flag_zones(
    no_buildings : bool,
    no_objects : bool,
    no_simulations: bool,
    global_zones: bool,
) -> None:
    if not global_zones:
        num_no_buildings : int = 0
        num_no_objects : int = 0
        num_no_simulations : int = 0
        with sqlmodel.Session(bind=database.engine) as session:
            zones = session.exec(
                sqlmodel.select(Zone)
                .where(Zone.type == ZoneType.block)
            ).all()
            for zone in tqdm.tqdm(zones):
                if no_buildings:
                    has_buildings : bool = False
                    for object_item in zone.objects:
                        if object_item.building is not None:
                            has_buildings = True
                            break
                    if zone.id is not None and  not has_buildings:
                        set_zone_status(
                            zone_id=zone.id,
                            zone_status=ZoneStatus.error
                        )
                        num_no_buildings += 1
                        continue
                if no_objects and zone.id is not None and len(zone.objects) == 0:
                    set_zone_status(
                        zone_id=zone.id,
                        zone_status=ZoneStatus.error
                    )
                    num_no_objects += 1
                    continue
                if no_simulations and zone.id is not None and len(zone.simulations) == 0:
                    set_zone_status(
                        zone_id=zone.id,
                        zone_status=ZoneStatus.error
                    )
                    num_no_simulations += 1
        if num_no_buildings > 0:
            print(f"Flagged {num_no_buildings} zones with no buildings")
        if num_no_objects > 0:
            print(f"Flagged {num_no_objects} zones with no objects")
        if num_no_simulations > 0:
            print(f"Flagged {num_no_simulations} zones with no simulations")
    else:
        with sqlmodel.Session(bind=database.engine) as session:
            zones = session.exec(
                sqlmodel.select(Zone)
                .where(Zone.type != ZoneType.block)
            ).all()
            for zone in tqdm.tqdm(zones):
                if zone.id is None:
                    raise RuntimeError
                set_zone_status(
                    zone_id=zone.id,
                    zone_status=ZoneStatus.processed
                )
            print(f"Set processed status on {len(zones)} global zones")

# ---
