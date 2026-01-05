#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
#
# Some parts adapted from citysim_db_linker / william oh code

import dataclasses
import importlib.resources
from io import TextIOWrapper

import os
import shutil
import subprocess
import sys
import time
import typing

import rich
import geoalchemy2
import geoalchemy2.functions
import sqlmodel
from xml.etree.ElementTree import Element, SubElement

import tqdm

from openbeers import attributes
from openbeers import config
from openbeers.citysim import citysim_xml
from openbeers.citysim import citysim_dictionaries
from openbeers import layers
from openbeers import database
from openbeers.cityjson import geojson_geometry
from openbeers.citysim.energy import PhotovoltaicType, get_photovoltaic_year_type
from openbeers.models.building import Building
from openbeers.models.energy_renovation import EnergyRenovation
from openbeers.models.object import Object
from openbeers.models.scenario import Scenario, ScenarioPhotovoltaicType
from openbeers.models.simulation import Simulation, SimulationStatus
from openbeers.models.surface import Surface, SurfaceType
from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystemType
from openbeers.citysim.citysim_xml import CitySimSurface, get_ventilation_rate
from openbeers.cityjson import GeoJSONGeometry, GeoJSONGeometryType
from openbeers.scripts.scenario import get_zone_scenarios_info
from openbeers.scripts.scenario import ScenarioSimulationInfo

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false
# pyright: reportCallIssue=false
# pyright: reportArgumentType=false
# pyright: reportUnreachable=false
# pyright: reportAny=false

# ---

@dataclasses.dataclass
class CitySimGroundLayer:

    layer_name : str
    short_wave_reflectance : float
    k_factor : float
    detailed_simulation : bool
    composite_type: int

# ---

CITYSIM_GROUND_LAYERS: list[CitySimGroundLayer] = [
    CitySimGroundLayer(
        layer_name="ground:road",
        short_wave_reflectance=0.08,
        k_factor=0.,
        detailed_simulation=False,
        composite_type=400
    ),
    CitySimGroundLayer(
        layer_name="ground:vegetation",
        short_wave_reflectance=0.3,
        k_factor=0.43,
        detailed_simulation=False,
        composite_type=401
    ),
    CitySimGroundLayer(
        layer_name="ground:water",
        short_wave_reflectance=0.3,
        k_factor=1.0,
        detailed_simulation=False,
        composite_type=402
    ),
    CitySimGroundLayer(
        layer_name="ground:other",
        short_wave_reflectance=0.21,
        k_factor=0.,
        detailed_simulation=False,
        composite_type=403
    ),
]

# ---

KEEP_FILE_POSTFIX : list[str] = [
    ".xml",
    "_TH.out",
    "_YearlyResults.out",
    "_YearlyResultsPerBuilding.out",
    ".log",
    ".cli"
]

# ---

def get_zone_buildings_ids(zone_id : int) -> list[int]:
    """ Get all buildings (ids) in a given zone. """
    buildings_ids : list[int]
    with sqlmodel.Session(bind=database.engine) as session:
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        objects_ids = [
            object_id
            for object_id in zone_objects_ids
            if object_id is not None
        ]
        zone_buildings_ids = session.exec(
            sqlmodel.select(Building.id)
            .where(sqlmodel.col(Building.object_id).in_(objects_ids))
        ).all()
        buildings_ids = [
            building_id
            for building_id in zone_buildings_ids
            if building_id is not None
        ]
    return buildings_ids

# ---

def get_scene_center_2d(
    zone_id : int
) -> tuple[float, float]:
    """ Compute the center of the scene and return a tuple with its (x,y) coordinates. """
    with sqlmodel.Session(bind=database.engine) as session:
        buildings_ids = get_zone_buildings_ids(zone_id=zone_id)
        wall_surfaces_ids = session.exec(
            sqlmodel.select(Building.wall_surface_id)
            .where(sqlmodel.col(Building.id).in_(buildings_ids))
        ).all()
        surfaces_ids = [
            surface_id
            for surface_id in wall_surfaces_ids
            if surface_id is not None
        ]
        if len(surfaces_ids) < 1:
            raise RuntimeError(f"No buildings in zone: {zone_id}")

        # ---

        min_x_multipolygons = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_XMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        min_x_collection = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_XMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.collection
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        min_x_all = [
            value
            for value in min_x_multipolygons
            if isinstance(value, float) 
        ]
        min_x_all += [
            value
            for value in min_x_collection
            if isinstance(value, float)
        ]
        if len(min_x_all) == 0:
            raise RuntimeError(f"Cannot compute scene center: {zone_id}")
        min_x = min(min_x_all)

        # ---

        max_x_multipolygons = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_XMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        max_x_collection = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_XMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.collection
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        max_x_all = [
            value
            for value in max_x_multipolygons
            if isinstance(value, float) 
        ]
        max_x_all += [
            value
            for value in max_x_collection
            if isinstance(value, float)
        ]
        if len(max_x_all) == 0:
            raise RuntimeError(f"Cannot compute scene center: {zone_id}")
        max_x = min(max_x_all)


        # ---

        min_y_multipolygons = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_YMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        min_y_collection = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_YMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.collection
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        min_y_all = [
            value
            for value in min_y_multipolygons
            if isinstance(value, float) 
        ]
        min_y_all += [
            value
            for value in min_y_collection
            if isinstance(value, float)
        ]
        if len(min_y_all) == 0:
            raise RuntimeError(f"Cannot compute scene center: {zone_id}")
        min_y = min(min_y_all)

        # ---

        max_y_multipolygons = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_YMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        max_y_collection = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_YMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.collection
                    )
                )
            )
            .where(sqlmodel.col(Surface.id).in_(surfaces_ids))
        ).all()
        max_y_all = [
            value
            for value in max_y_multipolygons
            if isinstance(value, float) 
        ]
        max_y_all += [
            value
            for value in max_y_collection
            if isinstance(value, float)
        ]
        if len(max_y_all) == 0:
            raise RuntimeError(f"Cannot compute scene center: {zone_id}")
        max_y = min(max_y_all)

    # ---

    mean_x = (min_x + max_x)/2
    mean_y = (min_y + max_y)/2
    return (mean_x, mean_y)

