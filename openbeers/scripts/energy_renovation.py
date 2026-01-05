#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import random
import typing
import math
import click
import geoalchemy2
import geoalchemy2.functions
import rich
import sqlmodel

from openbeers import attributes, database, geojson, layers
from openbeers import geometry
from openbeers import objects
from openbeers.models.building import Building
from openbeers.models.layer import LayerType
from openbeers.models.power_plant import PowerPlant
from openbeers.models.object import Object
from openbeers.models.point import Point
from openbeers.models.scenario import Scenario
from openbeers.models.surface import Surface
from openbeers.scripts import scenario
from openbeers import zones

from openbeers.models.zone import Zone, ZoneStatus, ZoneType
from openbeers.models.energy_renovation import EnergyRenovation
from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem, EnergyPhotovoltaicSystemType
from openbeers.models.energy_heat_pump import EnergyHeatPump, EnergyHeapPumpType
from openbeers.scripts.import_building_geometry import BUILDING_LAYER_NAME, BUILDING_SURFACE_FLOOR_LAYER_NAME

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false

# ---

ENERGY_RENOVATION_LAYER_NAME = "energy_renovations"
PHOTOVOLTAIC_RATIO_ATTRIBUTE_ID = "photovoltaic_ratio"
HEATING_ATTRIBUTE_ID = "gwaerzh1"

# ---

def logistic_probability(
    year : float,
    inflection_year : float,
    min_probability : float,
    max_probability : float,
    alpha : float
) -> float:
    argument : float = - alpha * (year - inflection_year)
    unit_probability : float = 1 / (1 + math.exp(argument))
    return (max_probability - min_probability) * unit_probability + min_probability

# ---

def get_renewable_deployment_probability(
    scenario_info : scenario.ScenarioSimulationInfo,
) -> float:
    with sqlmodel.Session(database.engine) as session:
        scenario: Scenario | None = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.id == scenario_info.scenario_id)
        ).first()
        if scenario is None:
            raise RuntimeError(f"Cannot find scenario: {scenario_info.scenario_id}")
        if scenario.photovoltaic_installation_max - scenario.photovoltaic_installation_min < 0.01:
            return scenario.photovoltaic_installation_min
        alpha : float = 4 * scenario.photovoltaic_installation_rate \
            / (scenario.photovoltaic_installation_max - scenario.photovoltaic_installation_min)
        return logistic_probability(
            year=scenario_info.year,
            inflection_year=scenario.photovoltaic_installation_start,
            min_probability=scenario.photovoltaic_installation_min,
            max_probability=scenario.photovoltaic_installation_max,
            alpha=alpha
        )

# ---

def get_renovation_probability(
    scenario_info : scenario.ScenarioSimulationInfo,
) -> float:
    with sqlmodel.Session(database.engine) as session:
        scenario: Scenario | None = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.id == scenario_info.scenario_id)
        ).first()
        if scenario is None:
            raise RuntimeError(f"Cannot find scenario: {scenario_info.scenario_id}")
        if scenario.renovation_max - scenario.renovation_min < 0.01:
            return scenario.renovation_min
        alpha : float = 4 * scenario.renovation_rate \
            / (scenario.renovation_max - scenario.renovation_min)
        return logistic_probability(
            year=scenario_info.year,
            inflection_year=scenario.renovation_start,
            min_probability=scenario.renovation_min,
            max_probability=scenario.renovation_max,
            alpha=alpha
        )

# ---

def get_full_renovation_probability(
    scenario_info : scenario.ScenarioSimulationInfo,
) -> float:
    with sqlmodel.Session(database.engine) as session:
        scenario: Scenario | None = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.id == scenario_info.scenario_id)
        ).first()
        if scenario is None:
            raise RuntimeError(f"Cannot find scenario: {scenario_info.scenario_id}")
        if scenario.full_renovation_max - scenario.full_renovation_min < 0.01:
            return scenario.full_renovation_min
        alpha : float = 4 * scenario.full_renovation_rate \
            / (scenario.full_renovation_max - scenario.full_renovation_min)
        return logistic_probability(
            year=scenario_info.year,
            inflection_year=scenario.full_renovation_start,
            min_probability=scenario.full_renovation_min,
            max_probability=scenario.full_renovation_max,
            alpha=alpha
        )

