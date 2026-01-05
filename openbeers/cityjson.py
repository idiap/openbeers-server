#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import collections
import collections.abc
import enum
import json
from math import ceil, floor
import random
import typing

import einops
import geoalchemy2
import geoalchemy2.functions
import pydantic
import rich
import sqlalchemy
import sqlmodel
import torch
import tqdm
import triangle # type:ignore

from openbeers import attributes, extents
from openbeers import database
from openbeers import geometry
from openbeers import layers
from openbeers import rasters
from openbeers import zones

from openbeers import time_series
from openbeers.models.layer import Layer
from openbeers.models.object import Object
from openbeers.models.object_type import ObjectType
from openbeers.models.simulation import Simulation, SimulationStatus
from openbeers.models.surface import Surface
from openbeers.models.zone import Zone, ZoneType
from openbeers.time_series import TimeSeriesInfo

# ---

# py 3.12 type aliases 
# -> need BasedPyrignt Plugin to be colored correctly (as of end 2024)

# for sqlmodel select
# bug apparently (https://github.com/microsoft/pyright/issues/2708)

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnnecessaryComparison=false
# pyright: reportUnknownMemberType=false
# pyright: reportMissingTypeStubs=false
# pyright: reportAssignmentType=false

# ---

CITYJSON_DEFAULT_METADATA : dict[str, list[int]] = {
    "geographicalExtent": [0, 0, 0, 1, 1, 1]
}
CITYJSON_DEFAULT_TRANSFORM : dict[str, list[int | float]] = {
    "scale": [0.001, 0.001, 0.001],
    "translate": [0, 0, 0]
}
CITYJSON_DEFAULT_EXTENSIONS : dict[str, dict[str, str]] = {}

COLORMAP_TYPE = "PNG"
COLORMAP_URL = "http://localhost:8000/static/colormap.png"

EXTRUDE_HEIGHT : float = 5000.0

# ---

GROUND_LAYERS_NAMES : list[str] = [
    "ground:building",
    "ground:road",
    "ground:vegetation",
    "ground:water",
    "ground:other",
]

# ---

GROUND_LAYERS_NAME_DEFAULT : str = "ground:other"

# ---

@enum.unique
class GeoJSONGeometryType(enum.Enum):

    Point = "Point"
    MultiPoint = "MultiPoint"
    LineString = "LineString"
    MultiLineString = "MultiLineString"
    Polygon = "Polygon"
    MultiPolygon = "MultiPolygon"
    GeometryCollection = "GeometryCollection"

# ---

# TODO: deleted and port to main one

type GeoJSONPointCoordinates = list[float]
type GeoJSONMultiPointCoordinates = list[list[float]]
type GeoJSONLineStringCoordinates = list[list[float]]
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

# TODO: deleted and port to main one

class GeoJSONGeometry(pydantic.BaseModel):

    type : GeoJSONGeometryType
    coordinates : GeoJSONGeometryCoordinates | None = None
    geometries : list[typing.Self] | None = None
    object_id : int | None = None

    # ---

    def get_polygon_coordinates(self) -> GeoJSONPolygonCoordinates:
        if self.type == GeoJSONGeometryType.Polygon:
            if self.coordinates is not None:
                if (isinstance(self.coordinates[0], list) and
                    isinstance(self.coordinates[0][0], list) and
                    isinstance(self.coordinates[0][0][0], float)):
                    return typing.cast(GeoJSONPolygonCoordinates, self.coordinates)
                else:
                    raise RuntimeError("GeoJSON: wrong coordinates array depth")
            else:
                raise RuntimeError("GeoJSON Polygon has no coordinates")
        raise RuntimeError("GeoJSON geometry is not a Polygon")

    # ---

    def get_multi_polygon_coordinates(self) -> GeoJSONMultiPolygonCoordinates:
        if self.type == GeoJSONGeometryType.MultiPolygon:
            if self.coordinates is not None:
                if (isinstance(self.coordinates[0], list) and
                    isinstance(self.coordinates[0][0], list) and
                    isinstance(self.coordinates[0][0][0], list) and
                    isinstance(self.coordinates[0][0][0][0], float)):
                    return typing.cast(GeoJSONMultiPolygonCoordinates, self.coordinates)
                else:
                    raise RuntimeError("GeoJSON: wrong coordinates array depth")
            else:
                raise RuntimeError("GeoJSON MultiPolygon has no coordinates")
        raise RuntimeError("GeoJSON geometry is not a MultiPolygon")

# ---

type CityJSONMultiPointBoundaries = list[int]
type CityJSONMultiLineStringBoundaries = list[list[int]]
type CityJSONMultiSurfaceBoundaries= list[list[list[int]]]
type CityJSONCompositeSurfaceBoundaries = list[list[list[int]]]
type CityJSONSolidBoundaries = list[list[list[list[int]]]]
type CityJSONMultiSolidBoundaries = list[list[list[list[list[int]]]]]
type CityJSONCompositeSolidBoundaries = list[list[list[list[list[int]]]]]

type CityJSONGeometryBoundaries = (
    CityJSONMultiPointBoundaries |
    CityJSONMultiLineStringBoundaries |
    CityJSONMultiSurfaceBoundaries |
    CityJSONCompositeSurfaceBoundaries |
    CityJSONSolidBoundaries |
    CityJSONMultiSolidBoundaries | 
    CityJSONCompositeSolidBoundaries
)

# ---

# for internal purposes

type CityJSONSurfaceBoundaries = list[list[int]]
type CityJSONSurfaceContour = list[int]

# ---

@enum.unique
class CityJSONGeometryObjectType(enum.Enum):

    MultiPoint = "MultiPoint"
    MultiLineString = "MultiLineString"
    MultiSurface ="MultiSurface"
    CompositeSurface = "CompositeSurface"
    Solid = "Solid"
    MultiSolid = "MultiSolid"
    CompositeSolid = "CompositeSolid"
    GeometryInstance = "GeometryInstance"

# ---

@enum.unique
class CityJSONGeometryLevelOfDetail(enum.Enum):

    lod_0 = "0"
    lod_0_0 = "0.0"
    lod_0_1 = "0.1"
    lod_0_2 = "0.2"
    lod_0_3 = "0.3"
    lod_1 = "1"
    lod_1_0 = "1.0"
    lod_1_1 = "1.1"
    lod_1_2 = "1.2"
    lod_1_3 = "1.3"
    lod_2 = "2"
    lod_2_0 = "2.0"
    lod_2_1 = "2.1"
    lod_2_2 = "2.2"
    lod_2_3 = "2.3"
    lod_3 = "3"
    lod_3_0 = "3.0"
    lod_3_1 = "3.1"
    lod_3_2 = "3.2"
    lod_3_3 = "3.3"

# ---

@enum.unique
class CityJSONCityObjectTypeStandard(enum.Enum):

    Building = "Building"
    BuildingPart =  "BuildingPart"
    BuildingRoom = "BuildingRoom"
    BuildingStorey = "BuildingStorey"
    BuildingUnit = "BuildingUnit"
    BuildingInstallation = "BuildingInstallation"
    WaterBody = "WaterBody"
    Road = "Road"
    Railway = "Railway"
    TransportSquare = "TransportSquare"
    TINRelief = "TINRelief"

# ---

# first char must be "+" 

type CityJSONCityObjectTypeExtension = str

type CityJSONCityObjectType = (
    CityJSONCityObjectTypeStandard |
    CityJSONCityObjectTypeExtension
)

# ---

# TODO check with CityGML

@enum.unique
class CityJSONSemanticObjectTypeStandard(enum.Enum):

    RoofSurface = "RoofSurface"
    GroundSurface = "GroundSurface"
    WallSurface = "WallSurface"
    ClosureSurface = "ClosureSurface"
    OuterCeilingSurface = "OuterCeilingSurface"
    OuterFloorSurface ="OuterFloorSurface"
    Window = "Window"
    Door = "Door"
    InteriorWallSurface = "InteriorWallSurface"
    CeilingSurface = "CeilingSurface"
    FloorSurface = "FloorSurface"
    WaterSurface = "WaterSurface"
    WaterGroundSurface = "WaterGroundSurface"
    WaterClosureSurface = "WaterClosureSurface"
    TrafficArea = "TrafficArea"
    AuxiliaryTrafficArea = "AuxiliaryTrafficArea"
    TransportationMarking = "TransportationMarking"
    TransportationHole = "TransportationHole"
    VegetationSurface = "VegetationSurface"

# ---

# first char must be "+" 

type CityJSONSemanticObjectTypeExtension = str

# ---

type CityJSONSemanticObjectType = (
    CityJSONSemanticObjectTypeStandard |
    CityJSONSemanticObjectTypeExtension
)

# ---

class CityJSONSemanticSurface(pydantic.BaseModel):

    type : CityJSONSemanticObjectType

# ---

class CityJSONSemantics(pydantic.BaseModel):

    values : list[int | None]
    surfaces : list[CityJSONSemanticSurface]
    
# ---

type CityJSONMultiSurfaceMaterial = list[int | None]
type CityJSONCompositeSurfaceMaterial = list[int | None]
type CityJSONSolidMaterial = list[list[int | None]]
type CityJSONMultiSolidMaterial = list[list[list[int | None]]]
type CityJSONCompositeSolidMaterials = list[list[list[int | None]]]
type CityJSONBoundariesMaterial = (
    CityJSONMultiSurfaceMaterial |
    CityJSONCompositeSurfaceMaterial |
    CityJSONSolidMaterial |
    CityJSONMultiSolidMaterial | 
    CityJSONCompositeSolidMaterials
)

# ---

class CityJSONGeometryObjectMaterialTheme(pydantic.BaseModel):

    values : CityJSONBoundariesMaterial

# ---

type CityJSONMultiSurfaceTexture= list[list[list[int | None]]]
type CityJSONCompositeSurfaceTexture = list[list[list[int | None]]]
type CityJSONSolidTexture = list[list[list[list[int | None]]]]
type CityJSONMultiSolidTexture = list[list[list[list[list[int | None]]]]]
type CityJSONCompositeSolidTexture = list[list[list[list[list[int | None]]]]]

type CityJSONBoundariesTexture = (
    CityJSONMultiSurfaceTexture |
    CityJSONCompositeSurfaceTexture |
    CityJSONSolidTexture |
    CityJSONMultiSolidTexture | 
    CityJSONCompositeSolidTexture
)

# ---

class CityJSONGeometryObjectTextureTheme(pydantic.BaseModel):

    values : CityJSONBoundariesTexture

# ---

class GeometryObject(pydantic.BaseModel):

    type : CityJSONGeometryObjectType
    lod : CityJSONGeometryLevelOfDetail
    boundaries : CityJSONGeometryBoundaries
    semantics : CityJSONSemantics | None = None
    material : dict[str, CityJSONGeometryObjectMaterialTheme] | None = None
    texture : dict[str, CityJSONGeometryObjectTextureTheme] | None = None
    template : int | None = None
    layer : str | None = pydantic.Field(
        default=None,
        alias="+layer"
    )
    transformation_matrix : list[float] | None = pydantic.Field(
        alias="transformationMatrix",
        default=None
    )


# ---

class CityObject(pydantic.BaseModel):

    type : CityJSONCityObjectType
    geometry : list[GeometryObject]
    attributes : dict[str, typing.Any] | None = None
    time_series : dict[str, TimeSeriesInfo] | None = None
    parents : list[str] | None = None
    children : list[str] | None = None
    object_id : int | None = None
    layer : str | None = pydantic.Field(
        default=None,
        alias="+layer"
    )

# ---

class MaterialObject(pydantic.BaseModel):

    name : str
    ambient_intensity : float | None = pydantic.Field(
        alias="ambientIntensity",
        default=None
    )
    diffuse_color : list[float] | None = pydantic.Field(
        alias="diffuseColor",
        default=None
    )
    emissive_color : list[float] | None = pydantic.Field(
        alias="emissiveColor",
        default=None
    )
    specular_color : list[float] | None = pydantic.Field(
        alias="specularColor",
        default=None
    )
    shininess : float | None = None
    transparency : float | None = None
    is_smooth : bool | None = pydantic.Field(
        alias="isSmooth",
        default=None
    )

# ---

class TextureObject(pydantic.BaseModel):

    type : str = COLORMAP_TYPE
    image : str = COLORMAP_URL

# ---

CITYJSON_DEFAULT_MATERIALS : list[MaterialObject] = []

CITYJSON_DEFAULT_TEXTURE_THEME : str = "jet-texture"

CITYJSON_DEFAULT_TEXTURES : list[TextureObject] = [
    TextureObject()
]

CITYJSON_DEFAULT_VERTICES_TEXTURE : list[list[float]] = [
    [0.0, 0.0],
    [0.0, 1.0],
    [1.0, 0.0],
    [1.0, 1.0],
]

# ---