# ---

def get_building_surface_polygons(
    building_id : int,
    surface_class : citysim_xml.CitySimSurfaceClass,
    flip_surface : bool = False
) -> list[list[list[float]]] | None:
    """ Return a list of triangles corresponding to a particular surface of a building. """
    surface_polygons : list[list[list[float]]] = []
    with sqlmodel.Session(bind=database.engine) as session:
        building_object = session.exec(
            sqlmodel.select(Building)
            .where(Building.id == building_id)
        ).first()
        if building_object is None:
            raise RuntimeError(f"Cannot find building : {building_id}")
        surface_id : int | None = None
        if surface_class == citysim_xml.CitySimSurfaceClass.floor:
            surface_id = building_object.floor_surface_id
        elif surface_class == citysim_xml.CitySimSurfaceClass.wall:
            surface_id = building_object.wall_surface_id
        elif surface_class == citysim_xml.CitySimSurfaceClass.roof:
            surface_id = building_object.roof_surface_id
        if surface_id is None:
            return None
        surface_type : SurfaceType = typing.cast(
            SurfaceType,
            session.exec(
                sqlmodel.select(Surface.surface_type) # type:ignore
                .where(Surface.id == surface_id)
            ).first()
        )
        polygon_vertices : list[list[float]]
        vertex_coordinates: list[float]
        if surface_type == SurfaceType.multipolygon3d:
            surface_multipolygon: GeoJSONGeometry | None = geojson_geometry(
                session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                            Surface.data
                        )
                    )
                    .where(Surface.id == surface_id)
                ).first()
            ) 
            if surface_multipolygon is None or surface_multipolygon.coordinates is None:
                return None
            if surface_multipolygon.type != GeoJSONGeometryType.MultiPolygon:
                raise RuntimeError("Invalid multipolygon")
            for polygon_coordinates in surface_multipolygon.coordinates:
                if not isinstance(polygon_coordinates, list):
                    return None
                polygon_outer_boundary = polygon_coordinates[0]
                if not isinstance(polygon_outer_boundary, list):
                    continue
                polygon_outer_boundary = typing.cast(
                    list[list[float]],
                    polygon_outer_boundary
                )
                num_vertices = len(polygon_outer_boundary) - 1
                if num_vertices < 3:
                    raise RuntimeError("Invalid polygon")
                polygon_vertices = []
                vertices_hash = []
                for v_i in range(num_vertices):
                    vertex_coordinates = polygon_outer_boundary[v_i]
                    if len(vertex_coordinates) != 3:
                        raise RuntimeError("Invalid vertex")
                    vertex_hash = f"{vertex_coordinates[0]:.1f}-{vertex_coordinates[1]:.1f}-{vertex_coordinates[2]:.1f}"
                    if vertex_hash not in vertices_hash:
                        polygon_vertices.append(vertex_coordinates)
                    vertices_hash.append(vertex_hash)
                if len(polygon_vertices) >= 3:
                    if flip_surface:
                        polygon_vertices.reverse()
                    surface_polygons.append(polygon_vertices)
        elif surface_type == SurfaceType.geometry_collection:
            surface_collection = geojson_geometry(
                session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                            Surface.collection
                        )
                    )
                    .where(Surface.id == surface_id)
                ).first()
            ) 
            if surface_collection is None or surface_collection.geometries is None:
                return None
            for surface_geometry in surface_collection.geometries:
                if surface_geometry.type != GeoJSONGeometryType.Polygon:
                    print(f"WARNING: unsupported geometry type: {surface_geometry.type.name}")
                    continue
                if surface_geometry.coordinates is None:
                    print("WARNING: empty polygon")
                    continue
                polygon_outer_boundary = surface_geometry.coordinates[0]
                if not isinstance(polygon_outer_boundary, list):
                    continue
                polygon_outer_boundary = typing.cast(
                    list[list[float]],
                    polygon_outer_boundary
                )
                num_vertices = len(polygon_outer_boundary) - 1
                if num_vertices < 3:
                    raise RuntimeError("Invalid polygon")
                polygon_vertices = []
                vertices_hash = []
                for v_i in range(num_vertices):
                    vertex_coordinates = polygon_outer_boundary[v_i]
                    if len(vertex_coordinates) != 3:
                        raise RuntimeError("Invalid vertex")
                    vertex_hash = f"{vertex_coordinates[0]:.1f}-{vertex_coordinates[1]:.1f}-{vertex_coordinates[2]:.1f}"
                    if vertex_hash not in vertices_hash:
                        polygon_vertices.append(vertex_coordinates)
                    vertices_hash.append(vertex_hash)
                if len(polygon_vertices) >= 3:
                    if flip_surface:
                        polygon_vertices.reverse()
                    surface_polygons.append(polygon_vertices)
        else:
            raise RuntimeError(f"Unsupported surface type: {surface_type.name}")
        if len(surface_polygons) == 0:
            return None
        return surface_polygons

