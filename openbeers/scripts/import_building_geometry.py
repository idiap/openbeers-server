#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# Some parts adapted from citysim_db_linker -> @author: Roberto

import dataclasses
import json
import traceback
import typing

import rich
import sqlmodel
import geoalchemy2.functions

from openbeers import database, geojson, geometry
from openbeers import layers
from openbeers import attributes
from openbeers import cityjson
from openbeers.models import surface
from openbeers.models.attribute import Attribute
from openbeers.models.attribute_type import AttributeType
from openbeers.models.building import Building
from openbeers.models.layer import LayerType
from openbeers.models.object import Object
from openbeers.models.surface import Surface, SurfaceType
from openbeers.cityjson import (
    GeoJSONGeometry,
    GeoJSONGeometryType,
    geojson_geometries,
    geojson_geometry
)
from openbeers.models.zone import ZoneStatus
from openbeers.scripts.import_footprint_geometry import (
    get_footprint_buffer_geometry_2d,
    #is_footprint_isolated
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
# pyright: reportCallIssue=false
# pyright: reportUnreachable=false
# pyright: reportUnusedCallResult=false

# ---

BUILDING_LAYER_NAME = "buildings"

BUILDING_SURFACE_FLOOR_LAYER_NAME = "buildings:floor"
BUILDING_SURFACE_WALL_LAYER_NAME = "buildings:wall"
BUILDING_SURFACE_ROOF_LAYER_NAME = "buildings:roof"
BUILDING_SOLID_LAYER_NAME = "buildings:solid"
BUILDING_SOLID_ROOF_LAYER_NAME = "buildings:solid:roof"

FLOOR_GEOMETRY_LAYER_NAME = "swissbuildings3d:floor"
WALL_GEOMETRY_LAYER_NAME = "swissbuildings3d:wall"
ROOF_GEOMETRY_LAYER_NAME = "swissbuildings3d:roof"

# ---

class ST_3DConvexHull(geoalchemy2.functions.GenericFunction):
    name : str = 'ST_3DConvexHull'
    type : typing.TypeAlias = geoalchemy2.Geometry

# ---

def get_surface_2d(
    surface_id : int,
) -> GeoJSONGeometry | None:
    """
        Query a surface, force it to 2D and return it's GeoJSON representation.
    """
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Force2D(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )))
                )
                .where(Surface.id == surface_id)
            ).first()
        )

# ---

def get_surfaces_2d(
    surface_ids : list[int],
) -> list[GeoJSONGeometry]:
    """
        Query a list of surfaces, force them to 2D and return their GeoJSON
        representation.
    """
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometries(
            query_results=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Force2D(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )))
                )
                .where(sqlmodel.col(Surface.id)
                    .in_(surface_ids))
            ).all()
        )

# ---

def get_surfaces_2d_centroids(
    surface_ids : list[int],
) -> list[GeoJSONGeometry]:
    """
        Query a list of surfaces, compute their 2D centroids and return
        the centroids GeoJSON representation.
    """
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometries(
            query_results=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Centroid(
                    geoalchemy2.functions.ST_Force2D(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    ))))
                )
                .where(sqlmodel.col(Surface.id)
                    .in_(surface_ids))
            ).all()
        )

# ---

# TODO remove Nones from list

def get_point_2d_surfaces_ids(
    point_coord_x : float,
    point_coord_y : float,
    surface_ids : list[int],
    buffer_radius : float = 0
) -> list[int | None]:
    """ Compute if a 2D point is contained in a list of surfaces.  """
    with sqlmodel.Session(database.engine) as session:
        return list(session.exec(
                sqlmodel.select(Surface.id)
                .where(sqlmodel.col(Surface.id)
                    .in_(surface_ids))
                .where(
                    geoalchemy2.functions.ST_Contains(
                        geoalchemy2.functions.ST_Buffer(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            buffer_radius
                        ),
                        f'POINT({point_coord_x} {point_coord_y})'
                    )
                )
            ).all())

# ---

# TODO remove Nones from list

