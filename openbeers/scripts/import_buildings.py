#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import math
import traceback

import click
import geoalchemy2
import geoalchemy2.functions
import rich
from openbeers.cityjson import GeoJSONGeometry
from openbeers import extents, geojson, time_series
from openbeers.models.zone import Zone, ZoneStatus
from openbeers.citysim import citysim_dictionaries
from openbeers.scripts.import_building_geometry import BUILDING_SURFACE_FLOOR_LAYER_NAME, BUILDING_SURFACE_ROOF_LAYER_NAME, BUILDING_SURFACE_WALL_LAYER_NAME, BuildingZInfo, copy_surface, delete_building, find_surface_by_intersection
import sqlmodel
import tqdm

from openbeers import database, geometry, redis
from openbeers import layers
from openbeers import attributes
from openbeers import units
from openbeers.models.attribute import Attribute
from openbeers.models.attribute_type import AttributeType
from openbeers.models.building import Building
from openbeers.models.layer import Layer, LayerType
from openbeers.models.object import Object
from openbeers.models.object_type import ObjectType
from openbeers.models.surface import Surface
from openbeers.scripts.import_building_geometry import (
    BUILDING_LAYER_NAME,
    FLOOR_GEOMETRY_LAYER_NAME,
    ROOF_GEOMETRY_LAYER_NAME,
    WALL_GEOMETRY_LAYER_NAME,
    find_surface_id_by_uuid,
    get_2d_intersect_surfaces_ids,
    get_building_volume,
    get_point_2d_surfaces_ids,
    get_surfaces_2d_centroids,
    get_building_z_info
)
from openbeers.scripts.import_footprint_geometry import (
    get_footprint_area,
    GROUND_COVER_LAYER_NAME,
    GROUND_COVER_GENRE_ATTR,
    GROUND_COVER_BUILDINGS_GENRES,
    get_footprint_buffer_geometry_2d,
    surface_fully_within_zone
)
from openbeers.zones import set_zone_status

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnnecessaryComparison=false
# pyright: reportUnknownMemberType=false
# pyright: reportMissingTypeStubs=false
# pyright: reportArgumentType=false
# pyright: reportGeneralTypeIssues=false

# ---

LAND_PLOTS_LAYER_NAME = "land_register:land_plots"
BUILDING_REGISTER_LAYER_NAME = "ch.bfs.building_register"
SOLID_GEOMETRY_LAYER_NAME = "swissbuildings3d:building_solid"

# ---

@dataclasses.dataclass
class BuildingInfo:

    """
        Dataclass describing a building from objects and
        surfaces ids of original datasets.
    """

    footprint_object_id : int
    footprint_surface_id : int
    egid : str | None = None
    egrid : str | None = None
    uuid : str | None = None
    regbl_object_id : int | None = None
    land_plot_object_id : int | None = None
    land_plot_surface_id : int | None = None
    floor_object_id : int | None = None
    wall_object_id : int | None = None
    roof_object_id : int | None = None
    solid_object_id : int | None = None
    to_delete : bool = False

# ---

# TODO: move the geometry part of this function to import_footprint_geometry.py

def get_building_list_from_land_cover_footprints(
    zone_id : int,
    fully_within : bool = True
) -> list[BuildingInfo]:
    """
        Iterate on the building footprints present in the zone and build a list
        of BuildingInfo objects from it.
    """
    print("-> Creating buildings list")
    buildings : list[BuildingInfo] = []
    zone_polygon : geojson.GeoJSONPolygon | None = None
    if fully_within:
        with sqlmodel.Session(database.engine) as session:
            zone_extent_id = session.exec(
                sqlmodel.select(Zone.extent_id)
                .where(Zone.id == zone_id)
            ).first()
            if zone_extent_id is not None:
                zone_polygon = extents.get_extent_polygon(
                    extent_id=zone_extent_id,
                    coordinate_system=geometry.CoordinateSystem.LV95
                )
    with sqlmodel.Session(bind=database.engine) as session:
        land_cover_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == GROUND_COVER_LAYER_NAME)
        ).first()
        genre_attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == GROUND_COVER_GENRE_ATTR)
        ).first()
        if genre_attribute_type_id is None:
            raise RuntimeError("Cannot find genre attribute type")
        footprint_genre_objects_ids = session.exec(
            sqlmodel.select(Attribute.object_id)
            .where(Attribute.attribute_type_id == genre_attribute_type_id)
            .where(sqlmodel.col(Attribute.value_string)
                .in_(GROUND_COVER_BUILDINGS_GENRES))
        ).all()
        building_footprint_objects = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == land_cover_layer_id)
            .where(Object.zone_id == zone_id)
            .where(sqlmodel.col(Object.id)
                .in_(footprint_genre_objects_ids))
        ).all()
        for footprint_object in building_footprint_objects:
            if (footprint_object is not None and
                footprint_object.id is not None
            ):
                for footprint_surface in footprint_object.surfaces:
                    if footprint_surface.id is not None:
                        if zone_polygon is not None:
                            if surface_fully_within_zone(
                                footprint_surface_id=footprint_surface.id,
                                zone_polygon=zone_polygon
                            ):
                                building_info = BuildingInfo(
                                    footprint_object_id=footprint_object.id,
                                    footprint_surface_id=footprint_surface.id
                                )
                                buildings.append(building_info)
                        else:
                            building_info = BuildingInfo(
                                footprint_object_id=footprint_object.id,
                                footprint_surface_id=footprint_surface.id
                            )
                            buildings.append(building_info)    
    return buildings

# ---