# ---

def create_energy_renovations_present(
    zone_id : int,
    scenario_info : scenario.ScenarioSimulationInfo,
    buffer_size : float = 2.0,
    verbose : bool = False,
    existing_pv_ratio : float = 0.7,
) -> None:
    num_photovoltaic : int = 0
    num_heat_pump : int = 0
    zone_bounding_box: geometry.BoundingBox = zones.get_zone_bounding_box(
        zone_id=zone_id,
        coordinate_system=geometry.CoordinateSystem.LV95
    )
    buildings_layer_id = layers.get_layer_id(layer_name=BUILDING_LAYER_NAME)
    if buildings_layer_id is None:
        raise RuntimeError("Missing buildings layers")
    energy_renovations_layer_id = layers.get_layer_id(layer_name=ENERGY_RENOVATION_LAYER_NAME)
    if energy_renovations_layer_id is None:
        energy_renovations_layer_id = layers.create_layer(
            name=ENERGY_RENOVATION_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=buildings_layer_id
        )
    photovoltaic_system_object_type_id = objects.get_object_type_id(
        object_type_name="Photovoltaic System",
        create_if_missing=True
    )
    heat_pump_object_type_id = objects.get_object_type_id(
        object_type_name="Heat Pump",
        create_if_missing=True
    )
    photovoltaic_ratio_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name=PHOTOVOLTAIC_RATIO_ATTRIBUTE_ID,
        create_if_missing=True
    )
    heating_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name=HEATING_ATTRIBUTE_ID,
        create_if_missing=False
    )
    with sqlmodel.Session(database.engine) as session:
        rich.print()
        rich.print("*** Creating present PV systems ***")
        rich.print()
        _power_plants_objects_ids = session.exec(
            sqlmodel.select(PowerPlant.object_id)
        ).all()
        power_plants_objects_ids: list[int] = [
            object_id
            for object_id in _power_plants_objects_ids
            if object_id is not None
        ]
        power_plants_points_geojson: list[tuple[int, str]] = typing.cast(
            list[tuple[int, str]],
            session.exec(
                sqlmodel.select(
                    Point.object_id,
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Force2D( 
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Point.data
                    )))
                )
                .where(sqlmodel.col(Point.object_id).in_(
                    power_plants_objects_ids
                ))
                .where(
                    geoalchemy2.functions.ST_Within(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Point.data
                        )),
                        geoalchemy2.functions.ST_Force2D(
                            zone_bounding_box.to_wkt_polygon()
                        )
                    )
                )
            ).all()
        )
        floor_layer_id = layers.get_layer_id(
            layer_name=BUILDING_SURFACE_FLOOR_LAYER_NAME
        )
        for power_plant_object_id, point_geojson in power_plants_points_geojson:
            if verbose:
                rich.print(f"--> Power plant: object_id={power_plant_object_id}")
            point: geojson.GeoJSONMultiPoint
            try:
                point = geojson.GeoJSONMultiPoint(**json.loads(point_geojson))
            except Exception as _:
                continue
            if verbose:
                rich.print(point)
            power_plant_object = session.exec(
                sqlmodel.select(Object)
                .where(Object.id == power_plant_object_id)
            ).first()
            if power_plant_object is None:
                continue
            if verbose:
                for attribute in power_plant_object.attributes:
                    rich.print("--->", str(attribute.attribute_type), "=", str(attribute))
            building_object_id: int | None = session.exec(
                sqlmodel.select(Surface.object_id)
                .where(
                    geoalchemy2.functions.ST_Contains(
                        geoalchemy2.functions.ST_Buffer(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            buffer_size
                        ),
                        point.wkt
                    )
                )
                .where(Surface.layer_id == floor_layer_id)
                .where(Surface.zone_id == zone_id)
            ).first()
            if building_object_id is None:
                print("WARNING: could not find building for PV installation")
                continue
            building = session.exec(
                sqlmodel.select(Building)
                .where(Building.object_id == building_object_id)
            ).first()
            if building is None or building.id is None:
                print(f"WARNING: could not find building for object id {building_object_id}")
                continue
            rich.print(f"--> Adding to building: {building.object.name}, (building_id={building.id})")
            if verbose:
                rich.print(building)
                print("--> Creating Energy Renovation object")
            energy_renovation = EnergyRenovation(
                building_id=building.id,
                scenario_id=scenario_info.scenario_id,
                scenario_year=scenario_info.year
            )
            session.add(energy_renovation)
            session.commit()
            session.refresh(energy_renovation)
            if verbose:
                rich.print(energy_renovation)
            if energy_renovation.id is None:
                raise RuntimeError("Cannot insert energy_renovation into database")
            print("--> Creating PV system")
            photovoltaic_system_object = Object(
                name=f"PhotovoltaicSystem{building.object.name.replace("Building", "")}",
                object_type_id=photovoltaic_system_object_type_id,
                zone_id=zone_id,
                layer_id=energy_renovations_layer_id,
                parent_id=building.object_id,
                scenario_id=scenario_info.scenario_id,
                scenario_year=scenario_info.year
            )
            session.add(photovoltaic_system_object)
            session.commit()
            session.refresh(photovoltaic_system_object)
            if photovoltaic_system_object.id is None:
                raise RuntimeError("Cannot insert photovoltaic_system_object into database")
            if verbose:
                rich.print(photovoltaic_system_object)
            photovoltaic_ratio_attribute_id = attributes.add_float_attribute(
                object_id=photovoltaic_system_object.id,
                attribute_type_id=photovoltaic_ratio_attribute_type_id,
                value=existing_pv_ratio
            )
            photovoltaic_system = EnergyPhotovoltaicSystem(
                type=EnergyPhotovoltaicSystemType.roof_photovoltaic_system,
                object_id=photovoltaic_system_object.id,
                energy_renovation_id=energy_renovation.id,
                photovoltaic_ratio_attribute_id=photovoltaic_ratio_attribute_id
            )
            session.add(photovoltaic_system)
            session.commit()
            session.refresh(photovoltaic_system)
            num_photovoltaic += 1
            if photovoltaic_system.id is None:
                raise RuntimeError("Cannot insert photovoltaic_system into database")
            if verbose:
                rich.print(photovoltaic_system)
        rich.print()
        rich.print("*** Creating present HP systems ***")
        rich.print()
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings = session.exec(
            sqlmodel.select(Building)
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_ids))
        ).all()
        for building in buildings:
            if building.object.id is None or building.id is None:
                continue
            heating_type: int | None = attributes.get_integer_attribute_value(
                building.object.id,
                attribute_type_id=heating_attribute_type_id
            )
            # TODO: check assumption
            # NOTE: assumption made that gwaerzh2 is not useful as it is generally for annex buildings and such
            if heating_type in [7410, 7411]:
                rich.print(f"--> Found HP heating for building: {building.object.name}")
                heat_pump_energy_renovation: EnergyRenovation | None = session.exec(
                    sqlmodel.select(EnergyRenovation)
                    .where(EnergyRenovation.building_id == building.id)
                    .where(EnergyRenovation.scenario_id == scenario_info.scenario_id)
                    .where(EnergyRenovation.scenario_year == scenario_info.year)
                ).first()
                if heat_pump_energy_renovation is not None:
                    rich.print("--> Found energy renovation for building")
                    if verbose:
                        rich.print(heat_pump_energy_renovation)
                else:
                    print("--> Creating Energy Renovation object")
                    heat_pump_energy_renovation = EnergyRenovation(
                        building_id=building.id,
                        scenario_id=scenario_info.scenario_id,
                        scenario_year=scenario_info.year
                    )
                    session.add(heat_pump_energy_renovation)
                    session.commit()
                    session.refresh(heat_pump_energy_renovation)
                    if heat_pump_energy_renovation.id is None:
                        raise RuntimeError("Cannot insert energy_renovation into database")
                    if verbose:
                        rich.print(heat_pump_energy_renovation)
                print("--> Creating HeatPump")
                heat_pump_object = Object(
                    name=f"HeatPump{building.object.name.replace("Building", "")}",
                    object_type_id=heat_pump_object_type_id,
                    zone_id=zone_id,
                    layer_id=energy_renovations_layer_id,
                    parent_id=building.object_id,
                    scenario_id=scenario_info.scenario_id,
                    scenario_year=scenario_info.year
                )
                session.add(heat_pump_object)
                session.commit()
                session.refresh(heat_pump_object)
                if heat_pump_object.id is None:
                    raise RuntimeError("Cannot insert heat_pump_object into database")
                if verbose:
                    rich.print(heat_pump_object)
                heat_pump = EnergyHeatPump(
                    type=EnergyHeapPumpType.domestic_heat_pump,
                    object_id=heat_pump_object.id,
                    energy_renovation_id=heat_pump_energy_renovation.id
                )
                session.add(heat_pump)
                session.commit()
                session.refresh(heat_pump)
                num_heat_pump += 1
                if heat_pump.id is None:
                    raise RuntimeError("Cannot insert heat_pump into database")
                if verbose:
                    rich.print(heat_pump)
    rich.print(f"---> created {num_photovoltaic} photovoltaic installations")
    rich.print(f"---> created {num_heat_pump} heat pumps")