def get_2d_intersect_surfaces_ids(
    test_surface_id : int,
    surface_ids : list[int]
) -> list[int | None]:
    """ Compute is a surface intersects a list of other surfaces in 2D. """
    with sqlmodel.Session(database.engine) as session:
        test_surface = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.id == test_surface_id)
        ).first()
        if test_surface is None:
            return []
        return list(session.exec(
            sqlmodel.select(Surface.id)
            .where(sqlmodel.col(Surface.id)
                .in_(surface_ids))
            .where(
                geoalchemy2.functions.ST_Intersects(
                    geoalchemy2.functions.ST_Force2D(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )),
                    test_surface.data
                )
            )
        ).all())

# ---

def find_surface_id_by_uuid(
    uuid : str,
    zone_id : int,
    layer_name : str
) -> int | None:
    layer_id = layers.get_layer_id(layer_name)
    if layer_id is None:
        raise RuntimeError
    with sqlmodel.Session(bind=database.engine) as session:
        uuid_attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == "uuid")
        ).first()
        if uuid_attribute_type_id is None:
            raise RuntimeError
        attributes_objects_ids = session.exec(
            sqlmodel.select(Attribute.object_id)
            .where(Attribute.attribute_type_id == uuid_attribute_type_id)
            .where(Attribute.value_string == uuid)
        ).all()
        objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.zone_id == zone_id)
            .where(sqlmodel.col(Object.id)
                .in_(attributes_objects_ids))
        )
        surface_id = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.layer_id == layer_id)
            .where(sqlmodel.col(Surface.object_id)
                .in_(objects_ids))
        ).first()
        return surface_id

# ---

def find_surface_by_intersection(
    intersection_surface_id : int,
    zone_id : int,
    layer_name : str
) -> int | None:
    layer_id = layers.get_layer_id(layer_name)
    if layer_id is None:
        raise RuntimeError(f"Cannot find layer: {layer_name}")
    try:
        with sqlmodel.Session(bind=database.engine) as session:
            intersection_surface_wkt: str | None =typing.cast(
                str | None,
                session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsEWKT(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        ))
                    )
                    .where(Surface.id == intersection_surface_id)
                ).first()
            )
            if intersection_surface_wkt is None:
                rich.print(f"ERROR: could not load surface : {intersection_surface_id}")
                return None
            intersecting_surface_id = session.exec(
                sqlmodel.select(Surface.id)
                .where(
                    geoalchemy2.functions.ST_Intersects(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        geoalchemy2.functions.ST_Force2D(
                            intersection_surface_wkt
                        )
                    )
                )
                .where(Surface.zone_id == zone_id)
                .where(Surface.layer_id == layer_id)
            ).first()
            return intersecting_surface_id
    except Exception as e:
        rich.print(f"ERROR: {str(e)}")
        rich.print(traceback.format_exc())
        return None

# ---

def copy_surface(
    source_surface_id : int,
    destination_object_id : int,
    destination_layer_id : int,
    zone_id : int,
    verbose : bool = False
) -> int | None:
    try:
        with sqlmodel.Session(bind=database.engine) as session:
            if verbose:
                surface_geojson = typing.cast(
                    str | None,
                    session.exec(
                        sqlmodel.select(
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            ))
                        )
                        .where(Surface.id == source_surface_id)
                    ).first()
                )
                if surface_geojson is None:
                    rich.print(f"ERROR: could not load surface : {source_surface_id}")
                else:
                    rich.print(geojson.GeoJSONMultiPolygon(**json.loads(surface_geojson)))
            surface_geometry = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
                .where(Surface.id == source_surface_id)
            ).first()
            if surface_geometry is None:
                return None
            extent_id = session.exec(
                sqlmodel.select(Surface.extent_id)
                .where(Surface.id == source_surface_id)
            ).first()
            if extent_id is None:
                raise RuntimeError
            surface = Surface(
                surface_type=SurfaceType.multipolygon3d,
                data=surface_geometry,
                asset_id=None,
                layer_id=destination_layer_id,
                zone_id=zone_id,
                object_id=destination_object_id,
                parent_id=source_surface_id,
                extent_id=extent_id
            )
            session.add(surface)
            session.commit()
            session.refresh(surface)
            return surface.id
    except Exception as e:
        print(f"ERROR: while copying geometry: {str(e)}")
        return None   

# ---