def get_buildings_land_plots(
    buildings : list[BuildingInfo],
    zone_id : int
) -> list[BuildingInfo]:
    """
        Link buildings to a land plot by checking if the footprint centroid is
        located in within a land_plot surface.
    """
    print("-> Linking buildings to land plots")
    footprint_surfaces_ids = [
        building.footprint_surface_id
        for building in buildings
    ]
    footprints_centroids = get_surfaces_2d_centroids(
        surface_ids=footprint_surfaces_ids
    )
    assert len(footprints_centroids) == len(buildings)
    egrid_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name="egris_egrid",
        create_if_missing=False
    )
    with sqlmodel.Session(bind=database.engine) as session:
        land_plots_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == LAND_PLOTS_LAYER_NAME)
        ).first()
        if land_plots_layer_id is None:
            raise RuntimeError(
                f"Cannot find land plot layer: {LAND_PLOTS_LAYER_NAME}"
            )
        zone_land_plots_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
        ).all()
        land_plot_ids = session.exec(
            sqlmodel.select(Surface.id, Surface.object_id)
            .where(Surface.layer_id == land_plots_layer_id)
            .where(sqlmodel.col(Surface.object_id)
                .in_(zone_land_plots_objects_ids))
        ).all()
        land_plot_surfaces_to_objects_ids : dict[int, int] = {}
        for surface_id, object_id in land_plot_ids:
            if surface_id is not None and object_id is not None:
                land_plot_surfaces_to_objects_ids[surface_id] = object_id
        land_plot_surfaces_ids = list(
            land_plot_surfaces_to_objects_ids.keys()
        )
    num_land_plots : int = 0
    for building, centroid in zip(buildings, footprints_centroids):
        if (centroid.coordinates is not None and len(centroid.coordinates) == 2):
            coord_x = centroid.coordinates[0]
            coord_y = centroid.coordinates[1]
            assert isinstance(coord_x, float)
            assert isinstance(coord_y, float)
            centroid_surfaces_ids = get_point_2d_surfaces_ids(
                point_coord_x=coord_x,
                point_coord_y=coord_y,
                surface_ids=land_plot_surfaces_ids
            )
            if len(centroid_surfaces_ids) == 1:
                land_plot_surface_id = centroid_surfaces_ids[0]
                if land_plot_surface_id is not None:
                    building.land_plot_surface_id = land_plot_surface_id
                    building.land_plot_object_id = land_plot_surfaces_to_objects_ids[land_plot_surface_id]
                    building.egrid = attributes.get_string_attribute_value(
                        object_id=building.land_plot_object_id,
                        attribute_type_id=egrid_attribute_type_id
                    )
                    num_land_plots += 1
    print(f"{num_land_plots}/{len(buildings)}")
    return buildings

# ---

def get_reg_bl_object_id_egid(object_id : int) -> str | None:
    egid_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name="egid",
        create_if_missing=False
    )
    return attributes.get_string_attribute_value(
        object_id=object_id,
        attribute_type_id=egid_attribute_type_id
    )

# ---

def delete_flagged_buildings(
    buildings : list[BuildingInfo]
) -> list[BuildingInfo]:
    return [
        building
        for building in buildings
        if not building.to_delete
    ]

# ---

def get_buildings_register_info_pass_1(
    buildings : list[BuildingInfo],
    zone_id : int
) -> list[BuildingInfo]:
    """
        Link a list of BuildingInfo objects to the building register
        entries by comparing the registers coordinate with the footprints.
    """
    print("-> Linking buildings to building register: pass 1")
    egid_numbers : list[str] = []
    footprint_surfaces_ids = [
        building.footprint_surface_id
        for building in buildings
    ]
    with sqlmodel.Session(bind=database.engine) as session:
        building_register_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == BUILDING_REGISTER_LAYER_NAME)
        ).first()
        building_register_entries = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == building_register_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        footprint_sid_to_register_entry_oid : dict[int, int] = {}
        for building_register_entry in tqdm.tqdm(
            building_register_entries,
            desc="Building register: pass 1"
        ):
            point_coord_x : float | None = None
            point_coord_y : float | None = None
            for attribute in building_register_entry.attributes:
                if attribute.attribute_type.name == "gkode":
                    point_coord_x = attribute.value_float
                if attribute.attribute_type.name == "gkodn":
                    point_coord_y = attribute.value_float
            if building_register_entry.id is None:
                raise RuntimeError("Building register entry has no id")
            if point_coord_x is not None and point_coord_y is not None:
                contain_surfaces_ids = get_point_2d_surfaces_ids(
                    point_coord_x,
                    point_coord_y,
                    footprint_surfaces_ids,
                    buffer_radius=0
                )
                for contain_surface_id in contain_surfaces_ids:
                    if contain_surface_id is not None:
                        footprint_sid_to_register_entry_oid[contain_surface_id] = building_register_entry.id
        num_entries : int = 0
        for building in buildings:
            if building.footprint_surface_id in footprint_sid_to_register_entry_oid:
                building.regbl_object_id = footprint_sid_to_register_entry_oid[building.footprint_surface_id]
                if building.regbl_object_id is not None:
                    building.egid = get_reg_bl_object_id_egid(object_id=building.regbl_object_id)
                    if building.egid is not None:
                        if building.egid in egid_numbers:
                            building.to_delete = True
                        else:
                            egid_numbers.append(building.egid)   
                num_entries += 1
    print(f"{num_entries}/{len(buildings)}")
    return buildings

# ---