# ---

def get_building_renovation_weight(object_id : int) -> float:
    construction_period_type_id = attributes.get_attribute_type_id(
        attribute_type_name="construction_period",
        create_if_missing=False
    )
    construction_period: int | None = attributes.get_integer_attribute_value(
        object_id=object_id,
        attribute_type_id=construction_period_type_id
    )
    if construction_period is None:
        rich.print(f"WARNING: building object has no construction_period attribute: {object_id}")
        return 1.0
    if construction_period <= 1980:
        return 3.0
    elif construction_period <= 1995:
        return 2.0
    elif construction_period <= 2010:
        return 1.0
    else:
        return 0.5

# ---

def create_renovations_future(
    zone_id : int,
    scenario_info : scenario.ScenarioSimulationInfo,
    verbose : bool = False
) -> None:
    rich.print("*** Creating future energy renovations ***")
    num_partial_renovation : int = 0
    num_full_renovation : int = 0
    energy_renovations_layer_id = layers.get_layer_id(layer_name=ENERGY_RENOVATION_LAYER_NAME)
    if energy_renovations_layer_id is None:
        raise RuntimeError(f"Cannot find layer: {ENERGY_RENOVATION_LAYER_NAME}")
    partial_renovation_probability: float = get_renovation_probability(
        scenario_info=scenario_info
    )
    rich.print(f"partial_renovation_probability            : {partial_renovation_probability}")
    full_renovation_probability: float = get_full_renovation_probability(
        scenario_info=scenario_info
    )
    rich.print(f"full_renovation_probability               : {full_renovation_probability}")
    with sqlmodel.Session(database.engine) as session:
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings = session.exec(
            sqlmodel.select(Building)
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_ids))
        ).all()
        buildings_ids: list[int] = [
            building.id
            for building in buildings
            if building.id is not None
        ]
        num_buildings = len(buildings_ids)
        rich.print(f"num_buildings                             : {num_buildings}")
        target_partial_renovations = int(num_buildings * partial_renovation_probability + 0.5)
        rich.print(f"target partial renovations                : {target_partial_renovations}")
        target_full_renovations = int(num_buildings * full_renovation_probability + 0.5)
        rich.print(f"target full renovations                   : {target_full_renovations}")
        full_renovation_buildings_ids: list[int] = []
        non_fully_renovated_buildings_ids: list[int] = []
        full_renovation_weights: list[float] = []
        for building in buildings:
            for energy_renovation in building.energy_renovations:
                if (
                    energy_renovation.scenario_id == scenario_info.scenario_id and
                    building.id is not None and
                    building.object_id is not None
                ):
                    if energy_renovation.window_renovation and energy_renovation.wall_renovation:
                        full_renovation_buildings_ids.append(building.id)
            if (
                building.id is not None and
                building.object_id is not None and
                building.id not in full_renovation_buildings_ids
            ):
                non_fully_renovated_buildings_ids.append(building.id)
                renovation_weight = get_building_renovation_weight(object_id=building.object_id)
                full_renovation_weights.append(renovation_weight)
        existing_full_renovations = len(full_renovation_buildings_ids)
        rich.print(f"full renovations from previous year       : {existing_full_renovations}")
        new_full_renovations = target_full_renovations - existing_full_renovations
        if verbose:
            rich.print("non_fully_renovated_buildings_ids", non_fully_renovated_buildings_ids)
            rich.print("full_renovation_weights", full_renovation_weights)
        new_full_renovations_buildings_ids: list[int] = []
        for _ in range(new_full_renovations):
            if len(non_fully_renovated_buildings_ids) == 0:
                break
            building_id = random.choices(
                population=non_fully_renovated_buildings_ids,
                weights=full_renovation_weights,
                k=1
            )[0]
            new_full_renovations_buildings_ids.append(building_id)
            index_of = non_fully_renovated_buildings_ids.index(building_id)
            _ = non_fully_renovated_buildings_ids.pop(index_of)
            _ = full_renovation_weights.pop(index_of)
        full_renovation_buildings_ids = full_renovation_buildings_ids + new_full_renovations_buildings_ids
        rich.print(f"full renovations for this year            : {len(full_renovation_buildings_ids)}")
        partial_renovation_buildings_ids: list[int] = []
        no_renovation_buildings_ids: list[int] = []
        no_renovation_weights: list[float] = []
        for building in buildings:
            for energy_renovation in building.energy_renovations:
                if (
                    energy_renovation.scenario_id == scenario_info.scenario_id and 
                    building.id is not None and 
                    building.object_id
                ):
                    if energy_renovation.window_renovation and not energy_renovation.wall_renovation:
                        partial_renovation_buildings_ids.append(building.id)
            if (
                building.id is not None and
                building.object_id is not None and
                building.id not in full_renovation_buildings_ids
            ):
                no_renovation_buildings_ids.append(building.id)
                renovation_weight = get_building_renovation_weight(object_id=building.object_id)
                no_renovation_weights.append(renovation_weight)
        existing_partial_renovations = len(partial_renovation_buildings_ids)
        rich.print(f"partial renovations from previous year    : {existing_partial_renovations}")
        existing_renovations = existing_partial_renovations + len(full_renovation_buildings_ids)
        rich.print(f"existing renovations                      : {existing_renovations}")
        new_partial_renovations_buildings_ids: list[int] = []
        while (
            len(new_partial_renovations_buildings_ids) + 
            len(full_renovation_buildings_ids) +
            existing_partial_renovations < 
            target_partial_renovations
        ):
            if len(no_renovation_buildings_ids) == 0:
                break
            building_id = random.choices(
                population=no_renovation_buildings_ids,
                weights=no_renovation_weights,
                k=1
            )[0]
            new_partial_renovations_buildings_ids.append(building_id)
            index_of = no_renovation_buildings_ids.index(building_id)
            _ = no_renovation_buildings_ids.pop(index_of)
            _ = no_renovation_weights.pop(index_of)
        rich.print(f"new partial renovations                   : {len(new_partial_renovations_buildings_ids)}")
        for building in buildings:
            if building.object.id is None or building.id is None:
                continue
            has_windows_renovation : bool = False
            has_floor_renovation : bool = False
            has_wall_renovation : bool = False
            has_roof_renovation : bool = False
            if (
                building.id in new_partial_renovations_buildings_ids or
                building.id in partial_renovation_buildings_ids
            ):
                has_windows_renovation = True
                num_partial_renovation += 1
            elif building.id in full_renovation_buildings_ids:
                has_windows_renovation = True
                has_floor_renovation = True
                has_wall_renovation = True
                has_roof_renovation = True
                num_full_renovation += 1
            else:
                continue
            if (
                has_windows_renovation or
                has_floor_renovation or
                has_wall_renovation or
                has_roof_renovation
            ):
                if verbose:
                    print("--> Creating Energy Renovation object")
                energy_renovation = EnergyRenovation(
                    building_id=building.id,
                    scenario_id=scenario_info.scenario_id,
                    scenario_year=scenario_info.year,
                    wall_renovation=has_wall_renovation,
                    window_renovation=has_windows_renovation,
                    roof_renovation=has_roof_renovation,
                    floor_renovation=has_floor_renovation,
                )
                session.add(energy_renovation)
                session.commit()
                session.refresh(energy_renovation)
                if energy_renovation.id is None:
                    raise RuntimeError("Cannot insert energy_renovation into database")
                if verbose:
                    rich.print(energy_renovation)
    rich.print(f"---> created {num_partial_renovation} partial installations")
    rich.print(f"---> created {num_full_renovation} full renovations")
    rich.print(f"---> created {num_partial_renovation+num_full_renovation} total renovations")