def copy_surface_footprint(
    source_surface_id : int,
    footprint_surface_id : int,
    destination_object_id : int,
    destination_layer_id : int,
    zone_id : int,
    buffer_radius : float = 1.0,
    extrude_height : float = 5000.0,
    verbose : bool = False
) -> int | None:
    try:
        with sqlmodel.Session(bind=database.engine) as session:
            buffer_geometry_2d: GeoJSONGeometry | None = get_footprint_buffer_geometry_2d(
                footprint_surface_id=footprint_surface_id,
                zone_id=zone_id,
                buffer_radius=buffer_radius,
                trim=True
            )
            if buffer_geometry_2d is None:
                return None
            if verbose:
                rich.print("buffer_geometry_2d:")
                rich.print(buffer_geometry_2d)
                rich.print()
                surface_geojson = typing.cast(
                    str | None,
                    session.exec(
                        sqlmodel.select(
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            ))
                        )
                        .where(Surface.id == source_surface_id)
                    ).first()
                )
                if surface_geojson is None:
                    rich.print(f"ERROR: could not load original surface : {source_surface_id}")
                else:
                    rich.print(geojson.GeoJSONMultiPolygon(**json.loads(surface_geojson)))
                rich.print("buffered_geometry WKT")
                rich.print(session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsEWKT(
                        geoalchemy2.functions.ST_CollectionHomogenize(
                            geoalchemy2.functions.ST_3DIntersection(
                                geoalchemy2.functions.ST_ForceCollection(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                )),
                                geoalchemy2.functions.ST_Extrude(
                                    buffer_geometry_2d.model_dump_json(),
                                    0,
                                    0,
                                    extrude_height
                                )
                            )
                        ))
                    )
                    .where(Surface.id == source_surface_id)
                ).first())
            buffered_geometry = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_CollectionHomogenize(
                        geoalchemy2.functions.ST_3DIntersection(
                            geoalchemy2.functions.ST_ForceCollection(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            geoalchemy2.functions.ST_Extrude(
                                buffer_geometry_2d.model_dump_json(),
                                0,
                                0,
                                extrude_height
                            )
                        )
                    ))
                )
                .where(Surface.id == source_surface_id)
            ).first()
            geojson_surface: GeoJSONGeometry | None = geojson_geometry(
                query_result=buffered_geometry
            )
            extent_id: int | None = session.exec(
                sqlmodel.select(Surface.extent_id)
                .where(Surface.id == source_surface_id)
            ).first()
            if extent_id is None:
                raise RuntimeError
            if geojson_surface is None:
                return None
            surface: Surface
            if geojson_surface.type == GeoJSONGeometryType.GeometryCollection:
                surface = Surface(
                    surface_type=SurfaceType.geometry_collection,
                    collection=geojson_surface.model_dump_json(),
                    asset_id=None,
                    layer_id=destination_layer_id,
                    zone_id=zone_id,
                    object_id=destination_object_id,
                    parent_id=source_surface_id,
                    extent_id=extent_id
                )
                session.add(surface)
                session.commit()
                session.refresh(surface)
                return surface.id
            else:
                surface = Surface(
                    surface_type=SurfaceType.multipolygon3d,
                    data=geojson_surface.model_dump_json(),
                    asset_id=None,
                    layer_id=destination_layer_id,
                    zone_id=zone_id,
                    object_id=destination_object_id,
                    parent_id=source_surface_id,
                    extent_id=extent_id
                )
                session.add(surface)
                session.commit()
                session.refresh(surface)
                return surface.id
    except Exception as e:
        print(f"ERROR: while cutting geometry: {str(e)}")
        try:
            with sqlmodel.Session(bind=database.engine) as session:
                buffer_geometry_2d_2: GeoJSONGeometry | None = get_footprint_buffer_geometry_2d(
                    footprint_surface_id=footprint_surface_id,
                    zone_id=zone_id,
                    buffer_radius=buffer_radius,
                    trim=True
                )
                if buffer_geometry_2d_2 is None:
                    return None
                buffered_geometry_2 = session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Collect(
                        geoalchemy2.functions.ST_MakePolygon(
                        geoalchemy2.functions.ST_ExteriorRing(
                        geoalchemy2.functions.ST_Dump(
                        geoalchemy2.functions.ST_CollectionHomogenize(
                            geoalchemy2.functions.ST_3DIntersection(
                                geoalchemy2.functions.ST_ForceCollection(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                )),
                                geoalchemy2.functions.ST_Extrude(
                                    buffer_geometry_2d_2.model_dump_json(),
                                    0,
                                    0,
                                    extrude_height
                                )
                            )
                        ))))))
                    )
                    .where(Surface.id == source_surface_id)
                ).first()
                geojson_surface_2: GeoJSONGeometry | None = geojson_geometry(
                    query_result=buffered_geometry_2
                )
                extent_id_2: int | None = session.exec(
                    sqlmodel.select(Surface.extent_id)
                    .where(Surface.id == source_surface_id)
                ).first()
                if extent_id_2 is None:
                    raise RuntimeError
                if geojson_surface_2 is None:
                    return None
                if geojson_surface_2.type == GeoJSONGeometryType.GeometryCollection:
                    surface = Surface(
                        surface_type=SurfaceType.geometry_collection,
                        collection=geojson_surface_2.model_dump_json(),
                        asset_id=None,
                        layer_id=destination_layer_id,
                        zone_id=zone_id,
                        object_id=destination_object_id,
                        parent_id=source_surface_id,
                        extent_id=extent_id_2
                    )
                    session.add(surface)
                    session.commit()
                    session.refresh(surface)
                    return surface.id
                else:
                    surface = Surface(
                        surface_type=SurfaceType.multipolygon3d,
                        data=geojson_surface_2.model_dump_json(),
                        asset_id=None,
                        layer_id=destination_layer_id,
                        zone_id=zone_id,
                        object_id=destination_object_id,
                        parent_id=source_surface_id,
                        extent_id=extent_id_2
                    )
                    session.add(surface)
                    session.commit()
                    session.refresh(surface)
                    return surface.id
        except Exception as e:
            print(f"ERROR: while cutting geometry2: {str(e)}")
            return None