# ---

def get_layer_surface_polygons(
    layer_id : int,
    zone_id : int,
    flip_surface : bool = False
) -> list[list[list[float]]] | None:
    """ Return a list of triangles corresponding to a particular surface of a building. """
    surface_polygons : list[list[list[float]]] = []
    with sqlmodel.Session(bind=database.engine) as session:
        surfaces_ids = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.layer_id == layer_id)
            .where(Surface.zone_id == zone_id)
        ).all()
        for surface_id in surfaces_ids:
            if surface_id is None:
                continue
            surface_type : SurfaceType = typing.cast(
                SurfaceType,
                session.exec(
                    sqlmodel.select(Surface.surface_type)
                    .where(Surface.id == surface_id)
                ).first()
            )
            polygon_vertices : list[list[float]]
            vertex_coordinates: list[float]
            if surface_type == SurfaceType.multipolygon3d:
                surface_multipolygon: GeoJSONGeometry | None = geojson_geometry(
                    session.exec(
                        sqlmodel.select(
                            geoalchemy2.functions.ST_AsGeoJSON(
                                Surface.data
                            )
                        )
                        .where(Surface.id == surface_id)
                        .where(
                            geoalchemy2.functions.ST_3DArea(
                            geoalchemy2.functions.ST_AsGeoJSON(
                                Surface.data
                            )) > 1.0
                        )
                    ).first()
                ) 
                if surface_multipolygon is None or surface_multipolygon.coordinates is None:
                    return None
                if surface_multipolygon.type != GeoJSONGeometryType.MultiPolygon:
                    raise RuntimeError("Invalid multipolygon")
                for polygon_coordinates in surface_multipolygon.coordinates:
                    if not isinstance(polygon_coordinates, list):
                        return None
                    polygon_outer_boundary = polygon_coordinates[0]
                    if not isinstance(polygon_outer_boundary, list):
                        continue
                    polygon_outer_boundary = typing.cast(
                        list[list[float]],
                        polygon_outer_boundary
                    )
                    num_vertices = len(polygon_outer_boundary) - 1
                    if num_vertices < 3:
                        raise RuntimeError("Invalid polygon")
                    polygon_vertices = []
                    vertices_hash = []
                    for v_i in range(num_vertices):
                        vertex_coordinates = polygon_outer_boundary[v_i]
                        if len(vertex_coordinates) != 3:
                            raise RuntimeError("Invalid vertex")
                        vertex_hash = f"{vertex_coordinates[0]:.1f}-{vertex_coordinates[1]:.1f}-{vertex_coordinates[2]:.1f}"
                        if vertex_hash not in vertices_hash:
                            polygon_vertices.append(vertex_coordinates)
                        vertices_hash.append(vertex_hash)
                    if len(polygon_vertices) >= 3:
                        if flip_surface:
                            polygon_vertices.reverse()
                        surface_polygons.append(polygon_vertices)
            elif surface_type == SurfaceType.geometry_collection:
                surface_collection = geojson_geometry(
                    session.exec(
                        sqlmodel.select(
                            geoalchemy2.functions.ST_AsGeoJSON(
                                Surface.collection
                            )
                        )
                        .where(Surface.id == surface_id)
                    ).first()
                ) 
                if surface_collection is None or surface_collection.geometries is None:
                    return None
                for surface_geometry in surface_collection.geometries:
                    if surface_geometry.type != GeoJSONGeometryType.Polygon:
                        print(f"WARNING: unsupported geometry type: {surface_geometry.type.name}")
                        continue
                    if surface_geometry.coordinates is None:
                        print("WARNING: empty polygon")
                        continue
                    polygon_outer_boundary = surface_geometry.coordinates[0]
                    if not isinstance(polygon_outer_boundary, list):
                        continue
                    polygon_outer_boundary = typing.cast(
                        list[list[float]],
                        polygon_outer_boundary
                    )
                    num_vertices = len(polygon_outer_boundary) - 1
                    if num_vertices < 3:
                        raise RuntimeError("Invalid polygon")
                    polygon_vertices = []
                    vertices_hash = []
                    for v_i in range(num_vertices):
                        vertex_coordinates = polygon_outer_boundary[v_i]
                        if len(vertex_coordinates) != 3:
                            raise RuntimeError("Invalid vertex")
                        vertex_hash = f"{vertex_coordinates[0]:.1f}-{vertex_coordinates[1]:.1f}-{vertex_coordinates[2]:.1f}"
                        if vertex_hash not in vertices_hash:
                            polygon_vertices.append(vertex_coordinates)
                        vertices_hash.append(vertex_hash)
                    if len(polygon_vertices) >=3:
                        if flip_surface:
                            polygon_vertices.reverse()
                        surface_polygons.append(polygon_vertices)
            else:
                raise RuntimeError(f"Unsupported surface type: {surface_type.name}")
        if len(surface_polygons) == 0:
            return None
        return surface_polygons

# ---

def get_building_construction_year(
    building_id : int
) -> int | None:
    """ Get a building construction year from its object's id. """
    with sqlmodel.Session(bind=database.engine) as session:
        construction_period_attribute_id = session.exec(
            sqlmodel.select(Building.construction_period_attribute_id)
            .where(Building.id == building_id)
        ).first()
        if construction_period_attribute_id is not None:
            construction_year = attributes.get_integer_value_from_attribute_id(
                attribute_id=construction_period_attribute_id
            )
            if construction_year is not None:
                return construction_year
    return None