class AppearanceObject(pydantic.BaseModel):

    materials : list[MaterialObject] = []
    textures : list[TextureObject] = CITYJSON_DEFAULT_TEXTURES
    vertices_texture : list[list[float]] = pydantic.Field(
        alias="vertices-texture",
        default=CITYJSON_DEFAULT_VERTICES_TEXTURE
    )
    default_theme_texture : str = pydantic.Field(
        alias="default-theme-texture",
        default=CITYJSON_DEFAULT_TEXTURE_THEME
    )
    # default_theme_material : str = pydantic.Field(
    #     alias='default-theme-material',
    #     default=CITYJSON_DEFAULT_MATERIALS
    # )

# ---

class GeometryTemplates(pydantic.BaseModel):

    templates : list[GeometryObject]
    vertices_templates : list[list[float]] = pydantic.Field(
        alias="vertices-templates",
        default=[]
    )

# ---

class SimulationInfo(pydantic.BaseModel):

    simulation_id : int
    scenario_id : int
    climate_scenario_id : int
    climate_id : int
    year : int

# ---

class CityFeature(pydantic.BaseModel):

    type : typing.Literal["CityJSONFeature"] = "CityJSONFeature"
    id : str
    city_objects : dict[str, CityObject] = pydantic.Field(
        default={},
        alias="CityObjects"
    )
    vertices : list[list[float]] = []
    appearance : AppearanceObject | None = None
    unit_of_measurement : dict[str, str] | None = pydantic.Field(
        default=None,
        alias="+unitOfMeasurement"
    )

# ---

class CityModel(pydantic.BaseModel):

    type : typing.Literal["CityJSON"] = "CityJSON"
    version : typing.Literal["2.0"] = "2.0"
    city_objects : dict[str, CityObject] = pydantic.Field(
        default={},
        alias="CityObjects"
    )
    vertices : list[list[float]] = []
    metadata : dict[str, typing.Any] = CITYJSON_DEFAULT_METADATA
    transform : dict[str, list[float]] = CITYJSON_DEFAULT_TRANSFORM
    extensions : dict[str, dict[str, str]] = CITYJSON_DEFAULT_EXTENSIONS
    appearance : AppearanceObject | None = None
    geometry_templates : GeometryTemplates | None = pydantic.Field(
        default=None,
        alias="geometry-templates"
    )
    unit_of_measurement : dict[str, str] | None = pydantic.Field(
        default=None,
        alias="+unitOfMeasurement"
    )
    simulations : list[SimulationInfo] | None = pydantic.Field(
        default=None,
        alias="+simulations"
    )
    num_objects : int | None = pydantic.Field(
        default=None,
        alias="+num_objects"
    )
    num_surfaces : int | None = pydantic.Field(
        default=None,
        alias="+num_surfaces"
    )

# ---

def geojson_geometry(
    query_result: typing.Any
) -> GeoJSONGeometry | None:
    if query_result is None:
        return None
    elif isinstance(query_result, str):
        geojson_geometry = GeoJSONGeometry(**json.loads(query_result))
        if geojson_geometry.type == GeoJSONGeometryType.GeometryCollection:
            if geojson_geometry.geometries is not None and len(geojson_geometry.geometries) > 0:
                return geojson_geometry
        if geojson_geometry.coordinates is None:
            return None
        if len(geojson_geometry.coordinates) > 0:
            return geojson_geometry
        return None
    elif isinstance(query_result, sqlalchemy.engine.row.Row):
        if len(query_result) == 2:
            object_id=query_result[0]
            geometry=query_result[1]
            geojson_geometry = GeoJSONGeometry(
                **json.loads(geometry),
                object_id=object_id
            )
            if geojson_geometry.coordinates is None:
                return None
            if len(geojson_geometry.coordinates) > 0:
                return geojson_geometry
            return None
        else:
            raise TypeError(f"Wrong PostGIS GeoJSON length: {len(query_result)}")
    raise TypeError(f"Wrong PostGIS GeoJSON type: {type(query_result)}")

# ---

def geojson_geometries(
    query_results: typing.Any
) -> list[GeoJSONGeometry]:
    if isinstance(query_results, list):
        geojson_geometries : list[GeoJSONGeometry] = []
        for query_result in query_results:
            geometry : str | None = None
            object_id : int | None = None
            if isinstance(query_result, str):
                geometry=query_result
            elif isinstance(query_result, sqlalchemy.engine.row.Row):
                if len(query_result) == 2:
                    object_id=query_result[0]
                    geometry=query_result[1]
                else:
                    raise TypeError(f"Wrong PostGIS GeoJSON length: {len(query_result)}")
            else:
                raise TypeError(f"Wrong PostGIS GeoJSON type: {type(query_result)}")
            if geometry is not None:
                geojson_geometry = GeoJSONGeometry(
                        **json.loads(geometry),
                        object_id=object_id
                    )
                if geojson_geometry.type == GeoJSONGeometryType.GeometryCollection:
                    if geojson_geometry.geometries is not None and len(geojson_geometry.geometries) > 0:
                        geojson_geometries.append(geojson_geometry)
                if geojson_geometry.coordinates is not None and len(geojson_geometry.coordinates) > 0:
                    geojson_geometries.append(geojson_geometry)
        return geojson_geometries
    raise RuntimeError(f"Wrong PostGIS GeoJSON type: {type(query_results)}")

# ---

# TODO merge with yield_layer_geojson_surfaces (?)

def get_layer_geojson_surfaces(
    layer_id : int,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox | None = None,
    collection : bool = False
) -> list[GeoJSONGeometry]:
    if collection:
        if zone_bounding_box is not None:
            with sqlmodel.Session(database.engine) as session:
                return geojson_geometries(
                    query_results=session.exec(
                        sqlmodel.select(
                            Surface.object_id,
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_CollectionHomogenize(
                            geoalchemy2.functions.ST_3DIntersection(
                                geoalchemy2.functions.ST_ForceCollection(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.collection
                                )),
                                geoalchemy2.functions.ST_Extrude(
                                    zone_bounding_box.to_wkt_polygon(),
                                    0,
                                    0,
                                    EXTRUDE_HEIGHT
                                )
                            )))
                        )
                        .where(Surface.layer_id == layer_id)
                        .where(Surface.zone_id == zone_id)
                    ).all()
                )
        else:
            with sqlmodel.Session(database.engine) as session:
                return geojson_geometries(
                        query_results=session.exec(
                        sqlmodel.select(
                            Surface.object_id,
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.collection
                            ))
                        )
                        .where(Surface.layer_id == layer_id)
                        .where(Surface.zone_id == zone_id)
                    ).all()
                )
    else:
        if zone_bounding_box is not None:
            with sqlmodel.Session(database.engine) as session:
                return geojson_geometries(
                    query_results=session.exec(
                        sqlmodel.select(
                            Surface.object_id,
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_CollectionHomogenize(
                            geoalchemy2.functions.ST_3DIntersection(
                                geoalchemy2.functions.ST_ForceCollection(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                )),
                                geoalchemy2.functions.ST_Extrude(
                                    zone_bounding_box.to_wkt_polygon(),
                                    0,
                                    0,
                                    EXTRUDE_HEIGHT
                                )
                            )))
                        )
                        .where(Surface.layer_id == layer_id)
                        .where(Surface.zone_id == zone_id)
                    ).all()
                )
        else:
            with sqlmodel.Session(database.engine) as session:
                return geojson_geometries(
                        query_results=session.exec(
                        sqlmodel.select(
                            Surface.object_id,
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            ))
                        )
                        .where(Surface.layer_id == layer_id)
                        .where(Surface.zone_id == zone_id)
                    ).all()
                )

# ---

async def yield_layer_geojson_surfaces(
    layer_id : int,
    zone_id : int,
    max_num_surfaces : int = 8
)  -> collections.abc.AsyncGenerator[list[GeoJSONGeometry], int]:
    with sqlmodel.Session(database.engine) as session:
        surface_offset : int = 0
        while True:
            geojson_surfaces = typing.cast(
                collections.abc.Sequence[tuple[int, str | None, str | None]],
                session.exec(
                    sqlmodel.select(
                        Surface.object_id,
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.collection
                        ))
                    )
                    .where(Surface.layer_id == layer_id)
                    .where(Surface.zone_id == zone_id)
                    .offset(offset=surface_offset)
                    .limit(limit=max_num_surfaces)
                ).all()
            )
            if len(geojson_surfaces) == 0:
                break
            surfaces : list[GeoJSONGeometry] = []
            for geojson_surface in geojson_surfaces:
                object_id: int = geojson_surface[0]
                multipolygon_geo: str | None = geojson_surface[1]
                multipolygon_surface: GeoJSONGeometry | None = geojson_geometry(
                    query_result=multipolygon_geo
                )
                collection_geojson: str | None = geojson_surface[2]
                collection_surface: GeoJSONGeometry | None = geojson_geometry(
                    query_result=collection_geojson
                )
                if multipolygon_surface is not None:
                    multipolygon_surface.object_id = object_id
                    surfaces.append(multipolygon_surface)
                elif collection_surface is not None:
                    collection_surface.object_id = object_id
                    surfaces.append(collection_surface)
                else:
                    raise RuntimeError(
                        f"Surface has no geometry: object_id={object_id}, layer_id={layer_id}"
                    )
            yield surfaces
            surface_offset += max_num_surfaces

# ---

def get_layer_geojson_surfaces_delaunay(
    layer_id : int,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox | None = None
) -> list[GeoJSONGeometry]:
    if zone_bounding_box is not None:
        with sqlmodel.Session(database.engine) as session:
            return geojson_geometries(
                query_results=session.exec(
                    sqlmodel.select(
                        Surface.object_id,
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_3DIntersection(
                            geoalchemy2.functions.ST_DelaunayTriangles(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            geoalchemy2.functions.ST_Extrude(
                                zone_bounding_box.to_wkt_polygon(),
                                0,
                                0,
                                EXTRUDE_HEIGHT
                            )
                        ))
                    )
                    .where(Surface.layer_id == layer_id)
                    .where(Surface.zone_id == zone_id)
                ).all()
            )
    else:
        with sqlmodel.Session(database.engine) as session:
                return geojson_geometries(
                    query_results=session.exec(
                        sqlmodel.select(
                            Surface.object_id,
                            geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_Intersection(
                            geoalchemy2.functions.ST_DelaunayTriangles(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            ))))
                        )
                        .where(Surface.layer_id == layer_id)
                        .where(Surface.zone_id == zone_id)
                    ).all()
                )

# ---

def get_layer_geojson_surfaces_2d(
    layer_id : int,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox | None = None,
    full_layer: bool = False
) -> list[GeoJSONGeometry]:
    if full_layer:
        with sqlmodel.Session(database.engine) as session:
            return geojson_geometries(
                query_results=session.exec(
                    sqlmodel.select(
                        Surface.object_id,
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )))
                    )
                    .where(Surface.layer_id == layer_id)
                    .where(Surface.zone_id == zone_id)
                ).all()
            )
    elif zone_bounding_box is not None:
        zone_bounding_box = zone_bounding_box.to_coordinate_system(
            coordinate_system=geometry.CoordinateSystem.LV95
        )
        with sqlmodel.Session(database.engine) as session:
            return geojson_geometries(
                query_results=session.exec(
                    sqlmodel.select(
                        Surface.object_id,
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Intersection(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            zone_bounding_box.to_wkt_polygon(),
                        ))
                    )
                    .where(Surface.layer_id == layer_id)
                    .where(Surface.zone_id == zone_id)
                ).all()
            )
    else:
        with sqlmodel.Session(database.engine) as session:
            extent_id = session.exec(
                sqlmodel.select(Zone.extent_id)
                .where(Zone.id == zone_id)
            ).first()
            if extent_id is None:
                raise RuntimeError(f"Zone has no extent: {extent_id}")
            extent_polygon = extents.get_extent_polygon(
                extent_id=extent_id,
                coordinate_system=geometry.CoordinateSystem.LV95
            )
            if extent_polygon is None:
                raise RuntimeError(f"Null extent: {extent_id}")
            polygon_wkt = extent_polygon.wkt
            return geojson_geometries(
                query_results=session.exec(
                    sqlmodel.select(
                        Surface.object_id,
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Intersection(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            polygon_wkt
                        ))
                    )
                    .where(Surface.layer_id == layer_id)
                    .where(Surface.zone_id == zone_id)
                ).all()
            )

# ---

# TODO store layer CRS in DB

def get_layer_geojson_multi_surface_2d(
    layer_id : int,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox
) -> GeoJSONGeometry | None:
    zone_bounding_box = zone_bounding_box.to_coordinate_system(
        coordinate_system=geometry.CoordinateSystem.LV95
    )
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    Surface.object_id,
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Multi(
                    geoalchemy2.functions.ST_Union(
                    geoalchemy2.functions.ST_Intersection(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromEWKB(
                            Surface.data
                        )),
                        zone_bounding_box.to_wkt_polygon(),
                    ))))
                )
                .where(Surface.layer_id == layer_id)
                .where(Surface.zone_id == zone_id)
            ).first()
        )

# ---

def get_bounding_box_geojson_geometry_2d(
    bounding_box : geometry.BoundingBox
) -> GeoJSONGeometry | None:
        with sqlmodel.Session(database.engine) as session:
            return geojson_geometry(
                query_result=session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_Multi(
                        geoalchemy2.functions.ST_Union(
                        geoalchemy2.functions.ST_Force2D(
                            bounding_box.to_wkt_polygon(),
                        ))))
                    )
                ).first()
            )