def get_buildings_register_info_pass_2(
    buildings : list[BuildingInfo],
    zone_id : int,
    buffer_radius : float = 5
) -> list[BuildingInfo]:
    print("-> Linking buildings to building register: pass 2")
    egid_numbers : list[str] = []
    footprint_surfaces_ids : list[int] = []
    for building in buildings:
        if building.regbl_object_id is None:
            footprint_surfaces_ids.append(building.footprint_surface_id)
    with sqlmodel.Session(bind=database.engine) as session:
        building_register_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == BUILDING_REGISTER_LAYER_NAME)
        ).first()
        building_register_entries = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == building_register_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        footprint_sid_to_register_entry_oid : dict[int, int] = {}
        for building_register_entry in tqdm.tqdm(
            building_register_entries,
            desc="Building register: pass 2"
        ):
            point_coord_x : float | None = None
            point_coord_y : float| None = None
            for attribute in building_register_entry.attributes:
                if attribute.attribute_type.name == "gkode":
                    point_coord_x = attribute.value_float
                if attribute.attribute_type.name == "gkodn":
                    point_coord_y = attribute.value_float
            if building_register_entry.id is None:
                raise RuntimeError
            if point_coord_x is not None and point_coord_y is not None:
                contain_surfaces_ids = get_point_2d_surfaces_ids(
                    point_coord_x,
                    point_coord_y,
                    footprint_surfaces_ids,
                    buffer_radius=buffer_radius
                )
                for contain_surface_id in contain_surfaces_ids:
                    if contain_surface_id is not None:
                        footprint_sid_to_register_entry_oid[contain_surface_id] = building_register_entry.id
    num_entries : int = 0
    for building in buildings:
        if building.regbl_object_id is not None:
            num_entries += 1
        else:
            if building.footprint_surface_id in footprint_sid_to_register_entry_oid:
                building.regbl_object_id = footprint_sid_to_register_entry_oid[building.footprint_surface_id]
                if building.regbl_object_id is not None:
                    building.egid = get_reg_bl_object_id_egid(object_id=building.regbl_object_id)
                    if building.egid is not None:
                        if building.egid in egid_numbers:
                            building.to_delete = True
                        else:
                            egid_numbers.append(building.egid)   
                num_entries += 1
    print(f"{num_entries}/{len(buildings)}")
    return buildings

# ---

def get_buildings_register_info_pass_3(
    buildings : list[BuildingInfo],
    zone_id : int,
    buffer_radius : float = 5
) -> list[BuildingInfo]:
    print("-> Linking buildings to building register: pass 3")
    egid_numbers : list[str] = []
    land_plot_surfaces_ids : list[int] = []
    for building in buildings:
        if building.regbl_object_id is None and building.land_plot_surface_id is not None:
            land_plot_surfaces_ids.append(building.land_plot_surface_id)
    with sqlmodel.Session(bind=database.engine) as session:
        building_register_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == BUILDING_REGISTER_LAYER_NAME)
        ).first()
        building_register_entries = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == building_register_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        land_plot_sid_to_register_entry_oid : dict[int, int] = {}
        for building_register_entry in tqdm.tqdm(
            building_register_entries,
            desc="Building register: pass 3"
        ):
            point_coord_x : float | None = None
            point_coord_y : float| None = None
            for attribute in building_register_entry.attributes:
                if attribute.attribute_type.name == "gkode":
                    point_coord_x = attribute.value_float
                if attribute.attribute_type.name == "gkodn":
                    point_coord_y = attribute.value_float
            if building_register_entry.id is None:
                raise RuntimeError
            if point_coord_x is not None and point_coord_y is not None:
                contain_surfaces_ids = get_point_2d_surfaces_ids(
                    point_coord_x,
                    point_coord_y,
                    land_plot_surfaces_ids,
                    buffer_radius=buffer_radius
                )
                for contain_surface_id in contain_surfaces_ids:
                    if contain_surface_id is not None:
                        land_plot_sid_to_register_entry_oid[contain_surface_id] = building_register_entry.id
    num_entries : int = 0
    for building in buildings:
        if building.regbl_object_id is not None:
            num_entries += 1
        else:
            if building.land_plot_surface_id in land_plot_sid_to_register_entry_oid:
                building.regbl_object_id = land_plot_sid_to_register_entry_oid[building.land_plot_surface_id]
                if building.regbl_object_id is not None:
                    building.egid = get_reg_bl_object_id_egid(object_id=building.regbl_object_id)
                    if building.egid is not None:
                        if building.egid in egid_numbers:
                            building.to_delete = True
                        else:
                            egid_numbers.append(building.egid)   
                num_entries += 1
    print(f"{num_entries}/{len(buildings)}")
    return buildings

# ---

def get_geometry_object_id_uuid(object_id : int) -> str | None:
    egid_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name="uuid",
        create_if_missing=False
    )
    return attributes.get_string_attribute_value(
        object_id=object_id,
        attribute_type_id=egid_attribute_type_id
    )

# ---

# TODO: sort by area in case of multiple touching
# TODO: fix Topology Exceptions

def get_buildings_geometry_pass_1(
    buildings : list[BuildingInfo],
    zone_id : int
) -> list[BuildingInfo]:
    print("-> Linking buildings geometry: pass 1")
    with sqlmodel.Session(bind=database.engine) as session:
        floor_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == FLOOR_GEOMETRY_LAYER_NAME)
        ).first()
        if floor_layer_id is None:
            raise RuntimeError("Cannot find floor layer")
        num_entries : int = 0
        for building_info in buildings:
            try:
                footprint_geometry: GeoJSONGeometry | None = get_footprint_buffer_geometry_2d(
                    footprint_surface_id=building_info.footprint_surface_id,
                    zone_id=zone_id
                )
                if footprint_geometry is None:
                    continue
                touching_floors = session.exec(
                    sqlmodel.select(Surface.object_id)
                    .where(
                        geoalchemy2.functions.ST_Intersects(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            geoalchemy2.functions.ST_Force2D(
                                footprint_geometry.model_dump_json()
                            )
                        )
                    )
                    .where(Surface.zone_id == zone_id)
                    .where(Surface.layer_id == floor_layer_id)
                ).all()
                print(touching_floors)
                for touching_floor in touching_floors:
                    if touching_floor is not None:
                        building_info.floor_object_id = touching_floor
                        building_info.uuid = get_geometry_object_id_uuid(
                            object_id=building_info.floor_object_id
                        )
                        num_entries += 1
                        break
            except Exception as e:
                print(f"Exception while processing geometry {str(e)}")
                print(traceback.format_exc())
                continue
    print(f"{num_entries}/{len(buildings)}")
    return buildings

# ---