# ---

def get_building_volume(
    building_solid_id : int,
    footprint_surface_id : int,
    extrude_height : float = 5000.0
) -> float | None:
    footprint_geometry_2d: GeoJSONGeometry | None = get_surface_2d(
        surface_id=footprint_surface_id
    )
    if footprint_geometry_2d is None:
        raise RuntimeError(
            f"Cannot find footprint surface: {footprint_surface_id}"
        )
    with sqlmodel.Session(bind=database.engine) as session:
        volume = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_Volume(
                geoalchemy2.functions.ST_MakeSolid(
                ST_3DConvexHull(
                geoalchemy2.functions.ST_3DIntersection(
                    geoalchemy2.functions.ST_ForceCollection(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )),
                    geoalchemy2.functions.ST_Extrude(
                        footprint_geometry_2d.model_dump_json(),
                        0,
                        0,
                        extrude_height
                    )
                ))))
            )
            .where(Surface.id == building_solid_id)
        ).first()
        return volume

# ---

def get_uuids_to_buildings_ids(
    buildings_ids : list[int]
) -> dict[str, list[int]]:
    uuid_to_buildings_ids : dict[str, list[int]] = {}
    with sqlmodel.Session(bind=database.engine) as session:
        for building_id in buildings_ids:
            building_uuid_attribute_id = session.exec(
                sqlmodel.select(Building.uuid_attribute_id)
                .where(Building.id == building_id)
            ).first()
            if building_uuid_attribute_id is None:
                continue
            uuid: str | None = attributes.get_string_value_from_attribute_id(
                    attribute_id=building_uuid_attribute_id
                )
            if uuid is None:
                continue
            if uuid in uuid_to_buildings_ids:
                uuid_to_buildings_ids[uuid].append(building_id)
            else:
                uuid_to_buildings_ids[uuid] = [building_id]
    return uuid_to_buildings_ids

# ---

def get_buildings_to_process_ids(zone_id : int) -> list[int]:
    with sqlmodel.Session(bind=database.engine) as session:
        buildings_layer_id: int | None = layers.get_layer_id(
            layer_name=BUILDING_LAYER_NAME
        )
        if buildings_layer_id is None:
            raise RuntimeError
        zone_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == buildings_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        buildings_ids = list(session.exec(
            sqlmodel.select(Building.id)
            .where(Building.geometry_processed == False) # noqa: E712
            .where(sqlmodel.col(Building.object_id)
                .in_(zone_objects_ids))
        ).all())
        return [
            building_id
            for building_id in buildings_ids
            if building_id is not None
        ]