# ---

def get_building_citysim_surfaces(
    building_id : int,
    surface_class : citysim_xml.CitySimSurfaceClass,
    flip_surface : bool = False,
    renovation_window : bool = False,
    renovation_wall : bool = False,
    renovation_roof : bool = False,
    renovation_floor : bool = False,
    photovoltaic_type : PhotovoltaicType | None = None,
    photovoltaic_ratio : float | None = None
) -> list[citysim_xml.CitySimSurface]:
    """ Builds a list of CitySim surface for a building and a given surface class. """
    surface_polygons = get_building_surface_polygons(
        building_id=building_id,
        surface_class=surface_class,
        flip_surface=flip_surface
    )
    if surface_polygons is None:
        return []
    citysim_surfaces : list[citysim_xml.CitySimSurface] = []
    construction_year : int | None = get_building_construction_year(building_id=building_id)
    # by default, most recent building
    construction_year_key : int = max(citysim_dictionaries.THRESHOLDS.keys())
    if construction_year is not None: 
        for year in citysim_dictionaries.THRESHOLDS.keys():
            if construction_year <= year:
                construction_year_key = year
    values: tuple[int, int, int, float, float, float, float] = \
        citysim_dictionaries.THRESHOLDS[construction_year_key]
    surface_type : int
    wall_type : int = values[0]
    roof_type : int = values[1]
    floor_type : int = values[2]
    glazing_u_value : float = values[4]
    glazing_g_value : float= values[5]
    glazing_ratio : float = values[6]
    openable_ratio : float
    shortwave_reflectance : float
    # William Oh renovation assumptions + glazing g value renovation assumption
    if renovation_window:
        glazing_u_value = 1.2
        glazing_g_value = 0.53
    if renovation_wall:
        wall_type = wall_type + 10 if wall_type < 108 else 117
    if renovation_roof:
        roof_type = 207
    if renovation_floor:
        roof_type = 307
    # Surface assumptions
    if surface_class == citysim_xml.CitySimSurfaceClass.floor:
        openable_ratio = 0.0
        shortwave_reflectance = 0.2
        surface_type = floor_type
    elif surface_class == citysim_xml.CitySimSurfaceClass.wall:
        openable_ratio = 0.5
        shortwave_reflectance = 0.2
        surface_type = wall_type
    elif surface_class == citysim_xml.CitySimSurfaceClass.roof:
        openable_ratio = 0.0 
        shortwave_reflectance = 0.2
        surface_type = roof_type
    else:
        raise RuntimeError(f"Unsupported surface class: {surface_class.name}")
    for polygon in surface_polygons:
        citysim_surface = citysim_xml.CitySimSurface(
            boundary_vertices=polygon,
            surface_class=surface_class,
            surface_type=surface_type,
            glazing_ratio=glazing_ratio,
            glazing_u_value=glazing_u_value,
            glazing_g_value=glazing_g_value,
            openable_ratio=openable_ratio,
            shortwave_reflectance=shortwave_reflectance,
            photovoltaic_type=photovoltaic_type,
            photovoltaic_ratio=photovoltaic_ratio
        )
        citysim_surfaces.append(citysim_surface)
    return citysim_surfaces

# ---

def get_ground_citysim_surfaces(
    layer_id : int,
    zone_id : int,
    surface_type : int,
    surface_class : citysim_xml.CitySimSurfaceClass = \
        citysim_xml.CitySimSurfaceClass.ground,
    flip_surface : bool = False,
) -> list[citysim_xml.CitySimSurface]:
    """ Builds a list of CitySim surface for a building and a given surface class. """
    surface_polygons = get_layer_surface_polygons(
        layer_id=layer_id,
        zone_id=zone_id,
        flip_surface=flip_surface
    )
    if surface_polygons is None:
        return []
    citysim_surfaces : list[citysim_xml.CitySimSurface] = []
    for polygon in surface_polygons:
        citysim_surface = citysim_xml.CitySimSurface(
            boundary_vertices=polygon,
            surface_class=surface_class,
            surface_type=surface_type,
        )
        citysim_surfaces.append(citysim_surface)
    return citysim_surfaces

# ---

def get_building_key(building_id : int) -> str:
    with sqlmodel.Session(bind=database.engine) as session:
        object_id = session.exec(
            sqlmodel.select(Building.object_id)
            .where(Building.id == building_id)
        ).first()
        if object_id is not None:
            object_name = session.exec(
                sqlmodel.select(Object.name)
                .where(Object.id == object_id)
            ).first()
            if object_name is not None and len(object_name) > 0:
                return object_name
    return f"Building-id-{building_id}"

# ---

def get_building_volume(
    building_id : int,
    default_volume : float = 1000.0
) -> float:
    with sqlmodel.Session(bind=database.engine) as session:
        volume_attribute_id = session.exec(
            sqlmodel.select(Building.volume_attribute_id)
            .where(Building.id == building_id)
        ).first()
        if volume_attribute_id is not None:
            volume = attributes.get_float_value_from_attribute_id(
                attribute_id=volume_attribute_id
            )
            if volume is not None:
                return volume
    return default_volume

# ---