# Non working version
# def _get_buildings_geometry_pass_1(buildings : list[BuildingInfo], zone_id : int ) -> list[BuildingInfo]:
#     print("-> Linking buildings geometry: pass 1")
#     footprint_surfaces_ids = [
#         building.footprint_surface_id
#         for building in buildings
#     ]
#     with sqlmodel.Session(bind=database.engine) as session:
#         floor_layer_id = session.exec(
#             sqlmodel.select(Layer.id)
#             .where(Layer.name == FLOOR_GEOMETRY_LAYER_NAME)
#         ).first()
#         if floor_layer_id is None:
#             raise RuntimeError
#         zone_floor_surface_objects_ids = session.exec(
#             sqlmodel.select(Object.id)
#             .where(Object.layer_id == floor_layer_id)
#             .where(Object.zone_id == zone_id)
#         ).all()
#         floor_surfaces = session.exec(
#             sqlmodel.select(Surface)
#             .where(Surface.layer_id == floor_layer_id)
#             .where(sqlmodel.col(Surface.object_id)
#                 .in_(zone_floor_surface_objects_ids))
#         ).all()
#         floor_surfaces_ids : list[int] = []
#         for floor_surface in floor_surfaces:
#             if floor_surface.id is not None:
#                 floor_surfaces_ids.append(floor_surface.id)
#         floor_centroids = get_surfaces_2d_centroids(floor_surfaces_ids)
#         footprint_sid_to_floor_sid : dict[int, int] = {}
#         for floor_centroid, floor_surface_id in tqdm.tqdm(
#             zip(floor_centroids, floor_surfaces_ids),
#             desc="Buildings geometry: pass 1"
#         ):
#             if floor_centroid.coordinates is not None and len(floor_centroid.coordinates) == 2:
#                 assert isinstance(floor_centroid.coordinates[0], float)
#                 assert isinstance(floor_centroid.coordinates[1], float)
#                 point_coord_x : float = floor_centroid.coordinates[0]
#                 point_coord_y : float = floor_centroid.coordinates[1]
#                 contain_surfaces_ids = get_point_2d_surfaces_ids(
#                     point_coord_x,
#                     point_coord_y,
#                     surface_ids=footprint_surfaces_ids,
#                     buffer_radius=0
#                 )
#                 for contain_surface_id in contain_surfaces_ids:
#                     if contain_surface_id is not None:
#                         footprint_sid_to_floor_sid[contain_surface_id] = floor_surface_id
#         num_entries : int = 0
#         for building in buildings:
#             if building.footprint_surface_id in footprint_sid_to_floor_sid:
#                 floor_surface_id = footprint_sid_to_floor_sid[building.footprint_surface_id]
#                 floor_object_id = session.exec(
#                     sqlmodel.select(Surface.object_id)
#                     .where(Surface.id == floor_surface_id)
#                 ).first()
#                 if floor_object_id is not None:
#                     building.floor_object_id = floor_object_id
#                     building.uuid = get_geometry_object_id_uuid(
#                         object_id=building.floor_object_id
#                     )
#                     num_entries += 1
#     print(f"{num_entries}/{len(buildings)}")
#     return buildings

# ---

# TODO: fix Topology Exceptions

def get_buildings_geometry_pass_2(buildings : list[BuildingInfo], zone_id : int) -> list[BuildingInfo]:
    print("-> Linking buildings geometry: pass 2")
    footprint_surfaces_ids = [
        building.footprint_surface_id
        for building in buildings
    ]
    footprints_centroids = get_surfaces_2d_centroids(
        surface_ids=footprint_surfaces_ids
    )
    assert len(footprints_centroids) == len(buildings)
    with sqlmodel.Session(bind=database.engine) as session:
        floor_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == FLOOR_GEOMETRY_LAYER_NAME)
        ).first()
        if floor_layer_id is None:
            raise RuntimeError
        zone_floor_surface_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == floor_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        floor_surfaces = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.layer_id == floor_layer_id)
            .where(sqlmodel.col(Surface.object_id).in_(zone_floor_surface_objects_ids))
        ).all()
        floor_surfaces_ids : list[int] = []
        for floor_surface in floor_surfaces:
            if floor_surface.id is not None:
                floor_surfaces_ids.append(floor_surface.id)
    num_floors : int = 0
    for building, centroid in tqdm.tqdm(
        zip(buildings, footprints_centroids),
        desc="Buildings geometry: pass 2"
    ):
        try:
            if building.floor_object_id is not None:
                num_floors += 1
                continue
            if (centroid.coordinates is not None and len(centroid.coordinates) == 2):
                coord_x = centroid.coordinates[0]
                coord_y = centroid.coordinates[1]
                assert isinstance(coord_x, float)
                assert isinstance(coord_y, float)
                centroid_surfaces_ids = get_point_2d_surfaces_ids(
                    point_coord_x=coord_x,
                    point_coord_y=coord_y,
                    surface_ids=floor_surfaces_ids
                )
                if len(centroid_surfaces_ids) > 0:
                    floor_surface_id = centroid_surfaces_ids[0]
                    if floor_surface_id is not None:
                        floor_object_id = session.exec(
                            sqlmodel.select(Surface.object_id)
                            .where(Surface.id == floor_surface_id)
                        ).first()
                        if floor_object_id is not None:
                            building.floor_object_id = floor_object_id
                            building.uuid = get_geometry_object_id_uuid(
                                object_id=building.floor_object_id
                            )
                            num_floors += 1
        except Exception as e:
            print(f"Exception while processing geometry {str(e)}")
            print(traceback.format_exc())
            continue
    print(f"{num_floors}/{len(buildings)}")
    return buildings

# ---

# TODO: fix Topology Exceptions