# ---

def get_footprint_altitude(
    surface_id : int,
    zone_id : int
) -> float | None:
    with sqlmodel.Session(bind=database.engine) as session:
        surface_bounding_box = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_XMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                ),
                geoalchemy2.functions.ST_XMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                ),
                geoalchemy2.functions.ST_YMin(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                ),
                geoalchemy2.functions.ST_YMax(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )
                )
            )
            .where(Surface.id == surface_id)
        ).first()
        if surface_bounding_box is None:
            return None
        x_min, x_max, y_min, y_max = typing.cast(
            tuple[float, float, float, float],
            surface_bounding_box
        )
        buffer = 2.
        bounding_box = geometry.BoundingBox(
            min_x=x_min-buffer,
            max_x=x_max+buffer,
            min_y=y_min-buffer,
            max_y=y_max+buffer,
            coordinate_system=geometry.CoordinateSystem.LV95
        )
        building_ground_layer_id = layers.get_layer_id(
            layer_name="swissbuildings3d:floor"
        )
        if building_ground_layer_id is None:
            raise RuntimeError("Cannot find layer: ground:building")
        z_coords = session.exec(
            sqlmodel.select(
                geoalchemy2.functions.ST_ZMin(
                    geoalchemy2.functions.ST_Union(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    ))
                ),
                geoalchemy2.functions.ST_ZMax(
                    geoalchemy2.functions.ST_Union(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    ))
                )
            )
            .where(Surface.layer_id == building_ground_layer_id)
            .where(Surface.zone_id == zone_id)
            .where(
                geoalchemy2.functions.ST_Intersects(
                    geoalchemy2.functions.ST_Force2D(
                    geoalchemy2.functions.ST_GeomFromEWKB(
                        Surface.data
                    )),
                    bounding_box.to_wkt_polygon()
                )
            )
        ).first()
        if z_coords is None:
            return None
        try: 
            altitude = (z_coords[0] + z_coords[1] ) / 2.
        except Exception as _:
            return None
        return altitude

# ---

def generate_lod1_geometry(
    building_id : int,
    zone_id : int,
    floor_height : float = 2.78
) -> None:
    print(f"-> generating LoD 1 geometry for building: {building_id}")
    with sqlmodel.Session(bind=database.engine) as session:
        building = session.exec(
            sqlmodel.select(Building)
            .where(Building.id == building_id)
        ).first()
        if building is None:
            raise RuntimeError(f"cannot find building: {building_id}")
        if building.footprint_surface_id is None:
            raise RuntimeError(f"building has not footprint: {building_id}")
        altitude = get_footprint_altitude(
            surface_id=building.footprint_surface_id,
            zone_id=zone_id
        )
        if building.object_id is None:
            raise RuntimeError(f"Building has none object_id: {building.id}")
        num_floors = attributes.get_integer_attribute_value(
            object_id=building.object_id,
            attribute_type_id=attributes.get_attribute_type_id(
                attribute_type_name="gastw",
                create_if_missing=False
            )
        )
        if num_floors is None:
            num_floors = 1
        height = num_floors * floor_height
        building_geometry = cityjson.geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_ForcePolygonCCW(
                        geoalchemy2.functions.ST_CollectionHomogenize(
                        geoalchemy2.functions.ST_Tesselate(
                        geoalchemy2.functions.ST_ForceCollection(
                        geoalchemy2.functions.ST_Translate(
                            geoalchemy2.functions.ST_Extrude(
                                geoalchemy2.functions.ST_Force2D(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                )),
                                0,
                                0,
                                height
                            ),
                            0,
                            0,
                            altitude
                        )))))
                    )
                )
                .where(Surface.id == building.footprint_surface_id)
            ).first()
        )
        if building_geometry is None:
            return
        footprint_extent_id = session.exec(
            sqlmodel.select(Surface.extent_id)
            .where(Surface.id == building.footprint_surface_id)
        ).first()
        if footprint_extent_id is None:
            return
        layer_id = layers.get_layer_id(
            layer_name=BUILDING_SURFACE_WALL_LAYER_NAME
        )
        if layer_id is None:
            return
        surface_item = Surface(
            surface_type=SurfaceType.geometry_collection,
            collection=building_geometry.model_dump_json(),
            asset_id=None,
            layer_id=layer_id,
            zone_id=zone_id,
            extent_id=footprint_extent_id,
            object_id=building.object_id
        )
        session.add(surface_item)
        session.commit()
        session.refresh(surface_item)
        building.wall_surface_id = surface_item.id
        session.add(building)
        session.commit()

