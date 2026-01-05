#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import sqlmodel
import tqdm

from openbeers import attributes
from openbeers import cityjson
from openbeers import objects
from openbeers import database
from openbeers import geojson
from openbeers import layers
from openbeers.models.layer import LayerType
from openbeers.models.object import Object
from openbeers.models.surface import Surface, SurfaceType

# ---

# pyright: strict
# pyright: reportArgumentType=false
# pyright: reportAny=false

# ---

GROUND_COVER_LAYER_NAME = "ground"
GROUND_TYPE_ATTRIBUTE_NAME = "genre_fr"
GROUND_COVER_SUB_LAYERS_GENRES_FR: dict[str, list[str]] = {
    "building" : [
        "Autre bâtiment",
        "Autre bâtiment1",
        "Habitation",
        "Habitation1",
        "Bâtiment mixte",
        "Bâtiment mixte1"
    ],
    "road" : [
        "Route / Chemin",
        "Route / Chemin1"
    ],
    "vegetation" : [
        "Autre surface verte",
        "Autre surface verte1",
        "Forêt dense",
        "Forêt dense1",
        "Jardin",
        "Jardin1",
        "Pré / Champ",
        "Pré / Champ1",
        "Vigne",
        "Vigne1"
    ],
    "water" : [
        "Cours d'eau",
        "Cours d'eau1",
        "Bassin",
        "Bassin1"
    ],
    "other" : [
        "Autre revêtement dur",
        "Autre revêtement dur1",
        "Trottoir",
        "Trottoir1",
        "Rocher",
        "Rocher1"
    ]
}

# ---

def get_ground_cover_layer_id(
    ground_cover_layer_name : str = GROUND_COVER_LAYER_NAME
) -> int:
    ground_cover_layer_id: int | None = layers.get_layer_id(
        layer_name=ground_cover_layer_name
    )
    if ground_cover_layer_id is None:
        ground_cover_layer_id = layers.create_layer(
            name=ground_cover_layer_name,
            type=LayerType.geometry
        )
    return ground_cover_layer_id

# ---

def get_ground_cover_sub_layer_id(
    object_genre : str | None,
    parent_layer_id : int
) -> int:
    sub_layer_name : str = GROUND_COVER_LAYER_NAME + ":other"
    if object_genre is not None:
        for sub_layer_key, genre_names in GROUND_COVER_SUB_LAYERS_GENRES_FR.items():
            if object_genre in genre_names:
                sub_layer_name = GROUND_COVER_LAYER_NAME + \
                    ":" + sub_layer_key
    sub_layer_id: int | None = layers.get_layer_id(
        layer_name=sub_layer_name
    )
    if sub_layer_id is None:
        sub_layer_id = layers.create_layer(
            name=sub_layer_name,
            type=LayerType.geometry,
            parent_id=parent_layer_id
        )
    return sub_layer_id

# ---

def get_ground_sub_layers_names() -> list[str]:
    ground_sub_layers_names : list[str] = []
    for sub_layer_key in GROUND_COVER_SUB_LAYERS_GENRES_FR.keys():
        sub_layer_name = GROUND_COVER_LAYER_NAME + ":" + sub_layer_key
        ground_sub_layers_names.append(sub_layer_name)
    return ground_sub_layers_names

# ---

