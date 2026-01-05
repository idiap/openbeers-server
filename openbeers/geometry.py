#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum
import json

import pydantic
import pyproj
import geoalchemy2
import geojson_pydantic
import shapely # type:ignore

# ---

# pyright: strict
# pyright: reportUnknownMemberType=false
# pyright: reportAny=false
# pyright: reportUnknownArgumentType=false
# pyright: reportArgumentType=false

# ---

GEOMETRIC_TYPES = [
    geojson_pydantic.geometries.Polygon,
    geojson_pydantic.geometries.MultiPolygon
]

# ---

class Coordinate(pydantic.BaseModel):

    x : float
    y : float

# ---

# TODO: might be more efficient doing this with PostGIS functions
def get_polygon_coordinates(
    polygon : geojson_pydantic.geometries.Polygon
) -> list[Coordinate]:
    polygon_shape = geoalchemy2.shape.to_shape(polygon) # type:ignore
    polygon_geojson = shapely.to_geojson(polygon_shape)
    polygon_dict = json.loads(polygon_geojson)
    assert 'type' in polygon_dict
    assert polygon_dict['type'] == 'Polygon'
    assert 'coordinates' in polygon_dict
    assert isinstance(polygon_dict['coordinates'], list)
    assert isinstance(polygon_dict['coordinates'][0], list)
    coordinates : list[Coordinate] = []
    for coord in polygon_dict['coordinates'][0]:
        assert isinstance(coord, list)
        coordinate = Coordinate(
            x=coord[0],
            y=coord[1]
        )
        coordinates.append(coordinate)
    return coordinates

# ---

@enum.unique
class CoordinateSystem(enum.Enum):

    WGS84 = "EPSG:4326"
    LV95 = "EPSG:2056"
    LV03 = "EPSG:21781"

# ---

def get_coordinate_system_crs(coordinate_system : CoordinateSystem) -> int:
    return int(coordinate_system.value.split(":")[1])

# ---

class BoundingBox(pydantic.BaseModel):

    coordinate_system : CoordinateSystem
    min_x : float
    max_x : float
    min_y : float
    max_y : float

    def to_coordinate_system(
        self,
        coordinate_system : CoordinateSystem
    ) -> 'BoundingBox':
        if self.coordinate_system == coordinate_system:
            return self
        else:
            original_crs = self.coordinate_system.value
            target_crs = coordinate_system.value
            transformer = pyproj.Transformer.from_crs(
                crs_from=original_crs,
                crs_to=target_crs,
                always_xy=True
            )
            target_bounds = transformer.transform_bounds(
                left=self.min_x,
                bottom=self.min_y,
                right=self.max_x,
                top=self.max_y,
                errcheck=True
            )
            target_left = target_bounds[0]
            target_bottom = target_bounds[1]
            target_right = target_bounds[2]
            target_top = target_bounds[3]
            return BoundingBox(
                coordinate_system=coordinate_system,
                min_x=target_left,
                max_x=target_right,
                min_y=target_bottom,
                max_y=target_top
            )
        
    def to_wkt_polygon(self) -> str:
        polygon = 'POLYGON(('
        polygon += f'{self.min_x:.5f} {self.max_y:.5f}, ' # NW
        polygon += f'{self.min_x:.5f} {self.min_y:.5f}, ' # SW
        polygon += f'{self.max_x:.5f} {self.min_y:.5f}, ' # SE
        polygon += f'{self.max_x:.5f} {self.max_y:.5f}, ' # NE
        polygon += f'{self.min_x:.5f} {self.max_y:.5f}))' # NW
        return polygon
    
    def to_tuple(self) -> tuple[float, float, float, float]:
        return (
            self.min_x,
            self.min_y,
            self.max_x,
            self.max_y
        )
    
    def to_list(self) -> list[float]:
        return [
            self.min_x,
            self.min_y,
            self.max_x,
            self.max_y
        ]

# ---

def point_to_coordinate_system(
    point_coordinates : list[float],
    source_coordinate_system : CoordinateSystem,
    target_coordinate_system : CoordinateSystem
)  -> list[float]:
    source_crs = source_coordinate_system.value
    target_crs = target_coordinate_system.value
    transformer = pyproj.Transformer.from_crs(
        crs_from=source_crs,
        crs_to=target_crs,
        always_xy=True
    )
    if len(point_coordinates) < 2 or len(point_coordinates) > 3:
        raise RuntimeError
    x : float = point_coordinates[0]
    y : float = point_coordinates[1]
    x, y = transformer.transform(xx=x, yy=y)
    point_coordinates[0] = x
    point_coordinates[1] = y
    return point_coordinates

# ---

def bounding_box_from_list(
    values: list[float],
    coordinate_system : CoordinateSystem
) -> BoundingBox:
    assert len(values) == 4
    return BoundingBox(
        coordinate_system=coordinate_system,
        min_x=values[0],
        min_y=values[1],
        max_x=values[2],
        max_y=values[3]
    )

# ---

def get_polygon_bounding_box(
    polygon : geojson_pydantic.geometries.Polygon,
    coordinate_system : CoordinateSystem
) -> BoundingBox:
    coordinates = get_polygon_coordinates(polygon=polygon)
    max_x : float | None = None
    min_x : float | None = None
    max_y : float | None = None
    min_y : float | None = None
    for coordinate in coordinates:
        max_x = coordinate.x if max_x is None else max(max_x, coordinate.x)
        min_x = coordinate.x if min_x is None else min(min_x, coordinate.x)
        max_y = coordinate.y if max_y is None else max(max_y, coordinate.y)
        min_y = coordinate.y if min_y is None else min(min_y, coordinate.y)
    assert max_x is not None
    assert min_x is not None
    assert max_y is not None
    assert min_y is not None
    bounding_box = BoundingBox(
        coordinate_system=coordinate_system,
        min_x=min_x,
        max_x=max_x,
        min_y=min_y,
        max_y=max_y,
    )
    return bounding_box

# ---

# TODO : implement

def is_bounding_box_in_polygon(
    bounding_box : BoundingBox,
    polygon : geojson_pydantic.geometries.Polygon
) -> bool:
    _ = bounding_box
    _ = polygon
    raise NotImplementedError

# ---

class Point(geojson_pydantic.Point):

    pass

# ---

class MultiPoint(geojson_pydantic.MultiPoint):

    pass

# ---

class Curve(geojson_pydantic.LineString):

    pass

# ---

class MultiCurve(geojson_pydantic.MultiLineString):

    pass

# ---

class Polygon(geojson_pydantic.Polygon):

    pass

# ---

class MultiPolygon(geojson_pydantic.MultiPolygon):

    pass

# ---

