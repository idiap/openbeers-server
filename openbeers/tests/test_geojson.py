#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# adapted from https://github.com/developmentseed/geojson-pydantic/tree/main

import json
from random import randint
from typing import Any
from uuid import uuid4

import pydantic
import pytest
import shapely

from openbeers import geojson

# ---

# pyright: reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false
# pyright: reportUnusedCallResult=false
# pyright: reportMissingTypeArgument=false
# pyright: reportUnknownParameterType=false
# pyright: reportUnknownVariableType=false 
# pyright: reportMissingParameterType=false
# pyright: reportExplicitAny=false
# pyright: reportArgumentType=false
# pyright: reportAny=false
# pyright: reportCallIssue=false
# pyright: reportOptionalSubscript=false
# pyright: reportOptionalMemberAccess=false

# ---

BOUNDING_BOXES = (
    (0, 100, 0, 0),
    (0, 0, 100, 0, 0, 0),
    (0, "a", 0, 0),  # Invalid Type
)

# ---

@pytest.mark.parametrize("values", BOUNDING_BOXES)
def test_bbox_validation(values: tuple) -> None:
    # Ensure validation is happening correctly on the base model
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONBase(bbox=values)

# ---

def test_bbox_antimeridian() -> None:
    with pytest.warns(UserWarning):
        geojson.GeoJSONBase(bbox=(100, 0, 0, 0))

# ---

@pytest.mark.parametrize("values", BOUNDING_BOXES)
def test_bbox_validation_subclass(values: tuple) -> None:
    # Ensure validation is happening correctly when subclassed
    class TestClass(geojson.GeoJSONBase):
        test_field: str | None = None
    with pytest.raises(pydantic.ValidationError):
        TestClass(bbox=values)

# ---

# @pytest.mark.parametrize("values", BOUNDING_BOXES)
# def test_bbox_validation_field(values: tuple) -> None:
#     # Ensure validation is happening correctly when used as a field
#     class TestClass(geojson.GeoJSONBase):
#         geo: geojson.GeoJSONBase
#     with pytest.raises(pydantic.ValidationError):
#         TestClass(geo={"bbox": values})

# ---

def test_exclude_if_none() -> None:
    model = geojson.GeoJSONBase()
    # Included in default dump
    assert model.model_dump() == {"bbox": None}
    # Not included when in json mode
    assert model.model_dump(mode="json") == {}
    # And not included in the output json string.
    assert model.model_dump_json() == "{}"

    # Included if it has a value
    model = geojson.GeoJSONBase(bbox=(0, 0, 0, 0))
    assert model.model_dump() == {"bbox": (0, 0, 0, 0)}
    assert model.model_dump(mode="json") == {"bbox": [0, 0, 0, 0]}
    assert model.model_dump_json() == '{"bbox":[0.0,0.0,0.0,0.0]}'

    # Since `validate_assignment` is not set, you can do this without an error.
    # The solution should handle this and not just look at if the field is set.
    model.bbox = None
    assert model.model_dump() == {"bbox": None}
    assert model.model_dump(mode="json") == {}
    assert model.model_dump_json() == "{}"

# ---

def test_exclude_if_none_subclass() -> None:
    # Create a subclass that adds a field, and ensure it works.
    class TestClass(geojson.GeoJSONBase):
        test_field: str | None= None
        __geojson_exclude_if_none__: set[str] = {"bbox", "test_field"}

    assert TestClass().model_dump_json() == "{}"
    assert TestClass(test_field="a").model_dump_json() == '{"test_field":"a"}'
    assert (
        TestClass(bbox=(0, 0, 0, 0)).model_dump_json() == '{"bbox":[0.0,0.0,0.0,0.0]}'
    )

# ---

def test_exclude_if_none_kwargs() -> None:
    # Create a subclass that adds fields and dumps it with kwargs to ensure
    # the kwargs are still being utilized.
    class TestClass(geojson.GeoJSONBase):
        test_field: str = pydantic.Field(default="test", alias="field")
        null_field: str | None = None

    model = TestClass(bbox=(0, 0, 0, 0))
    assert (
        model.model_dump_json(indent=2, by_alias=True, exclude_none=True)
        == """{
  "bbox": [
    0.0,
    0.0,
    0.0,
    0.0
  ],
  "field": "test"
}"""
    )

# ---

@pytest.mark.parametrize(
    "obj",
    [
        geojson.GeoJSONGeometryCollection,
        geojson.GeoJSONLineString,
        geojson.GeoJSONMultiLineString,
        geojson.GeoJSONMultiPoint,
        geojson.GeoJSONMultiPolygon,
        geojson.GeoJSONPoint,
        geojson.GeoJSONPolygon,
    ],
)
def test_pydantic_geometry_schema(obj : pydantic.BaseModel) -> None:
    """Test schema for Pydantic Object."""
    assert obj.model_json_schema()

# ---

@pytest.mark.parametrize("coordinates", [[1.01, 2.01], [1.0, 2.0, 3.0], [1.0, 2.0]])
def test_point_valid_coordinates(coordinates):
    """
    Two or three number elements as coordinates should be okay
    """
    p = geojson.GeoJSONPoint(type="Point", coordinates=coordinates)
    assert p.type == "Point"
    assert p.coordinates == coordinates
    assert hasattr(p, "__geo_interface__")

# ---

@pytest.mark.parametrize(
    "coordinates",
    ["Foo", (None, 2.0), [1.0, [2.0,]], None],
)
def test_point_invalid_coordinates(coordinates):
    """
    Too few or to many elements should not, nor weird data types
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONPoint(type="Point", coordinates=coordinates)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Empty array
        [],
        # No Z
        [[1.0, 2.0]],
        [[1.0, 2.0], [1.0, 2.0]],
        # Has Z
        [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0]],
        # Mixed
        [[1.0, 2.0], [1.0, 2.0, 3.0]],
    ],
)
def test_multi_point_valid_coordinates(coordinates):
    """
    Two or three number elements as coordinates should be okay, as well as an empty array.
    """
    p = geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=coordinates)
    assert p.type == "MultiPoint"
    assert p.coordinates == coordinates
    assert hasattr(p, "__geo_interface__")

# ---

@pytest.mark.parametrize(
    "coordinates",
    [["Foo"], [[None, 2.0]], [[1.0, (2.0,)]], None],
)
def test_multi_point_invalid_coordinates(coordinates):
    """
    Too few or to many elements should not, nor weird data types
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=coordinates)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Two Points, no Z
        [[1.0, 2.0], [3.0, 4.0]],
        # Three Points, no Z
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        # Two Points, has Z
        [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]],
        # Shapely doesn't like mixed here
    ],
)
def test_line_string_valid_coordinates(coordinates):
    """
    A list of two coordinates or more should be okay
    """
    linestring = geojson.GeoJSONLineString(type="LineString", coordinates=coordinates)
    assert linestring.type == "LineString"
    assert linestring.coordinates == coordinates
    assert hasattr(linestring, "__geo_interface__")

