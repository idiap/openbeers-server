#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import os
import pathlib
import typing
from collections.abc import Sequence

import sqlmodel
import fiona # type: ignore
import tqdm

from openbeers import config
from openbeers import database
from openbeers import geometry

from openbeers.io.geodata import import_geodata
from openbeers.extents import create_extent_from_bbox_list
from openbeers.layers import create_layer
from openbeers.objects import create_object, get_object_id
from openbeers.objects import get_object_type_id
from openbeers.attributes import (
    add_float_attribute,
    add_integer_attribute,
    add_string_attribute
)
from openbeers.attributes import get_attribute_type_id

from openbeers.models.point import Point, PointType
from openbeers.models.curve import Curve, CurveType
from openbeers.models.surface import Surface, SurfaceType
from openbeers.models.solid import Solid, SolidType
from openbeers.models.asset import Asset
from openbeers.models.asset import AssetType
from openbeers.models.layer import Layer, LayerType

# ---

# TODO geometry types

# ---

# pyright: strict
# pyright: reportMissingTypeStubs=false
# pyright: reportUnknownMemberType=false
# pyright: reportArgumentType=false

# ---

type FionaGeoJSONCoordinate = (
    tuple[float, float] |
    tuple[float, float, float]
)
type FionaGeoJSONCoordinates = (
    FionaGeoJSONCoordinate |
    list[FionaGeoJSONCoordinate] |
    list[list[FionaGeoJSONCoordinate]] |
    list[list[list[FionaGeoJSONCoordinate]]]
)

# ---

def create_bbox_extent_from_geometry(
    geometry_item : fiona.Geometry,
    coordinate_system : geometry.CoordinateSystem
) -> int:
    """ 
        Parse Fiona geometry item, extract a 2d bounding box, create an extent 
        and returns it's id.
    """
    latitudes : list[float] = []
    longitudes : list[float] = []
    def extract_2d_coordinates(item : FionaGeoJSONCoordinates) -> None:
        nonlocal latitudes
        nonlocal longitudes
        if isinstance(item, list):
            for sub_item in item:
                extract_2d_coordinates(sub_item)
        else:
            latitudes.append(float(item[0]))
            longitudes.append(float(item[1]))
        # else:
        #     raise RuntimeError("Fiona coordinate neither list or tuple")
    if geometry_item.coordinates is None:
        raise RuntimeError("Fiona Geometry has None coordinates")
    extract_2d_coordinates(
        item=typing.cast(
            FionaGeoJSONCoordinates,
            geometry_item.coordinates
        )
    )
    bbox_west = min(longitudes)
    bbox_south = min(latitudes)
    bbox_east = max(longitudes)
    bbox_north = max(latitudes)
    bbox = [[bbox_west, bbox_south, bbox_east, bbox_north]]
    return create_extent_from_bbox_list(
        bbox=bbox,
        coordinate_system=coordinate_system
    )

# ---