# ---

def get_geojson_surface_2d_intersection(
    multi_polygon_2d_a : GeoJSONGeometry,
    multi_polygon_2d_b : GeoJSONGeometry,
) -> GeoJSONGeometry | None:
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Multi(
                    geoalchemy2.functions.ST_Union(
                    geoalchemy2.functions.ST_Intersection(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_a.model_dump_json()
                        )),
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_b.model_dump_json()
                        ))
                    ))))
                )
            ).first()
        )

# ---

def get_geojson_surface_2d_difference(
    multi_polygon_2d_a : GeoJSONGeometry,
    multi_polygon_2d_b : GeoJSONGeometry,
) -> GeoJSONGeometry | None:
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Multi(
                    geoalchemy2.functions.ST_Union(
                    geoalchemy2.functions.ST_Difference(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_a.model_dump_json()
                        )),
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_b.model_dump_json()
                        ))
                    ))))
                )
            ).first()
        )

# ---

def get_geojson_surface_2d_union(
    multi_polygon_2d_a : GeoJSONGeometry,
    multi_polygon_2d_b : GeoJSONGeometry,
) -> GeoJSONGeometry | None:
    with sqlmodel.Session(database.engine) as session:
        return geojson_geometry(
            query_result=session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Multi(
                    geoalchemy2.functions.ST_Union(
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_a.model_dump_json()
                        )),
                        geoalchemy2.functions.ST_Force2D(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            multi_polygon_2d_b.model_dump_json()
                        ))
                    )))
                )
            ).first()
        )

# ---

def get_geojson_object_name(geometry : GeoJSONGeometry) -> str | None:
    if geometry.object_id is not None:
        with sqlmodel.Session(database.engine) as session:
            return session.exec(
                sqlmodel.select(Object.name)
                .where(Object.id == geometry.object_id)
            ).first()
    return None

# ---

def get_geojson_object_type(geometry : GeoJSONGeometry) -> CityJSONCityObjectType | None:
    if geometry.object_id is not None:
        with sqlmodel.Session(database.engine) as session:
            object_type_id = session.exec(
                sqlmodel.select(Object.object_type_id)
                .where(Object.id == geometry.object_id)
            ).first()
            if object_type_id is None:
                return None
            object_type_name = session.exec(
                sqlmodel.select(ObjectType.name)
                .where(ObjectType.id == object_type_id)
            ).first()
            if object_type_name in CityJSONCityObjectTypeStandard.__members__:
                return CityJSONCityObjectTypeStandard(object_type_name)
            return object_type_name
    else:
        return None

# ---

def get_geojson_object_parents(geometry : GeoJSONGeometry) -> list[str] | None:
    if geometry.object_id is not None:
        with sqlmodel.Session(database.engine) as session:
            object = session.exec(
                sqlmodel.select(Object)
                .where(Object.id == geometry.object_id)
            ).first()
            if object is None or object.parent is None:
                return None
            return [object.parent.name]
    else:
        return None

# ---

def get_geojson_object_children(geometry : GeoJSONGeometry) -> list[str] | None:
    if geometry.object_id is not None:
        with sqlmodel.Session(database.engine) as session:
            object = session.exec(
                sqlmodel.select(Object)
                .where(Object.id == geometry.object_id)
            ).first()
            if object is None:
                return None
            return [child.name for child in object.children]
    else:
        return None

# ---

def geojson_surface_to_cityjson_surface(
    geojson_surface : GeoJSONGeometry,
    city_model : CityModel | CityFeature,
    geometry_2d_z_coordinate : float = 0.0,
    reverse_vertex_order : bool = True,
    skip_last_vertex : bool = True,
) -> CityJSONMultiSurfaceBoundaries | None:
    vertex_index : int = len(city_model.vertices)
    cityjson_surfaces : CityJSONMultiSurfaceBoundaries = []

    # ---

    def add_vertex(
        vertex: list[float]
    ) -> int:
        nonlocal vertex_index
        nonlocal city_model
        if len(vertex) == 3:
            city_model.vertices.append(vertex)
        elif len(vertex) == 2:
            city_model.vertices.append([vertex[0], vertex[1], geometry_2d_z_coordinate])
        else:
            raise RuntimeError(f"Incorrect vertex dimension: {len(vertex)}")
        vertex_index += 1
        return vertex_index - 1
    
    # ---

    def add_cityjson_surface_contour(
        geojson_polygon_contour : GeoJSONLineStringCoordinates
    ) -> CityJSONSurfaceContour:
        cityjson_contour : CityJSONSurfaceContour = []
        num_contour_vertices : int = len(geojson_polygon_contour)
        for i_vertex, geojson_vertex in enumerate(geojson_polygon_contour):
            if skip_last_vertex and i_vertex == num_contour_vertices - 1:
                break
            cityjson_contour.append(add_vertex(vertex=geojson_vertex))
        if reverse_vertex_order:
            cityjson_contour = list(reversed(cityjson_contour))
        return cityjson_contour
    
    # ---

    def add_geojson_polygon_to_cityjson_surfaces(
        geojson_polygon_coordinates : GeoJSONPolygonCoordinates
    ) -> None:
        nonlocal cityjson_surfaces
        cityjson_surface : CityJSONSurfaceBoundaries = []
        for geojson_polygon_contour in geojson_polygon_coordinates:
            cityjson_surface.append(add_cityjson_surface_contour(geojson_polygon_contour))
        cityjson_surfaces.append(cityjson_surface)
    
    # ---

    def add_geojson_multi_polygon_to_cityjson_surfaces(
        geojson_multi_polygon_coordinates : GeoJSONMultiPolygonCoordinates
    ) -> None:
        for geojson_polygon in geojson_multi_polygon_coordinates:
            cityjson_surface : CityJSONSurfaceBoundaries = []
            for geojson_polygon_contour in geojson_polygon:
                cityjson_surface.append(add_cityjson_surface_contour(geojson_polygon_contour))
            cityjson_surfaces.append(cityjson_surface)
    
    # ---

    if geojson_surface.type == GeoJSONGeometryType.Polygon:
        add_geojson_polygon_to_cityjson_surfaces(
            geojson_polygon_coordinates=geojson_surface.get_polygon_coordinates()
        )
    elif geojson_surface.type == GeoJSONGeometryType.MultiPolygon:
        add_geojson_multi_polygon_to_cityjson_surfaces(
            geojson_multi_polygon_coordinates=geojson_surface.get_multi_polygon_coordinates()
        )
    elif geojson_surface.type == GeoJSONGeometryType.GeometryCollection:
        if geojson_surface.geometries is None:
            raise RuntimeError("GeoJSON GeometryCollection has no geometries")
        for geojson_collection_item in geojson_surface.geometries:
            if geojson_collection_item.type == GeoJSONGeometryType.Polygon:
                add_geojson_polygon_to_cityjson_surfaces(
                    geojson_polygon_coordinates=geojson_collection_item.get_polygon_coordinates()
                )
            elif geojson_collection_item.type == GeoJSONGeometryType.MultiPolygon:
                if geojson_collection_item.coordinates is None:
                    raise RuntimeError("GeoJSON Polygon has no coordinates")
                add_geojson_multi_polygon_to_cityjson_surfaces(
                    geojson_multi_polygon_coordinates=geojson_collection_item.get_multi_polygon_coordinates()
                )
            else:
                msg = "WARNING: Unsupported GeoJSON GeometryCollection item: "
                msg += geojson_collection_item.type.name
                print(msg)
                return None
        else:
            msg = f"Unsupported GeoJSON geometry: {geojson_surface.type}"
    else:
        msg = f"Unsupported GeoJSON boundary geometry: {geojson_surface.type}"
        print(msg)
        return None
    return cityjson_surfaces

# ---

def get_cityjson_surface_semantic_type(
    city_object_type : CityJSONCityObjectType,
    layer_name : str
) -> CityJSONSemanticObjectType:
    if layer_name == "buildings:roof":
        return CityJSONSemanticObjectTypeStandard.RoofSurface
    elif layer_name == "buildings:wall":
        return CityJSONSemanticObjectTypeStandard.WallSurface
    elif layer_name == "buildings:floor":
        return CityJSONSemanticObjectTypeStandard.FloorSurface
    elif layer_name == "ground:building":
        return CityJSONSemanticObjectTypeStandard.RoofSurface
    elif layer_name == "ground:road":
        return CityJSONSemanticObjectTypeStandard.TrafficArea
    elif layer_name == "ground:vegetation":
        return CityJSONSemanticObjectTypeStandard.VegetationSurface
    elif layer_name == "ground:water":
        return CityJSONSemanticObjectTypeStandard.WaterSurface
    elif city_object_type == CityJSONCityObjectTypeStandard.Building:
        return CityJSONSemanticObjectTypeStandard.RoofSurface
    else:
        return CityJSONSemanticObjectTypeStandard.GroundSurface

# ---

def add_surface_to_model[
    ModelType : (CityModel | CityFeature)
](
    geojson_surface : GeoJSONGeometry,
    city_model : ModelType,
    layer_name : str | None = None,
    city_object_type : CityJSONCityObjectType | None = None,
    city_object_name : str | None = None,
    geometry_2d_z_coordinate : float = 0.0,
    reverse_vertex_order : bool = True,
    skip_last_vertex : bool = True,
    lod : CityJSONGeometryLevelOfDetail = CityJSONGeometryLevelOfDetail.lod_2
) -> ModelType:
    if city_object_name is None:
        city_object_name = get_geojson_object_name(geojson_surface)
        if city_object_name is None:
            num_city_objects = len(city_model.city_objects)
            city_object_name = f"object-{num_city_objects}"
    if city_object_type is None:
        city_object_type = get_geojson_object_type(geojson_surface)
        if city_object_type is None:
            city_object_type = f"+type-{city_object_name}"
    cityjson_surfaces : CityJSONMultiSurfaceBoundaries | None = geojson_surface_to_cityjson_surface(
        geojson_surface=geojson_surface,
        city_model=city_model,
        geometry_2d_z_coordinate=geometry_2d_z_coordinate,
        reverse_vertex_order=reverse_vertex_order,
        skip_last_vertex=skip_last_vertex
    )
    if cityjson_surfaces is None:
        return city_model
    semantics: CityJSONSemantics | None = None
    if layer_name is not None:
        semantics= CityJSONSemantics(
            surfaces=[
                CityJSONSemanticSurface(
                    type=get_cityjson_surface_semantic_type(
                        city_object_type=city_object_type,
                        layer_name=layer_name
                    )
                )
            ],
            values=[
                0
                for _ in range(len(cityjson_surfaces))
            ]
        )
    geometry_item = GeometryObject(
        type=CityJSONGeometryObjectType.MultiSurface,
        lod=lod,
        boundaries=cityjson_surfaces,
        semantics=semantics
    )
    geometry_item.layer=layer_name
    if city_object_name in city_model.city_objects:
        city_model.city_objects[city_object_name].geometry.append(geometry_item)
    else:
        city_object = CityObject(
            type=city_object_type,
            geometry=[geometry_item],
            attributes=attributes.get_object_attribute_dict(
                object_id=geojson_surface.object_id
            ),
            time_series=time_series.get_object_time_series_infos(
                object_id=geojson_surface.object_id
            ),
            object_id=geojson_surface.object_id
        )
        city_object.layer=layer_name
        city_model.city_objects[city_object_name] = city_object
    return city_model

# ---

def cityjson_geometry_to_geojson_surface(
    city_model : CityModel,
    cityjson_geometry : GeometryObject,
    add_last_vertex : bool = True,
) -> GeoJSONGeometry:
    geojson_geometry_type : GeoJSONGeometryType
    geojson_geometries: list[GeoJSONGeometry] | None = None

    # ---

    def get_vertex(
        index : int
    ) -> GeoJSONPointCoordinates:
        nonlocal city_model
        return city_model.vertices[index]

    # ---

    def get_contour(
        contour_vertex_indices : CityJSONMultiPointBoundaries
    ) -> GeoJSONLineStringCoordinates:
        contour_coordinates : GeoJSONLineStringCoordinates = []
        for vertex_index in contour_vertex_indices:
            contour_coordinates.append(get_vertex(vertex_index))
        if add_last_vertex:
            contour_coordinates.append(get_vertex(contour_vertex_indices[0]))
        return contour_coordinates

    # ---

    def get_polygon(
        polygon_contour_vertex_indices : CityJSONMultiLineStringBoundaries
    ) -> GeoJSONPolygonCoordinates:
        polygon_coordinates : GeoJSONPolygonCoordinates = []
        for polygon_contour in polygon_contour_vertex_indices:
            polygon_coordinates.append(get_contour(polygon_contour))
        return polygon_coordinates

    # ---

    def get_multi_polygon(
        multi_polygon_vertex_indices : CityJSONMultiSurfaceBoundaries
    ) -> GeoJSONMultiPolygonCoordinates:
        multi_polygon_coordinates : GeoJSONMultiPolygonCoordinates = []
        for polygon in multi_polygon_vertex_indices:
            multi_polygon_coordinates.append(get_polygon(polygon))
        return multi_polygon_coordinates

    # ---

    if (cityjson_geometry.type == CityJSONGeometryObjectType.CompositeSurface or
        cityjson_geometry.type == CityJSONGeometryObjectType.MultiSurface
    ):
        geojson_geometry_type = GeoJSONGeometryType.MultiPolygon
        if (isinstance(cityjson_geometry.boundaries[0], list) and 
            isinstance(cityjson_geometry.boundaries[0][0], list) and 
            isinstance(cityjson_geometry.boundaries[0][0][0], int)
        ):
            geojson_coordinates : GeoJSONMultiPolygonCoordinates = get_multi_polygon(
                multi_polygon_vertex_indices=typing.cast(
                    CityJSONMultiSurfaceBoundaries,
                    cityjson_geometry.boundaries)
            )
        else:
            raise TypeError("CitySON boundaries do not conform to type.")
    else:
        raise TypeError(f"Unsupported geometry type: {cityjson_geometry.type.name}")
    return GeoJSONGeometry(
        type=geojson_geometry_type,
        coordinates=geojson_coordinates,
        geometries=geojson_geometries
    )