# ---

# TODO
# @pytest.mark.parametrize("coordinates", [None, "Foo", [], [[1.0, 2.0]], ["Foo", "Bar"]])

@pytest.mark.parametrize("coordinates", [None, "Foo", ["Foo", "Bar"]])
def test_line_string_invalid_coordinates(coordinates):
    """
    But we don't accept non-list inputs, too few coordinates, or bogus coordinates
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONLineString(type="LineString", coordinates=coordinates)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Empty array
        [],
        # One line, two points, no Z
        [[[1.0, 2.0], [3.0, 4.0]]],
        # One line, two points, has Z
        [[[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]],
        # One line, three points, no Z
        [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]],
        # Two lines, two points each, no Z
        [[[1.0, 2.0], [3.0, 4.0]], [[0.0, 0.0], [1.0, 1.0]]],
        # Two lines, two points each, has Z
        [[[1.0, 2.0, 0.0], [3.0, 4.0, 1.0]], [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]],
        # Mixed
        [[[1.0, 2.0], [3.0, 4.0]], [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]],
    ],
)
def test_multi_line_string_valid_coordinates(coordinates):
    """
    A list of two coordinates or more should be okay
    """
    multilinestring = geojson.GeoJSONMultiLineString(type="MultiLineString", coordinates=coordinates)
    assert multilinestring.type == "MultiLineString"
    assert multilinestring.coordinates == coordinates
    assert hasattr(multilinestring, "__geo_interface__")

# ---

# TODO
# @pytest.mark.parametrize(
#     "coordinates", [None, [None], ["Foo"], [[]], [[[1.0, 2.0]]], [["Foo", "Bar"]]]
# )

@pytest.mark.parametrize(
    "coordinates", [None, [None], ["Foo"], [["Foo", "Bar"]]]
)
def test_multi_line_string_invalid_coordinates(coordinates):
    """
    But we don't accept non-list inputs, too few coordinates, or bogus coordinates
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONMultiLineString(type="MultiLineString", coordinates=coordinates)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Empty array
        [],
        # Polygon, no Z
        [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]],
        # Polygon, has Z
        [[[0.0, 0.0, 0.0], [1.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 0.0]]],
    ],
)
def test_polygon_valid_coordinates(coordinates):
    """
    Should accept lists of linear rings
    """
    polygon = geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)
    assert polygon.type == "Polygon"
    assert polygon.coordinates == coordinates
    assert hasattr(polygon, "__geo_interface__")
    if polygon.coordinates:
        assert polygon.exterior == coordinates[0]
    else:
        assert polygon.exterior is None
    assert not list(polygon.interiors)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Polygon with holes, no Z
        [
            [[0.0, 0.0], [0.0, 10.0], [10.0, 10.0], [10.0, 0.0], [0.0, 0.0]],
            [[2.0, 2.0], [2.0, 4.0], [4.0, 4.0], [4.0, 2.0], [2.0, 2.0]],
        ],
        # Polygon with holes, has Z
        [
            [
                (0.0, 0.0, 0.0),
                (0.0, 10.0, 0.0),
                (10.0, 10.0, 0.0),
                (10.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
            ],
            [
                (2.0, 2.0, 1.0),
                (2.0, 4.0, 1.0),
                (4.0, 4.0, 1.0),
                (4.0, 2.0, 1.0),
                (2.0, 2.0, 1.0),
            ],
        ],
        # Mixed
        [
            [[0.0, 0.0], [0.0, 10.0], [10.0, 10.0], [10.0, 0.0], [0.0, 0.0]],
            [
                (2.0, 2.0, 2.0),
                (2.0, 4.0, 0.0),
                (4.0, 4.0, 0.0),
                (4.0, 2.0, 0.0),
                (2.0, 2.0, 2.0),
            ],
        ],
    ],
)
def test_polygon_with_holes(coordinates):
    """Check interior and exterior rings."""
    polygon = geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)
    assert polygon.type == "Polygon"
    assert hasattr(polygon, "__geo_interface__")
    assert polygon.exterior == polygon.coordinates[0]
    assert list(polygon.interiors) == [polygon.coordinates[1]]

# ---

# TODO
# @pytest.mark.parametrize(
#     "coordinates",
#     [
#         "foo",
#         None,
#         [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]], "foo", None],
#         [[[1.0, 2.0], [3.0, 4.0], [1.0, 2.0]]],
#         [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]]],
#     ],
# )