# ---

def create_photovoltaic_future(
    zone_id : int,
    scenario_info : scenario.ScenarioSimulationInfo,
    present_baseline: scenario.ScenarioSimulationInfo,
    existing_pv_ratio : float = 0.7,
    renovation_photovoltaic_weight : float = 2.0,
    verbose : bool = False
) -> None:
    num_photovoltaic : int = 0
    energy_renovations_layer_id = layers.get_layer_id(layer_name=ENERGY_RENOVATION_LAYER_NAME)
    if energy_renovations_layer_id is None:
        raise RuntimeError(f"Cannot find layer: {ENERGY_RENOVATION_LAYER_NAME}")
    photovoltaic_system_object_type_id = objects.get_object_type_id(
        object_type_name="Photovoltaic System",
        create_if_missing=True
    )
    photovoltaic_ratio_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name=PHOTOVOLTAIC_RATIO_ATTRIBUTE_ID,
        create_if_missing=True
    )
    renewable_deployment_probability: float = get_renewable_deployment_probability(
        scenario_info=scenario_info
    )
    rich.print(f"renewable deployment probability            : {renewable_deployment_probability}")
    with sqlmodel.Session(database.engine) as session:
        rich.print("*** Creating photovoltaic future ***")
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings = session.exec(
            sqlmodel.select(Building)
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_ids))
        ).all()
        num_buildings = len(buildings)
        rich.print(f"num_buildings                             : {num_buildings}")
        past_photovoltaic_buildings_ids: list[int] = []
        no_photovoltaic_buildings_ids: list[int] = []
        photovoltaic_buildings_weights: list[float] = []
        for building in buildings:
            if building.id is None:
                continue
            has_photovoltaic_system : bool = False
            for building_energy_renovation in building.energy_renovations:
                if building_energy_renovation.scenario_id in [
                    present_baseline.scenario_id,
                    scenario_info.scenario_id
                ]:
                    if len(building_energy_renovation.energy_photovoltaic_systems) > 0:
                        past_photovoltaic_buildings_ids.append(building.id)
                        has_photovoltaic_system = True
                        break
            if not has_photovoltaic_system:
                no_photovoltaic_buildings_ids.append(building.id)
                if len(building.energy_renovations) > 1:
                    photovoltaic_buildings_weights.append(renovation_photovoltaic_weight)
                else:
                    photovoltaic_buildings_weights.append(1.0)
        num_past_photovoltaic_buildings : int = len(past_photovoltaic_buildings_ids)
        target_photovoltaic_buildings : int = int(num_buildings * renewable_deployment_probability + 0.5)
        new_photovoltaic_buildings_ids: list[int] = []
        while (
            len(new_photovoltaic_buildings_ids) +
            num_past_photovoltaic_buildings <
            target_photovoltaic_buildings
        ):
            if len(no_photovoltaic_buildings_ids) == 0:
                break
            building_id = random.choices(
                population=no_photovoltaic_buildings_ids,
                weights=photovoltaic_buildings_weights,
                k=1
            )[0]
            new_photovoltaic_buildings_ids.append(building_id)
            index_of = no_photovoltaic_buildings_ids.index(building_id)
            _ = no_photovoltaic_buildings_ids.pop(index_of)
            _ = photovoltaic_buildings_weights.pop(index_of)
        photovoltaic_buildings_ids: list[int] = new_photovoltaic_buildings_ids + past_photovoltaic_buildings_ids
        for building in buildings:
            if building.id is None:
                continue
            if building.id not in photovoltaic_buildings_ids:
                continue
            energy_renovation: EnergyRenovation | None = session.exec(
                sqlmodel.select(EnergyRenovation)
                .where(EnergyRenovation.building_id == building.id)
                .where(EnergyRenovation.scenario_id == scenario_info.scenario_id)
                .where(EnergyRenovation.scenario_year == scenario_info.year)
            ).first()
            if energy_renovation is None:
                if verbose:
                    print("--> Creating Energy Renovation object")
                energy_renovation = EnergyRenovation(
                    building_id=building.id,
                    scenario_id=scenario_info.scenario_id,
                    scenario_year=scenario_info.year,
                    wall_renovation=False,
                    window_renovation=False,
                    roof_renovation=False,
                    floor_renovation=False,
                )
                session.add(energy_renovation)
                session.commit()
                session.refresh(energy_renovation)
                if energy_renovation.id is None:
                    raise RuntimeError("Cannot insert energy_renovation into database")
                if verbose:
                    rich.print(energy_renovation)
            elif verbose:
                print("--> Found Energy Renovation object")
                rich.print(energy_renovation)
            if verbose:
                print("--> Creating PV system")
            photovoltaic_system_object = Object(
                name=f"PhotovoltaicSystem{building.object.name.replace("Building", "")}",
                object_type_id=photovoltaic_system_object_type_id,
                zone_id=zone_id,
                layer_id=energy_renovations_layer_id,
                parent_id=building.object_id,
                scenario_id=scenario_info.scenario_id,
                scenario_year=scenario_info.year
            )
            session.add(photovoltaic_system_object)
            session.commit()
            session.refresh(photovoltaic_system_object)
            if photovoltaic_system_object.id is None:
                raise RuntimeError("Cannot insert photovoltaic_system_object into database")
            if verbose:
                rich.print(photovoltaic_system_object)
            photovoltaic_ratio_attribute_id = attributes.add_float_attribute(
                object_id=photovoltaic_system_object.id,
                attribute_type_id=photovoltaic_ratio_attribute_type_id,
                value=existing_pv_ratio
            )
            photovoltaic_system = EnergyPhotovoltaicSystem(
                type=EnergyPhotovoltaicSystemType.roof_photovoltaic_system,
                object_id=photovoltaic_system_object.id,
                energy_renovation_id=energy_renovation.id,
                photovoltaic_ratio_attribute_id=photovoltaic_ratio_attribute_id
            )
            session.add(photovoltaic_system)
            session.commit()
            session.refresh(photovoltaic_system)
            if photovoltaic_system.id is None:
                raise RuntimeError("Cannot insert photovoltaic_system into database")
            if verbose:
                rich.print(photovoltaic_system)
            num_photovoltaic +=1
    rich.print(f"---> found {num_past_photovoltaic_buildings} past photovoltaic installations")
    rich.print(f"---> added {len(new_photovoltaic_buildings_ids)} new photovoltaic installations")
    rich.print(f"---> created {num_photovoltaic} photovoltaic installations")

