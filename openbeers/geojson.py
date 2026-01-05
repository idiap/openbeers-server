#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# adapted from https://github.com/developmentseed/geojson-pydantic/tree/main

import abc
import collections.abc
import enum
import typing
import warnings

import pydantic

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportIncompatibleMethodOverride=false
# pyright: reportIncompatibleVariableOverride=false

# ---

type GeoJSONBoundingBox2D = tuple[float, float, float, float]
type GeoJSONBoundingBox3D = tuple[float, float, float, float, float, float]

type GeoJSONBoundingBox = (
    GeoJSONBoundingBox2D |
    GeoJSONBoundingBox3D
)

type GeoJSONPointCoordinates = list[float]
type GeoJSONMultiPointCoordinates = list[list[float]]
type GeoJSONLineStringCoordinates = list[list[float]]
type GeoJSONLineRingCoordinates = GeoJSONLineStringCoordinates
type GeoJSONMultiLineStringCoordinates = list[list[list[float]]]
type GeoJSONPolygonCoordinates = list[list[list[float]]]
type GeoJSONMultiPolygonCoordinates = list[list[list[list[float]]]]

type GeoJSONGeometryCoordinates = (
    GeoJSONPointCoordinates |
    GeoJSONMultiPointCoordinates |
    GeoJSONLineStringCoordinates |
    GeoJSONMultiLineStringCoordinates |
    GeoJSONPolygonCoordinates |
    GeoJSONMultiPolygonCoordinates
)

# ---

class GeoJSONBase(pydantic.BaseModel):

    bbox: GeoJSONBoundingBox | None = None

    # These fields will not be included when serializing in json mode
    # `.model_dump_json()` or `.model_dump(mode="json")`
    __geojson_exclude_if_none__: set[str] = {"bbox"}

    @property
    def __geo_interface__(self : typing.Self) -> dict[str, typing.Any]:
        """GeoJSON-like protocol for geo-spatial (GIS) vector data.

        ref: https://gist.github.com/sgillies/2217756#__geo_interface
        """
        return self.model_dump(mode="json")

    @pydantic.field_validator("bbox")
    def validate_bbox(cls, bbox : GeoJSONBoundingBox | None) -> GeoJSONBoundingBox | None:
        """Validate BBox values are ordered correctly."""
        # If bbox is None, there is nothing to validate.
        if bbox is None:
            return None

        # A list to store any errors found so we can raise them all at once.
        errors: list[str] = []

        # Determine where the second position starts. 2 for 2D, 3 for 3D.
        offset = len(bbox) // 2

        # Check X
        if bbox[0] > bbox[offset]:
            warnings.warn(
                f"BBOX crossing the Anti-meridian line, Min X ({bbox[0]}) > Max X ({bbox[offset]}).",
                UserWarning,
            )

        # Check Y
        if bbox[1] > bbox[1 + offset]:
            errors.append(f"Min Y ({bbox[1]}) must be <= Max Y ({bbox[1 + offset]}).")

        # If 3D, check Z values.
        if offset > 2 and bbox[2] > bbox[2 + offset]:
            errors.append(f"Min Z ({bbox[2]}) must be <= Max Z ({bbox[2 + offset]}).")

        # Raise any errors found.
        if errors:
            raise ValueError("Invalid BBox. Error(s): " + " ".join(errors))

        return bbox

    # This return is untyped due to a workaround until this issue is resolved:
    # https://github.com/tiangolo/fastapi/discussions/10661
    @pydantic.model_serializer(when_used="always", mode="wrap")
    def clean_model(
        self : typing.Self, 
        serializer : typing.Any, 
        info: pydantic.SerializationInfo
    ) -> typing.Any:  # type: ignore [no-untyped-def]
        """Custom Model serializer to match the GeoJSON specification.

        Used to remove fields which are optional but cannot be null values.
        """
        # This seems like the best way to have the least amount of unexpected consequences.
        # We want to avoid forcing values in `exclude_none` or `exclude_unset` which could
        # cause issues or unexpected behavior for downstream users.
        # ref: https://github.com/pydantic/pydantic/issues/6575
        data: dict[str, typing.Any] = serializer(self)

        # Only remove fields when in JSON mode.
        if info.mode_is_json():
            for field in self.__geojson_exclude_if_none__:
                if field in data and data[field] is None:
                    del data[field]

        return data

# ---