def import_point_item(
    geometry_item : fiona.Geometry | None,
    asset_id : int,
    layer_id : int,
    coordinate_system : geometry.CoordinateSystem,
    object_id : int | None = None,
    default_z_coordinate : float = 0.0
) -> int | None:
    if geometry_item is None:
        return None
    if geometry_item.type is None:
        return None
    if geometry_item.coordinates is None:
        raise RuntimeError("Fiona Geometry has None coordinates")
    if geometry_item.type not in ['Point', 'MultiPoint']:
        raise RuntimeError("Fiona Geometry is not point-like")
    coordinates : FionaGeoJSONCoordinates | list[FionaGeoJSONCoordinates] 
    coordinates = typing.cast(
        FionaGeoJSONCoordinates,
        geometry_item.coordinates
    )
    with sqlmodel.Session(database.engine) as session:
        wkt_3d_geometry : str
        extent_id : int
        if geometry_item.type == 'Point':
            coordinates = [coordinates]
        if not isinstance(coordinates, list):
            raise RuntimeError("Fiona coordinates are not a list")
        if len(coordinates) == 0:
            return None
        wkt_3d_geometry = 'MULTIPOINTZ('
        for point_coordinates in coordinates:
            assert isinstance(point_coordinates, tuple)
            if len(point_coordinates) == 3:
                wkt_3d_geometry += f'({point_coordinates[0]} '
                wkt_3d_geometry += f'{point_coordinates[1]} '
                wkt_3d_geometry += f'{point_coordinates[2]}), '
            elif len(point_coordinates) == 2:
                wkt_3d_geometry += f'({point_coordinates[0]} '
                wkt_3d_geometry += f'{point_coordinates[1]} '
                wkt_3d_geometry += f'{default_z_coordinate}), '
            else:
                raise RuntimeError("Unsupported number of dimensions")
        wkt_3d_geometry = wkt_3d_geometry[:-2]
        wkt_3d_geometry += ')'
        extent_id = create_bbox_extent_from_geometry(
            geometry_item=geometry_item,
            coordinate_system=coordinate_system
        )
        point_item = Point(
            point_type=PointType.none,
            asset_id=asset_id,
            layer_id=layer_id,
            extent_id=extent_id,
            object_id=object_id,
            data=wkt_3d_geometry # type:ignore
        )
        session.add(point_item)
        session.commit()
        session.refresh(point_item)
        return point_item.id
        
# ---

def import_curve_item(
    geometry_item : fiona.Geometry | None,
    asset_id : int,
    layer_id : int,
    coordinate_system : geometry.CoordinateSystem,
    object_id : int | None = None,
    default_z_coordinate : float = 0.0
) -> int | None:
    if geometry_item is None:
        return None
    if geometry_item.type is None:
        return None
    if geometry_item.coordinates is None:
        raise RuntimeError("Fiona Geometry has None coordinates")
    if geometry_item.type not in ['LineString', 'MultiLineString']:
        raise RuntimeError("Fiona Geometry is not curve-like")
    coordinates : FionaGeoJSONCoordinates | list[FionaGeoJSONCoordinates] 
    coordinates = typing.cast(
        FionaGeoJSONCoordinates,
        geometry_item.coordinates
    )
    with sqlmodel.Session(database.engine) as session:
        wkt_3d_geometry : str
        extent_id : int
        if geometry_item.type == 'LineString':
            coordinates = [coordinates]
        if not isinstance(coordinates, list):
            raise RuntimeError("Fiona coordinates are not a list")
        if len(coordinates) == 0:
            return None
        wkt_3d_geometry = 'MULTILINESTRINGZ('
        for curve_coordinates in coordinates:
            assert isinstance(curve_coordinates, list)
            if len(curve_coordinates) > 0:
                wkt_3d_geometry += '('
                for point_coordinates in curve_coordinates:
                    assert isinstance(point_coordinates, tuple)
                    if len(point_coordinates) == 3:
                        wkt_3d_geometry += f'{point_coordinates[0]} '
                        wkt_3d_geometry += f'{point_coordinates[1]} '
                        wkt_3d_geometry += f'{point_coordinates[2]}, '
                    elif len(point_coordinates) == 2:
                        wkt_3d_geometry += f'{point_coordinates[0]} '
                        wkt_3d_geometry += f'{point_coordinates[1]} '
                        wkt_3d_geometry += f'{default_z_coordinate}, '
                    else:
                        raise RuntimeError
                wkt_3d_geometry = wkt_3d_geometry[:-2]
                wkt_3d_geometry += '), '
        wkt_3d_geometry = wkt_3d_geometry[:-2]
        wkt_3d_geometry += ')'
        extent_id = create_bbox_extent_from_geometry(
            geometry_item=geometry_item,
            coordinate_system=coordinate_system
        )
        curve_item = Curve(
            curve_type=CurveType.none,
            asset_id=asset_id,
            layer_id=layer_id,
            extent_id=extent_id,
            object_id=object_id,
            data=wkt_3d_geometry
        )
        session.add(curve_item)
        session.commit()
        session.refresh(curve_item)
        return curve_item.id