# ---

# TODO

# def create_heat_pump_future(
#     zone_id : int,
#     scenario_info : scenario.ScenarioSimulationInfo,
#     present_baseline: scenario.ScenarioSimulationInfo,
#     verbose : bool = False
# ) -> None:
#     pass

# ---

def create_energy_renovations_future(
    zone_id : int,
    scenario_info : scenario.ScenarioSimulationInfo,
    present_baseline: scenario.ScenarioSimulationInfo,
    verbose : bool = False
) -> None:
    create_renovations_future(
        zone_id=zone_id,
        scenario_info=scenario_info,
        verbose=verbose
    )
    create_photovoltaic_future(
        zone_id=zone_id,
        scenario_info=scenario_info,
        present_baseline=present_baseline,
        verbose=verbose
    )
    # create_heat_pump_future(
    #     zone_id=zone_id,
    #     scenario_info=scenario_info,
    #     present_baseline=present_baseline,
    #     verbose=verbose
    # )

# ---

def create_energy_renovations() -> None:
    print("")
    rich.print("-> Creating energy renovations...")
    with sqlmodel.Session(database.engine) as session:
        zones = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status == ZoneStatus.processed)
        ).all()
        for zone in zones:
            if zone.id is not None:
                rich.print("")
                rich.print(f"--> Processing zone: {zone.name} (id={zone.id})")
                scenarios_infos: list[scenario.ScenarioSimulationInfo] = (
                    scenario.get_zone_scenarios_info(zone_id=zone.id)
                )
                rich.print("--> Creating present baselines")
                present_baseline : scenario.ScenarioSimulationInfo | None = None
                for scenario_info in scenarios_infos:
                    if not scenario_info.future:
                        rich.print(f"--> Processing scenario: {scenario_info.name}")
                        create_energy_renovations_present(
                            zone_id=zone.id,
                            scenario_info=scenario_info
                        )
                        present_baseline = scenario_info
                        break
                rich.print("--> Creating futures")
                for scenario_info in scenarios_infos:
                    if scenario_info.future:
                        rich.print(f"--> Processing scenario: {scenario_info.name}")
                        if present_baseline is None:
                            raise RuntimeError("cannot find present baseline")
                        create_energy_renovations_future(
                            zone_id=zone.id,
                            scenario_info=scenario_info,
                            present_baseline=present_baseline
                        )
    print("... done")