def get_building_type(
    building_id : int,
    default_building_type : int = 1
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        building_type_attribute_id = session.exec(
            sqlmodel.select(Building.building_type_attribute_id)
            .where(Building.id == building_id)
        ).first()
        if building_type_attribute_id is not None:
            building_type = attributes.get_integer_value_from_attribute_id(
                attribute_id=building_type_attribute_id
            )
            if building_type is not None and str(building_type) in citysim_dictionaries.TYPE:
                return citysim_dictionaries.TYPE[str(building_type)]
    return default_building_type

# ---

def get_min_temperature_set_point(
    building_type : int,
    default_min_temperature : float = 21.0
) -> float:
    if str(building_type) in citysim_dictionaries.TEMPERATURE:
        return citysim_dictionaries.TEMPERATURE[str(building_type)]
    return default_min_temperature

# ---

def get_building_num_occupants(
    building_id : int,
    default_num_occupants : int = 5
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        num_occupants_attribute_id = session.exec(
            sqlmodel.select(Building.num_occupants_attribute_id)
            .where(Building.id == building_id)
        ).first()
        if num_occupants_attribute_id is not None:
            num_occupants = attributes.get_integer_value_from_attribute_id(
                attribute_id=num_occupants_attribute_id
            )
            if num_occupants is not None:
                return num_occupants
    return default_num_occupants

# ---

def get_scenario_photovoltaic_type(
    scenario_id : int
) -> ScenarioPhotovoltaicType | None:
    with sqlmodel.Session(bind=database.engine) as session:
        scenario = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.id == scenario_id)
        ).first()
        if scenario is None:
            raise RuntimeError
        if scenario.photovoltaic_installation:
            return scenario.photovoltaic_type

# ---

def get_photovoltaic_ratio(
    building_id : int,
    scenario_id : int,
    scenario_year : int,
    photovoltaic_system_type : EnergyPhotovoltaicSystemType
) -> float | None:
    with sqlmodel.Session(bind=database.engine) as session:
        energy_renovation: EnergyRenovation | None = session.exec(
            sqlmodel.select(EnergyRenovation)
            .where(EnergyRenovation.building_id == building_id)
            .where(EnergyRenovation.scenario_id == scenario_id)
            .where(EnergyRenovation.scenario_year == scenario_year)
        ).first()
        if energy_renovation is None:
            return None
        for photovoltaic_system in energy_renovation.energy_photovoltaic_systems:
            if photovoltaic_system.type == photovoltaic_system_type:
                if photovoltaic_system.photovoltaic_ratio is not None:
                    return photovoltaic_system.photovoltaic_ratio.value_float
                else:
                    return None
        return None

# ---

def get_heat_pump(
    building_id : int,
    scenario_id : int,
    scenario_year : int
) -> bool:
    with sqlmodel.Session(bind=database.engine) as session:
        energy_renovation: EnergyRenovation | None = session.exec(
            sqlmodel.select(EnergyRenovation)
            .where(EnergyRenovation.building_id == building_id)
            .where(EnergyRenovation.scenario_id == scenario_id)
            .where(EnergyRenovation.scenario_year == scenario_year)
        ).first()
        if energy_renovation is None:
            return False
        if len(energy_renovation.energy_heat_pumps):
            return True
        return False

# ---

@dataclasses.dataclass
class BuildingRenovation:

    wall_renovation : bool = False
    window_renovation : bool = False
    roof_renovation : bool = False
    floor_renovation : bool = False

# ---

def get_building_renovation(
    building_id : int,
    scenario_id : int,
    scenario_year : int
) -> BuildingRenovation:
    building_renovation = BuildingRenovation()
    with sqlmodel.Session(bind=database.engine) as session:
        energy_renovation: EnergyRenovation | None = session.exec(
            sqlmodel.select(EnergyRenovation)
            .where(EnergyRenovation.building_id == building_id)
            .where(EnergyRenovation.scenario_id == scenario_id)
            .where(EnergyRenovation.scenario_year == scenario_year)
        ).first()
        if energy_renovation is not None:
            building_renovation.wall_renovation = energy_renovation.wall_renovation
            building_renovation.window_renovation = energy_renovation.window_renovation
            building_renovation.roof_renovation = energy_renovation.roof_renovation
            building_renovation.floor_renovation = energy_renovation.floor_renovation
    return building_renovation

# ---