# ---

def delete_building(building_id : int) -> None:
    print(f"-> Deleting building: {building_id}")
    with sqlmodel.Session(bind=database.engine) as session:
        building: Building | None = session.exec(
            sqlmodel.select(Building)
            .where(Building.id == building_id)
        ).first()
        if building is not None:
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
    print("... done")

# ---

def import_buildings_geometry(
    zone_id : int,
    remove_surfaces_on_error : bool = True,
    copy_surfaces_on_error : bool = False,
    replace_lod2_by_lod1_on_error : bool = False,
    verbose : bool = False
) -> None:
    print("-> Import buildings geometry")
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processing_geometry)
    buildings_to_process_ids : list[int] = get_buildings_to_process_ids(
        zone_id=zone_id
    )
    print(f"{len(buildings_to_process_ids)} to process")
    uuid_to_buildings_ids = get_uuids_to_buildings_ids(
        buildings_ids=buildings_to_process_ids
    )
    print("UUID to building ids")
    rich.print(
        uuid_to_buildings_ids
    )
    building_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_LAYER_NAME
    )
    building_surfaces_floor_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_SURFACE_FLOOR_LAYER_NAME
    )
    if building_surfaces_floor_layer_id is None:
        building_surfaces_floor_layer_id = layers.create_layer(
            name=BUILDING_SURFACE_FLOOR_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=building_layer_id
        )
    building_surfaces_wall_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_SURFACE_WALL_LAYER_NAME
    )
    if building_surfaces_wall_layer_id is None:
        building_surfaces_wall_layer_id = layers.create_layer(
            name=BUILDING_SURFACE_WALL_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=building_layer_id
        )
    building_surfaces_roof_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_SURFACE_ROOF_LAYER_NAME
    )
    if building_surfaces_roof_layer_id is None:
        building_surfaces_roof_layer_id = layers.create_layer(
            name=BUILDING_SURFACE_ROOF_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=building_layer_id
        )
    building_solid_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_SOLID_LAYER_NAME
    )
    if building_solid_layer_id is None:
        building_solid_layer_id = layers.create_layer(
            name=BUILDING_SOLID_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=building_layer_id
        )
    building_solid_roof_layer_id: int | None = layers.get_layer_id(
        layer_name=BUILDING_SOLID_ROOF_LAYER_NAME
    )
    if building_solid_roof_layer_id is None:
        building_solid_roof_layer_id = layers.create_layer(
            name=BUILDING_SOLID_ROOF_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=building_layer_id
        )
    for building_id in buildings_to_process_ids:
        with sqlmodel.Session(bind=database.engine) as session:
            try:
                building = session.exec(
                    sqlmodel.select(Building)
                    .where(Building.id == building_id)
                ).first()
                if building is None:
                    continue
                egid: str | None
                if building.egid_attribute_id is None:
                    egid = None
                else:
                    egid = attributes.get_string_value_from_attribute_id(
                            attribute_id=building.egid_attribute_id
                        )
                egrid: str | None
                if building.egrid_attribute_id is None:
                    egrid = None
                else:
                    egrid = attributes.get_string_value_from_attribute_id(
                            attribute_id=building.egrid_attribute_id
                        )
                uuid: str | None 
                if building.uuid_attribute_id is None:
                    uuid = None
                else:
                    uuid = attributes.get_string_value_from_attribute_id(
                            attribute_id=building.uuid_attribute_id
                        )
                print(f"--> {egid} - {egrid} - {uuid}")
                building.geometry_processed = True
                session.add(building)
                session.commit()
                if building.uuid_attribute_id is None or uuid is None:
                    continue
                contour_surface_id = building.footprint_surface_id
                if contour_surface_id is None:
                    continue
                copy_surface_error : bool = False
                simple_copy : bool = False
                # if uuid not in uuid_to_buildings_ids:
                #     print("WARNING: uuid miss-match: {uuid}")
                #     continue
                # if (
                #     len(uuid_to_buildings_ids[uuid]) == 1 or 
                #     is_footprint_isolated(
                #         footprint_surface_id=building.footprint_surface_id,
                #         zone_id=zone_id
                #     )
                # ):
                #     simple_copy = True
                if building.object_id is None:
                    raise RuntimeError(f"Building has none object_id: {building.id}")
                if len(uuid_to_buildings_ids[uuid]) == 1:
                    simple_copy = True
                if simple_copy:
                    if building.floor_surface_id is not None:
                        building.floor_surface_id = copy_surface(
                            source_surface_id=building.floor_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_floor_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.floor_surface_id is None:
                            copy_surface_error = True
                    if building.wall_surface_id is not None and not copy_surface_error:
                        building.wall_surface_id = copy_surface(
                            source_surface_id=building.wall_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_wall_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.wall_surface_id is None:
                            copy_surface_error = True
                    if building.roof_surface_id is not None and not copy_surface_error:
                        building.roof_surface_id = copy_surface(
                            source_surface_id=building.roof_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_roof_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.roof_surface_id is None:
                            copy_surface_error = True
                    
                    # TODO set building solid + roof solid
                    
                    if copy_surface_error:
                        print(
                            f"WARNING: Error while copying surfaces for building: {building_id}"
                        )
                    if copy_surface_error and replace_lod2_by_lod1_on_error:
                        generate_lod1_geometry(
                            building_id=building_id,
                            zone_id=zone_id
                        )
                        session.add(building)
                        session.commit()
                    elif copy_surface_error and remove_surfaces_on_error and building.id is not None:
                        delete_building(building_id=building.id)
                    else:
                        session.add(building)
                        session.commit()
                else:
                    if building.floor_surface_id is not None:
                        floor_surface_id: int = building.floor_surface_id
                        building.floor_surface_id = copy_surface_footprint(
                            source_surface_id=floor_surface_id,
                            footprint_surface_id=contour_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_floor_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.floor_surface_id is None and copy_surfaces_on_error:
                            rich.print(f"WARNING: floor surface cut error, copying: {floor_surface_id}")
                            building.floor_surface_id = copy_surface(
                                source_surface_id=floor_surface_id,
                                destination_object_id=building.object_id,
                                destination_layer_id=building_surfaces_floor_layer_id,
                                zone_id=zone_id,
                                verbose=verbose
                            )
                        if building.floor_surface_id is None:
                            copy_surface_error = True
                    if building.wall_surface_id is not None and not copy_surface_error:
                        wall_surface_id: int = building.wall_surface_id
                        building.wall_surface_id = copy_surface_footprint(
                            source_surface_id=wall_surface_id,
                            footprint_surface_id=contour_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_wall_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.floor_surface_id is None and copy_surfaces_on_error:
                            rich.print(f"WARNING: wall surface cut error, copying: {wall_surface_id}")
                            building.wall_surface_id = copy_surface(
                                source_surface_id=wall_surface_id,
                                destination_object_id=building.object_id,
                                destination_layer_id=building_surfaces_wall_layer_id,
                                zone_id=zone_id,
                                verbose=verbose
                            )
                        if building.floor_surface_id is None:
                            copy_surface_error = True
                    if building.roof_surface_id is not None and not copy_surface_error:
                        roof_surface_id: int = building.roof_surface_id
                        building.roof_surface_id = copy_surface_footprint(
                            source_surface_id=roof_surface_id,
                            footprint_surface_id=contour_surface_id,
                            destination_object_id=building.object_id,
                            destination_layer_id=building_surfaces_roof_layer_id,
                            zone_id=zone_id,
                            verbose=verbose
                        )
                        if building.roof_surface_id is None and copy_surfaces_on_error:
                            rich.print(f"WARNING: roof surface cut error, copying: {roof_surface_id}")
                            building.roof_surface_id = copy_surface(
                                source_surface_id=roof_surface_id,
                                destination_object_id=building.object_id,
                                destination_layer_id=building_surfaces_roof_layer_id,
                                zone_id=zone_id,
                                verbose=verbose
                            )
                        if building.roof_surface_id is None:
                            copy_surface_error = True

                    # TODO set building solid + roof solid
                    if copy_surface_error:
                        print(
                            f"WARNING: Error while cutting surfaces for building: {building_id}"
                        )
                    if copy_surface_error and replace_lod2_by_lod1_on_error:
                        generate_lod1_geometry(
                            building_id=building_id,
                            zone_id=zone_id
                        )
                        session.add(building)
                        session.commit()
                    elif copy_surface_error and remove_surfaces_on_error and building.id is not None:
                        delete_building(building_id=building.id)
                    else:
                        session.add(building)
                        session.commit()
            except Exception as e:
                print(f"Exception while processing geometry {str(e)}")
                print(traceback.format_exc())
                #session.rollback()
                continue
    set_zone_status(zone_id=zone_id, zone_status=ZoneStatus.processed_geometry)

# ---

@dataclasses.dataclass
class ZInfo:

    min_z : float
    max_z : float

# ---

def get_surface_z_info(
    surface_id : int | None
) -> ZInfo | None:
    """ Get min / max z for a given surface. """
    if surface_id is None:
        return None
    with sqlmodel.Session(bind=database.engine) as session:
        surface_type = session.exec(
            sqlmodel.select(Surface.surface_type) # type:ignore
            .where(Surface.id == surface_id)
        ).first()
        if surface is None:
            return None
        if surface_type == SurfaceType.multipolygon3d:
            z_min = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_ZMin(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )
                    )
                ).where(Surface.id == surface_id)
            ).first()
            z_max = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_ZMax(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )
                    )
                ).where(Surface.id == surface_id)
            ).first()
            if isinstance(z_min, float) and isinstance(z_max, float):
                return ZInfo(
                    min_z=z_min,
                    max_z=z_max
                )
        elif surface_type == SurfaceType.geometry_collection:
            z_min = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_ZMin(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.collection
                        )
                    )
                ).where(Surface.id == surface_id)
            ).first()
            z_max = session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_ZMax(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.collection
                        )
                    )
                ).where(Surface.id == surface_id)
            ).first()
            if isinstance(z_min, float) and isinstance(z_max, float):
                return ZInfo(
                    min_z=z_min,
                    max_z=z_max
                )
        else:
            raise RuntimeError("Unsupported geometry type")
        return None