# ---

def get_geojson_wkt_representation(
    geojson_geometry : GeoJSONGeometry
) -> str:
    if geojson_geometry.type == GeoJSONGeometryType.MultiPolygon:
        multi_polygon : str = "MULTIPOLYGON Z ( "
        if geojson_geometry.coordinates is None:
            raise TypeError
        multi_polygon_coordinates = typing.cast(
            GeoJSONMultiPolygonCoordinates,
            geojson_geometry.coordinates
        )
        for polygon in multi_polygon_coordinates:
            multi_polygon += "("
            for polygon_contour in polygon:
                multi_polygon += "("
                for vertex in polygon_contour:
                    multi_polygon += f"{vertex[0]:.5f} {vertex[1]:.5f} {vertex[2]:.5f}, "
                multi_polygon = multi_polygon[:-2]
                multi_polygon += "), "
            multi_polygon = multi_polygon[:-2]
            multi_polygon += "), "
        multi_polygon = multi_polygon[:-2]
        multi_polygon += ")"
        return multi_polygon
    else:
        raise TypeError(f"Unsupported geometry type: {geojson_geometry.type.name}")

# ---

def build_cityjson_city_objects(
    city_model : CityModel,
    layer_name : str,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox | None = None,
    city_object_type : CityJSONCityObjectType | None = None,
    collection : bool = False
) -> CityModel:
    layer_id = layers.get_layer_id(layer_name=layer_name)
    if layer_id is None:
        return city_model
    geojson_surfaces = get_layer_geojson_surfaces(
        layer_id=layer_id,
        zone_id=zone_id,
        zone_bounding_box=zone_bounding_box,
        collection=collection
    )
    for geojson_surface in geojson_surfaces:
        city_model = add_surface_to_model(
            geojson_surface=geojson_surface,
            city_model=city_model,
            city_object_type=city_object_type,
            layer_name=layer_name,
            reverse_vertex_order=True,
            skip_last_vertex=False,
        )
    zone_layer_objects_ids = [
        geojson_surface.object_id
        for geojson_surface in geojson_surfaces
        if geojson_surface.object_id is not None
    ]
    unit_of_measurement_dict = attributes.get_objects_attributes_units_pretty(
        objects_ids=zone_layer_objects_ids
    )
    if city_model.unit_of_measurement is None:
        city_model.unit_of_measurement = unit_of_measurement_dict
    else:
        city_model.unit_of_measurement |= unit_of_measurement_dict
    return city_model

# ---

# async generator -> yield CityFeature stream

async def yield_cityjson_city_features(
    zone_id : int,
    layer_id : int,
    max_object_per_feature : int = 8
)  -> collections.abc.AsyncGenerator[CityFeature, int]:
    num_city_features : int = 0
    layer_name = layers.get_layer_name(layer_id=layer_id)

    
    async for geojson_surfaces in yield_layer_geojson_surfaces(
        layer_id=layer_id,
        zone_id=zone_id,
        max_num_surfaces=max_object_per_feature
    ):
        city_feature_id = f"feature:{zone_id}:{layer_id}:{num_city_features}"
        city_feature = CityFeature(
            id=city_feature_id
        )

        for geojson_surface in geojson_surfaces:
            city_feature = add_surface_to_model(
                geojson_surface=geojson_surface,
                city_model=city_feature,
                layer_name=layer_name,
                reverse_vertex_order=True,
                skip_last_vertex=False,
            )

        yield city_feature
        num_city_features += 1



    # zone_layer_objects_ids = [
    #     geojson_surface.object_id
    #     for geojson_surface in geojson_surfaces
    #     if geojson_surface.object_id is not None
    # ]
    # unit_of_measurement_dict = attributes.get_objects_attributes_units_pretty(
    #     objects_ids=zone_layer_objects_ids
    # )
    # if city_model.unit_of_measurement is None:
    #     city_model.unit_of_measurement = unit_of_measurement_dict
    # else:
    #     city_model.unit_of_measurement |= unit_of_measurement_dict
    # return city_model

# ---

def build_cityjson_tlm_2d_surfaces(
    city_model : CityModel,
    layer_name : str,
    zone_id : int,
    zone_bounding_box : geometry.BoundingBox | None = None,
    city_object_type : CityJSONCityObjectType | None = None,
    geometry_2d_z_coordinate : float = 0.0
) -> CityModel:
    if zone_bounding_box is not None:
        zone_bounding_box = zone_bounding_box.to_coordinate_system(coordinate_system=geometry.CoordinateSystem.LV95)
    layer_id = layers.get_layer_id(layer_name=layer_name)
    if layer_id is None:
        raise RuntimeError(f"Cannot find layer: {layer_name}")
    geojson_surfaces_2d = get_layer_geojson_surfaces_2d(
        layer_id=layer_id,
        zone_id=zone_id,
        zone_bounding_box=zone_bounding_box,
        full_layer=True
    )
    for geojson_surface_2d in geojson_surfaces_2d:
        city_model = add_surface_to_model(
            geojson_surface=geojson_surface_2d,
            city_model=city_model,
            city_object_type=city_object_type,
            layer_name=layer_name,
            geometry_2d_z_coordinate=geometry_2d_z_coordinate,
            reverse_vertex_order=True,
            skip_last_vertex=False
        )
    return city_model

# ---

def build_cityjson_tlm_3d_surfaces(
    city_model : CityModel,
    layer_name : str,
    zone_id : int,
    city_object_type : CityJSONCityObjectType | None = None,
) -> CityModel:
    zone_bounding_box : geometry.BoundingBox | None = None
    if zone_id is not None:
        zone_bounding_box = zones.get_zone_bounding_box(
            zone_id=zone_id,
            coordinate_system=geometry.CoordinateSystem.LV95
        )
    layer_id = layers.get_layer_id(layer_name=layer_name)
    if layer_id is None:
        raise RuntimeError(f"Cannot find layer: {layer_name}")
    geojson_triangulated_surfaces = get_layer_geojson_surfaces_delaunay(
        layer_id=layer_id,
        zone_id=zone_id,
        zone_bounding_box=zone_bounding_box
    )
    for geojson_triangulated_surface in geojson_triangulated_surfaces:
        city_model = add_surface_to_model(
            geojson_surface=geojson_triangulated_surface,
            city_model=city_model,
            city_object_type=city_object_type,
            layer_name=layer_name,
            reverse_vertex_order=False,
            skip_last_vertex=False
        )
    return city_model

# ---

class TINReliefGeometry(pydantic.BaseModel):

    tin_relief : GeometryObject
    tin_model_box : GeometryObject | None

# ---