def add_building(
    city_simulation : Element,
    district : Element,
    building_id : int,
    center_coordinates_2d : tuple[float, float],
    scenario_id : int,
    year : int,
    net_volume_ratio : float = 0.8,
    cool_tank : bool = False,
    min_building_volume : float = 40.0,
    model_heat_pump : bool = False
) -> tuple[Element, Element]:
    citysim_building_id = building_id
    construction_year : int | None = get_building_construction_year(building_id=building_id)
    if construction_year is None:
        construction_year = max(citysim_dictionaries.THRESHOLDS.keys())
    building_type = get_building_type(
        building_id=building_id
    )
    net_volume = net_volume_ratio * get_building_volume(building_id=building_id)
    if net_volume < min_building_volume:
        return city_simulation, district
    building_renovation: BuildingRenovation = get_building_renovation(
        building_id=building_id,
        scenario_id=scenario_id,
        scenario_year=year
    )
    ventilation_rate = get_ventilation_rate(
        construction_year=construction_year,
        renovated_ventilation_rate=0.3,
        renovation=building_renovation.wall_renovation,
        perez_default=True
    )
    building_element: Element = citysim_xml.add_building_element(
        district=district,
        building_id=str(citysim_building_id),
        building_key=get_building_key(building_id=building_id),
        construction_year=construction_year,
        volume=net_volume,
        simulate=True,
        temperature_min=get_min_temperature_set_point(building_type=building_type),
        temperature_max=26,
        blinds_lambda=0.2,
        blinds_irradiance_cutoff=150,
        ventilation_rate=ventilation_rate
    )
    # if construction_year < 1990:
    #     _ = citysim_xml.add_heat_tank(
    #         building=building_element,
    #         temperature_min=50,
    #         temperature_max=60,
    #         temperature_crit=90
    #     )
    # else: # Underfloor heating
    #     _ = citysim_xml.add_heat_tank(
    #         building=building_element,
    #         temperature_min=35,
    #         temperature_max=40,
    #         temperature_crit=90
    #     )
    if cool_tank:
        _ = citysim_xml.add_cool_tank(building_element)
    zone = citysim_xml.add_zone(
        building=building_element,
        net_volume=net_volume
    )
    activity_type : int | None
    if building_type == 11:
        activity_type = None
    else:
        activity_type = building_type
    dhw_type = building_type
    # Add DHW tank according to number of occupants (0.05 m3/person, 3 m3 max.)
    num_occupants = get_building_num_occupants(building_id=building_id)
    if num_occupants > 0:
        volume_dhw: float = 50 * 1e-3 * num_occupants
        if volume_dhw > 3.0:
            volume_dhw = 3.0
        _ = citysim_xml.add_dhw_tank(
            building=building_element,
            volume=volume_dhw
        )
        _ = citysim_xml.add_occupants(
            zone=zone,
            number_of_occupants=num_occupants,
            building_type=building_type,
            activity_type=activity_type,
            dhw_type=dhw_type,
            stochastic=False
        )
    heat_source = citysim_xml.add_heat_source(building=building_element)
    if (
        model_heat_pump and
        get_heat_pump(
            building_id=building_id,
            scenario_id=scenario_id,
            scenario_year=year
        )
    ):
        _ = citysim_xml.add_heat_pump(
            heat_source=heat_source
        )
    else:
        _ = citysim_xml.add_boiler(
            heat_source=heat_source,
            power_max=10e6
        )
    scenario_photovoltaic_type: ScenarioPhotovoltaicType | None = get_scenario_photovoltaic_type(
        scenario_id=scenario_id
    )
    photovoltaic_year_type : PhotovoltaicType | None = None
    photovoltaic_type_roof : PhotovoltaicType | None = None
    photovoltaic_type_wall : PhotovoltaicType | None = None
    photovoltaic_ratio_roof : float | None = None
    photovoltaic_ratio_wall : float | None = None
    if scenario_photovoltaic_type is not None and scenario_photovoltaic_type != ScenarioPhotovoltaicType.none:
        photovoltaic_year_type = get_photovoltaic_year_type(
            year=year
        )
    if (
        scenario_photovoltaic_type == ScenarioPhotovoltaicType.roof or
        scenario_photovoltaic_type == ScenarioPhotovoltaicType.roof_wall
    ):
        photovoltaic_type_roof = photovoltaic_year_type
        photovoltaic_ratio_roof = get_photovoltaic_ratio(
            building_id=building_id,
            scenario_id=scenario_id,
            scenario_year=year,
            photovoltaic_system_type=EnergyPhotovoltaicSystemType.roof_photovoltaic_system
        )
    if (
        scenario_photovoltaic_type == ScenarioPhotovoltaicType.wall or
        scenario_photovoltaic_type == ScenarioPhotovoltaicType.roof_wall
    ):
        photovoltaic_type_wall = photovoltaic_year_type
        photovoltaic_ratio_wall = get_photovoltaic_ratio(
            building_id=building_id,
            scenario_id=scenario_id,
            scenario_year=year,
            photovoltaic_system_type=EnergyPhotovoltaicSystemType.wall_photovoltaic_system
        )
    floor_surfaces: list[CitySimSurface] = get_building_citysim_surfaces(
        building_id=building_id,
        surface_class=citysim_xml.CitySimSurfaceClass.floor,
        flip_surface=False,
        renovation_floor=building_renovation.floor_renovation
    )
    wall_surfaces: list[CitySimSurface] = get_building_citysim_surfaces(
        building_id=building_id,
        surface_class=citysim_xml.CitySimSurfaceClass.wall,
        flip_surface=True,
        renovation_wall=building_renovation.wall_renovation,
        renovation_window=building_renovation.window_renovation,
        photovoltaic_type=photovoltaic_type_wall,
        photovoltaic_ratio=photovoltaic_ratio_wall
    )
    roof_surfaces: list[CitySimSurface] = get_building_citysim_surfaces(
        building_id=building_id,
        surface_class=citysim_xml.CitySimSurfaceClass.roof,
        flip_surface=True,
        renovation_roof=building_renovation.roof_renovation,
        renovation_window=building_renovation.window_renovation,
        photovoltaic_type=photovoltaic_type_roof,
        photovoltaic_ratio=photovoltaic_ratio_roof
    )
    building_surfaces: list[CitySimSurface] = floor_surfaces + wall_surfaces + roof_surfaces
    citysim_xml.add_surfaces(
        zone=zone,
        surfaces=building_surfaces,
        center_coordinates_2d=center_coordinates_2d,
        citysim_building_id=citysim_building_id
    )
    return city_simulation, district

# ---