def get_buildings_geometry_pass_3(buildings : list[BuildingInfo], zone_id : int) -> list[BuildingInfo]:
    print("-> Linking buildings geometry: pass 3")
    footprint_surfaces_ids : list[int] = []
    for building in buildings:
        if building.floor_object_id is None:
            footprint_surfaces_ids.append(building.footprint_surface_id)
    with sqlmodel.Session(bind=database.engine) as session:
        floor_layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == FLOOR_GEOMETRY_LAYER_NAME)
        ).first()
        if floor_layer_id is None:
            raise RuntimeError
        zone_floor_surface_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == floor_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        floor_surfaces = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.layer_id == floor_layer_id)
            .where(sqlmodel.col(Surface.object_id).in_(zone_floor_surface_objects_ids))
        ).all()
        floor_surfaces_ids : list[int] = []
        for floor_surface in floor_surfaces:
            if floor_surface.id is not None:
                floor_surfaces_ids.append(floor_surface.id)
        footprint_sid_to_floor_sid : dict[int, int] = {}
        for footprint_surface_id in tqdm.tqdm(
            footprint_surfaces_ids,
            desc="Buildings geometry: pass 3"
        ):
            try:
                intersecting_surfaces_ids = get_2d_intersect_surfaces_ids(
                    test_surface_id=footprint_surface_id,
                    surface_ids=floor_surfaces_ids
                )
                for floor_surface_id in intersecting_surfaces_ids:
                    if floor_surface_id is not None:
                        footprint_sid_to_floor_sid[footprint_surface_id] = floor_surface_id
            except Exception as e:
                print(f"Exception while processing geometry {str(e)}")
                print(traceback.format_exc())
                continue
    num_floors : int = 0
    for building in buildings:
        try:
            if building.floor_object_id is not None:
                num_floors += 1
            elif building.footprint_surface_id in footprint_sid_to_floor_sid:
                floor_surface_id = footprint_sid_to_floor_sid[building.footprint_surface_id]
                floor_object_id = session.exec(
                    sqlmodel.select(Surface.object_id)
                    .where(Surface.id == floor_surface_id)
                ).first()
                if floor_object_id is not None:
                    building.floor_object_id = floor_object_id
                    building.uuid = get_geometry_object_id_uuid(
                        object_id=building.floor_object_id
                    )
                    num_floors += 1
        except Exception as e:
            print(f"Exception while processing geometry {str(e)}")
            print(traceback.format_exc())
            continue
    print(f"{num_floors}/{len(buildings)}")
    return buildings

# ---

def get_building_name(building : BuildingInfo) -> str:
    building_name : str = "Building"
    if building.egid is not None:
        building_name += f"-{building.egid}"
    else:
        building_name += "-n/a"
    if building.egrid is not None:
        building_name += f"-{building.egrid}"
    else:
        building_name += "-n/a"
    return building_name

# ---

def create_buildings(
    buildings_infos : list[BuildingInfo],
    zone_id : int
) -> None:
    print("-> Create buildings")
    with sqlmodel.Session(bind=database.engine) as session:
        building_layer_id = layers.create_layer(
            name=BUILDING_LAYER_NAME,
            type=LayerType.geometry
        )
        building_object_type = ObjectType(
            name="Building"
        )
        session.add(building_object_type)
        session.commit()
        session.refresh(building_object_type)
        if building_object_type.id is None:
            raise RuntimeError
        for building_info in tqdm.tqdm(
            buildings_infos,
            desc="Create buildings"
        ):
            if building_info.egid is None or building_info.egrid is None or building_info.uuid is None:
                continue
            building_name = get_building_name(building_info)
            building_object = Object(
                name=building_name,
                object_type_id=building_object_type.id,
                zone_id=zone_id,
                layer_id=building_layer_id,
                parent_id=building_info.land_plot_object_id
            )
            session.add(building_object)
            session.commit()
            session.refresh(building_object)
            if building_object.id is None:
                raise RuntimeError
            building = Building(
                object_id=building_object.id,
                footprint_object_id=building_info.footprint_object_id,
                footprint_surface_id=building_info.footprint_surface_id
            )
            if building_info.regbl_object_id is not None:
                attributes.copy_attributes(
                    source_object_id=building_info.regbl_object_id,
                    destination_object_id=building_object.id
                )
                building.regbl_object_id = building_info.regbl_object_id
                building.egid_attribute_id = attributes.get_object_attribute_id(
                    building.regbl_object_id,
                    "egid"
                )
            if building_info.land_plot_object_id is not None:
                attributes.copy_attributes(
                    source_object_id=building_info.land_plot_object_id,
                    destination_object_id=building_object.id
                )
                #copy_timeseries(
                # land_plot_id=building_info.land_plot_object_id,
                # destination_object_id=building_object.id)
                building.land_plot_object_id = building_info.land_plot_object_id
                building.land_plot_surface_id = building_info.land_plot_surface_id
                building.municipality_object_id = session.exec(
                    sqlmodel.select(Object.parent_id)
                    .where(Object.id == building_info.land_plot_object_id)
                ).first()
                building.egrid_attribute_id = attributes.get_object_attribute_id(
                    object_id=building.land_plot_object_id,
                    attribute_type_name="egris_egrid"
                )
            if building_info.floor_object_id is not None:
                attributes.copy_attributes(
                    source_object_id=building_info.floor_object_id,
                    destination_object_id=building_object.id
                )
                building.uuid_attribute_id = attributes.get_object_attribute_id(
                    object_id=building_info.floor_object_id,
                    attribute_type_name="uuid"
                )
                uuid: str | None 
                if building.uuid_attribute_id is None:
                    uuid = None
                else:
                    uuid = attributes.get_string_value_from_attribute_id(
                        attribute_id=building.uuid_attribute_id
                    )
                if uuid is not None:
                    building.floor_surface_id = find_surface_id_by_uuid(
                        uuid,
                        zone_id,
                        FLOOR_GEOMETRY_LAYER_NAME
                    )
                    building.wall_surface_id = find_surface_id_by_uuid(
                        uuid,
                        zone_id,
                        WALL_GEOMETRY_LAYER_NAME
                    )
                    building.roof_surface_id = find_surface_id_by_uuid(
                        uuid,
                        zone_id,
                        ROOF_GEOMETRY_LAYER_NAME
                    )
                    if building.floor_surface_id is not None:
                        if building.wall_surface_id is None:
                            rich.print(f"WARING: cannot find wall surface by UUID: {uuid}")
                            building.wall_surface_id = find_surface_by_intersection(
                                intersection_surface_id=building.floor_surface_id,
                                zone_id=zone_id,
                                layer_name=WALL_GEOMETRY_LAYER_NAME
                            )
                            if building.wall_surface_id is None:
                                rich.print("WARING: cannot find wall surface by intersection...")
                                continue
                        if building.roof_surface_id is None:
                            rich.print(f"WARING: cannot find roof surface by UUID: {uuid}")
                            building.roof_surface_id = find_surface_by_intersection(
                                intersection_surface_id=building.floor_surface_id,
                                zone_id=zone_id,
                                layer_name=ROOF_GEOMETRY_LAYER_NAME
                            )
                            if building.roof_surface_id is None:
                                rich.print("WARING: cannot find roof surface by intersection...")
                                continue

                    # TODO set building solid + roof solid
                    
            session.add(building)
            session.commit()

