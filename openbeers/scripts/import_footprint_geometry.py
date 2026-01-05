#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# Some parts adapted from citysim_db_linker -> @author: Roberto


import typing
import sqlmodel
import geoalchemy2.functions

from openbeers import attributes
from openbeers import extents
from openbeers import geojson
from openbeers import geometry
from openbeers import database
from openbeers import layers

from openbeers.cityjson import GeoJSONGeometry
from openbeers.cityjson import geojson_geometry
from openbeers.models.attribute_type import AttributeType
from openbeers.models.layer import Layer
from openbeers.models.object import Object
from openbeers.models.surface import Surface
from openbeers.models.attribute import Attribute
from openbeers.models.zone import Zone

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false
# pyright: reportCallIssue=false
# pyright: reportArgumentType=false

# ---

GROUND_COVER_LAYER_NAME = "land_register:ground_cover"
GROUND_COVER_GENRE_ATTR = "genre_fr"
GROUND_COVER_BUILDINGS_GENRES = [
    "Habitation",
    "Bâtiment public",
    "Autre bâtiment",
    "Bâtiment industriel",
    "Bâtiment mixte",
]

# ---

def surface_fully_within_zone(
    footprint_surface_id : int,
    zone_polygon : geojson.GeoJSONPolygon
) -> bool:
    with sqlmodel.Session(bind=database.engine) as session:
        within = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_Within(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        zone_polygon.wkt
                    )
                )
                .where(Surface.id == footprint_surface_id)
            ).first()
        if within:
            return True
    return False

# ---

def get_footprint_buffer_geometry_2d(
    footprint_surface_id : int,
    zone_id : int,
    buffer_radius : float = 1,
    trim_buffer_radius : float = .1,
    trim : bool = False
) -> GeoJSONGeometry | None:
    """
        Get the footprint surface, extends it by ```buffer_radius```,
        subtract the extended geometry by the surrounding footprints,
        so that there is no overlap, and return the WKT geometry.
    """
    with sqlmodel.Session(bind=database.engine) as session:
        buffer_geometry_2d = geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_ConvexHull(
                        geoalchemy2.functions.ST_Buffer(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            buffer_radius
                        ))
                    ))
                .where(Surface.id == footprint_surface_id)
            ).first()
        )
        if buffer_geometry_2d is None:
            raise RuntimeError(
                f"Cannot compute buffer geometry for footprint: {footprint_surface_id}"
            )
        if not trim:
            return buffer_geometry_2d
        land_cover_layer_id = layers.get_layer_id(
            GROUND_COVER_LAYER_NAME
        )
        if land_cover_layer_id is None:
            raise RuntimeError(f"Cannot find layer: {GROUND_COVER_LAYER_NAME}")
        genre_attribute_type_id = attributes.get_attribute_type_id(
            GROUND_COVER_GENRE_ATTR
        )
        footprint_genre_objects_ids = session.exec(
            sqlmodel.select(Attribute.object_id)
            .where(Attribute.attribute_type_id == genre_attribute_type_id)
            .where(sqlmodel.col(Attribute.value_string)
                .in_(GROUND_COVER_BUILDINGS_GENRES))
        ).all()
        trimmed_buffer_geometry_2d = geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Difference(
                            geoalchemy2.functions.ST_Force2D(
                                buffer_geometry_2d.model_dump_json()
                            ),
                            geoalchemy2.functions.ST_Buffer(
                            geoalchemy2.functions.ST_Union(
                                geoalchemy2.functions.ST_Force2D(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                ))
                            ),
                            trim_buffer_radius  
                        ))
                    )
                )
                .where(Surface.zone_id == zone_id)
                .where(sqlmodel.col(Surface.object_id)
                    .in_(footprint_genre_objects_ids))
                .where(Surface.id != footprint_surface_id)
                .where(
                    geoalchemy2.functions.ST_DWithin(
                        geoalchemy2.functions.ST_Force2D(
                            buffer_geometry_2d.model_dump_json()
                        ),
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        buffer_radius
                    )
                )
            ).first()
        )
        if trimmed_buffer_geometry_2d is None:
            print(f"WARNING: empty trimmed buffer for surface: {footprint_surface_id}")
            return None
        return trimmed_buffer_geometry_2d

# ---

def get_footprint_area(footprint_surface_id : int) -> float:
    """
        Compute the footprint area.
    """
    with sqlmodel.Session(bind=database.engine) as session:
        area = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_Area(
                geoalchemy2.functions.ST_Force2D(
                geoalchemy2.functions.ST_GeomFromEWKB(
                    Surface.data
                )))
        )
        .where(Surface.id == footprint_surface_id)
        ).first()
        if area is not None and isinstance(area, float):
            return area
        raise RuntimeError(f"Cannot compute foot print area {footprint_surface_id}")

# ---

def get_zone_footprint_surfaces_ids(
    zone_id : int,
    fully_within : bool = True
) -> list[int]:
    """ Get the list of footprint surfaces for a given zone. """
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
    footprint_surfaces_ids : list[int] = []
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
            if footprint_object.id is not None:
                for footprint_surface in footprint_object.surfaces:
                    if footprint_surface.id is not None:
                        if zone_polygon is not None:
                            if surface_fully_within_zone(
                                footprint_surface_id=footprint_surface.id,
                                zone_polygon=zone_polygon
                            ):
                                footprint_surfaces_ids.append(footprint_surface.id)
                        else:
                            footprint_surfaces_ids.append(footprint_surface.id)
    return footprint_surfaces_ids

# ---

def is_footprint_isolated(
    footprint_surface_id : int,
    zone_id : int,
    buffer_radius : float = .1
) -> bool:
    """ Check if a footprint surface is isolated, i.e. does not touches another footprint. """
    with sqlmodel.Session(bind=database.engine) as session:
        zone_footprint_surfaces_ids: list[int] = get_zone_footprint_surfaces_ids(
            zone_id=zone_id
        )
        other_footprint_surfaces_ids: list[int] = [
            other_surface_id
            for other_surface_id in zone_footprint_surfaces_ids
            if other_surface_id != footprint_surface_id
        ]
        footprint_geometry: GeoJSONGeometry | None = geojson_geometry(
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    ))
                )
                .where(Surface.id == footprint_surface_id)
            ).first()
        )
        if footprint_geometry is None:
            return True
        touching_footprints: list[bool | None] = typing.cast(
            list[bool | None],
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_Intersects(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        geoalchemy2.functions.ST_Buffer(
                            geoalchemy2.functions.ST_Force2D(
                                footprint_geometry.model_dump_json()
                            ),
                            buffer_radius
                        )
                    )
                )
                .where(sqlmodel.col(Surface.id)
                    .in_(other_footprint_surfaces_ids))
            ).all()
        )
        for touching_footprint in touching_footprints:
            if touching_footprint:
                return False
    return True

# ---