def _position_wkt_coordinates(coordinates : GeoJSONPointCoordinates, force_z : bool = False) -> str:
    """Converts a Position to WKT Coordinates."""
    wkt_coordinates = " ".join(str(number) for number in coordinates)
    if force_z and len(coordinates) < 3:
        wkt_coordinates += " 0.0"
    return wkt_coordinates

# ---

def _position_has_z(position: GeoJSONPointCoordinates) -> bool:
    return len(position) == 3

# ---

def _position_list_wkt_coordinates(
    coordinates : list[GeoJSONPointCoordinates],
    force_z : bool = False
) -> str:
    """Converts a list of Positions to WKT Coordinates."""
    return ", ".join(
        _position_wkt_coordinates(position, force_z) for position in coordinates
    )

# ---

def _position_list_has_z(positions : list[GeoJSONPointCoordinates]) -> bool:
    """Checks if any position in a list has a Z."""
    return any(_position_has_z(position) for position in positions)

# ---

def _lines_wtk_coordinates(
    coordinates : list[GeoJSONLineStringCoordinates], force_z: bool = False
) -> str:
    """Converts lines to WKT Coordinates."""
    return ", ".join(
        f"({_position_list_wkt_coordinates(line, force_z)})" for line in coordinates
    )

# ---

def _lines_has_z(lines : list[GeoJSONLineStringCoordinates]) -> bool:
    """Checks if any position in a list has a Z."""
    return any(
        _position_has_z(position) for positions in lines for position in positions
    )

# ---

def _polygons_wkt_coordinates(
    coordinates : list[GeoJSONPolygonCoordinates], force_z: bool = False
) -> str:
    return ", ".join(
        f"({_lines_wtk_coordinates(polygon, force_z)})" for polygon in coordinates
    )

# ---

@enum.unique
class GeoJSONGeometryType(str, enum.Enum):

    point = "Point"
    multi_point = "MultiPoint"
    line_string = "LineString"
    multi_line_string = "MultiLineString"
    polygon = "Polygon"
    multi_polygon = "MultiPolygon"
    geometry_collection = "GeometryCollection"

# ---

class GeoJSONGeometryBase(GeoJSONBase, abc.ABC):
    """Base class for geometry models"""

    type : str
    coordinates : typing.Any

    @abc.abstractmethod
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        ...

    # ---

    @property
    @abc.abstractmethod
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinate has a Z value."""
        ...

    # ---

    @property
    def wkt(self : typing.Self) -> str:
        """Return the Well Known Text representation."""
        # Start with the WKT Type
        wkt = self.type.upper()
        has_z = self.has_z
        if self.coordinates:
            # If any of the coordinates have a Z add a "Z" to the WKT
            wkt += " Z " if has_z else " "
            # Add the rest of the WKT inside parentheses
            wkt += f"({self.__wkt_coordinates__(self.coordinates, force_z=has_z)})"
        else:
            # Otherwise it will be "EMPTY"
            wkt += " EMPTY"

        return wkt

# ---

class GeoJSONPoint(GeoJSONGeometryBase):
    """Point Model"""

    type : typing.Literal[GeoJSONGeometryType.point] = GeoJSONGeometryType.point
    coordinates : GeoJSONPointCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return _position_wkt_coordinates(coordinates, force_z)

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinate has a Z value."""
        return _position_has_z(self.coordinates)

# ---

class GeoJSONMultiPoint(GeoJSONGeometryBase):
    """MultiPoint Model"""

    type : typing.Literal[GeoJSONGeometryType.multi_point] = GeoJSONGeometryType.multi_point
    coordinates : GeoJSONMultiPointCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return ", ".join(
            f"({_position_wkt_coordinates(position, force_z)})"
            for position in coordinates
        )

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinate has a Z value."""
        return _position_list_has_z(self.coordinates)

# ---

class GeoJSONLineString(GeoJSONGeometryBase):
    """LineString Model"""

    type : typing.Literal[GeoJSONGeometryType.line_string] = GeoJSONGeometryType.line_string
    coordinates : GeoJSONLineStringCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return _position_list_wkt_coordinates(coordinates, force_z)

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinate has a Z value."""
        return _position_list_has_z(self.coordinates)

# ---

