#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.cityjson import CityModel

import dataclasses
import json
import multiprocessing
import time

import click
import requests
import sqlmodel
import tqdm

from openbeers import config
from openbeers import cityjson
from openbeers import database
from openbeers import redis
from openbeers.models.zone import Zone, ZoneStatus, ZoneType

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportExplicitAny=false
# pyright: reportArgumentType=false
# pyright: reportUnknownMemberType=false

# ---

FETCH_TIMEOUT = 1000
WORKER_TIMEOUT = 10000

# ---

@dataclasses.dataclass
class FetchWorker:

    zones_ids : list[int] 
    process : multiprocessing.Process
    start_time : float
    done : bool
    
# ---

def fetch_zone(zones_ids : list[int] ) -> None:
    local_server = f"http://localhost:{config.openbeers_config.backend_port}"
    for zone_id in zones_ids:
        url = f"{local_server}/api/cityjson/zone/{zone_id}"
        try:
            print(f"-> fetching: {url}")
            response = requests.get(
                str(url),
                timeout=FETCH_TIMEOUT
            )
            response_data = response.content.decode(encoding="utf-8")
            print(f"... fetched: {url}")
            city_model: CityModel = cityjson.CityModel(**json.loads(response_data))
            if city_model.simulations is not None:
                for simulation_info in city_model.simulations:
                    simulation_id: int = simulation_info.simulation_id
                    for city_object_name in tqdm.tqdm(
                        city_model.city_objects,
                        position=simulation_id,
                        desc=f"simulation data: {simulation_id}"
                    ):
                        city_object = city_model.city_objects[city_object_name]
                        if city_object.object_id is not None:
                            object_id: int = city_object.object_id
                            url = f"{local_server}/api/attributes/object/{object_id}/simulation/{simulation_id}"
                            _ = requests.get(
                                str(url),
                                timeout=FETCH_TIMEOUT
                            )
                            url = f"{local_server}/api/time_series/info/object/{object_id}/simulation/{simulation_id}"
                            _ = requests.get(
                                str(url),
                                timeout=FETCH_TIMEOUT
                            )
        except Exception as e:
            print(f"ERROR while fetching: {url}")
            print(str(e))

# ---

def cache_build(
    num_workers : int,
    chunk_size : int = 16
) -> None:
    with sqlmodel.Session(database.engine) as session:
        zones_ids = list(session.exec(
            sqlmodel.select(Zone.id)
            .where(sqlmodel.or_(
                Zone.type == ZoneType.region,
                Zone.type == ZoneType.block
            ))
            .where(Zone.status == ZoneStatus.processed)
            .order_by(Zone.id) # type:ignore
        ).all())
    workers : list[FetchWorker] = []
    database.engine.dispose() # avoid leaking engine to child processes
    while True:
        if len(workers) < num_workers:
            if len(zones_ids) > 0:
                next_zones_ids : list[int] = []
                for _ in range(chunk_size):
                    if len(zones_ids) > 0:
                        zone_id: int | None = zones_ids.pop(0)
                        if zone_id is not None:
                            next_zones_ids.append(zone_id)
                if len(next_zones_ids) > 0:
                    process = multiprocessing.Process(
                        target=fetch_zone,
                        args=(next_zones_ids, )
                    )
                    print(f"-> started fetch worker for zones {next_zones_ids}")
                    start_time: float = time.time()
                    process.start()
                    worker: FetchWorker = FetchWorker(
                        zones_ids=next_zones_ids,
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
                if run_time > WORKER_TIMEOUT:
                    print(f"WARNING: worker timeout for zones: {worker.zones_ids}")
                    try:
                        worker.process.kill()
                    except Exception as e:
                        print(f"ERROR: cannot kill simulation worker: {str(e)}")
                    worker.done = True
            else:
                worker.process.join()
                print(f"... worker for zones {worker.zones_ids}: done")
                worker.done = True
        time.sleep(1.)
        workers = [
            worker
            for worker in workers
            if not worker.done
        ]
        time.sleep(1.)

# ---

@click.group(help='Cache utilities', chain=True)
@click.pass_context
def cache(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@cache.command(help='Build cache')
@click.option('-w', '--num-workers', type=int, default=10)
def build(
    num_workers : int
) -> None:
    cache_build(num_workers=num_workers)

# ---

@cache.command(help='Flush cache')
def flush() -> None:
    _ = redis.client.flushall()

# ---