# ---

def echo_building_list(buildings: list[BuildingInfo]) -> None:
    print("echo buildings: footprint_object_id - egid - egrid - uuid")
    for building in buildings:
        egid = "n/a"
        egrid = "n/a"
        uuid = "n/a"
        if building.egid is not None:
            egid = building.egid
        if building.egrid is not None:
            egrid = building.egrid
        if building.uuid is not None:
            uuid = building.uuid
        print(f"{building.footprint_object_id} - {egid} - {egrid} - {uuid} - {building.to_delete}")

# ---

def import_buildings(zone_id : int) -> None:
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processing_buildings)
    print("-> Import buildings")
    buildings: list[BuildingInfo] = get_building_list_from_land_cover_footprints(zone_id)
    echo_building_list(buildings=buildings)
    buildings = get_buildings_land_plots(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = get_buildings_register_info_pass_1(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = delete_flagged_buildings(buildings=buildings)
    buildings = get_buildings_register_info_pass_2(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = delete_flagged_buildings(buildings=buildings)
    buildings = get_buildings_register_info_pass_3(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = delete_flagged_buildings(buildings=buildings)
    buildings = get_buildings_geometry_pass_1(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = get_buildings_geometry_pass_2(buildings, zone_id)
    echo_building_list(buildings=buildings)
    buildings = get_buildings_geometry_pass_3(buildings, zone_id)
    echo_building_list(buildings=buildings)
    create_buildings(buildings, zone_id)
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processed_buildings)
    try:
        _ = redis.client.delete(f"city_zone_{zone_id}")
    except Exception as _:
        pass

# ---

def delete_zone_buildings(zone_id : int) -> None:
    print(f"-> Deleting zone buildings: {zone_id}")
    set_zone_status(
        zone_id=zone_id,
        zone_status=ZoneStatus.processing_data
    )
    with sqlmodel.Session(bind=database.engine) as session:
        buildings_layer_id = layers.get_layer_id("buildings")
        objects_in_zone_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == buildings_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings = session.exec(
            sqlmodel.select(Building)
            .where(sqlmodel.col(Building.object_id).in_(objects_in_zone_ids))
        ).all()
        for building in buildings:
            session.delete(building)
            building_object = session.exec(
                sqlmodel.select(Object)
                .where(Object.id == building.object_id)
            ).first()
            if building_object is not None:
                for point in building_object.points:
                    session.delete(point)
                for curve in building_object.curves:
                    session.delete(curve)
                for surface in building_object.surfaces:
                    session.delete(surface)
                for solid in building_object.solids:
                    session.delete(solid)
                for attribute in building_object.attributes:
                    session.delete(attribute)
                for time_series in building_object.time_series:
                    session.delete(time_series)
                session.delete(building_object)
        session.commit()
    set_zone_status(
        zone_id=zone_id,
        zone_status=ZoneStatus.processed_data
    )
    print("... done")

# ---

def get_attribute_value_str(object_id : int, attribute_type_name : str) -> str | None:
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == attribute_type_name)
        ).first()
        if attribute_type_id is None:
            return None
        return session.exec(
            sqlmodel.select(Attribute.value_string)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.object_id == object_id)
        ).first()

# ---

def get_attribute_value_float(object_id : int, attribute_type_name : str) -> float | None:
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == attribute_type_name)
        ).first()
        if attribute_type_id is None:
            return None
        return session.exec(
            sqlmodel.select(Attribute.value_float)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.object_id == object_id)
        ).first()

# ---

def get_attribute_value_int(object_id : int, attribute_type_name : str) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == attribute_type_name)
        ).first()
        if attribute_type_id is None:
            return None
        return session.exec(
            sqlmodel.select(Attribute.value_integer)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.object_id == object_id)
        ).first()

# ---