def build_cityjson_tin_relief_geometry(
    city_model : CityModel,
    zone_id : int,
    relief_layer_name : str = "swissalti3d_2m0",
    model_box : bool = True,
    lod : CityJSONGeometryLevelOfDetail = CityJSONGeometryLevelOfDetail.lod_2,
) -> TINReliefGeometry:
    tin_relief_triangles : torch.Tensor
    tin_model_box_triangles : torch.Tensor | None = None
    relief_layer_id = layers.get_layer_id(layer_name=relief_layer_name)
    if relief_layer_id is None:
        raise RuntimeError(f"Cannot find layer: {relief_layer_name}")
    raster_data = rasters.load_zone_raster_layer(
        zone_id=zone_id,
        layer_id=relief_layer_id
    )
    vertex_index_start : int = len(city_model.vertices)
    num_triangles_x : int = raster_data.size_x - 1
    num_triangles_y : int = raster_data.size_y - 1
    pos_x = torch.arange(
        start=raster_data.pos_x,
        end=raster_data.pos_x + raster_data.scale_x * raster_data.size_x,
        step=raster_data.scale_x,
        dtype=torch.float64
    )
    pos_y = torch.arange(
        start=raster_data.pos_y,
        end=raster_data.pos_y + raster_data.scale_y * raster_data.size_y,
        step=raster_data.scale_y,
        dtype=torch.float64
    )
    pos_z = raster_data.data[0,:,:]
    pos_z_min = torch.min(pos_z)
    num_vertices_relief : int = 0
    base_start_x : torch.Tensor | None = None
    base_end_x : torch.Tensor | None = None
    base_start_y : torch.Tensor | None = None
    base_end_y : torch.Tensor | None = None
    if model_box:
        height = pos_z_min - 30.0
        num_vertices_relief = raster_data.size_x * raster_data.size_y
        start_x = raster_data.pos_x
        end_x = raster_data.pos_x + raster_data.scale_x * num_triangles_x
        start_y = raster_data.pos_y
        end_y = raster_data.pos_y + raster_data.scale_y * num_triangles_y
        base_start_y_y = pos_y.clone()
        base_start_y_x = torch.ones_like(base_start_y_y) * start_x
        base_start_y_z = torch.ones_like(base_start_y_y) * height
        base_end_y_y = pos_y.clone()
        base_end_y_x = torch.ones_like(base_end_y_y) * end_x
        base_end_y_z = torch.ones_like(base_end_y_y) * height
        base_start_x_x = pos_x.clone()
        base_start_x_y = torch.ones_like(base_start_x_x) * start_y
        base_start_x_z = torch.ones_like(base_start_x_x) * height
        base_end_x_x = pos_x.clone()
        base_end_x_y = torch.ones_like(base_end_x_x) * end_y
        base_end_x_z = torch.ones_like(base_end_x_x) * height
        base_start_y = torch.stack(
            (base_start_y_x, base_start_y_y, base_start_y_z), 
            dim=0
        ).T
        base_end_y = torch.stack(
            (base_end_y_x, base_end_y_y, base_end_y_z), 
            dim=0
        ).T
        base_start_x = torch.stack(
            (base_start_x_x, base_start_x_y, base_start_x_z), 
            dim=0
        ).T
        base_end_x = torch.stack(
            (base_end_x_x, base_end_x_y, base_end_x_z), 
            dim=0
        ).T
    pos_x  = einops.repeat(pos_x, 'x -> y x', y=raster_data.size_y)
    pos_y = einops.repeat(pos_y, 'y -> y x', x=raster_data.size_x)
    pos_xyz = torch.stack((pos_x, pos_y, pos_z), dim=0)
    pos_xyz = pos_xyz.flatten(start_dim=1, end_dim=2).T
    if model_box:
        if (base_start_x is None or
            base_end_x is None or
            base_start_y is None or
            base_end_y is None
        ):
            raise RuntimeError
        pos_xyz = torch.cat(
            (
                pos_xyz,
                base_start_x,
                base_end_x,
                base_start_y,
                base_end_y,
            ),
            dim=0
        )
    vertices = pos_xyz.tolist()
    city_model.vertices += vertices
    triangles_up_v0 = torch.arange(
        start=0,
        end=num_triangles_x,
        step=1,
        dtype=torch.int
    )
    triangles_up_v0 = einops.repeat(triangles_up_v0, 'x -> y x', y=num_triangles_y)
    stripes_offsets = torch.arange(
        start=0,
        end=num_triangles_y*raster_data.size_x,
        step=raster_data.size_x,
        dtype=torch.int
    )
    stripes_offsets = einops.repeat(stripes_offsets, 'y -> y x', x=num_triangles_x)
    triangles_up_v0 = triangles_up_v0 + stripes_offsets
    triangle_up_v1 = triangles_up_v0.clone() + raster_data.size_x
    triangle_up_v2 = triangles_up_v0.clone() + 1
    triangle_down_v0 = triangles_up_v0.clone() + 1
    triangle_down_v1 = triangles_up_v0.clone() + raster_data.size_x 
    triangle_down_v2 = triangles_up_v0.clone() + raster_data.size_x + 1
    triangles_up = torch.stack(
        [
            triangles_up_v0, 
            triangle_up_v1, 
            triangle_up_v2
        ], 
        dim=2
    )
    triangles_down = torch.stack(
        [
            triangle_down_v0, 
            triangle_down_v1, 
            triangle_down_v2
        ], 
        dim=2
    )
    triangles_up = triangles_up.flatten(start_dim=0, end_dim=1)
    triangles_down = triangles_down.flatten(start_dim=0, end_dim=1)
    tin_relief_triangles = torch.stack([triangles_up, triangles_down])
    tin_relief_triangles = tin_relief_triangles.flatten(start_dim=0, end_dim=1)
    if model_box:
        vertices_start_x_relief = torch.arange(
            start=0,
            end=num_triangles_x,
            step=1,
            dtype=torch.int
        )
        vertices_start_x_base = torch.arange(
            start=0,
            end=num_triangles_x,
            step=1,
            dtype=torch.int
        ) + num_vertices_relief
        vertices_end_x_relief = (
            vertices_start_x_relief 
            + raster_data.size_x * (raster_data.size_y - 1)
        )
        vertices_end_x_base = vertices_start_x_base + num_triangles_x + 1
        vertices_start_y_relief = torch.arange(
            start=0,
            end=num_triangles_y*raster_data.size_x,
            step=raster_data.size_x,
            dtype=torch.int
        )
        vertices_start_y_base = torch.arange(
            start=0,
            end=num_triangles_y,
            step=1,
            dtype=torch.int
        ) + num_vertices_relief + 2 * raster_data.size_x
        vertices_end_y_relief = vertices_start_y_relief + num_triangles_x
        vertices_end_y_base = vertices_start_y_base + raster_data.size_y
        triangles_start_x_v0_u = vertices_start_x_relief
        triangles_start_x_v1_u = vertices_start_x_relief + 1
        triangles_start_x_v2_u = vertices_start_x_base
        triangles_start_x_v0_d = vertices_start_x_relief + 1
        triangles_start_x_v1_d = vertices_start_x_base + 1
        triangles_start_x_v2_d = vertices_start_x_base
        triangles_end_x_v0_u = vertices_end_x_relief + 1
        triangles_end_x_v1_u = vertices_end_x_relief
        triangles_end_x_v2_u = vertices_end_x_base
        triangles_end_x_v0_d = vertices_end_x_relief + 1
        triangles_end_x_v1_d = vertices_end_x_base
        triangles_end_x_v2_d = vertices_end_x_base + 1
        triangles_start_y_v0_u = vertices_start_y_relief + raster_data.size_x
        triangles_start_y_v1_u = vertices_start_y_relief
        triangles_start_y_v2_u = vertices_start_y_base
        triangles_start_y_v0_d = vertices_start_y_relief + raster_data.size_x
        triangles_start_y_v1_d = vertices_start_y_base
        triangles_start_y_v2_d = vertices_start_y_base + 1
        triangles_end_y_v0_u = vertices_end_y_relief
        triangles_end_y_v1_u = vertices_end_y_relief + raster_data.size_x
        triangles_end_y_v2_u = vertices_end_y_base
        triangles_end_y_v0_d = vertices_end_y_relief + raster_data.size_x
        triangles_end_y_v1_d = vertices_end_y_base + 1
        triangles_end_y_v2_d = vertices_end_y_base
        triangles_base_v0_u = vertices_start_x_base
        triangles_base_v1_u = vertices_start_x_base + 1
        triangles_base_v2_u = vertices_end_x_base
        triangles_base_v0_d = vertices_start_x_base + 1
        triangles_base_v1_d = vertices_end_x_base + 1
        triangles_base_v2_d = vertices_end_x_base
        triangles_start_x_u = torch.stack(
            (
                triangles_start_x_v0_u,
                triangles_start_x_v1_u,
                triangles_start_x_v2_u
            )
        ).T
        triangles_start_x_d = torch.stack(
            (
                triangles_start_x_v0_d,
                triangles_start_x_v1_d,
                triangles_start_x_v2_d
            )
        ).T
        triangles_end_x_u = torch.stack(
            (
                triangles_end_x_v0_u,
                triangles_end_x_v1_u,
                triangles_end_x_v2_u
            )
        ).T
        triangles_end_x_d = torch.stack(
            (
                triangles_end_x_v0_d,
                triangles_end_x_v1_d,
                triangles_end_x_v2_d
            )
        ).T
        triangles_start_y_u = torch.stack(
            (
                triangles_start_y_v0_u,
                triangles_start_y_v1_u,
                triangles_start_y_v2_u
            )
        ).T
        triangles_start_y_d = torch.stack(
            (
                triangles_start_y_v0_d,
                triangles_start_y_v1_d,
                triangles_start_y_v2_d
            )
        ).T
        triangles_end_y_u = torch.stack(
            (
                triangles_end_y_v0_u,
                triangles_end_y_v1_u,
                triangles_end_y_v2_u
            )
        ).T
        triangles_end_y_d = torch.stack(
            (
                triangles_end_y_v0_d,
                triangles_end_y_v1_d,
                triangles_end_y_v2_d
            )
        ).T
        triangles_base_u = torch.stack(
            (
                triangles_base_v0_u,
                triangles_base_v1_u,
                triangles_base_v2_u
            )
        ).T
        triangles_base_d = torch.stack(
            (
                triangles_base_v0_d,
                triangles_base_v1_d,
                triangles_base_v2_d
            )
        ).T
        tin_model_box_triangles = torch.cat(
            (
                triangles_start_x_u,
                triangles_start_x_d,
                triangles_end_x_u,
                triangles_end_x_d,
                triangles_start_y_u,
                triangles_start_y_d,
                triangles_end_y_u,
                triangles_end_y_d,
                triangles_base_u,
                triangles_base_d
            )
        )
    tin_relief_triangles = tin_relief_triangles.unsqueeze(1)
    tin_relief_triangles += vertex_index_start
    boundaries : CityJSONMultiSurfaceBoundaries = tin_relief_triangles.tolist()
    tin_relief = GeometryObject(
        type=CityJSONGeometryObjectType.CompositeSurface,
        lod=lod,
        boundaries=boundaries
    )
    tin_model_box : GeometryObject | None = None
    if model_box and tin_model_box_triangles is not None:
        tin_model_box_triangles = tin_model_box_triangles.unsqueeze(1)
        tin_model_box_triangles += vertex_index_start
        model_boundaries : CityJSONMultiSurfaceBoundaries = tin_model_box_triangles.tolist()
        tin_model_box = GeometryObject(
            type=CityJSONGeometryObjectType.CompositeSurface,
            lod=lod,
            boundaries=model_boundaries
        )
    return TINReliefGeometry(
        tin_relief=tin_relief,
        tin_model_box=tin_model_box
    )

# ---

def build_cityjson_tin_relief(
    city_model : CityModel,
    zone_id : int,
    relief_layer_name : str = "swissalti3d_2m0",
    model_box : bool = True
) -> CityModel:
    tin_relief_geometry = build_cityjson_tin_relief_geometry(
        city_model=city_model,
        zone_id=zone_id,
        relief_layer_name=relief_layer_name,
        model_box=model_box
    )
    geometry_items : list[GeometryObject] = [tin_relief_geometry.tin_relief]
    if tin_relief_geometry.tin_model_box is not None:
        geometry_items.append(tin_relief_geometry.tin_model_box)
    tin_relief_city_object = CityObject(
        type=CityJSONCityObjectTypeStandard.TINRelief,
        geometry=geometry_items,
    )
    city_model.city_objects["relief"] = tin_relief_city_object
    return city_model

# ---

def build_cityjson_tlm_relief(
    city_model : CityModel,
    zone_id : int,
    layers_names : list[str] | None = None,
    relief_layer_name : str = "swissalti3d_2m0",
    model_box : bool = True
) -> CityModel:
    rich.print("-> build_cityjson_tin_relief_geometry")
    tin_relief_geometry = build_cityjson_tin_relief_geometry(
        city_model=city_model,
        zone_id=zone_id,
        relief_layer_name=relief_layer_name,
        model_box=model_box
    )
    zone_bounding_box : geometry.BoundingBox | None = None
    if zone_id is not None:
        zone_bounding_box = zones.get_zone_bounding_box(
            zone_id=zone_id,
            coordinate_system=geometry.CoordinateSystem.LV95
        )
    if layers_names is None:
        layers_names = []
    layers_ids = [
        layers.get_layer_id(layer_name=layer_name) for layer_name in layers_names
    ]
    rich.print("-> cityjson_geometry_to_geojson_surface")
    geojson_tin_relief = cityjson_geometry_to_geojson_surface(
        city_model=city_model,
        cityjson_geometry=tin_relief_geometry.tin_relief,
        add_last_vertex=True
    )
    for layer_id, layer_name in zip(layers_ids, layers_names):
        with sqlmodel.Session(database.engine) as session:
            rich.print(f"-> compute layer surfaces: {layer_name} (id={layer_id})")
            layer_surfaces = geojson_geometries(
                session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                        geoalchemy2.functions.ST_CollectionHomogenize(
                        geoalchemy2.functions.ST_3DIntersection(
                            geoalchemy2.functions.ST_ForceCollection(
                            geoalchemy2.functions.ST_GeomFromGeoJSON(
                                geojson_tin_relief.model_dump_json()
                            )),
                            geoalchemy2.functions.ST_Extrude(
                                geoalchemy2.functions.ST_Intersection(
                                    geoalchemy2.functions.ST_Force2D(
                                    geoalchemy2.functions.ST_GeomFromEWKB(
                                        Surface.data
                                    )),
                                    zone_bounding_box.to_wkt_polygon(),
                                ),
                                0,
                                0,
                                EXTRUDE_HEIGHT
                            )
                        )))
                    ).where(Surface.layer_id == layer_id)
                ).all()
            )
            layer_surface_id : int = 0
            for layer_surface in layer_surfaces:
                layer_name = layer_name
                city_object_type = f"+layer-type:{layer_name}"
                city_object_name = f"{layer_name}-{layer_surface_id}"
                rich.print(f"-> geojson_surface_to_cityjson_object: {city_object_name}")
                city_model = add_surface_to_model(
                    geojson_surface=layer_surface,
                    city_model=city_model,
                    city_object_type=city_object_type,
                    city_object_name=city_object_name,
                    layer_name=layer_name,
                    reverse_vertex_order = False
                )
                layer_surface_id += 1
    with sqlmodel.Session(database.engine) as session:
        rich.print("-> compute relief remainder surfaces")
        tin_relief_remaining_surfaces = geojson_geometries(
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_CollectionHomogenize(
                    geoalchemy2.functions.ST_3DIntersection(
                        geoalchemy2.functions.ST_ForceCollection(
                        geoalchemy2.functions.ST_GeomFromGeoJSON(
                            geojson_tin_relief.model_dump_json()
                        )),
                        geoalchemy2.functions.ST_Extrude(
                            geoalchemy2.functions.ST_Difference(
                                zone_bounding_box.to_wkt_polygon(),
                                geoalchemy2.functions.ST_Union(
                                geoalchemy2.functions.ST_Force2D(
                                geoalchemy2.functions.ST_GeomFromEWKB(
                                    Surface.data
                                ))),
                            ),
                            0,
                            0,
                            EXTRUDE_HEIGHT
                        )
                    )))
                ).where(sqlmodel.col(Surface.layer_id).in_(layers_ids))
            ).all()
        )
        relief_id : int = 0
        for tin_relief_remaining_surface in tin_relief_remaining_surfaces:
            city_object_name = f"relief-{relief_id}"
            rich.print(f"-> geojson_surface_to_cityjson_object: {city_object_name}")
            city_model = add_surface_to_model(
                geojson_surface=tin_relief_remaining_surface,
                city_model=city_model,
                city_object_type=CityJSONCityObjectTypeStandard.TINRelief,
                city_object_name=city_object_name,
                layer_name=GROUND_LAYERS_NAME_DEFAULT,
                reverse_vertex_order = False
            )
            relief_id += 1
    if tin_relief_geometry.tin_model_box is not None:
        geometry_items : list[GeometryObject] = [tin_relief_geometry.tin_model_box]
        tin_relief_city_object = CityObject(
            type=CityJSONCityObjectTypeStandard.TINRelief,
            geometry=geometry_items,
        )
        city_model.city_objects["relief-model-box"] = tin_relief_city_object
    return city_model

# ---

