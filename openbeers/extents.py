#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import typing
import sqlmodel
import geoalchemy2

from openbeers import database
from openbeers import geojson
from openbeers import geometry
from openbeers.models.extent import Extent

# ---

# pyright: strict
# pyright: reportArgumentType=false
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false
# pyright: reportCallIssue=false
# pyright: reportUnknownArgumentType=false
# pyright: reportPrivateImportUsage=false

# ---

def create_extent_from_list(
    polygon_coordinates_list : list[list[float]],
    coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.WGS84
) -> int:
    polygon: geojson.GeoJSONPolygon = geojson.GeoJSONPolygon(
        type=geojson.GeoJSONGeometryType.polygon,
        coordinates=[polygon_coordinates_list]
    )
    polygon_wkt: str = polygon.wkt
    with sqlmodel.Session(database.engine) as session:
        extent = Extent(
            polygon=polygon_wkt, # type:ignore
            coordinate_system=coordinate_system
        )
        session.add(extent)
        session.commit()
        session.refresh(extent)
        assert extent.id is not None
        return extent.id

# ---

def create_extent_from_bbox_list(
    bbox : list[list[float]],
    coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.WGS84
) -> int:
    assert isinstance(bbox, list)
    assert isinstance(bbox[0], list)
    bbox_west = float(bbox[0][0])
    bbox_south = float(bbox[0][1])
    bbox_east = float(bbox[0][2])
    bbox_north = float(bbox[0][3])
    polygon_list = [
        [bbox_west, bbox_north],
        [bbox_east, bbox_north],
        [bbox_east, bbox_south],
        [bbox_west, bbox_south],
        [bbox_west, bbox_north],
    ]
    return create_extent_from_list(
        polygon_coordinates_list=polygon_list,
        coordinate_system=coordinate_system    
    )

# ---

def create_extent_from_geojson_bbox(
    bbox : geojson.GeoJSONBoundingBox,
    coordinate_system : geometry.CoordinateSystem = \
        geometry.CoordinateSystem.WGS84
) -> int:
    assert isinstance(bbox, tuple)
    bbox_west = float(bbox[0])
    bbox_south = float(bbox[1])
    bbox_east = float(bbox[2])
    bbox_north = float(bbox[3])
    polygon_list = [
        [bbox_west, bbox_north],
        [bbox_east, bbox_north],
        [bbox_east, bbox_south],
        [bbox_west, bbox_south],
        [bbox_west, bbox_north],
    ]
    return create_extent_from_list(
        polygon_coordinates_list=polygon_list,
        coordinate_system=coordinate_system    
    )

# ---

def get_extent_polygon(
    extent_id : int,
    coordinate_system : geometry.CoordinateSystem = \
        geometry.CoordinateSystem.WGS84
) -> geojson.GeoJSONPolygon | None:
    with sqlmodel.Session(database.engine) as session:
        polygon_geojson: str | None = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Extent.polygon
                        )
                    )
                )
                .where(Extent.id == extent_id)
            ).first()
        )
        if polygon_geojson is None:
            return None
        polygon: geojson.GeoJSONPolygon = geojson.GeoJSONPolygon(
            **json.loads(polygon_geojson)
        )
        if coordinate_system == geometry.CoordinateSystem.WGS84:
            return polygon
        else:
            coordinates : geojson.GeoJSONPolygonCoordinates = []
            for polygon_element in polygon.coordinates:
                transformed_polygon_element : list[list[float]] = []
                for vertex_coordinates in polygon_element:
                    transformed_vertex_coordinates = geometry.point_to_coordinate_system(
                        point_coordinates=vertex_coordinates,
                        source_coordinate_system=geometry.CoordinateSystem.WGS84,
                        target_coordinate_system=coordinate_system
                    )
                    transformed_polygon_element.append(transformed_vertex_coordinates)
                coordinates.append(transformed_polygon_element)
            return geojson.GeoJSONPolygon(
                coordinates=coordinates
            )

# ---