def import_buildings_information(zone_id : int) -> None:
    print("-> Import buildings information")
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processing_information)
    buildings_to_process_ids : list[int | None]
    with sqlmodel.Session(bind=database.engine) as session:
        buildings_layer_id = layers.get_layer_id(BUILDING_LAYER_NAME)
        if buildings_layer_id is None:
            raise RuntimeError
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == buildings_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings_to_process_ids = list(session.exec(
            sqlmodel.select(Building.id)
            .where(Building.volume_attribute_id == None)  # noqa: E711
            .where(sqlmodel.col(Building.object_id).in_(zone_objects_ids))
        ).all())
        print(f"{len(buildings_to_process_ids)} to process")
        for building_id in buildings_to_process_ids:
            building = session.exec(
                sqlmodel.select(Building)
                .where(Building.id == building_id)
            ).first()
            if building is not None:
                object_id = building.object_id
                if object_id is not None:
                    construction_period_code: int | None = get_attribute_value_int(
                        object_id, 
                        attribute_type_name="gbaup"
                    )
                    if str(construction_period_code) in citysim_dictionaries.PERIODS:
                        building.construction_period_attribute_id = attributes.add_integer_attribute(
                            object_id=object_id,
                            attribute_type_id=attributes.get_attribute_type_id(
                                attribute_type_name="construction_period"
                            ),
                            value=citysim_dictionaries.PERIODS[str(construction_period_code)]
                        )
                    building_type_regbl: int | None = get_attribute_value_int(
                        object_id, 
                        attribute_type_name="gklas"
                    )
                    if building_type_regbl is None: # TEMP: some values parsed as floats
                        building_type_regbl_float: float | None = get_attribute_value_float(
                            object_id, 
                            attribute_type_name="gklas"
                        )
                        if building_type_regbl_float is not None:
                            try:
                                building_type_regbl = int(building_type_regbl_float)
                            except Exception as _:
                                pass
                    building_type : int = 1 # default: residential
                    if (
                        building_type_regbl is not None and
                        str(building_type_regbl) in citysim_dictionaries.TYPE
                    ):
                        building_type = citysim_dictionaries.TYPE[str(building_type_regbl)]
                    building.building_type_attribute_id = attributes.add_integer_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="building_type"
                        ),
                        value=building_type
                    )
                    num_floors = get_attribute_value_int(
                        object_id, 
                        attribute_type_name="gastw"
                    )
                    if num_floors is None:
                        num_floors = 1
                    building.num_floors_attribute_id = attributes.add_integer_attribute(
                        object_id=object_id,
                            attribute_type_id=attributes.get_attribute_type_id(
                                attribute_type_name="num_floors"
                            ),
                        value=num_floors
                    )
                    sre: int | None = get_attribute_value_int(
                        object_id, 
                        attribute_type_name="gebf"
                    )
                    if sre is None:
                        sre = 0
                    building.sre_attribute_id = attributes.add_integer_attribute(
                        object_id=object_id,
                            attribute_type_id=attributes.get_attribute_type_id(
                                attribute_type_name="sre"
                            ),
                        value=sre
                    )
                    floor_height: float = 2.73
                    building.floor_height_attribute_id = attributes.add_float_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="floor_height",
                            unit_id=units.get_unit_id("m"),
                        ),
                        value=floor_height
                    )
                    building_z_info: BuildingZInfo = get_building_z_info(
                        floor_surface_id=building.floor_surface_id,
                        wall_surface_id=building.wall_surface_id,
                        roof_surface_id=building.roof_surface_id,
                        default_altitude=0.0,
                        default_height=num_floors * floor_height
                    )
                    building.height_attribute_id = attributes.add_float_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="height",
                            unit_id=units.get_unit_id("m")
                        ),
                        value=building_z_info.height
                    )
                    building.altitude_attribute_id = attributes.add_float_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="altitude",
                            unit_id=units.get_unit_id("m")
                        ),
                        value=building_z_info.altitude
                    )
                    area : float | None = None
                    if building.footprint_surface_id is not None:
                        area = get_footprint_area(
                            footprint_surface_id=building.footprint_surface_id
                        )
                    else:
                        area = get_attribute_value_int(
                            object_id, 
                            attribute_type_name="garea"
                        )
                    if area is not None:
                        building.area_attribute_id = attributes.add_float_attribute(
                            object_id=object_id,
                            attribute_type_id=attributes.get_attribute_type_id(
                                attribute_type_name="area",
                                unit_id=units.get_unit_id("m**2")
                            ),
                            value=area
                        )
                    volume: float | None = None
                    total_area : float
                    num_occupants : int
                    if building.uuid_attribute_id is not None:
                        uuid = attributes.get_string_value_from_attribute_id(
                            attribute_id=building.uuid_attribute_id
                        )
                        if uuid is not None:
                            building_solid_id: int | None = find_surface_id_by_uuid(
                                uuid=uuid,
                                zone_id=zone_id,
                                layer_name=SOLID_GEOMETRY_LAYER_NAME
                            )
                            if building_solid_id is not None:
                                if building.footprint_surface_id is not None:
                                    volume= get_building_volume(
                                        building_solid_id=building_solid_id,
                                        footprint_surface_id=building.footprint_surface_id
                                    )
                                total_area = sre
                                if volume is not None:
                                    building.volume_attribute_id = attributes.add_float_attribute(
                                        object_id=object_id,
                                        attribute_type_id=attributes.get_attribute_type_id(
                                            attribute_type_name="volume",
                                            unit_id=units.get_unit_id("m**3")
                                        ),
                                        value=volume
                                    )
                                    print(f" -> volume : {volume}")
                                else:
                                    print("WARNING:cannot compute volume from solid surface")
                            else:
                                print("WARNING: building has no solid surface")
                    else:
                        print("WARNING: building has no UUID")
                    area_person = 50.0 # default: residential
                    if str(building_type) in citysim_dictionaries.SURFACE:
                        area_person = float(citysim_dictionaries.SURFACE[str(building_type)])
                    building.area_person_attribute_id = attributes.add_float_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="area_person",
                            unit_id=units.get_unit_id("m**2")
                        ),
                        value=area_person
                    )
                    alpha_floor = 0.8
                    if area is not None:
                        habitable_surface = num_floors * area * alpha_floor
                        building.habitable_surface_attribute_id = attributes.add_float_attribute(
                            object_id=object_id,
                            attribute_type_id=attributes.get_attribute_type_id(
                                attribute_type_name="habitable_surface",
                                unit_id=units.get_unit_id("m**2")
                            ),
                            value=habitable_surface
                        )
                    if volume is not None and volume > 0.0:
                        floor_thickness: float = 0.2
                        effective_volume = volume * alpha_floor
                        total_area = effective_volume / ( floor_height - floor_thickness )
                        num_occupants = math.ceil(total_area / area_person)
                    elif sre != 0:
                        total_area = float(sre)
                    elif area is not None:
                        total_area = area * alpha_floor * num_floors
                    else:
                        total_area = 100.0 * alpha_floor * num_floors
                    num_occupants = math.ceil(total_area / area_person)
                    building.num_occupants_attribute_id = attributes.add_integer_attribute(
                        object_id=object_id,
                        attribute_type_id=attributes.get_attribute_type_id(
                            attribute_type_name="num_occupants"
                        ),
                        value=num_occupants
                    )
                    session.commit()
                if building.land_plot_object_id is not None:
                    scale = 1 / 1000.0
                    # TODO fix normalization
                    # if building.volume_attribute_id is not None and building.volume_attribute_id > 100.0:
                    #     scale = 1 / building.volume_attribute_id
                    # TODO add municipality_id to info
                    municipality_id: int | None = session.exec(
                        sqlmodel.select(Object.parent_id)
                        .where(Object.id == building.land_plot_object_id)
                    ).first()
                    if municipality_id is not None and building.object_id is not None:
                        time_series.copy_time_series(
                            source_object_id=municipality_id,
                            destination_object_id=building.object_id,
                            scale=scale
                        )
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processed)