def import_meshed_zone_ground_cover(
    zone_id : int,
    ground_layer_id : int | None = None,
    relief_layer_name: str = "swissalti3d_2m0",
    flip_triangles : bool = False
) -> None:
    """ Mesh the ground cover surfaces and save them to database. """
    print(f"-> Meshing zone ground cover: {zone_id}")
    if ground_layer_id is None:
        ground_layer_id = get_ground_cover_layer_id()
    relief_object_type_id=objects.get_object_type_id("TINRelief")
    ground_genre_attribute_type_id = attributes.get_attribute_type_id(
        attribute_type_name=GROUND_TYPE_ATTRIBUTE_NAME,
        create_if_missing=False
    )
    city_model = cityjson.CityModel()
    relief_layers_names = ["land_register:ground_cover"]
    print("--> Creating constrained Delaunay triangulation")
    city_model = cityjson.build_cityjson_tlm_relief_delaunay(
        city_model=city_model,
        zone_id=zone_id,
        layers_names=relief_layers_names,
        relief_layer_name=relief_layer_name,
        z_offset_min=0,
        z_offset_max=0
    )
    print("--> importing triangulation into database")
    with sqlmodel.Session(database.engine) as session:
        for city_object_name, city_object in tqdm.tqdm(city_model.city_objects.items()):
            original_object_id = city_object.object_id
            if original_object_id is None:
                continue
            object_genre = attributes.get_string_attribute_value(
                object_id=original_object_id,
                attribute_type_id=ground_genre_attribute_type_id
            )
            ground_sub_layer_id = get_ground_cover_sub_layer_id(
                object_genre=object_genre,
                parent_layer_id=ground_layer_id
            )
            object_item = Object(
                name=city_object_name,
                object_type_id=relief_object_type_id,
                zone_id=zone_id,
                layer_id=ground_sub_layer_id,
                parent_id=None
            )
            session.add(object_item)
            session.commit()
            session.refresh(object_item)
            if object_item.id is None:
                raise RuntimeError("Cannot create ground object")
            attributes.copy_attributes(
                source_object_id=original_object_id,
                destination_object_id=object_item.id
            )
            for geometry_object in city_object.geometry:
                if (geometry_object.type == cityjson.CityJSONGeometryObjectType.MultiSurface or
                    geometry_object.type == cityjson.CityJSONGeometryObjectType.CompositeSurface
                ):
                    cityjson_delaunay_surface: list[list[list[int]]] = typing.cast(
                        list[list[list[int]]],
                        geometry_object.boundaries
                    )
                    geojson_surface: geojson.GeoJSONGeometryCollection = geojson.GeoJSONGeometryCollection(
                        geometries=[]
                    )
                    for triangle_boundary in cityjson_delaunay_surface:
                        if len(triangle_boundary) != 1:
                            print(f"WARNING: triangle has more than one boundary: {len(triangle_boundary)}")
                            continue
                        triangle_vertex_indices = triangle_boundary[0]
                        if len(triangle_vertex_indices) != 3:
                            print(f"WARNING: triangle has more than three vertices: {len(triangle_vertex_indices)}")
                            continue
                        if flip_triangles:
                            vertex_0_id = triangle_vertex_indices[0]
                            vertex_1_id = triangle_vertex_indices[1]
                            vertex_2_id = triangle_vertex_indices[2]
                        else:
                            vertex_0_id = triangle_vertex_indices[2]
                            vertex_1_id = triangle_vertex_indices[1]
                            vertex_2_id = triangle_vertex_indices[0]
                        vertex_0_coords = city_model.vertices[vertex_0_id]
                        vertex_1_coords = city_model.vertices[vertex_1_id]
                        vertex_2_coords = city_model.vertices[vertex_2_id]
                        geojson_triangle = geojson.GeoJSONPolygon(
                            coordinates=[[
                                vertex_0_coords,
                                vertex_1_coords,
                                vertex_2_coords,
                                vertex_0_coords
                            ]]
                        )
                        geojson_surface.geometries.append(geojson_triangle)
                    geojson_surface_wkt = geojson_surface.wkt
                    # extent_id = extents.create_bbox_extent_from_geometry(
                    #     geometry_item=geometry_item,
                    #     coordinate_system=coordinate_system
                    # )
                    # TODO 
                    extent_id = 1
                    surface_item = Surface(
                        surface_type=SurfaceType.geometry_collection,
                        collection=geojson_surface_wkt,
                        asset_id=None,
                        layer_id=ground_sub_layer_id,
                        zone_id=zone_id,
                        extent_id=extent_id,
                        object_id=object_item.id,
                        parent_id=None,
                    )
                    session.add(surface_item)
                    session.commit()

# ---