# ---

@dataclasses.dataclass
class BuildingZInfo:

    altitude : float
    height : float

# ---

def get_building_z_info(
    floor_surface_id : int | None,
    wall_surface_id : int | None,
    roof_surface_id : int | None,
    default_altitude : float = 0.0,
    default_height: float = 2.73
) -> BuildingZInfo:
    """ Get building heigh and altitude from geometry. """
    floor_z_info: ZInfo | None = get_surface_z_info(surface_id=floor_surface_id)
    wall_z_info: ZInfo | None = get_surface_z_info(surface_id=wall_surface_id)
    roof_z_info: ZInfo | None = get_surface_z_info(surface_id=roof_surface_id)
    min_z : float | None = None
    max_z : float | None = None
    if floor_z_info is not None:
        min_z = floor_z_info.min_z
        max_z = floor_z_info.max_z
    if wall_z_info is not None:
        if min_z is not None and max_z is not None:
            min_z = min(min_z, wall_z_info.min_z)
            max_z = max(max_z, wall_z_info.max_z)
        else:
            min_z = wall_z_info.min_z
            max_z = wall_z_info.max_z
    if roof_z_info is not None:
        if min_z is not None and max_z is not None:
            min_z = min(min_z, roof_z_info.min_z)
            max_z = max(max_z, roof_z_info.max_z)
        else:
            min_z = roof_z_info.min_z
            max_z = roof_z_info.max_z
    altitude : float = default_altitude
    height : float = default_height
    if min_z is not None:
        altitude = min_z
        if max_z is not None:
            height = max_z - min_z
    return BuildingZInfo(
        altitude=altitude,
        height=height
    )

# ---