# ---

def import_surface_item(
    geometry_item : fiona.Geometry | None,
    asset_id : int,
    layer_id : int,
    zone_id : int,
    coordinate_system : geometry.CoordinateSystem,
    object_id : int | None = None,
    default_z_coordinate : float = 0.0
) -> int | None:
    if geometry_item is None:
        return None
    if geometry_item.type is None:
        return None
    if geometry_item.coordinates is None:
        raise RuntimeError("Fiona Geometry has None coordinates")
    if geometry_item.type not in ['Polygon', 'MultiPolygon']:
        raise RuntimeError("Fiona Geometry is not surface-like")
    coordinates : FionaGeoJSONCoordinates | list[FionaGeoJSONCoordinates] 
    coordinates = typing.cast(
        FionaGeoJSONCoordinates,
        geometry_item.coordinates
    )
    with sqlmodel.Session(database.engine) as session:
        wkt_3d_geometry : str
        extent_id : int
        if geometry_item.type == 'Polygon':
            coordinates = [coordinates]
        if not isinstance(coordinates, list):
            raise RuntimeError("Fiona coordinates are not a list")
        if len(coordinates) == 0:
            return None
        wkt_3d_geometry = 'MULTIPOLYGONZ('
        for polygon_coordinates in coordinates:
            assert isinstance(polygon_coordinates, list)
            if len(polygon_coordinates) > 0:
                wkt_3d_geometry += '('
                for curve_coordinates in polygon_coordinates:
                    assert isinstance(curve_coordinates, list)
                    if len(curve_coordinates) > 0:
                        wkt_3d_geometry += '('
                        for point_coordinates in curve_coordinates:
                            assert isinstance(point_coordinates, tuple)
                            if len(point_coordinates) == 3:
                                wkt_3d_geometry += f'{point_coordinates[0]} '
                                wkt_3d_geometry += f'{point_coordinates[1]} '
                                wkt_3d_geometry += f'{point_coordinates[2]}, '
                            elif len(point_coordinates) == 2:
                                wkt_3d_geometry += f'{point_coordinates[0]} '
                                wkt_3d_geometry += f'{point_coordinates[1]} '
                                wkt_3d_geometry += f'{default_z_coordinate}, '
                            else:
                                raise RuntimeError
                        wkt_3d_geometry = wkt_3d_geometry[:-2]
                        wkt_3d_geometry += '), '
                wkt_3d_geometry = wkt_3d_geometry[:-2]
                wkt_3d_geometry += '), '
        wkt_3d_geometry = wkt_3d_geometry[:-2]
        wkt_3d_geometry += ')'
        extent_id = create_bbox_extent_from_geometry(
            geometry_item=geometry_item,
            coordinate_system=coordinate_system
        )
        surface_item = Surface(
            surface_type=SurfaceType.multipolygon3d,
            asset_id=asset_id,
            layer_id=layer_id,
            zone_id=zone_id,
            extent_id=extent_id,
            object_id=object_id,
            data=wkt_3d_geometry
        )
        session.add(surface_item)
        session.commit()
        session.refresh(surface_item)
        return surface_item.id


# ---