def build_cityjson_tlm_relief_delaunay(
    city_model : CityModel,
    zone_id : int,
    layers_names : list[str] | None = None,
    relief_layer_name : str = "swissalti3d_2m0",
    #model_box : bool = True,
    lod: CityJSONGeometryLevelOfDetail = CityJSONGeometryLevelOfDetail.lod_2,
    delaunay_quality_triangles : bool = False,
    conforming_delaunay : bool = False,
    delaunay_algorithm_verbose : bool = False,
    triangle_area_max : float | None = None,
    z_offset_min : float = .0,
    z_offset_max : float = .0,
    cut_to_bounding_box: bool = False
) -> CityModel:
    print("-> Building relief")
    zone_bounding_box : geometry.BoundingBox | None = None
    objects_ids : list[int] = []
    if zone_id is not None and cut_to_bounding_box:
        zone_bounding_box = zones.get_zone_bounding_box(
            zone_id=zone_id,
            coordinate_system=geometry.CoordinateSystem.LV95
        )
    if layers_names is None:
        layers_names = []
    layers_ids = [
        layers.get_layer_id(layer_name=layer_name) for layer_name in layers_names
    ]
    relief_layer_id = layers.get_layer_id(layer_name=relief_layer_name)
    if relief_layer_id is None:
        raise RuntimeError(f"Cannot find layer: {relief_layer_name}")
    print("-> Loading raster data")
    raster_data = rasters.load_zone_raster_layer(
        zone_id=zone_id,
        layer_id=relief_layer_id
    )
    print("... raster data loaded")

    # ---

    def get_height(
        coord : torch.Tensor,
        z_offset : float = 0.0
    ) -> float:
        """ Perform bi-linear interpolation of height. """
        coord_x: float = float(coord[0])
        coord_y: float = float(coord[1])
        index_x : float = (coord_x - raster_data.pos_x) / raster_data.scale_x
        index_y : float = (coord_y - raster_data.pos_y) / raster_data.scale_y
        i_x_0 : int = floor(index_x)
        i_x_1 : int = ceil(index_x)
        i_y_0 : int = floor(index_y)
        i_y_1 : int = ceil(index_y)
        i_x_0 = max(i_x_0, 0)
        i_x_1 = max(i_x_1, 0) 
        i_y_0 = max(i_y_0, 0) 
        i_y_1 = max(i_y_1, 0) 
        i_x_0 = min(i_x_0, raster_data.size_x - 1)
        i_x_1 = min(i_x_1, raster_data.size_x - 1) 
        i_y_0 = min(i_y_0, raster_data.size_y - 1) 
        i_y_1 = min(i_y_1, raster_data.size_y - 1)
        coord_x_0: float = i_x_0 * raster_data.scale_x + raster_data.pos_x
        coord_y_0: float = i_y_0 * raster_data.scale_y + raster_data.pos_y
        lambda_x = (coord_x - coord_x_0) / raster_data.scale_x
        lambda_y = (coord_y - coord_y_0) / raster_data.scale_y
        height = (
            raster_data.data[0, i_y_0, i_x_0] * (1 - lambda_y) * (1 - lambda_x) +
            raster_data.data[0, i_y_1, i_x_0] * lambda_y * (1 - lambda_x) +
            raster_data.data[0, i_y_0, i_x_1] * (1 - lambda_y) * lambda_x +
            raster_data.data[0, i_y_1, i_x_1] * lambda_y * lambda_x
        )
        return float(height) + z_offset

    # ---

    def triangulate_cityjson_surface(
        cityjson_multi_surface : CityJSONMultiSurfaceBoundaries,
        city_model : CityModel,
        z_offset : float = 0.0
    ) -> CityJSONMultiSurfaceBoundaries:
        nonlocal delaunay_quality_triangles
        nonlocal conforming_delaunay
        nonlocal delaunay_algorithm_verbose
        nonlocal triangle_area_max
        cityjson_to_triangle_vertex_indices : dict[int, int] = {}
        triangle_to_cityjson_vertex_indices : dict[int, int] = {}
        input_vertices : list[list[float]] = []
        input_vertex_markers : list[list[int]] = []
        input_vertex_heights : list[list[float]] = []
        input_border_segments : list[list[int]] = []
        input_segments_markers: list[list[int]] = []
        for cityjson_surface in cityjson_multi_surface:
            surface_outer_boundary : CityJSONMultiPointBoundaries
            surface_outer_boundary = cityjson_surface[0].copy()
            surface_outer_boundary.append(surface_outer_boundary[0])
            previous_triangle_vertex_index : int | None = None
            for city_model_vertex_index in surface_outer_boundary:
                triangle_vertex_index : int
                if city_model_vertex_index in cityjson_to_triangle_vertex_indices:
                    triangle_vertex_index = cityjson_to_triangle_vertex_indices[city_model_vertex_index]
                else:
                    triangle_vertex_index = len(input_vertices)
                    cityjson_to_triangle_vertex_indices[city_model_vertex_index] = triangle_vertex_index
                    triangle_to_cityjson_vertex_indices[triangle_vertex_index] = city_model_vertex_index
                    vertex_3d = city_model.vertices[city_model_vertex_index]
                    input_vertices.append(vertex_3d[0:2])
                    input_vertex_heights.append([vertex_3d[2]])
                    vertex_marker =[triangle_vertex_index + 1]
                    input_vertex_markers.append(vertex_marker)
                if previous_triangle_vertex_index is not None:
                    border_segment : list[int] = [previous_triangle_vertex_index, triangle_vertex_index]
                    segment_marker = [- len(input_border_segments)]
                    input_segments_markers.append(segment_marker)
                    input_border_segments.append(border_segment)
                previous_triangle_vertex_index = triangle_vertex_index
        for city_model_vertex_index in cityjson_to_triangle_vertex_indices.keys():
            cityjson_vertex = city_model.vertices[city_model_vertex_index]
            vertex_height = get_height(
                coord=torch.tensor(cityjson_vertex[0:2]),
                z_offset=z_offset
            )
            city_model.vertices[city_model_vertex_index][2] = vertex_height
        triangle_input = {
            "vertices": input_vertices,
            "segments": input_border_segments,
            #"vertex_attributes": vertex_attributes,
            "vertex_markers" : input_vertex_markers,
            "segment_markers": input_segments_markers
            #"holes": holes
        }
        triangle_area_max = 3.0
        triangle_options : str = "p"
        if delaunay_quality_triangles:
            triangle_options += "q"
        if conforming_delaunay:
            triangle_options += "D"
        if delaunay_algorithm_verbose:
            triangle_options += "V"
        if triangle_area_max is not None:
            triangle_options += f"a{triangle_area_max}"
        print("--> triangulate")
        triangle_output = triangle.triangulate(
            tri=triangle_input,
            opts=triangle_options
        )
        print("... done triangulate")
        output_vertices : torch.Tensor
        output_vertex_markers : torch.Tensor
        output_triangles : torch.Tensor
        # output_segments : torch.Tensor
        # output_segment_markers : torch.Tensor
        if "vertices" in triangle_output:
            output_vertices = torch.tensor(triangle_output["vertices"])  
        else:
            raise RuntimeError
        if "vertex_markers" in triangle_output:
            output_vertex_markers = torch.tensor(triangle_output["vertex_markers"])  
        else:
            raise RuntimeError
        if "triangles" in triangle_output:
            output_triangles = torch.tensor(triangle_output["triangles"])  
        else:
            raise RuntimeError
        # if "segments" in triangle_output:
        #     output_segments = torch.tensor(triangle_output["segments"])  
        # else:
        #     raise RuntimeError
        # if "segment_markers" in triangle_output:
        #     output_segment_markers = torch.tensor(triangle_output["segment_markers"])  
        # else:
        #     raise RuntimeError
        cityjson_delaunay_surface: CityJSONMultiSurfaceBoundaries = []
        for triangle_vertices in tqdm.tqdm(output_triangles, desc="build triangles"):
            cityjson_triangle_boundary : CityJSONMultiLineStringBoundaries = []
            cityjson_triangle_vertex_indices : CityJSONMultiPointBoundaries = []
            for triangle_vertex_index in triangle_vertices.tolist():
                triangle_vertex_marker = int(output_vertex_markers[triangle_vertex_index][0])
                cityjson_vertex_index : int
                if triangle_vertex_marker > 0: # existing city model vertex
                    cityjson_vertex_index = triangle_to_cityjson_vertex_indices[triangle_vertex_marker-1]
                else: # new vertex
                    if triangle_vertex_index in triangle_to_cityjson_vertex_indices: # has already been added
                        cityjson_vertex_index = triangle_to_cityjson_vertex_indices[triangle_vertex_index]
                    else:
                        cityjson_vertex_index = len(city_model.vertices)
                        vertex_coord_2d = output_vertices[triangle_vertex_index]
                        vertex_coord_3d : list [float]= [
                            float(vertex_coord_2d[0]),
                            float(vertex_coord_2d[1]),
                            get_height(
                                coord=vertex_coord_2d,
                                z_offset=z_offset
                            )
                        ]
                        city_model.vertices.append(vertex_coord_3d)
                        cityjson_to_triangle_vertex_indices[cityjson_vertex_index] = triangle_vertex_index
                        triangle_to_cityjson_vertex_indices[triangle_vertex_index] = cityjson_vertex_index
                cityjson_triangle_vertex_indices.append(cityjson_vertex_index)
            cityjson_triangle_boundary.append(cityjson_triangle_vertex_indices)
            cityjson_delaunay_surface.append(cityjson_triangle_boundary)
        return cityjson_delaunay_surface

    # ---

    for layer_id, layer_name in zip(layers_ids, layers_names):
        print(f"--> processing layer: {layer_name}")
        if layer_id is None:
            raise RuntimeError(f"Cannot find layer: {layer_name}")
        geojson_surfaces_2d = get_layer_geojson_surfaces_2d(
            layer_id=layer_id,
            zone_id=zone_id,
            zone_bounding_box=zone_bounding_box
        )
        for geojson_surface_2d in tqdm.tqdm(geojson_surfaces_2d, desc="surfaces"):
            if geojson_surface_2d.object_id is not None:
                objects_ids.append(geojson_surface_2d.object_id)
            city_object_name = get_geojson_object_name(geojson_surface_2d)
            if city_object_name is None:
                num_city_objects = len(city_model.city_objects)
                city_object_name = f"object-{num_city_objects}"
            city_object_type = get_geojson_object_type(geojson_surface_2d)
            if city_object_type is None:
                city_object_type = f"+type-{city_object_name}"
            cityjson_multi_surface : CityJSONMultiSurfaceBoundaries | None = geojson_surface_to_cityjson_surface(
                geojson_surface=geojson_surface_2d,
                city_model=city_model,
                reverse_vertex_order=False,
                skip_last_vertex=True
            )
            if cityjson_multi_surface is None:
                continue
            z_offset = random.uniform(a=z_offset_min, b=z_offset_max)
            cityjson_delaunay_surface = triangulate_cityjson_surface(
                cityjson_multi_surface=cityjson_multi_surface,
                city_model=city_model,
                z_offset=z_offset
            )
            semantics = CityJSONSemantics(
                surfaces=[
                    CityJSONSemanticSurface(
                        type=get_cityjson_surface_semantic_type(
                            city_object_type=city_object_type,
                            layer_name=layer_name
                        )
                    )
                ],
                values=[
                    0
                    for _ in range(len(cityjson_delaunay_surface))
                ]
            )
            geometry_item = GeometryObject( 
                type=CityJSONGeometryObjectType.MultiSurface,
                lod=lod,
                boundaries=cityjson_delaunay_surface,
                semantics=semantics
            )
            geometry_item.layer = layer_name
            city_object = CityObject(
                type=city_object_type,
                geometry=[geometry_item],
                attributes=attributes.get_object_attribute_dict(
                    object_id=geojson_surface_2d.object_id),
                time_series=time_series.get_object_time_series_infos(
                    object_id=geojson_surface_2d.object_id),
                object_id=geojson_surface_2d.object_id,
            )
            city_object.layer = layer_name
            if city_object_name in city_model.city_objects:
                city_object_name = f"{city_object_name}-{len(city_model.city_objects)}"
            city_model.city_objects[city_object_name] = city_object
    print("--> Finalizing city model")
    unit_of_measurement_dict = attributes.get_objects_attributes_units_pretty(
        objects_ids=objects_ids
    )
    if city_model.unit_of_measurement is None:
        city_model.unit_of_measurement = unit_of_measurement_dict
    else:
        city_model.unit_of_measurement |= unit_of_measurement_dict    
    print("... done")
    return city_model

# ---

# TODO merge with the other function