# ---

@click.group(help='Building data', chain=True)
@click.pass_context
def import_building(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@import_building.command(help='Fix building geometry')
@click.option(
    '--name',
    '-n',
    help='Building name',
    type=str
)
@click.option(
    '--verbose',
    '-v',
    help='Verbose',
    is_flag=True
)
def fix_building_surfaces(
    name : str,
    verbose : bool,
    simple_copy : bool = True
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        building_object = session.exec(
            sqlmodel.select(Object)
            .where(Object.name == name)
        ).first()
        if building_object is None or building_object.building is None:
            raise RuntimeError(f"Cannot find building name: {name}")
        zone_id = building_object.zone_id
        building = building_object.building
        rich.print(f"--> Deleting surfaces geometries: {name}")
        building.floor_surface_id = None
        building.wall_surface_id = None
        building.roof_surface_id = None
        session.add(building)
        session.commit()
        for surface in building_object.surfaces:
            session.delete(surface)
        session.commit()
        rich.print(f"--> Copying surfaces geometries: {name}")
        if building.uuid is None or building.uuid.value_string is None:
            raise RuntimeError("Cannot find building uuid")
        uuid: str = building.uuid.value_string
        rich.print(f"--> Found UUID: {uuid}")
        geometry_floor_layer_id: int | None = layers.get_layer_id(
            layer_name=FLOOR_GEOMETRY_LAYER_NAME
        )
        geometry_wall_layer_id: int | None = layers.get_layer_id(
            layer_name=WALL_GEOMETRY_LAYER_NAME
        )
        geometry_roof_layer_id: int | None = layers.get_layer_id(
            layer_name=ROOF_GEOMETRY_LAYER_NAME
        )
        building_surfaces_floor_layer_id: int | None = layers.get_layer_id(
            layer_name=BUILDING_SURFACE_FLOOR_LAYER_NAME
        )
        building_surfaces_wall_layer_id: int | None = layers.get_layer_id(
            layer_name=BUILDING_SURFACE_WALL_LAYER_NAME
        )
        building_surfaces_roof_layer_id: int | None = layers.get_layer_id(
            layer_name=BUILDING_SURFACE_ROOF_LAYER_NAME
        )
        floor_object_id = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.name == f"{FLOOR_GEOMETRY_LAYER_NAME}-{uuid}")
        ).first()
        if floor_object_id is None:
            raise RuntimeError("Cannot find floor object")
        floor_surface_id = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.object_id == floor_object_id)
            .where(Surface.layer_id == geometry_floor_layer_id)
        ).first()
        if floor_surface_id is None:
            raise RuntimeError("Cannot find floor surface")
        wall_object_id = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.name == f"{WALL_GEOMETRY_LAYER_NAME}-{uuid}")
        ).first()
        if wall_object_id is None:
            raise RuntimeError("Cannot find wall object")
        wall_surface_id = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.object_id == wall_object_id)
            .where(Surface.layer_id == geometry_wall_layer_id)
        ).first()
        if wall_surface_id is None:
            raise RuntimeError("Cannot find wall surface")
        roof_object_id = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.name == f"{ROOF_GEOMETRY_LAYER_NAME}-{uuid}")
        ).first()
        if roof_object_id is None:
            raise RuntimeError("Cannot find roof object")
        roof_surface_id = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.object_id == roof_object_id)
            .where(Surface.layer_id == geometry_roof_layer_id)
        ).first()
        if roof_surface_id is None:
            raise RuntimeError("Cannot find roof surface")
        if simple_copy:
            if building.floor_surface_id is not None:
                building.floor_surface_id = copy_surface(
                    source_surface_id=floor_surface_id,
                    destination_object_id=building.object_id,
                    destination_layer_id=building_surfaces_floor_layer_id,
                    zone_id=zone_id,
                    verbose=verbose
                )
                if building.floor_surface_id is None:
                    raise RuntimeError("Cannot copy floor surface")
            if building.wall_surface_id is not None:
                building.wall_surface_id = copy_surface(
                    source_surface_id=wall_surface_id,
                    destination_object_id=building.object_id,
                    destination_layer_id=building_surfaces_wall_layer_id,
                    zone_id=zone_id,
                    verbose=verbose
                )
                if building.wall_surface_id is None:
                    raise RuntimeError("Cannot copy wall surface")
            if building.roof_surface_id is not None:
                building.roof_surface_id = copy_surface(
                    source_surface_id=roof_surface_id,
                    destination_object_id=building.object_id,
                    destination_layer_id=building_surfaces_roof_layer_id,
                    zone_id=zone_id,
                    verbose=verbose
                )
                if building.roof_surface_id is None:
                    raise RuntimeError("Cannot copy roof surface")
        session.add(building)
        session.commit()
        rich.print("... done")

# ---

@import_building.command(help='Delete building')
@click.option(
    '--name',
    '-n',
    help='Building name',
    type=str
)
def delete(
    name : str,
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        building_object = session.exec(
            sqlmodel.select(Object)
            .where(Object.name == name)
        ).first()
        if building_object is None or building_object.building is None or building_object.building.id is None:
            raise RuntimeError(f"Cannot find building name: {name}")
        rich.print(f"--> Deleting building: {name}")
        delete_building(building_id=building_object.building.id)
        rich.print("... done")

# ---