class GeoJSONMultiLineString(GeoJSONGeometryBase):
    """MultiLineString Model"""

    type : typing.Literal[GeoJSONGeometryType.multi_line_string] = GeoJSONGeometryType.multi_line_string
    coordinates : GeoJSONMultiLineStringCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return _lines_wtk_coordinates(coordinates, force_z)

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinate has a Z value."""
        return _lines_has_z(self.coordinates)

# ---

class GeoJSONPolygon(GeoJSONGeometryBase):
    """Polygon Model"""

    type : typing.Literal[GeoJSONGeometryType.polygon] = GeoJSONGeometryType.polygon
    coordinates : GeoJSONPolygonCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return _lines_wtk_coordinates(coordinates, force_z)

    # ---

    @pydantic.field_validator("coordinates")
    def check_closure(cls, coordinates : GeoJSONPolygonCoordinates) -> GeoJSONPolygonCoordinates:
        """Validate that Polygon is closed (first and last coordinate are the same)."""
        if any(ring[-1] != ring[0] for ring in coordinates):
            raise ValueError("All linear rings have the same start and end coordinates")

        return coordinates

    # ---

    @property
    def exterior(self : typing.Self) -> GeoJSONLineRingCoordinates | None:
        """Return the exterior Linear Ring of the polygon."""
        return self.coordinates[0] if self.coordinates else None

    # ---

    @property
    def interiors(
        self : typing.Self
    ) -> collections.abc.Iterator[GeoJSONLineRingCoordinates]:
        """Interiors (Holes) of the polygon."""
        yield from (
            interior for interior in self.coordinates[1:] if len(self.coordinates) > 1
        )

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinates have a Z value."""
        return _lines_has_z(self.coordinates)

    # ---

    @classmethod
    def from_bounds(
        cls,
        xmin : float,
        ymin : float,
        xmax : float,
        ymax : float
    ) -> typing.Self:
        """Create a Polygon geometry from a bounding box."""
        return cls(
            type=GeoJSONGeometryType.polygon,
            coordinates=[
                [
                    [xmin, ymin],
                    [xmax, ymin],
                    [xmax, ymax],
                    [xmin, ymax],
                    [xmin, ymin]
                ]
            ],
        )

# ---

class GeoJSONMultiPolygon(GeoJSONGeometryBase):
    """MultiPolygon Model"""

    type : typing.Literal[GeoJSONGeometryType.multi_polygon] = GeoJSONGeometryType.multi_polygon
    coordinates : GeoJSONMultiPolygonCoordinates

    # ---

    @typing.override
    def __wkt_coordinates__(self : typing.Self, coordinates: typing.Any, force_z: bool) -> str:
        """return WKT coordinates."""
        return _polygons_wkt_coordinates(coordinates, force_z)

    # ---

    @property
    @typing.override
    def has_z(self : typing.Self) -> bool:
        """Checks if any coordinates have a Z value."""
        return any(_lines_has_z(polygon) for polygon in self.coordinates)

    # ---

    @pydantic.field_validator("coordinates")
    def check_closure(cls, coordinates: GeoJSONMultiPolygonCoordinates) -> GeoJSONMultiPolygonCoordinates:
        """Validate that Polygon is closed (first and last coordinate are the same)."""
        if any(ring[-1] != ring[0] for polygon in coordinates for ring in polygon):
            raise ValueError("All linear rings have the same start and end coordinates")
        return coordinates

# ---

type GeoJSONGeometryElement = typing.Annotated[
    (
        GeoJSONPoint |
        GeoJSONMultiPoint |
        GeoJSONLineString |
        GeoJSONMultiLineString |
        GeoJSONPolygon |
        GeoJSONMultiPolygon
    ),
    pydantic.Field(discriminator="type"),
]

# ---