def import_solid_item(
    geometry_item : fiona.Geometry | None,
    asset_id : int,
    layer_id : int,
    coordinate_system : geometry.CoordinateSystem,
    object_id : int | None = None,
    default_z_coordinate : float = 0.0
) -> int | None:
    if geometry_item is None:
        return None
    if geometry_item.type is None:
        return None
    if geometry_item.coordinates is None:
        raise RuntimeError("Fiona Geometry has None coordinates")
    if geometry_item.type !=  'MultiPolygon':
        raise RuntimeError("Fiona Geometry is not multi-polygon")
    coordinates : FionaGeoJSONCoordinates | list[FionaGeoJSONCoordinates] 
    coordinates = typing.cast(
        FionaGeoJSONCoordinates,
        geometry_item.coordinates
    )
    with sqlmodel.Session(database.engine) as session:
        wkt_3d_geometry : str
        extent_id : int
        if not isinstance(coordinates, list):
            raise RuntimeError("Fiona coordinates are not a list")
        if len(coordinates) == 0:
            return None
        wkt_3d_geometry = 'MULTIPOLYGONZ('
        for polygon_coordinates in coordinates:
            assert isinstance(polygon_coordinates, list)
            if len(polygon_coordinates) > 0:
                wkt_3d_geometry += '('
                for curve_coordinates in polygon_coordinates:
                    assert isinstance(curve_coordinates, list)
                    if len(curve_coordinates) > 0:
                        wkt_3d_geometry += '('
                        for point_coordinates in curve_coordinates:
                            assert isinstance(point_coordinates, tuple)
                            if len(point_coordinates) == 3:
                                wkt_3d_geometry += f'{point_coordinates[0]} '
                                wkt_3d_geometry += f'{point_coordinates[1]} '
                                wkt_3d_geometry += f'{point_coordinates[2]}, '
                            elif len(point_coordinates) == 2:
                                wkt_3d_geometry += f'{point_coordinates[0]} '
                                wkt_3d_geometry += f'{point_coordinates[1]} '
                                wkt_3d_geometry += f'{default_z_coordinate}, '
                            else:
                                raise RuntimeError
                        wkt_3d_geometry = wkt_3d_geometry[:-2]
                        wkt_3d_geometry += '), '
                wkt_3d_geometry = wkt_3d_geometry[:-2]
                wkt_3d_geometry += '), '
        wkt_3d_geometry = wkt_3d_geometry[:-2]
        wkt_3d_geometry += ')'
        extent_id = create_bbox_extent_from_geometry(
            geometry_item=geometry_item,
            coordinate_system=coordinate_system
        )
        solid_item = Solid(
            solid_type=SolidType.none,
            asset_id=asset_id,
            layer_id=layer_id,
            extent_id=extent_id,
            object_id=object_id,
            data=wkt_3d_geometry
        )
        session.add(solid_item)
        session.commit()
        session.refresh(solid_item)
        return solid_item.id

# ---