def add_all_buildings(
    city_simulation : Element,
    district : Element,
    zone_id : int,
    center_coordinates_2d : tuple[float, float],
    scenario_id : int,
    year : int,
) -> tuple[Element, Element]:
    """ Add all buildings to the XML file. """
    buildings_ids = get_zone_buildings_ids(zone_id=zone_id)
    for building_id in buildings_ids:
        city_simulation, district = add_building(
            city_simulation=city_simulation,
            district=district,
            center_coordinates_2d=center_coordinates_2d,
            building_id=building_id,
            scenario_id=scenario_id,
            year=year
        )
    return city_simulation, district

# ---

def add_layer_ground_surfaces(
    ground_surface : Element,
    zone_id : int,
    citysim_ground_layer : CitySimGroundLayer,
    center_coordinates : tuple[float, float]
) -> Element:
    layer_id: int | None = layers.get_layer_id(
        layer_name=citysim_ground_layer.layer_name
    )
    if layer_id is None:
        raise RuntimeError(f"Cannot find layer: {citysim_ground_layer.layer_name}")
    citysim_surfaces = get_ground_citysim_surfaces(
        layer_id=layer_id,
        zone_id=zone_id,
        surface_type=citysim_ground_layer.composite_type,
        flip_surface=True
    )
    if len(citysim_surfaces) > 0:
        ground_surface = citysim_xml.add_ground(
            ground_surface=ground_surface,
            surfaces=citysim_surfaces,
            center_coordinates_2d=center_coordinates,
            composite_type=citysim_ground_layer.composite_type,
            detailed_simulation=citysim_ground_layer.detailed_simulation,
            ShortWaveReflectance=citysim_ground_layer.short_wave_reflectance
        )
    return ground_surface

# ---

def add_all_ground_surfaces(
    district : Element,
    zone_id : int,
    scenario_id : int,
    center_coordinates : tuple[float, float]
) -> Element:
    _ = scenario_id
    ground_surface = SubElement(district, "GroundSurface")
    for citysim_ground_layer in CITYSIM_GROUND_LAYERS:
        print(citysim_ground_layer)
        ground_surface = add_layer_ground_surfaces(
            ground_surface=ground_surface,
            zone_id=zone_id,
            citysim_ground_layer=citysim_ground_layer,
            center_coordinates=center_coordinates
        )
    return district

# ---

def create_xml_root(
    template_xml_file_path : str,
    climate_file_path : str,
    horizon_file_path : str,
    name : str
) -> tuple[Element, Element]:
    """ Copy parameters from template XML file. """
    print("-> Writing XML file...")
    city_simulation = citysim_xml.add_root(name=name)
    _ = citysim_xml.add_simulation_days(city_simulation)
    _ = citysim_xml.add_climate(city_simulation, climate_file_path)
    district = citysim_xml.add_district(city_simulation)
    horizon = citysim_xml.load_horizon_file(file_path=horizon_file_path)
    _ = citysim_xml.add_far_field_obstructions(district=district, horizon_elements=horizon)
    citysim_xml.add_composites_from_xml(district, template_xml_file_path)
    citysim_xml.add_profiles_from_xml(district, template_xml_file_path)
    citysim_xml.add_child_from_xml_to_district(
        district=district,
        xml_file=template_xml_file_path,
        tag='DeviceType')
    citysim_xml.add_child_from_xml_to_district(
        district=district,
        xml_file=template_xml_file_path,
        tag='ActivityType')
    citysim_xml.add_child_from_xml_to_district(
        district=district,
        xml_file=template_xml_file_path,
        tag='Building')
    citysim_xml.add_child_from_xml_to_district(
        district=district,
        xml_file=template_xml_file_path,
        tag='DistrictEnergyCenter')
    print("... XML source copied")
    return city_simulation, district

# ---

def get_citysim_executable_path() -> str:
    """ Get the path to the CitySim executable. """
    return config.openbeers_config.citysim_path

# ---