class GeoJSONGeometryCollection(GeoJSONBase):
    """GeometryCollection Model"""

    type : typing.Literal[GeoJSONGeometryType.geometry_collection] = GeoJSONGeometryType.geometry_collection
    geometries : list[GeoJSONGeometryElement]

    # ---

    @typing.override
    def __iter__(self : typing.Self) -> collections.abc.Iterator[GeoJSONGeometryElement]:  # type: ignore [override]
        """iterate over geometries"""
        return iter(self.geometries)

    # ---

    def __len__(self : typing.Self) -> int:
        """return geometries length"""
        return len(self.geometries)

    # ---

    def __getitem__(self : typing.Self, index: int) -> GeoJSONGeometryElement:
        """get geometry at a given index"""
        return self.geometries[index]

    # ---

    @property
    def wkt(self : typing.Self) -> str:
        """Return the Well Known Text representation."""
        # Each geometry will check its own coordinates for Z and include "Z" in the wkt
        # if necessary. Rather than looking at the coordinates for each of the geometries
        # again, we can just get the wkt from each of them and check if there is a Z
        # anywhere in the text.

        # Get the wkt from each of the geometries in the collection
        geometries = (
            f'({", ".join(geom.wkt for geom in self.geometries)})'
            if self.geometries
            else "EMPTY"
        )
        # If any of them contain `Z` add Z to the output wkt
        z = " Z " if "Z" in geometries else " "
        return f"{self.type.upper()}{z}{geometries}"

    # ---

    @pydantic.field_validator("geometries")
    def check_geometries(cls, geometries: list[GeoJSONGeometryElement]) -> list[GeoJSONGeometryElement]:
        """Add warnings for conditions the spec does not explicitly forbid."""
        if len(geometries) == 1:
            warnings.warn(
                "GeometryCollection should not be used for single geometries."
            )
        # if any(geom.type == "GeometryCollection" for geom in geometries):
        #     warnings.warn(
        #         "GeometryCollection should not be used for nested GeometryCollections."
        #     )
        if len({geom.type for geom in geometries}) == 1:
            warnings.warn(
                "GeometryCollection should not be used for homogeneous collections."
            )
        return geometries

# ---

_ = GeoJSONGeometryCollection.model_rebuild()

# ---

type GeoJSONGeometry = typing.Annotated[
    (
        GeoJSONPoint |
        GeoJSONMultiPoint |
        GeoJSONLineString |
        GeoJSONMultiLineString |
        GeoJSONPolygon |
        GeoJSONMultiPolygon |
        GeoJSONGeometryCollection
    ),
    pydantic.Field(discriminator="type"),
]


# ---

def parse_geometry_obj(obj: typing.Any) -> GeoJSONGeometry:
    """
    `obj` is an object that is supposed to represent a GeoJSON geometry. This method returns the
    reads the `"type"` field and returns the correct pydantic Geometry model.
    """
    if "type" not in obj:
        raise ValueError("Missing 'type' field in geometry")
    if obj["type"] == "Point":
        return GeoJSONPoint.model_validate(obj)
    elif obj["type"] == "MultiPoint":
        return GeoJSONMultiPoint.model_validate(obj)
    elif obj["type"] == "LineString":
        return GeoJSONLineString.model_validate(obj)
    elif obj["type"] == "MultiLineString":
        return GeoJSONMultiLineString.model_validate(obj)
    elif obj["type"] == "Polygon":
        return GeoJSONPolygon.model_validate(obj)
    elif obj["type"] == "MultiPolygon":
        return GeoJSONMultiPolygon.model_validate(obj)
    elif obj["type"] == "GeometryCollection":
        return GeoJSONGeometryCollection.model_validate(obj)
    raise ValueError(f"Unknown type: {obj['type']}")

# ---

class GeoJSONFeature[
    GeometryT : GeoJSONGeometry, 
    PropertyT : dict[str, typing.Any] | pydantic.BaseModel
](
    GeoJSONBase
):

    """ Feature Model """

    type : typing.Literal["Feature"]
    geometry : GeometryT | None = pydantic.Field(...)
    properties : PropertyT | None = pydantic.Field(...)
    id : pydantic.StrictInt | pydantic.StrictStr | None = None

    __geojson_exclude_if_none__ : set[str] = {"bbox", "id"}

    # ---

    @pydantic.field_validator("geometry", mode="before")
    def set_geometry(cls, geometry: typing.Any) -> typing.Any:
        """ set geometry from geo interface or input. """
        if hasattr(geometry, "__geo_interface__"):
            return geometry.__geo_interface__
        return geometry

# ---

class GeoJSONFeatureCollection[
    FeatureT : GeoJSONFeature[GeoJSONGeometry, dict[str, typing.Any] | pydantic.BaseModel]
](
    GeoJSONBase
):

    """FeatureCollection Model"""

    type : typing.Literal["FeatureCollection"]
    features : list[FeatureT]
    name : str | None = None

    # ---

    @typing.override
    def __iter__(self : typing.Self) -> collections.abc.Iterator[FeatureT]: # type: ignore [override]
        """iterate over features"""
        return iter(self.features)

    # ---
    
    def __len__(self : typing.Self) -> int:
        """return features length"""
        return len(self.features)

    # ---
    
    def __getitem__(self : typing.Self, index: int) -> FeatureT:
        """get feature at a given index"""
        return self.features[index]

# ---