def import_geometry_asset(
    asset_id : int,
    zone_id : int,
    base_layer_id : int,
    sub_layer_names : dict[str, str] | None,
    per_type_layer : bool = False,
    existing_objects : bool = True,
    solid_geometry : bool = False,
    translate_objects_names : dict[str, str] | None = None,
    bounding_box : geometry.BoundingBox | None = None
) -> None:
    with sqlmodel.Session(database.engine) as session:
        asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.id == asset_id)
        ).first()
        if asset is None:
            raise RuntimeError(f"Cannot find asset by id {asset_id}")
        file_path = os.path.join(config.openbeers_config.data, asset.file_path_relative)
        if not os.path.exists(file_path):
            print(f"WARNING: asset doesn't exists, skipping: {asset.file_path_relative}")
            return
        base_layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.id == base_layer_id)
        ).first()
        if base_layer is None:
            raise RuntimeError(f"Cannot find base layer by id {base_layer_id}")
        if (asset.file_type == AssetType.gdb or
            asset.file_type == AssetType.gdb_zip or
            asset.file_type == AssetType.geopackage or
            asset.file_type == AssetType.geopackage_zip
        ):
            asset_layer_names : list[str] | None = None
            if sub_layer_names is not None:
                asset_layer_names = list(sub_layer_names.keys())
            file_path = os.path.join(config.openbeers_config.data, asset.file_path_relative)
            geodata = import_geodata(
                file_path=pathlib.Path(file_path),
                bounding_box=bounding_box,
                layer_names=asset_layer_names
            )
            for geo_layer_name, geo_layer in geodata.layers.items():
                if sub_layer_names is not None:
                    if geo_layer_name not in sub_layer_names:
                        continue
                layer_name : str
                if sub_layer_names is not None:
                    layer_name = sub_layer_names[geo_layer_name]
                else:
                    layer_name = f"{base_layer.name}:{geo_layer_name.lower()}"
                layer_id = create_layer(
                    name=layer_name,
                    type=LayerType.geometry,
                    parent_id=base_layer_id
                )
                for geo_feature in tqdm.tqdm(
                    geo_layer.features,
                    desc=f"Saving geo-layer: {layer_name}"
                ):
                    object_type_name : str = layer_name
                    feature_layer_id : int = layer_id
                    if per_type_layer:
                        feature_type_name : str | None = None
                        if "type" in geo_feature.properties:
                            geo_feature_type = geo_feature.properties["type"]
                            if isinstance(geo_feature_type, str):
                                feature_type_name = geo_feature_type.replace(" ", "_").lower()
                        elif "genre_de" in geo_feature.properties:
                            geo_feature_type = geo_feature.properties["genre_de"]
                            geo_feature_type = str(geo_feature_type).lower()
                            geo_feature_type = geo_feature_type.replace("ü", "ue")
                            geo_feature_type = geo_feature_type.replace("ö", "oe")
                            geo_feature_type = geo_feature_type.replace("ä", "ae")
                            geo_feature_type = geo_feature_type.replace(" ", "_")
                            feature_type_name = geo_feature_type
                        if feature_type_name is not None:
                            feature_layer_name = f"{layer_name}:{feature_type_name}"
                            feature_layer_id = create_layer(
                                name=feature_layer_name,
                                type=LayerType.geometry,
                                parent_id=layer_id
                            )
                            object_type_name = feature_layer_name
                    object_uuid : str = "{}"
                    if "uuid" in geo_feature.properties:
                        geo_feature_uuid = geo_feature.properties["uuid"]
                        if isinstance(geo_feature_uuid, str):
                            object_uuid = geo_feature_uuid.replace(" ", "_").lower()
                    object_name : str = f"{layer_name}-{object_uuid}"
                    if "name" in geo_feature.properties:
                        geo_feature_name = geo_feature.properties["name"]
                        if isinstance(geo_feature_name, str):
                            object_name = geo_feature_name
                    if (
                        translate_objects_names is not None and
                        object_name in translate_objects_names
                    ):
                        object_name = translate_objects_names[object_name]
                    if "type" in geo_feature.properties:
                        geo_feature_type = geo_feature.properties["type"]
                        if isinstance(geo_feature_type, int):
                            object_type_name = f"object-type:{geo_layer_name}:{geo_feature_type}"
                        elif isinstance(geo_feature_type, str):
                            object_type_name= geo_feature_type
                    object_id : int
                    if existing_objects:
                        _object_id = get_object_id(
                            object_name=object_name,
                            layer_name=layer_name
                        )
                        if _object_id is not None:
                            object_id = _object_id
                        else:
                            continue
                    else:
                        object_type_id = get_object_type_id(
                            object_type_name=object_type_name,
                            create_if_missing=True
                        )
                        object_id = create_object(
                            object_name=object_name,
                            object_type_id=object_type_id,
                            zone_id=zone_id,
                            layer_id=feature_layer_id
                        )
                    attribute_type_name = "uuid"
                    attribute_type_alias = "UUID"
                    attribute_type_id = get_attribute_type_id(
                        attribute_type_name=attribute_type_name,
                        attribute_type_alias=attribute_type_alias
                    )
                    _ = add_string_attribute(
                        object_id=object_id,
                        attribute_type_id=attribute_type_id,
                        value=object_uuid
                    )
                    for property_name, property_value in geo_feature.properties.items():
                        if property_name in ["type", "uuid", "name"]:
                            continue
                        attribute_type_id = get_attribute_type_id(
                            attribute_type_name=property_name,
                            attribute_type_alias=property_name
                        )
                        if isinstance(property_value, int):
                            _ = add_integer_attribute(
                                object_id=object_id,
                                attribute_type_id=attribute_type_id,
                                value=property_value
                            )
                        elif isinstance(property_value, float):
                            _ = add_float_attribute(
                                object_id=object_id,
                                attribute_type_id=attribute_type_id,
                                value=property_value
                            )
                        else:
                            _ = add_string_attribute(
                                object_id=object_id,
                                attribute_type_id=attribute_type_id,
                                value=str(property_value)
                            )
                    if geo_feature.geometry.type == 'Point' or geo_feature.geometry.type == 'MultiPoint':
                        _ = import_point_item(
                            geometry_item=geo_feature.geometry,
                            asset_id=asset_id,
                            layer_id=feature_layer_id,
                            coordinate_system=geo_layer.coordinate_system,
                            object_id=object_id
                        )
                    elif geo_feature.geometry.type == 'LineString' or geo_feature.geometry.type == 'MultiLineString':
                        _ = import_curve_item(
                            geometry_item=geo_feature.geometry,
                            asset_id=asset_id,
                            layer_id=feature_layer_id,
                            coordinate_system=geo_layer.coordinate_system,
                            object_id=object_id
                        )
                    elif geo_feature.geometry.type == 'Polygon' or geo_feature.geometry.type == 'MultiPolygon':
                        if solid_geometry:
                            _ = import_solid_item(
                                geometry_item=geo_feature.geometry,
                                asset_id=asset_id,
                                layer_id=feature_layer_id,
                                coordinate_system=geo_layer.coordinate_system,
                                object_id=object_id
                            )
                        else:
                            _ = import_surface_item(
                                geometry_item=geo_feature.geometry,
                                asset_id=asset_id,
                                layer_id=feature_layer_id,
                                zone_id=zone_id,
                                coordinate_system=geo_layer.coordinate_system,
                                object_id=object_id
                            )
                    else:
                        raise RuntimeError(f"Unknown geometry type: {geo_feature.geometry.type}")
        else:
            raise RuntimeError(f"Unrecognized asset format: {asset.file_type.name}")