def get_simulation_directory(
    simulation_id : int,
    create_if_missing : bool = False
) -> str:
    """ Get the directory path for a simulation. """
    with sqlmodel.Session(bind=database.engine) as session:
        base_path = os.path.join(config.openbeers_config.data, "simulations")
        simulation_name = session.exec(
            sqlmodel.select(Simulation.name)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation_name is None:
            raise RuntimeError(f"Simulation has no name: {simulation_id}")
        simulation_directory = os.path.join(base_path, simulation_name)
        if not os.path.exists(simulation_directory):
            if create_if_missing:
                os.mkdir(simulation_directory)
        return simulation_directory

# ---

def get_simulation_file_name() -> str:
    """ Get the XML file name. """
    return "simulation.xml"

# ---

def create_zone_simulation(
    zone_id : int,
    scenario_simulation_info : ScenarioSimulationInfo,
    include_ground : bool = True
) -> None:
    """ Create a simulation in database and write the CitySim XML input file. """
    with sqlmodel.Session(bind=database.engine) as session:
        simulation: Simulation = Simulation(
            name=scenario_simulation_info.name,
            year=scenario_simulation_info.year,
            scenario_id=scenario_simulation_info.scenario_id,
            climate_id=scenario_simulation_info.climate_id,
            zone_id=zone_id,
            horizon_file=scenario_simulation_info.horizon_file_name,
            status=SimulationStatus.created
        )
        session.add(simulation)
        session.commit()
        session.refresh(simulation)
        if simulation.id is None:
            raise RuntimeError("Cannot insert simulation in database")
        simulation_directory: str = get_simulation_directory(
            simulation_id=simulation.id,
            create_if_missing=True
        )
        simulation_file_path: str = os.path.join(
            simulation_directory,
            get_simulation_file_name()
        )
        print(f"-> Generating XML : {simulation_file_path}")
        template_xml_file_path: str = str(
            importlib.resources
                .files("openbeers.resources")
                .joinpath("xml_base.xml")
            )
        climate_file_path: str = os.path.join(
            config.openbeers_config.data,
            "scenarios",
            scenario_simulation_info.climate_file_name
        )
        _ = shutil.copy(
            src=climate_file_path,
            dst=os.path.join(
                simulation_directory,
                scenario_simulation_info.climate_file_name
            )
        )
        horizon_file_path: str = os.path.join(
            config.openbeers_config.data,
            "scenarios",
            scenario_simulation_info.horizon_file_name
        )
        print(template_xml_file_path)
        print(climate_file_path)
        print(horizon_file_path)
        city_simulation, district = create_xml_root(
            template_xml_file_path=template_xml_file_path,
            climate_file_path=scenario_simulation_info.climate_file_name,
            horizon_file_path=horizon_file_path,
            name=scenario_simulation_info.name
        )
        center_coordinates_2d = get_scene_center_2d(
            zone_id=zone_id
        )
        city_simulation, district = add_all_buildings(
            city_simulation=city_simulation,
            district=district,
            zone_id=zone_id,
            scenario_id=scenario_simulation_info.scenario_id,
            year=scenario_simulation_info.year,
            center_coordinates_2d=center_coordinates_2d
        )
        if include_ground:
            district = add_all_ground_surfaces(
                district=district,
                zone_id=zone_id,
                scenario_id=scenario_simulation_info.scenario_id,
                center_coordinates=center_coordinates_2d
            )
        citysim_xml.write_xml_file(
            root=city_simulation, 
            file_name=simulation_file_path
        )
        simulation.status = SimulationStatus.ready
        session.add(simulation)
        session.commit()

# ---

def run_citysim_simulation(
    simulation_id : int,
    stdout : TextIOWrapper | None = None, 
    stderr : TextIOWrapper | None = None, 
    num_threads : int = 2
) -> None:
    """ Run a CitySim simulation. """
    simulation_directory = get_simulation_directory(simulation_id=simulation_id)
    simulation_file_name = get_simulation_file_name()
    simulation_file_path = os.path.join(simulation_directory, simulation_file_name)
    citysim_executable_path = get_citysim_executable_path()
    time_start = time.time()
    print(" -> Process started...")
    print(f"Simulation of {simulation_file_path}...")
    simulation_stdout = sys.stdout
    simulation_stderr = sys.stderr
    if stdout is not None:
        simulation_stdout = stdout
    if stderr is not None:
        simulation_stdout = stderr
    _ = subprocess.run(
        [citysim_executable_path, '-q', f"{simulation_file_path}"],
        stdout=simulation_stdout,
        stderr=simulation_stderr,
        env=dict(
            os.environ, 
            OMP_NUM_THREADS=str(num_threads)
        )
    )
    time_end = time.time()
    time_duration = time_end - time_start
    time_minutes, time_seconds = divmod(time_duration, 60)
    print(f"Simulation ended: {time_minutes} min {time_seconds} s")
    print("...done")

# ---

def citysim_create_zone_simulations(
    zone_id : int,
    include_ground : bool = True
) -> None:
    print("---> Creating CitySim XML input files...")
    scenario_simulation_info_list: list[ScenarioSimulationInfo] = get_zone_scenarios_info(
        zone_id=zone_id
    )
    for scenario_simulation_info in scenario_simulation_info_list:
        rich.print(scenario_simulation_info)
        create_zone_simulation(
            zone_id=zone_id,
            scenario_simulation_info=scenario_simulation_info,
            include_ground=include_ground
        )
    print("... done")

# ---

def citysim_run_simulation(
    simulation_id : int
) -> None:
    print("-> Running CitySim XML input file...")
    with sqlmodel.Session(bind=database.engine) as session:
        simulation = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation is None:
            raise RuntimeError(f"Cannot find simulation {simulation_id}")
    run_citysim_simulation(simulation_id=simulation_id)
    print("...done")

# ---

def citysim_delete_simulation(
    simulation_id : int
) -> None:
    print(f"--> Deleting simulation: {simulation_id}")
    simulation_directory = get_simulation_directory(
        simulation_id=simulation_id
    )
    if os.path.exists(simulation_directory):
        shutil.rmtree(simulation_directory)
    with sqlmodel.Session(bind=database.engine) as session:
        simulation = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation is not None:
            for attribute in tqdm.tqdm(simulation.attributes, desc="attributes"):
                session.delete(attribute)
                session.commit()
            for time_series in tqdm.tqdm(simulation.time_series, desc="time_series"):
                session.delete(time_series)
                session.commit()
            session.delete(simulation)
            session.commit()

# ---

def delete_unnecessary_files(simulation_id : int) -> None:
    simulation_directory = get_simulation_directory(
        simulation_id=simulation_id,
        create_if_missing=False
    )
    for file_name in os.listdir(simulation_directory):
        file_path = os.path.join(simulation_directory, file_name)
        if os.path.isfile(file_path):
            keep : bool = False
            for postfix in KEEP_FILE_POSTFIX:
                if file_name.endswith(postfix):
                    keep = True
                    break
            if not keep:
                os.remove(file_path)

# ---