def build_cityjson_tlm_relief_delaunay_difference(
    city_model : CityModel,
    zone_id : int,
    layers_names : list[str] | None = None,
    relief_layer_name : str = "swissalti3d_2m0",
    lod : CityJSONGeometryLevelOfDetail = CityJSONGeometryLevelOfDetail.lod_2,
    #model_box : bool = True,
    delaunay_quality_triangles : bool = False,
    conforming_delaunay : bool = False,
    delaunay_algorithm_verbose : bool = False,
    triangle_area_max : float | None = None,
    z_offset_min : float = 0.0,
    z_offset_max : float = 0.0
) -> CityModel:
    zone_bounding_box : geometry.BoundingBox | None = None
    if zone_id is not None:
        zone_bounding_box = zones.get_zone_bounding_box(
            zone_id=zone_id,
            coordinate_system=geometry.CoordinateSystem.LV95
        )
    if layers_names is None:
        layers_names = []
    layers_ids = [
        layers.get_layer_id(layer_name=layer_name) for layer_name in layers_names
    ]
    relief_layer_id = layers.get_layer_id(layer_name=relief_layer_name)
    if relief_layer_id is None:
        raise RuntimeError(f"Cannot find layer: {relief_layer_name}")
    raster_data = rasters.load_zone_raster_layer(
        zone_id=zone_id,
        layer_id=relief_layer_id
    )

    # ---

    def get_height(
        coord : torch.Tensor,
        z_offset : float = 0.0
    ) -> float:
        coord_x = float(coord[0])
        coord_y = float(coord[1])
        index_x : float = (coord_x - raster_data.pos_x) / raster_data.scale_x
        index_y : float = (coord_y - raster_data.pos_y) / raster_data.scale_y
        i_x_0 : int = floor(index_x)
        i_x_1 : int = ceil(index_x)
        i_y_0 : int = floor(index_y)
        i_y_1 : int = ceil(index_y)
        i_x_0 = max(i_x_0, 0)
        i_x_1 = max(i_x_1, 0) 
        i_y_0 = max(i_y_0, 0) 
        i_y_1 = max(i_y_1, 0) 
        i_x_0 = min(i_x_0, raster_data.size_x - 1)
        i_x_1 = min(i_x_1, raster_data.size_x - 1) 
        i_y_0 = min(i_y_0, raster_data.size_y - 1) 
        i_y_1 = min(i_y_1, raster_data.size_y - 1)
        # TODO better interpolation
        height = 0.25 * (
            raster_data.data[0, i_y_0, i_x_0] +
            raster_data.data[0, i_y_1, i_x_0] +
            raster_data.data[0, i_y_0, i_x_1] +
            raster_data.data[0, i_y_1, i_x_1]
        )
        return float(height) + z_offset

    # ---

    def triangulate_cityjson_surface(
        cityjson_multi_surface : CityJSONMultiSurfaceBoundaries,
        city_model : CityModel,
        z_offset : float = 0.0,
        polygon_contour_inner_remove : bool = False,
        inner_contour_average: bool = False
    ) -> CityJSONMultiSurfaceBoundaries:
        nonlocal delaunay_quality_triangles
        nonlocal conforming_delaunay
        nonlocal delaunay_algorithm_verbose
        nonlocal triangle_area_max
        cityjson_to_triangle_vertex_indices : dict[int, int] = {}
        triangle_to_cityjson_vertex_indices : dict[int, int] = {}
        input_vertices : list[list[float]] = []
        input_vertex_markers : list[list[int]] = []
        input_vertex_heights : list[list[float]] = []
        input_border_segments : list[list[int]] = []
        input_segments_markers: list[list[int]] = []
        input_holes : list[list[float]] = []
        for cityjson_surface in cityjson_multi_surface:
            surface_outer_boundary : CityJSONMultiPointBoundaries
            surface_outer_boundary = cityjson_surface[0].copy()
            surface_outer_boundary.append(surface_outer_boundary[0])
            previous_triangle_vertex_index : int | None = None
            for city_model_vertex_index in surface_outer_boundary:
                triangle_vertex_index : int
                if city_model_vertex_index in cityjson_to_triangle_vertex_indices:
                    triangle_vertex_index = cityjson_to_triangle_vertex_indices[city_model_vertex_index]
                else:
                    triangle_vertex_index = len(input_vertices)
                    cityjson_to_triangle_vertex_indices[city_model_vertex_index] = triangle_vertex_index
                    triangle_to_cityjson_vertex_indices[triangle_vertex_index] = city_model_vertex_index
                    vertex_3d = city_model.vertices[city_model_vertex_index]
                    input_vertices.append(vertex_3d[0:2])
                    input_vertex_heights.append([vertex_3d[2]])
                    vertex_marker =[triangle_vertex_index + 1]
                    input_vertex_markers.append(vertex_marker)
                if previous_triangle_vertex_index is not None:
                    border_segment : list[int] = [previous_triangle_vertex_index, triangle_vertex_index]
                    segment_marker = [- len(input_border_segments)]
                    input_segments_markers.append(segment_marker)
                    input_border_segments.append(border_segment)
                previous_triangle_vertex_index = triangle_vertex_index
            if polygon_contour_inner_remove:
                if inner_contour_average:
                    for surface_inner_boundary in cityjson_surface[1:]:
                        inner_boundary_2d_vertices : GeoJSONLineStringCoordinates = []
                        for city_model_vertex_index in surface_inner_boundary:
                            vertex = city_model.vertices[city_model_vertex_index]
                            inner_boundary_2d_vertices.append(vertex[0:2])
                        inner_boundary_2d_vertices_tensor = torch.tensor(inner_boundary_2d_vertices)
                        average_2d_vertex_tensor = torch.mean(
                            inner_boundary_2d_vertices_tensor, 
                            dim=0
                        )
                        hole_position_2d = average_2d_vertex_tensor.tolist()
                        input_holes.append(hole_position_2d)
                else:
                    for surface_inner_boundary in cityjson_surface[1:]:
                        if len(surface_inner_boundary) > 1:
                            city_model_vertex_index_0 = surface_inner_boundary[0]
                            city_model_vertex_index_1 = surface_inner_boundary[1]
                            vertex_0 = city_model.vertices[city_model_vertex_index_0]
                            vertex_1 = city_model.vertices[city_model_vertex_index_1]
                            hole_position_2d_x = .5 * (vertex_0[0] + vertex_1[0])
                            hole_position_2d_y = .5 * (vertex_0[1] + vertex_1[1])
                            epsilon = +0.01
                            hole_position_2d_x += epsilon * (vertex_0[1] - vertex_1[1])
                            hole_position_2d_y += epsilon * (vertex_0[0] - vertex_1[0])
                            input_holes.append([hole_position_2d_x, hole_position_2d_y])
        for city_model_vertex_index in cityjson_to_triangle_vertex_indices.keys():
            cityjson_vertex = city_model.vertices[city_model_vertex_index]
            vertex_height = get_height(
                coord=torch.tensor(cityjson_vertex[0:2]),
                z_offset=z_offset
            )
            city_model.vertices[city_model_vertex_index][2] = vertex_height
        if len(input_holes) > 0 and polygon_contour_inner_remove:
            triangle_input = {
                "vertices": input_vertices,
                "segments": input_border_segments,
                #"vertex_attributes": vertex_attributes,
                "vertex_markers" : input_vertex_markers,
                "segment_markers": input_segments_markers,
                #"holes": input_holes
            }
        else:
            triangle_input = {
                "vertices": input_vertices,
                "segments": input_border_segments,
                "vertex_markers" : input_vertex_markers,
                "segment_markers": input_segments_markers,
            }
        triangle_area_max = 3.0
        triangle_options : str = "p"
        if delaunay_quality_triangles:
            triangle_options += "q"
        if conforming_delaunay:
            triangle_options += "D"
        if delaunay_algorithm_verbose:
            triangle_options += "V"
        if triangle_area_max is not None:
            triangle_options += f"a{triangle_area_max}"
        print("-> tri")
        triangle_output = triangle.triangulate(
            tri=triangle_input,
            opts=triangle_options
        )
        print("tri ->")
        output_vertices : torch.Tensor
        output_vertex_markers : torch.Tensor
        output_triangles : torch.Tensor
        # output_segments : torch.Tensor
        # output_segment_markers : torch.Tensor
        if "vertices" in triangle_output:
            output_vertices = torch.tensor(triangle_output["vertices"])  
        else:
            raise RuntimeError
        if "vertex_markers" in triangle_output:
            output_vertex_markers = torch.tensor(triangle_output["vertex_markers"])  
        else:
            raise RuntimeError
        if "triangles" in triangle_output:
            output_triangles = torch.tensor(triangle_output["triangles"])  
        else:
            raise RuntimeError
        # if "segments" in triangle_output:
        #     output_segments = torch.tensor(triangle_output["segments"])  
        # else:
        #     raise RuntimeError
        # if "segment_markers" in triangle_output:
        #     output_segment_markers = torch.tensor(triangle_output["segment_markers"])  
        # else:
        #     raise RuntimeError
        cityjson_delaunay_surface: CityJSONMultiSurfaceBoundaries = []
        for triangle_vertices in output_triangles:
            cityjson_triangle_boundary : CityJSONMultiLineStringBoundaries = []
            cityjson_triangle_vertex_indices : CityJSONMultiPointBoundaries = []
            for triangle_vertex_index in triangle_vertices.tolist():
                triangle_vertex_marker = int(output_vertex_markers[triangle_vertex_index][0])
                cityjson_vertex_index : int
                if triangle_vertex_marker > 0: # existing city model vertex
                    cityjson_vertex_index = triangle_to_cityjson_vertex_indices[triangle_vertex_marker-1]
                else: # new vertex
                    if triangle_vertex_index in triangle_to_cityjson_vertex_indices: # has already been added
                        cityjson_vertex_index = triangle_to_cityjson_vertex_indices[triangle_vertex_index]
                    else:
                        cityjson_vertex_index = len(city_model.vertices)
                        vertex_coord_2d = output_vertices[triangle_vertex_index]
                        vertex_coord_3d : list [float]= [
                            float(vertex_coord_2d[0]),
                            float(vertex_coord_2d[1]),
                            get_height(
                                coord=vertex_coord_2d,
                                z_offset=z_offset
                            )
                        ]
                        city_model.vertices.append(vertex_coord_3d)
                        cityjson_to_triangle_vertex_indices[cityjson_vertex_index] = triangle_vertex_index
                        triangle_to_cityjson_vertex_indices[triangle_vertex_index] = cityjson_vertex_index
                cityjson_triangle_vertex_indices.append(cityjson_vertex_index)
            cityjson_triangle_boundary.append(cityjson_triangle_vertex_indices)
            cityjson_delaunay_surface.append(cityjson_triangle_boundary)
        return cityjson_delaunay_surface

    # ---

    zone_remainder_multi_polygon_2d = get_bounding_box_geojson_geometry_2d(
        bounding_box=zone_bounding_box
    )
    geojson_surface_union : GeoJSONGeometry | None = None
    for layer_id, layer_name in zip(layers_ids, layers_names):
        rich.print(layer_name)
        if layer_id is None:
            raise RuntimeError(f"Cannot find layer: {layer_name}")
        if zone_remainder_multi_polygon_2d is None:
            break
        layer_multi_surface_2d = get_layer_geojson_multi_surface_2d(
            layer_id=layer_id,
            zone_id=zone_id,
            zone_bounding_box=zone_bounding_box
        )
        if layer_multi_surface_2d is None:
            continue
        geojson_surface_2d = get_geojson_surface_2d_intersection(
            multi_polygon_2d_a=zone_remainder_multi_polygon_2d,
            multi_polygon_2d_b=layer_multi_surface_2d
        )
        if geojson_surface_2d is None:
            continue
        if geojson_surface_2d.type != GeoJSONGeometryType.MultiPolygon:
            continue
        # zone_remainder_multi_polygon_2d = get_geojson_surface_2d_difference(
        #     multi_polygon_2d_a=zone_remainder_multi_polygon_2d,
        #     multi_polygon_2d_b=geojson_surface_2d
        # )
        if geojson_surface_union is not None:
            geojson_surface_union = get_geojson_surface_2d_union(
                multi_polygon_2d_a=geojson_surface_union,
                multi_polygon_2d_b=geojson_surface_2d
            )
        else:
            geojson_surface_union = geojson_surface_2d
        city_object_name = f"object-{layer_name}"
        city_object_type: CityJSONCityObjectTypeExtension = f"+type-{layer_name}"
        cityjson_multi_surface : CityJSONMultiSurfaceBoundaries | None = geojson_surface_to_cityjson_surface(
            geojson_surface=geojson_surface_2d,
            city_model=city_model,
            reverse_vertex_order=False,
            skip_last_vertex=True
        )
        if cityjson_multi_surface is None:
            continue
        z_offset = random.uniform(a=z_offset_min, b=z_offset_max)
        cityjson_delaunay_surface = triangulate_cityjson_surface(
            cityjson_multi_surface=cityjson_multi_surface,
            city_model=city_model,
            z_offset=z_offset
        )
        geometry_item = GeometryObject(
            type=CityJSONGeometryObjectType.MultiSurface,
            lod=lod,
            boundaries=cityjson_delaunay_surface
        )
        geometry_item.layer=layer_name
        city_object = CityObject(
            type=city_object_type,
            geometry=[geometry_item],
            attributes=attributes.get_object_attribute_dict(
                object_id=geojson_surface_2d.object_id
            ),
            time_series=time_series.get_object_time_series_infos(
                object_id=geojson_surface_2d.object_id
            ),
            object_id=geojson_surface_2d.object_id
        )
        city_object.layer=layer_name
        if city_object_name in city_model.city_objects:
            raise RuntimeError(f"Object name already in city model: {city_object_name}")
        city_model.city_objects[city_object_name] = city_object
    #zone_remainder_multi_polygon_2d = None
    if zone_remainder_multi_polygon_2d is not None:
        if geojson_surface_union is not None:
            zone_remainder_multi_polygon_2d = get_geojson_surface_2d_difference(
                multi_polygon_2d_a=zone_remainder_multi_polygon_2d,
                multi_polygon_2d_b=geojson_surface_union
            )
        relief_object_name = "relief"
        if zone_remainder_multi_polygon_2d is not None:
            cityjson_relief_surface : CityJSONMultiSurfaceBoundaries | None = geojson_surface_to_cityjson_surface(
                geojson_surface=zone_remainder_multi_polygon_2d,
                city_model=city_model,
                reverse_vertex_order=False,
                skip_last_vertex=True
            )
            if cityjson_relief_surface is not None:
                z_offset = random.uniform(a=z_offset_min, b=z_offset_max)
                zone_remainder_z_offset = 0.0
                cityjson_delaunay_surface = triangulate_cityjson_surface(
                    cityjson_multi_surface=cityjson_relief_surface,
                    city_model=city_model,
                    z_offset=zone_remainder_z_offset
                )
                geometry_item = GeometryObject(
                    type=CityJSONGeometryObjectType.MultiSurface,
                    lod=lod,
                    boundaries=cityjson_delaunay_surface
                )
                city_object = CityObject(
                    type=CityJSONCityObjectTypeStandard.TINRelief,
                    geometry=[geometry_item],
                )
                relief_object_name = "relief"
                city_model.city_objects[relief_object_name] = city_object
    return city_model