# ---

# TODO: filter assets by extent
def import_geometry_layer(
    layer_name : str,
    zone_id : int,
    features_ids : list[int],
    bounding_box : geometry.BoundingBox | None = None
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        layer_id = session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == layer_name)
        ).first()
        if layer_id is None:
            raise RuntimeError(f"Cannot find layer by name: {layer_name}")
        layer_assets_ids: Sequence[int] | Sequence[None] = session.exec(
            sqlmodel.select(Asset.id)
            .where(Asset.layer_id == layer_id)
            .where(sqlmodel.col(Asset.feature_id)
                .in_(features_ids)
            )
        ).all()
        layer_config = config.get_layer_config(layer_name=layer_name)
        sub_layer_names : dict[str, str] | None = None
        per_type_layer : bool = False
        existing_objects : bool = True
        solid_geometry : bool = False
        translate_objects_names : dict[str, str] | None = None
        if layer_config is not None:
            sub_layer_names = layer_config.sub_layers_names
            per_type_layer = layer_config.per_type_layer
            existing_objects = layer_config.existing_objects
            solid_geometry = layer_config.solid_geometry
            translate_objects_names  = layer_config.translate_objects_names
        for layer_asset_id in layer_assets_ids:
            if layer_asset_id is None:
                continue
            import_geometry_asset(
                asset_id=layer_asset_id,
                base_layer_id=layer_id,
                zone_id=zone_id,
                sub_layer_names=sub_layer_names,
                per_type_layer=per_type_layer,
                existing_objects=existing_objects,
                solid_geometry=solid_geometry,
                translate_objects_names=translate_objects_names,
                bounding_box=bounding_box
            )

# ---
