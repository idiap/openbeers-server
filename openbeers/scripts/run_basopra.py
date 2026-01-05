#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from collections.abc import Sequence

import argparse
import dataclasses

import polars
import sqlmodel

from openbeers import attributes
from openbeers import database
from openbeers import time_series
from openbeers.models.building import Building
from openbeers.models.object import Object
from openbeers.models.simulation import Simulation, SimulationStatus
from openbeers.models.zone import Zone, ZoneStatus

# ---

# pyright: strict
# pyright: reportAny=false

# ---

TIME_SERIES_TYPE_NAME_PV_PRODUCTION = "SolarPVProduction"
TIME_SERIES_TYPE_NAME_HEATING = "Heating"

# ---

@dataclasses.dataclass
class BuildingInfo:

    building_id : int
    object_id : int
    egid : str
    pv_production : polars.DataFrame
    heating : polars.DataFrame

# ---

def load_zone_buildings_info(
    zone_id : int,
    simulation_id : int
) -> list[BuildingInfo]:
    with sqlmodel.Session(bind=database.engine) as session:
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        zone_buildings: Sequence[Building] = session.exec(
            sqlmodel.select(Building)
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_ids))
        ).all()
        if len(zone_buildings) == 0:
            raise RuntimeError(f"Zone has no buildings: zone_id={zone_id}")
        time_series_type_pv_production_id = time_series.get_time_series_type_id(
            time_series_type_name=TIME_SERIES_TYPE_NAME_PV_PRODUCTION
        )
        time_series_type_heating_id = time_series.get_time_series_type_id(
            time_series_type_name=TIME_SERIES_TYPE_NAME_PV_PRODUCTION
        )
        if (
            time_series_type_pv_production_id is None or
            time_series_type_heating_id is None
        ):
            raise RuntimeError("Missing time series type(s)")
        buildings_info : list[BuildingInfo] = []
        for building in zone_buildings:
            if (
                building.id is None or
                building.object_id is None or
                building.egid_attribute_id is None
            ):
                continue
            egid: str | None = attributes.get_string_value_from_attribute_id(
                attribute_id=building.egid_attribute_id
            )
            if egid is None:
                continue
            pv_production: polars.DataFrame | None = None
            pv_production_time_series_id = time_series.get_time_series_id(
                time_series_type_id=time_series_type_pv_production_id,
                object_id=building.object_id,
                simulation_id=simulation_id
            )
            if pv_production_time_series_id is not None:
                pv_production = time_series.get_time_series_dataframe(
                    time_series_id=pv_production_time_series_id,
                    include_timestamps=False
                )
            if pv_production is None:
                print(f"WARING: missing PV production for building: {building.id}")
                continue
            heating: polars.DataFrame | None = None
            heating_time_series_id = time_series.get_time_series_id(
                time_series_type_id=time_series_type_heating_id,
                object_id=building.object_id,
                simulation_id=simulation_id
            )
            if heating_time_series_id is not None:
                heating = time_series.get_time_series_dataframe(
                    time_series_id=time_series_type_heating_id,
                    include_timestamps=False
                )
            if heating is None:
                print(f"WARING: missing Heating for building: {building.id}")
                continue
            building_info = BuildingInfo(
                building_id=building.id,
                object_id=building.object_id,
                egid=egid,
                pv_production=pv_production,
                heating=heating
            )
            buildings_info.append(building_info)
        if len(buildings_info) == 0:
            raise RuntimeError(f"Zone has no valid buildings: zone_id={zone_id}")
    return buildings_info

# ---

def get_simulation_year(simulation_id : int) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        year = session.exec(
            sqlmodel.select(Simulation.year)
            .where(Simulation.id == simulation_id)
        ).first()
        return year

# ---

def run_basopra_zone_simulation(
    zone_id : int,
    simulation_id : int
) -> None:
    buildings_info = load_zone_buildings_info(
        zone_id=zone_id,
        simulation_id=simulation_id
    )
    year = get_simulation_year(simulation_id=simulation_id)
    # >>>> INSERT BASOPRA GLUE CODE HERE <<<<
    _ = buildings_info
    _ = year
    # Set status to completed
    with sqlmodel.Session(bind=database.engine) as session:
        simulation = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation is not None:
            simulation.status = SimulationStatus.completed_basopra
            session.add(simulation)
            session.commit()

# ---

def run_basopra_zone(zone_id : int) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        simulations_ids = session.exec(
            sqlmodel.select(Simulation.id)
            .where(Simulation.status == SimulationStatus.completed_processing)
        ).all()
        for simulation_id in simulations_ids:
            if simulation_id is not None:
                run_basopra_zone_simulation(
                    zone_id=zone_id,
                    simulation_id=simulation_id
                )

# ---

def run_basopra_all_zones() -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        zones_ids = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.status == ZoneStatus.processed)
        ).all()
        for zone_id in zones_ids:
            if zone_id is not None:
                run_basopra_zone(zone_id=zone_id)

# ---

def run_basopra() -> None:
    zone_id : int | None = None
    parser = argparse.ArgumentParser(description='Run BASOPRA for one/all zone(s)')
    _ = parser.add_argument('-z','--zone', type=int, default=None, help='Zone id')
    arguments = vars(parser.parse_args())
    if arguments["zone"]:
        zone_id = int(arguments["zone"])
    if zone_id is None:
        run_basopra_all_zones()
    else:
        run_basopra_zone(zone_id=zone_id)

# ---