# ---

def get_zone_simulations_infos(zone_id : int | None) -> list[SimulationInfo]:
    with sqlmodel.Session(database.engine) as session:
        simulations = session.exec(
            sqlmodel.select(Simulation)
            .where(sqlmodel.or_(
 Simulation.status == SimulationStatus.completed_processing,
                Simulation.status == SimulationStatus.completed_basopra,
            ))
            .where(Simulation.zone_id == zone_id)
        ).all()
        simulations_infos : list[SimulationInfo] = []
        for simulation in simulations:
            if simulation.id is None or simulation.scenario.id is None or simulation.year is None:
                continue
            simulation_info = SimulationInfo(
                simulation_id=simulation.id,
                scenario_id=simulation.scenario.id,
                climate_scenario_id=simulation.climate.climate_scenario_id,
                climate_id=simulation.climate_id,
                year=simulation.year
            )
            simulations_infos.append(simulation_info)
        return simulations_infos

# ---

def get_cityjson(
    buildings_floors : bool = False,
    buildings_walls : bool = False,
    buildings_roof : bool = False,
    tlm_2d : bool = False,
    tlm_3d : bool = False,
    tin_relief : bool = False,
    tlm_relief : bool = False,
    tlm_relief_delaunay : bool = False,
    mo_relief_delaunay : bool = False,
) -> CityModel:
    city_model = CityModel()
    zone_id : int | None
    with sqlmodel.Session(database.engine) as session:
        zone_id = session.exec(sqlmodel.select(Zone.id)).first()
        if zone_id is None:
            raise RuntimeError
        layer_names = session.exec(sqlmodel.select(Layer.name)).all()
    if buildings_floors:
        for layer_name in layer_names:
            if layer_name.startswith('swissbuildings3d:floor:'):
                rich.print(f"-> {layer_name}")
                city_model = build_cityjson_city_objects(
                    city_model=city_model,
                    layer_name=layer_name,
                    #city_object_type=layer_name,
                    city_object_type="GroundSurface",
                    zone_id=zone_id
                )
    if buildings_walls:
        for layer_name in layer_names:
            if layer_name.startswith('swissbuildings3d:wall:'):
                rich.print(f"-> {layer_name}")
                city_model = build_cityjson_city_objects(
                    city_model=city_model,
                    layer_name=layer_name,
                    #city_object_type=layer_name,
                    city_object_type="WallSurface",
                    zone_id=zone_id
                )
    if buildings_roof:
        for layer_name in layer_names:
            if layer_name.startswith('swissbuildings3d:roof:'):
                rich.print(f"-> {layer_name}")
                city_model = build_cityjson_city_objects(
                    city_model=city_model,
                    layer_name=layer_name,
                    city_object_type=layer_name,
                    #city_object_type="RoofSurface",
                    zone_id=zone_id,
                )
    if tlm_2d:
        z_offset = 800.0
        for layer_name in layer_names:
            if layer_name.startswith('swisstlm3d:tlm_bb_bodenbedeckung'):
                rich.print(f"-> {layer_name} -> 2d")
                city_model = build_cityjson_tlm_2d_surfaces(
                    city_model=city_model,
                    layer_name=layer_name,
                    zone_id=zone_id,
                    geometry_2d_z_coordinate=z_offset
                )
                z_offset += 1.0
    if tlm_3d:
        for layer_name in layer_names:
            if layer_name.startswith('swisstlm3d:tlm_bb_bodenbedeckung'):
                rich.print(f"-> {layer_name} -> 3d")
                city_model = build_cityjson_tlm_3d_surfaces(
                    city_model=city_model,
                    layer_name=layer_name,
                    zone_id=zone_id
                )
    if tin_relief:
        city_model = build_cityjson_tin_relief(
            city_model=city_model,
            zone_id=zone_id
        )
    relief_layers_names : list[str]
    if tlm_relief:
        relief_layers_names = []
        for layer_name in layer_names:
            if layer_name.startswith('swisstlm3d:tlm_bb_bodenbedeckung'):
                relief_layers_names.append(layer_name)
        city_model = build_cityjson_tlm_relief(
            city_model=city_model,
            zone_id=zone_id,
            layers_names=relief_layers_names
        )
    if tlm_relief_delaunay:
        relief_layers_names = []
        for layer_name in layer_names:
            if (layer_name.startswith("swisstlm3d:tlm_bb_bodenbedeckung")):
                relief_layers_names.append(layer_name)
        city_model = build_cityjson_tlm_relief_delaunay_difference(
            city_model=city_model,
            zone_id=zone_id,
            layers_names=relief_layers_names
        )
    if mo_relief_delaunay:
        relief_layers_names = []
        for layer_name in layer_names:
            if (layer_name.startswith("mo:bodenbedeckung:strasse_/_weg")
            ):  	
                relief_layers_names.append(layer_name)
        city_model = build_cityjson_tlm_relief_delaunay(
            city_model=city_model,
            zone_id=zone_id,
            layers_names=relief_layers_names,
            z_offset_min=0.5,
            z_offset_max=0.5
        )

    return city_model

# ---

def get_cityjson_region(
    zone_id : int,
    layer_name : str = "swissboundaries3d:municipality"
) -> CityModel:
    city_model = CityModel()
    z_offset = 0.0
    city_model = build_cityjson_tlm_2d_surfaces(
        city_model=city_model,
        layer_name=layer_name,
        zone_id=zone_id,
        geometry_2d_z_coordinate=z_offset
    )
    return city_model

# ---

def get_cityjson_relief(
    relief_layer_name : str = "swissalti3d_2m0",
    zone_id : int = 1,
    model_box : bool = False
) -> CityModel:
    city_model = CityModel()
    city_model = build_cityjson_tin_relief(
        city_model=city_model,
        zone_id=zone_id,
        relief_layer_name=relief_layer_name,
        model_box=model_box,
    )
    return city_model

# ---

def get_cityjson_buildings(
    buildings_floors : bool = True,
    buildings_walls : bool = True,
    buildings_roof : bool = True,
) -> CityModel:
    city_model = CityModel()
    zone_id : int = 2
    if buildings_floors:
        rich.print("-> 'swissbuildings3d:floor'")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name='swissbuildings3d:floor',
            city_object_type="GroundSurface",
            zone_id=zone_id
        )
    if buildings_walls:
        rich.print("-> swissbuildings3d:wall")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name='swissbuildings3d:wall',
            city_object_type="WallSurface",
            zone_id=zone_id
        )
    if buildings_roof:
        rich.print("-> swissbuildings3d:roof")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name='swissbuildings3d:roof',
            city_object_type="RoofSurface",
            zone_id=zone_id,
        )
    return city_model

# ---

def get_cityjson_ground_cover_3d() -> CityModel:
    city_model = CityModel()
    zone_id : int | None
    with sqlmodel.Session(database.engine) as session:
        zone_id = session.exec(sqlmodel.select(Zone.id)).first()
        if zone_id is None:
            raise RuntimeError
    relief_layers_names = ["land_register:ground_cover"]
    city_model = build_cityjson_tlm_relief_delaunay(
        city_model=city_model,
        zone_id=zone_id,
        layers_names=relief_layers_names,
        z_offset_min=0,
        z_offset_max=0
    )
    return city_model

# ---

def get_cityjson_ground_cover_2d(zone_id : int = 2) -> CityModel:
    city_model = CityModel()
    zone_bounding_box = zones.get_zone_bounding_box(zone_id=zone_id)
    city_model = build_cityjson_tlm_2d_surfaces(
        city_model=city_model,
        layer_name="land_register:ground_cover",
        zone_id=zone_id,
        zone_bounding_box=zone_bounding_box
    )
    return city_model

# ---

def get_cityjson_land_plots_2d() -> CityModel:
    city_model = CityModel()
    zone_id : int | None
    with sqlmodel.Session(database.engine) as session:
        zone_id = session.exec(sqlmodel.select(Zone.id)).first()
        if zone_id is None:
            raise RuntimeError
    city_model = build_cityjson_tlm_2d_surfaces(
        city_model=city_model,
        layer_name="land_register:land_plots",
        zone_id=zone_id,
    )
    return city_model

# ---

def get_cityjson_land_plots_3d() -> CityModel:
    city_model = CityModel()
    zone_id : int | None
    with sqlmodel.Session(database.engine) as session:
        zone_id = session.exec(sqlmodel.select(Zone.id)).first()
        if zone_id is None:
            raise RuntimeError
    relief_layers_names = ["land_register:land_plots"]
    city_model = build_cityjson_tlm_relief_delaunay(
        city_model=city_model,
        zone_id=zone_id,
        layers_names=relief_layers_names,
        z_offset_min=0,
        z_offset_max=0
    )
    return city_model

# ---

def get_cityjson_city(
    zone_id : int,
    ground_from_database : bool = True
) -> CityModel | None:
    zone_type = zones.get_zone_type(zone_id=zone_id)
    if zone_type == ZoneType.region:
        return get_cityjson_region(zone_id=zone_id)
    elif zone_type == ZoneType.block:
        print("-> city")
        city_model = CityModel()
        print("-> buildings: floor")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:floor",
            zone_id=zone_id,
            collection=True
        )
        print("-> buildings: wall")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:wall",
            zone_id=zone_id,
            collection=True
        )
        print("-> buildings: roof")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:roof",
            zone_id=zone_id,
            collection=True
        )
        print("-> buildings: floor")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:floor",
            zone_id=zone_id,
            collection=False
        )
        print("-> buildings: wall")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:wall",
            zone_id=zone_id,
            collection=False
        )
        print("-> buildings: roof")
        city_model = build_cityjson_city_objects(
            city_model=city_model,
            layer_name="buildings:roof",
            zone_id=zone_id,
            collection=False
        )
        relief_layers_names = ["land_register:ground_cover"]
        print("-> ground")
        if ground_from_database:
            for sub_layer_name in GROUND_LAYERS_NAMES:
                print(f"  -> {sub_layer_name}")
                city_model = build_cityjson_city_objects(
                    city_model=city_model,
                    layer_name=sub_layer_name,
                    zone_id=zone_id,
                    collection=True
                )
        else:
            city_model = build_cityjson_tlm_relief_delaunay(
                city_model=city_model,
                zone_id=zone_id,
                layers_names=relief_layers_names,
                z_offset_min=0,
                z_offset_max=0
            )
        city_model.simulations = get_zone_simulations_infos(zone_id=zone_id)
        return city_model
    else:
        return None

# ---

async def yield_cityjson_zone_features(
    zone_id : int
) -> collections.abc.AsyncGenerator[CityModel | CityFeature, int]:
    _ = zone_id
    num_objects : int | None = zones.get_zone_num_objects(
        zone_id=zone_id
    )
    num_surfaces : int | None = zones.get_zone_num_surfaces(
        zone_id=zone_id
    )
    city_model: CityModel = CityModel()
    city_model.num_objects = num_objects # set after instantiated to avoid typing issues
    city_model.num_surfaces = num_surfaces
    yield city_model
    layers_names: list[str] = [
        "buildings:floor",
        "buildings:wall",
        "buildings:roof"
    ] + GROUND_LAYERS_NAMES
    for layer_name in layers_names:
        layer_id = layers.get_layer_id(layer_name=layer_name)
        if layer_id is not None:
            async for city_feature in yield_cityjson_city_features(
                zone_id=zone_id,
                layer_id=layer_id
            ):
                yield city_feature

# ---

async def yield_cityjson_zone_layer_features(
    zone_id : int,
    layer_id : int
) -> collections.abc.AsyncGenerator[CityModel | CityFeature, int]:
    _ = zone_id
    num_objects : int | None = zones.get_zone_num_objects(
        zone_id=zone_id,
        layer_id=layer_id
    )
    num_surfaces : int | None = zones.get_zone_num_surfaces(
        zone_id=zone_id,
        layer_id=layer_id
    )
    city_model: CityModel = CityModel()
    city_model.num_objects = num_objects # set after instantiated to avoid typing issues
    city_model.num_surfaces = num_surfaces
    yield city_model
    async for city_feature in yield_cityjson_city_features(
        zone_id=zone_id,
        layer_id=layer_id
    ):
        yield city_feature

# ---