@pytest.mark.parametrize(
    "coordinates",
    [
        "foo",
        None,
        [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]], "foo", None],
        [[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]]],
    ],
)
def test_polygon_invalid_coordinates(coordinates):
    """
    Should not accept when:
    - Coordinates is not a list
    - Not all elements in coordinates are lists
    - If not all elements have four or more coordinates
    - If not all elements are linear rings
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        # Empty array
        [],
        # Multipolygon, no Z
        [
            [
                [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]],
                [[2.1, 2.1], [2.2, 2.1], [2.2, 2.2], [2.1, 2.2], [2.1, 2.1]],
            ]
        ],
        # Multipolygon, has Z
        [
            [
                [
                    (0.0, 0.0, 4.0),
                    (1.0, 0.0, 4.0),
                    (1.0, 1.0, 4.0),
                    (0.0, 1.0, 4.0),
                    (0.0, 0.0, 4.0),
                ],
                [
                    (2.1, 2.1, 4.0),
                    (2.2, 2.1, 4.0),
                    (2.2, 2.2, 4.0),
                    (2.1, 2.2, 4.0),
                    (2.1, 2.1, 4.0),
                ],
            ]
        ],
        # Mixed
        [
            [
                [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]],
                [
                    (2.1, 2.1, 2.1),
                    (2.2, 2.1, 2.0),
                    (2.2, 2.2, 2.2),
                    (2.1, 2.2, 2.3),
                    (2.1, 2.1, 2.1),
                ],
            ]
        ],
    ],
)
def test_multi_polygon(coordinates):
    """Should accept sequence of polygons."""
    multi_polygon = geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=coordinates)

    assert multi_polygon.type == "MultiPolygon"
    assert hasattr(multi_polygon, "__geo_interface__")

# ---

@pytest.mark.parametrize(
    "coordinates",
    [
        "foo",
        None,
        [
            [
                [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]],
            ],
            [
                [[2.1, 2.1], [2.2, 2.1], [2.2, 2.2], [2.1, 4.2]],
            ],
        ],
    ],
)
def test_multipolygon_invalid_coordinates(coordinates):
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=coordinates)


def test_parse_geometry_obj_point():
    assert geojson.parse_geometry_obj({"type": "Point", "coordinates": [102.0, 0.5]}) == geojson.GeoJSONPoint(
        type="Point", coordinates=(102.0, 0.5)
    )

# ---

# TODO
@pytest.mark.parametrize(
    "geojson_pydantic_model",
    (
        geojson.GeoJSONGeometryCollection,
        geojson.GeoJSONLineString,
        geojson.GeoJSONMultiLineString,
        geojson.GeoJSONMultiPoint,
        geojson.GeoJSONMultiPolygon,
        geojson.GeoJSONPoint,
        geojson.GeoJSONPolygon,
    ),
)
def test_schema_consistency(geojson_pydantic_model : pydantic.BaseModel) -> None:
    """Test to check that the schema is the same for validation and serialization"""
    assert geojson_pydantic_model.model_json_schema(
        mode="validation"
    ) == geojson_pydantic_model.model_json_schema(mode="serialization")

# ---

def test_parse_geometry_obj_multi_point():
    assert geojson.parse_geometry_obj(
        {"type": "MultiPoint", "coordinates": [[100.0, 0.0], [101.0, 1.0]]}
    ) == geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=[[100.0, 0.0], [101.0, 1.0]])

# ---

def test_parse_geometry_obj_line_string():
    assert geojson.parse_geometry_obj(
        {
            "type": "LineString",
            "coordinates": [[102.0, 0.0], [103.0, 1.0], [104.0, 0.0], [105.0, 1.0]],
        }
    ) == geojson.GeoJSONLineString(
        type="LineString",
        coordinates=[[102.0, 0.0], [103.0, 1.0], [104.0, 0.0], [105.0, 1.0]],
    )

# ---

def test_parse_geometry_obj_multi_line_string():
    assert geojson.parse_geometry_obj(
        {
            "type": "MultiLineString",
            "coordinates": [[[100.0, 0.0], [101.0, 1.0]], [[102.0, 2.0], [103.0, 3.0]]],
        }
    ) == geojson.GeoJSONMultiLineString(
        type="MultiLineString",
        coordinates=[[[100.0, 0.0], [101.0, 1.0]], [[102.0, 2.0], [103.0, 3.0]]],
    )

# ---

def test_parse_geometry_obj_polygon():
    assert geojson.parse_geometry_obj(
        {
            "type": "Polygon",
            "coordinates": [
                [[100.0, 0.0], [101.0, 0.0], [101.0, 1.0], [100.0, 1.0], [100.0, 0.0]]
            ],
        }
    ) == geojson.GeoJSONPolygon(
        type="Polygon",
        coordinates=[
            [[100.0, 0.0], [101.0, 0.0], [101.0, 1.0], [100.0, 1.0], [100.0, 0.0]]
        ],
    )

# ---

def test_parse_geometry_obj_multi_polygon():
    assert geojson.parse_geometry_obj(
        {
            "type": "MultiPolygon",
            "coordinates": [
                [
                    [
                        [102.0, 2.0],
                        [103.0, 2.0],
                        [103.0, 3.0],
                        [102.0, 3.0],
                        [102.0, 2.0],
                    ]
                ],
                [
                    [
                        [100.0, 0.0],
                        [101.0, 0.0],
                        [101.0, 1.0],
                        [100.0, 1.0],
                        [100.0, 0.0],
                    ],
                    [
                        [100.2, 0.2],
                        [100.8, 0.2],
                        [100.8, 0.8],
                        [100.2, 0.8],
                        [100.2, 0.2],
                    ],
                ],
            ],
        }
    ) == geojson.GeoJSONMultiPolygon(
        type="MultiPolygon",
        coordinates=[
            [[[102.0, 2.0], [103.0, 2.0], [103.0, 3.0], [102.0, 3.0], [102.0, 2.0]]],
            [
                [[100.0, 0.0], [101.0, 0.0], [101.0, 1.0], [100.0, 1.0], [100.0, 0.0]],
                [[100.2, 0.2], [100.8, 0.2], [100.8, 0.8], [100.2, 0.8], [100.2, 0.2]],
            ],
        ],
    )

# ---

def test_parse_geometry_obj_geometry_collection():
    assert geojson.parse_geometry_obj(
        {
            "type": "GeometryCollection",
            "geometries": [
                {"type": "Point", "coordinates": [102.0, 0.5]},
                {"type": "MultiPoint", "coordinates": [[100.0, 0.0], [101.0, 1.0]]},
            ],
        }
    ) == geojson.GeoJSONGeometryCollection(
        type="GeometryCollection",
        geometries=[
            geojson.GeoJSONPoint(type="Point", coordinates=(102.0, 0.5)),
            geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=[[100.0, 0.0], [101.0, 1.0]]),
        ],
    )

# ---

def test_parse_geometry_obj_invalid_type():
    with pytest.raises(ValueError):
        geojson.parse_geometry_obj({"type": "This type", "obviously": "doesn't exist"})

    with pytest.raises(ValueError):
        geojson.parse_geometry_obj({"type": "", "obviously": "doesn't exist"})

    with pytest.raises(ValueError):
        geojson.parse_geometry_obj({})

# ---

def test_parse_geometry_obj_invalid_point():
    """
    litmus test that invalid geometries don't get parsed
    """
    with pytest.raises(pydantic.ValidationError):
        geojson.parse_geometry_obj(
            {"type": "Point", "coordinates": ["not", "valid", "coordinates"]}
        )

# ---

@pytest.mark.parametrize(
    "coordinates", [[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]]]
)
def test_geometry_collection_iteration(coordinates):
    """test if geometry collection is iterable"""
    polygon = geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)
    multipolygon = geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=[coordinates])
    gc = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection", geometries=[polygon, multipolygon]
    )
    assert hasattr(gc, "__geo_interface__")
    iter(gc)

# ---

@pytest.mark.parametrize(
    "coordinates", [[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]]]
)
def test_len_geometry_collection(coordinates):
    """test if GeometryCollection return self leng"""
    polygon = geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)
    multipolygon = geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=[coordinates])
    gc = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection", geometries=[polygon, multipolygon]
    )
    assert len(gc) == 2

# ---

@pytest.mark.parametrize(
    "coordinates", [[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]]]
)
def test_getitem_geometry_collection(coordinates):
    """test if GeometryCollection is subscriptable"""
    polygon = geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates)
    multipolygon = geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=[coordinates])
    gc = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection", geometries=[polygon, multipolygon]
    )
    assert polygon == gc[0]
    assert multipolygon == gc[1]

# ---

def test_wkt_mixed_geometry_collection():
    point = geojson.GeoJSONPoint(type="Point", coordinates=(0.0, 0.0, 0.0))
    line_string = geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]])
    assert (
        geojson.GeoJSONGeometryCollection(
            type="GeometryCollection", geometries=[point, line_string]
        ).wkt
        == "GEOMETRYCOLLECTION Z (POINT Z (0.0 0.0 0.0), LINESTRING (0.0 0.0, 1.0 1.0))"
    )

# ---

def test_wkt_empty_geometry_collection():
    assert (
        geojson.GeoJSONGeometryCollection(type="GeometryCollection", geometries=[]).wkt
        == "GEOMETRYCOLLECTION EMPTY"
    )

# ---

def test_geometry_collection_warnings():
    point = geojson.GeoJSONPoint(type="Point", coordinates=(0.0, 0.0, 0.0))
    #line_string = geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]])

    # one geometry
    with pytest.warns(
        UserWarning,
        match="GeometryCollection should not be used for single geometries.",
    ):
        geojson.GeoJSONGeometryCollection(
            type="GeometryCollection",
            geometries=[
                point,
            ],
        )

    # TODO still required?
    # collections of collections
    # with pytest.warns(
    #     UserWarning,
    #     match="GeometryCollection should not be used for nested GeometryCollections.",
    # ):
    #     geojson.GeoJSONGeometryCollection(
    #         type="GeometryCollection",
    #         geometries=[
    #             geojson.GeoJSONGeometryCollection(
    #                 type="GeometryCollection", geometries=[point, line_string]
    #             ),
    #             point,
    #         ],
    #     )

    # homogeneous geometry
    with pytest.warns(
        UserWarning,
        match="GeometryCollection should not be used for homogeneous collections.",
    ):
        geojson.GeoJSONGeometryCollection(type="GeometryCollection", geometries=[point, point])

# ---

def test_polygon_from_bounds():
    """Result from `from_bounds` class method should be the same."""
    coordinates = [[[1.0, 2.0], [3.0, 2.0], [3.0, 4.0], [1.0, 4.0], [1.0, 2.0]]]
    assert geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates) == geojson.GeoJSONPolygon.from_bounds(
        1.0, 2.0, 3.0, 4.0
    )

# ---

def test_wkt_name():
    """Make sure WKT name is derived from geometry Type."""

    class PointType(geojson.GeoJSONPoint):
        ...

    assert (
        PointType(type="Point", coordinates=(1.01, 2.01)).wkt
        == geojson.GeoJSONPoint(type="Point", coordinates=(1.01, 2.01)).wkt
    )

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ((0, 0), False),
        ((0, 0, 0), True),
    ],
)
def test_point_has_z(coordinates, expected):
    assert geojson.GeoJSONPoint(type="Point", coordinates=coordinates).has_z == expected

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ([[0, 0]], False),
        ([[0, 0], [1, 1]], False),
        ([[0, 0], [1, 1, 1]], True),
        ([[0, 0, 0]], True),
        ([[0, 0, 0], [1, 1]], True),
    ],
)
def test_multipoint_has_z(coordinates, expected):
    assert geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=coordinates).has_z == expected

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ([[0, 0], [1, 1]], False),
        ([[0, 0], [1, 1, 1]], True),
        ([[0, 0, 0], [1, 1, 1]], True),
        ([[0, 0, 0], [1, 1]], True),
    ],
)
def test_linestring_has_z(coordinates, expected):
    assert geojson.GeoJSONLineString(type="LineString", coordinates=coordinates).has_z == expected

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ([[[0, 0], [1, 1]]], False),
        ([[[0, 0], [1, 1]], [[0, 0], [1, 1]]], False),
        ([[[0, 0], [1, 1]], [[0, 0, 0], [1, 1]]], True),
        ([[[0, 0], [1, 1]], [[0, 0], [1, 1, 1]]], True),
        ([[[0, 0], [1, 1, 1]]], True),
        ([[[0, 0, 0], [1, 1, 1]]], True),
        ([[[0, 0, 0], [1, 1]]], True),
        ([[[0, 0, 0], [1, 1, 1]], [[0, 0, 0], [1, 1, 1]]], True),
    ],
)
def test_multilinestring_has_z(coordinates, expected):
    assert (
        geojson.GeoJSONMultiLineString(type="MultiLineString", coordinates=coordinates).has_z
        == expected
    )

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ([[[0, 0], [1, 1], [2, 2], [0, 0]]], False),
        ([[[0, 0], [1, 1], [2, 2, 2], [0, 0]]], True),
        ([[[0, 0], [1, 1], [2, 2], [0, 0]], [[0, 0], [1, 1], [2, 2], [0, 0]]], False),
        (
            [[[0, 0], [1, 1], [2, 2], [0, 0]], [[0, 0], [1, 1], [2, 2, 2], [0, 0]]],
            True,
        ),
        ([[[0, 0, 0], [1, 1, 1], [2, 2, 2], [0, 0, 0]]], True),
        (
            [
                [[0, 0, 0], [1, 1, 1], [2, 2, 2], [0, 0, 0]],
                [[0, 0], [1, 1], [2, 2], [0, 0]],
            ],
            True,
        ),
    ],
)
def test_polygon_has_z(coordinates, expected):
    assert geojson.GeoJSONPolygon(type="Polygon", coordinates=coordinates).has_z == expected

# ---

@pytest.mark.parametrize(
    "coordinates,expected",
    [
        ([[[[0, 0], [1, 1], [2, 2], [0, 0]]]], False),
        ([[[[0, 0], [1, 1], [2, 2, 2], [0, 0]]]], True),
        (
            [[[[0, 0], [1, 1], [2, 2], [0, 0]]], [[[0, 0], [1, 1], [2, 2], [0, 0]]]],
            False,
        ),
        (
            [
                [[[0, 0], [1, 1], [2, 2], [0, 0]]],
                [
                    [[0, 0], [1, 1], [2, 2], [0, 0]],
                    [[0, 0, 0], [1, 1, 1], [2, 2, 2], [0, 0, 0]],
                ],
            ],
            True,
        ),
        (
            [[[[0, 0], [1, 1], [2, 2], [0, 0]]], [[[0, 0], [1, 1], [2, 2, 2], [0, 0]]]],
            True,
        ),
        ([[[[0, 0, 0], [1, 1, 1], [2, 2, 2], [0, 0, 0]]]], True),
        (
            [
                [[[0, 0, 0], [1, 1, 1], [2, 2, 2], [0, 0, 0]]],
                [[[0, 0], [1, 1], [2, 2], [0, 0]]],
            ],
            True,
        ),
    ],
)
def test_multipolygon_has_z(coordinates, expected):
    assert geojson.GeoJSONMultiPolygon(type="MultiPolygon", coordinates=coordinates).has_z == expected

# ---

# TODO
# @pytest.mark.parametrize(
#     "shape",
#     [
#         geojson.GeoJSONMultiPoint,
#         geojson.GeoJSONMultiLineString,
#         geojson.GeoJSONPolygon,
#         geojson.GeoJSONMultiPolygon,
#     ],
# )
# def test_wkt_empty(shape):
#     assert shape(type=shape.__name__, coordinates=[]).wkt.endswith(" EMPTY")

# ---

def test_wkt_empty_geometrycollection():
    assert geojson.GeoJSONGeometryCollection(type="GeometryCollection", geometries=[]).wkt.endswith(
        " EMPTY"
    )

# ---

@pytest.mark.parametrize(
    "wkt",
    (
        "POINT (0.0 0.0)",
        # "POINT EMPTY" does not result in valid GeoJSON
        "POINT Z (0.0 0.0 0.0)",
        "MULTIPOINT ((0.0 0.0))",
        "MULTIPOINT Z ((0.0 0.0 0.0))",
        "MULTIPOINT ((0.0 0.0), (1.0 1.0))",
        "MULTIPOINT Z ((0.0 0.0 0.0), (1.0 1.0 1.0))",
        "MULTIPOINT EMPTY",
        "LINESTRING (0.0 0.0, 1.0 1.0, 2.0 2.0)",
        "LINESTRING Z (0.0 0.0 0.0, 1.0 1.0 1.0, 2.0 2.0 2.0)",
        # "LINESTRING EMPTY" does not result in valid GeoJSON
        "MULTILINESTRING ((0.0 0.0, 1.0 1.0))",
        "MULTILINESTRING ((0.0 0.0, 1.0 1.0), (1.0 1.0, 2.0 2.0))",
        "MULTILINESTRING Z ((0.0 0.0 0.0, 1.0 1.0 1.0))",
        "MULTILINESTRING Z ((0.0 0.0 0.0, 1.0 1.0 1.0), (1.0 1.0 1.0, 2.0 2.0 2.0))",
        "MULTILINESTRING EMPTY",
        "POLYGON ((0.0 0.0, 1.0 1.0, 2.0 2.0, 3.0 3.0, 0.0 0.0))",
        "POLYGON ((0.0 0.0, 4.0 0.0, 4.0 4.0, 0.0 4.0, 0.0 0.0), (1.0 1.0, 1.0 2.0, 2.0 2.0, 2.0 1.0, 1.0 1.0))",
        "POLYGON Z ((0.0 0.0 0.0, 1.0 1.0 0.0, 2.0 2.0 0.0, 3.0 3.0 0.0, 0.0 0.0 0.0))",
        "POLYGON Z ((0.0 0.0 0.0, 4.0 0.0 0.0, 4.0 4.0 0.0, 0.0 4.0 0.0, 0.0 0.0 0.0), (1.0 1.0 0.0, 1.0 2.0 0.0, 2.0 2.0 0.0, 2.0 1.0 0.0, 1.0 1.0 0.0))",
        "POLYGON EMPTY",
        "MULTIPOLYGON (((0.0 0.0, 1.0 1.0, 2.0 2.0, 3.0 3.0, 0.0 0.0)))",
        "MULTIPOLYGON (((0.0 0.0, 1.0 1.0, 2.0 2.0, 3.0 3.0, 0.0 0.0)), ((1.0 1.0, 2.0 2.0, 3.0 3.0, 4.0 4.0, 1.0 1.0)))",
        "MULTIPOLYGON Z (((0.0 0.0 0.0, 1.0 1.0 0.0, 2.0 2.0 0.0, 3.0 3.0 0.0, 0.0 0.0 0.0)))",
        "MULTIPOLYGON Z (((0.0 0.0 0.0, 1.0 1.0 0.0, 2.0 2.0 0.0, 3.0 3.0 0.0, 0.0 0.0 0.0)), ((1.0 1.0 0.0, 2.0 2.0 0.0, 3.0 3.0 0.0, 4.0 4.0 0.0, 1.0 1.0 0.0)))",
        "MULTIPOLYGON EMPTY",
        "GEOMETRYCOLLECTION (POINT (0.0 0.0))",
        "GEOMETRYCOLLECTION (POINT (0.0 0.0), MULTIPOINT ((0.0 0.0), (1.0 1.0)))",
        #"GEOMETRYCOLLECTION Z (POLYGON EMPTY, MULTIPOLYGON Z (((0.0 0.0 0.0, 1.0 1.0 0.0, 2.0 2.0 0.0, 3.0 3.0 0.0, 0.0 0.0 0.0))))",
        #"GEOMETRYCOLLECTION Z (LINESTRING Z (0.0 0.0 0.0, 1.0 1.0 1.0, 2.0 2.0 2.0), MULTILINESTRING ((0.0 0.0, 1.0 1.0), (1.0 1.0, 2.0 2.0)))",
        "GEOMETRYCOLLECTION EMPTY",
    ),
)
def test_wkt(wkt: str):
    # Use Shapely to parse the input WKT so we know it is parsable by other tools.
    # Then load it into a Geometry and ensure the output WKT is the same as the input.
    assert geojson.parse_geometry_obj(shapely.from_wkt(wkt).__geo_interface__).wkt == wkt

# ---

@pytest.mark.parametrize(
    "geom",
    (
        geojson.GeoJSONPoint(type="Point", coordinates=[0, 0], bbox=[0, 0, 0, 0]),
        geojson.GeoJSONPoint(type="Point", coordinates=[0, 0]),
        geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=[[0.0, 0.0]], bbox=[0, 0, 0, 0]),
        geojson.GeoJSONMultiPoint(type="MultiPoint", coordinates=[[0.0, 0.0]]),
        geojson.GeoJSONLineString(
            type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]], bbox=[0, 0, 1, 1]
        ),
        geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]]),
        geojson.GeoJSONMultiLineString(
            type="MultiLineString",
            coordinates=[[[0.0, 0.0], [1.0, 1.0]]],
            bbox=[0, 0, 1, 1],
        ),
        geojson.GeoJSONMultiLineString(type="MultiLineString", coordinates=[[[0.0, 0.0], [1.0, 1.0]]]),
        geojson.GeoJSONPolygon(
            type="Polygon",
            coordinates=[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]],
            bbox=[1.0, 2.0, 5.0, 6.0],
        ),
        geojson.GeoJSONPolygon(
            type="Polygon",
            coordinates=[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]],
        ),
        geojson.GeoJSONMultiPolygon(
            type="MultiPolygon",
            coordinates=[[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]]],
            bbox=[1.0, 2.0, 5.0, 6.0],
        ),
        geojson.GeoJSONMultiPolygon(
            type="MultiPolygon",
            coordinates=[[[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [1.0, 2.0]]]],
        ),
    ),
)
def test_geometry_serializer(geom: geojson.GeoJSONGeometry):
    # bbox should always be in the dictionary version of the model
    # but should only be in the JSON version if not None
    assert "bbox" in geom.model_dump()
    if geom.bbox is not None:
        assert "bbox" in geom.model_dump_json()
    else:
        assert "bbox" not in geom.model_dump_json()

# ---

def test_geometry_collection_serializer():
    geom = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection",
        geometries=[
            geojson.GeoJSONPoint(type="Point", coordinates=[0, 0]),
            geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]]),
        ],
    )
    # bbox will be in the Dict
    assert "bbox" in geom.model_dump()
    assert "bbox" in geom.model_dump()["geometries"][0]

    # bbox should not be in any Geometry nor at the top level
    geom_ser = json.loads(geom.model_dump_json())
    assert "bbox" not in geom_ser
    assert "bbox" not in geom_ser["geometries"][0]
    assert "bbox" not in geom_ser["geometries"][0]

    geom = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection",
        geometries=[
            geojson.GeoJSONPoint(type="Point", coordinates=[0, 0], bbox=[0, 0, 0, 0]),
            geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]]),
        ],
    )
    # bbox not in the top level but in the first geometry (point)
    geom_ser = json.loads(geom.model_dump_json())
    assert "bbox" not in geom_ser
    assert "bbox" in geom_ser["geometries"][0]
    assert "bbox" not in geom_ser["geometries"][1]

    geom = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection",
        geometries=[
            geojson.GeoJSONPoint(type="Point", coordinates=[0, 0], bbox=[0, 0, 0, 0]),
            geojson.GeoJSONLineString(
                type="LineString",
                coordinates=[[0.0, 0.0], [1.0, 1.0]],
                bbox=[0, 0, 1, 1],
            ),
        ],
    )
    geom_ser = json.loads(geom.model_dump_json())
    assert "bbox" not in geom_ser
    assert "bbox" in geom_ser["geometries"][0]
    assert "bbox" in geom_ser["geometries"][1]

    geom = geojson.GeoJSONGeometryCollection(
        type="GeometryCollection",
        geometries=[
            geojson.GeoJSONPoint(type="Point", coordinates=[0, 0]),
            geojson.GeoJSONLineString(type="LineString", coordinates=[[0.0, 0.0], [1.0, 1.0]]),
        ],
        bbox=[0, 0, 1, 1],
    )
    geom_ser = json.loads(geom.model_dump_json())
    assert "bbox" in geom_ser
    assert "bbox" not in geom_ser["geometries"][0]
    assert "bbox" not in geom_ser["geometries"][1]

# ---

class GenericProperties(pydantic.BaseModel):
    id: str
    description: str
    size: int

# ---

properties: dict[str, Any] = {
    "id": str(uuid4()),
    "description": str(uuid4()),
    "size": randint(0, 1000),
}

# ---

coordinates = [
    [
        [13.38272, 52.46385],
        [13.42786, 52.46385],
        [13.42786, 52.48445],
        [13.38272, 52.48445],
        [13.38272, 52.46385],
    ]
]

# ---

polygon: dict[str, Any] = {
    "type": "Polygon",
    "coordinates": coordinates,
}

# ---

multipolygon: dict[str, Any] = {
    "type": "MultiPolygon",
    "coordinates": [coordinates],
}

# ---

geom_collection: dict[str, Any] = {
    "type": "GeometryCollection",
    "geometries": [polygon, multipolygon],
}

# ---

test_feature: dict[str, Any] = {
    "type": "Feature",
    "geometry": polygon,
    "properties": properties,
    "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
}

# ---

test_feature_geom_null: dict[str, Any] = {
    "type": "Feature",
    "geometry": None,
    "properties": properties,
}

# ---

test_feature_geometry_collection: dict[str, Any] = {
    "type": "Feature",
    "geometry": geom_collection,
    "properties": properties,
}

# ---

@pytest.mark.parametrize(
    "obj",
    [
        geojson.GeoJSONFeatureCollection,
        geojson.GeoJSONFeature,
    ],
)
def test_pydantic_schema(obj : pydantic.BaseModel):
    """Test schema for Pydantic Object."""
    assert obj.model_json_schema()

# ---

def test_feature_collection_iteration():
    """test if feature collection is iterable"""
    gc = geojson.GeoJSONFeatureCollection(
        type="FeatureCollection", features=[test_feature, test_feature]
    )
    assert hasattr(gc, "__geo_interface__")
    iter(gc)

# ---

def test_geometry_collection_iteration_2():
    """test if feature collection is iterable"""
    gc = geojson.GeoJSONFeatureCollection(
        type="FeatureCollection", features=[test_feature_geometry_collection]
    )
    assert hasattr(gc, "__geo_interface__")
    iter(gc)

# ---

def test_generic_properties_is_dict():
    feature = geojson.GeoJSONFeature(**test_feature)
    assert hasattr(feature, "__geo_interface__")
    assert feature.properties["id"] == test_feature["properties"]["id"]
    assert type(feature.properties) is dict
    assert not hasattr(feature.properties, "id")

# ---

def test_generic_properties_is_dict_collection():
    feature = geojson.GeoJSONFeature(**test_feature_geometry_collection)
    assert hasattr(feature, "__geo_interface__")
    assert (
        feature.properties["id"] == test_feature_geometry_collection["properties"]["id"]
    )
    assert type(feature.properties) is dict
    assert not hasattr(feature.properties, "id")

# ---

def test_generic_properties_is_object():
    feature = geojson.GeoJSONFeature[geojson.GeoJSONGeometry, GenericProperties](**test_feature)
    assert feature.properties.id == test_feature["properties"]["id"]
    assert type(feature.properties) is GenericProperties
    assert hasattr(feature.properties, "id")

# ---

def test_generic_geometry():
    feature = geojson.GeoJSONFeature[geojson.GeoJSONPolygon, GenericProperties](**test_feature)
    assert feature.properties.id == test_feature_geometry_collection["properties"]["id"]
    assert type(feature.geometry) is geojson.GeoJSONPolygon
    assert type(feature.properties) is GenericProperties
    assert hasattr(feature.properties, "id")

    feature = geojson.GeoJSONFeature[geojson.GeoJSONPolygon, dict](**test_feature)
    assert type(feature.geometry) is geojson.GeoJSONPolygon
    assert feature.properties["id"] == test_feature["properties"]["id"]
    assert type(feature.properties) is dict
    assert not hasattr(feature.properties, "id")

    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONFeature[geojson.GeoJSONMultiPolygon, dict](**({"type": "Feature", "geometry": polygon}))

# ---

def test_generic_geometry_collection():
    feature = geojson.GeoJSONFeature[geojson.GeoJSONGeometryCollection, GenericProperties](
        **test_feature_geometry_collection
    )
    assert feature.properties.id == test_feature_geometry_collection["properties"]["id"]
    assert type(feature.geometry) is geojson.GeoJSONGeometryCollection
    assert feature.geometry.wkt.startswith("GEOMETRYCOLLECTION (POLYGON ")
    assert type(feature.properties) is GenericProperties
    assert hasattr(feature.properties, "id")

    feature = geojson.GeoJSONFeature[geojson.GeoJSONGeometryCollection, dict](**test_feature_geometry_collection)
    assert type(feature.geometry) is geojson.GeoJSONGeometryCollection
    assert (
        feature.properties["id"] == test_feature_geometry_collection["properties"]["id"]
    )
    assert type(feature.properties) is dict
    assert not hasattr(feature.properties, "id")

    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONFeature[geojson.GeoJSONMultiPolygon, dict](**({"type": "Feature", "geometry": polygon}))

# ---

def test_generic_properties_should_raise_for_string():
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONFeature(
            **({"type": "Feature", "geometry": polygon, "properties": "should raise"})
        )

# ---

# TODO
# def test_feature_collection_generic():
#     fc = geojson.GeoJSONFeatureCollection[geojson.GeoJSONFeature[geojson.GeoJSONPolygon, GenericProperties]](
#         type="FeatureCollection", features=[test_feature, test_feature]
#     )
#     assert len(fc) == 2
#     assert type(fc[0].properties) == GenericProperties
#     assert type(fc[0].geometry) == geojson.GeoJSONPolygon

# ---

def test_geo_interface_protocol():
    class Pointy:
        __geo_interface__ : dict = {"type": "Point", "coordinates": [0.0, 0.0]}

    feat = geojson.GeoJSONFeature(type="Feature", geometry=Pointy(), properties={})
    assert feat.geometry.model_dump(exclude_unset=True) == Pointy.__geo_interface__

# ---

def test_feature_with_null_geometry():
    feature = geojson.GeoJSONFeature(**test_feature_geom_null)
    assert feature.geometry is None

# ---

def test_feature_geo_interface_with_null_geometry():
    feature = geojson.GeoJSONFeature(**test_feature_geom_null)
    assert "bbox" not in feature.__geo_interface__

# ---

def test_feature_collection_geo_interface_with_null_geometry():
    fc = geojson.GeoJSONFeatureCollection(
        type="FeatureCollection", features=[test_feature_geom_null, test_feature]
    )
    assert "bbox" not in fc.__geo_interface__
    assert "bbox" not in fc.__geo_interface__["features"][0]
    assert "bbox" in fc.__geo_interface__["features"][1]

# ---

@pytest.mark.parametrize("id", ["a", 1, "1"])
def test_feature_id(id):
    """Test if a string stays a string and if an int stays an int."""
    feature = geojson.GeoJSONFeature(**test_feature, id=id)
    assert feature.id == id

# ---

@pytest.mark.parametrize("id", [True, 1.0])
def test_bad_feature_id(id):
    """make sure it raises error."""
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONFeature(**test_feature, id=id)

# ---

def test_feature_validation():
    """Test default."""
    assert geojson.GeoJSONFeature(type="Feature", properties=None, geometry=None)
    assert geojson.GeoJSONFeature(type="Feature", properties=None, geometry=None, bbox=None)

    with pytest.raises(pydantic.ValidationError):
        # should be type=Feature
        geojson.GeoJSONFeature(type="feature", properties=None, geometry=None)

    with pytest.raises(pydantic.ValidationError):
        # missing type
        geojson.GeoJSONFeature(properties=None, geometry=None)

    with pytest.raises(pydantic.ValidationError):
        # missing properties
        geojson.GeoJSONFeature(type="Feature", geometry=None)

    with pytest.raises(pydantic.ValidationError):
        # missing geometry
        geojson.GeoJSONFeature(type="Feature", properties=None)

    assert geojson.GeoJSONFeature(
        type="Feature", properties=None, bbox=(0, 0, 100, 100), geometry=None
    )
    assert geojson.GeoJSONFeature(
        type="Feature", properties=None, bbox=(0, 0, 0, 100, 100, 100), geometry=None
    )

    with pytest.raises(pydantic.ValidationError):
        # bad bbox2d
        geojson.GeoJSONFeature(type="Feature", properties=None, bbox=(0, 100, 100, 0), geometry=None)

    with pytest.raises(pydantic.ValidationError):
        # bad bbox3d
        geojson.GeoJSONFeature(
            type="Feature",
            properties=None,
            bbox=(0, 100, 100, 100, 0, 0),
            geometry=None,
        )

    # Antimeridian
    with pytest.warns(UserWarning):
        geojson.GeoJSONFeature(type="Feature", properties=None, bbox=(100, 0, 0, 100), geometry=None)

    with pytest.warns(UserWarning):
        geojson.GeoJSONFeature(
            type="Feature",
            properties=None,
            bbox=(100, 0, 0, 0, 100, 100),
            geometry=None,
        )

# ---

def test_bbox_validation_2():
    # Some attempts at generic validation did not validate the types within
    # bbox before passing them to the function and resulted in TypeErrors.
    # This test exists to ensure that doesn't happen in the future.
    with pytest.raises(pydantic.ValidationError):
        geojson.GeoJSONFeature(
            type="Feature",
            properties=None,
            bbox=(0, "a", 0, 1, 1, 1),
            geometry=None,
        )

# ---

def test_feature_validation_error_count():
    # Tests that validation does not include irrelevant errors to make them
    # easier to read. The input below used to raise 18 errors.
    # See #93 for more details.
    with pytest.raises(pydantic.ValidationError):
        try:
            geojson.GeoJSONFeature(
                type="Feature",
                geometry=geojson.GeoJSONPolygon(
                    type="Polygon",
                    coordinates=[
                        [
                            (-55.9947406591177, -9.26104045526505),
                            (-55.9976752102375, -9.266589696568962),
                            (-56.00200328975916, -9.264041751931352),
                            (-55.99899921566248, -9.257935213034594),
                            (-55.99477406591177, -9.26103945526505),
                        ]
                    ],
                ),
                properties={},
            )
        except pydantic.ValidationError as e:
            assert e.error_count() == 1
            raise

# ---

def test_feature_serializer():
    f = geojson.GeoJSONFeature(
        **{
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": coordinates,
            },
            "properties": {},
            "id": "Yo",
            "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
        }
    )
    assert "bbox" in f.model_dump()
    assert "id" in f.model_dump()

    # Exclude
    assert "bbox" not in f.model_dump(exclude={"bbox"})
    assert "bbox" not in list(json.loads(f.model_dump_json(exclude={"bbox"})).keys())

    # Include
    assert ["bbox"] == list(f.model_dump(include={"bbox"}).keys())
    assert ["bbox"] == list(json.loads(f.model_dump_json(include={"bbox"})).keys())

    feat_ser = json.loads(f.model_dump_json())
    assert "bbox" in feat_ser
    assert "id" in feat_ser
    assert "bbox" not in feat_ser["geometry"]

    f = geojson.GeoJSONFeature(
        **{
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": coordinates,
            },
            "properties": {},
        }
    )
    # BBOX Should'nt be present if `None`
    # https://github.com/developmentseed/geojson-pydantic/issues/125
    assert "bbox" in f.model_dump()

    feat_ser = json.loads(f.model_dump_json())
    assert "bbox" not in feat_ser
    assert "id" not in feat_ser
    assert "bbox" not in feat_ser["geometry"]

    f = geojson.GeoJSONFeature(
        **{
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": coordinates,
                "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
            },
            "properties": {},
        }
    )
    feat_ser = json.loads(f.model_dump_json())
    assert "bbox" not in feat_ser
    assert "id" not in feat_ser
    assert "bbox" in feat_ser["geometry"]

# ---

def test_feature_collection_serializer():
    fc = geojson.GeoJSONFeatureCollection(
        **{
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": coordinates,
                        "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
                    },
                    "properties": {},
                    "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
                }
            ],
            "bbox": [13.38272, 52.46385, 13.42786, 52.48445],
        }
    )
    assert "bbox" in fc.model_dump()

    # Exclude
    assert "bbox" not in fc.model_dump(exclude={"bbox"})
    assert "bbox" not in list(json.loads(fc.model_dump_json(exclude={"bbox"})).keys())

    # Include
    assert ["bbox"] == list(fc.model_dump(include={"bbox"}).keys())
    assert ["bbox"] == list(json.loads(fc.model_dump_json(include={"bbox"})).keys())

    feature_coll_ser = json.loads(fc.model_dump_json())
    assert "bbox" in feature_coll_ser
    assert "bbox" in feature_coll_ser["features"][0]
    assert "bbox" in feature_coll_ser["features"][0]["geometry"]

    fc = geojson.GeoJSONFeatureCollection(
        **{
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": coordinates,
                    },
                    "properties": {},
                }
            ],
        }
    )
    assert "bbox" in fc.model_dump()

    feature_coll_ser = json.loads(fc.model_dump_json())
    assert "bbox" not in feature_coll_ser
    assert "bbox" not in feature_coll_ser["features"][0]
    assert "bbox" not in feature_coll_ser["features"][0]["geometry"]

# ---