# ---

def delete_energy_renovations() -> None:
    print("")
    print("-> Deleting energy renovations...")
    with sqlmodel.Session(database.engine) as session:
        energy_renovations = session.exec(
            sqlmodel.select(EnergyRenovation)
        ).all()
        for energy_renovation in energy_renovations:
            for energy_photovoltaic_system in energy_renovation.energy_photovoltaic_systems:
                object_item = energy_photovoltaic_system.object
                for attribute in object_item.attributes:
                    session.delete(attribute)
                session.delete(energy_photovoltaic_system)
                session.delete(object_item)
            for energy_heat_pumps in energy_renovation.energy_heat_pumps:
                object_item = energy_heat_pumps.object
                for attribute in object_item.attributes:
                    session.delete(attribute)
                session.delete(energy_heat_pumps)
                session.delete(object_item)
            session.delete(energy_renovation)
            session.commit()
    print("... done")

# ---

@click.group(help='Energy renovations', chain=True)
@click.pass_context
def energy_renovation(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@energy_renovation.command(help="Create all energy renovations")
def create_all() -> None:
    create_energy_renovations()

# ---

@energy_renovation.command(help="Create all energy renovations")
def delete_all() -> None:
    delete_energy_renovations()

# ---

@energy_renovation.command(help='Show renovation probabilities')
def show_probabilities() -> None:
    with sqlmodel.Session(database.engine) as session:
        zones = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.type == ZoneType.block)
            .where(Zone.status == ZoneStatus.processed)
        ).all()
        for zone in zones:
            if zone.id is not None:
                rich.print(f"-> zone: {zone.name} (id={zone.id})")
                scenarios_infos: list[scenario.ScenarioSimulationInfo] = (
                    scenario.get_zone_scenarios_info(zone_id=zone.id)
                )
                for scenario_info in scenarios_infos:
                    rich.print("--->", scenario_info.name, scenario_info.year)
                    rich.print(f"     renewable_deployment : {get_renewable_deployment_probability(scenario_info)}")
                    rich.print(f"     renovation_partial   : {get_renovation_probability(scenario_info)}")
                    rich.print(f"     renovation_full      : {get_full_renovation_probability(scenario_info)}")

# ---
