#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import pathlib
import typing

import fiona # type:ignore
import rich
import tqdm

from openbeers import geometry

# ---

# pyright: strict 
# pyright: reportMissingTypeStubs=false
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false
# pyright: reportOptionalMemberAccess=false
# pyright: reportUnknownArgumentType=false

# ---

TRANSLATE_PROPERTY_NAME = {
    "UUID" : "uuid",
    "uuid" : "uuid",
    "NAME" : "name",
    "Name" : "name",
    "name" : "name",
    "TYPE" : "type",
    "Type" : "type",
    "type" : "type",
    "OBJEKTART" : "type",
    "objektart" : "type",
}

# ---

@dataclasses.dataclass
class GeoFeature:

    geometry : fiona.Geometry
    properties : dict[str, str | int | float]

# ---

@dataclasses.dataclass
class GeoLayer:

    name : str
    coordinate_system : geometry.CoordinateSystem
    features : list[GeoFeature]

# ---

@dataclasses.dataclass
class GeoData:

    layers : dict[str, GeoLayer]

# ---

def list_geo_layers(file_path : pathlib.Path) -> list[str] | None:
    """ List the names of the layers in a geo data file. """
    fiona_layers : typing.Any = fiona.listlayers(file_path)
    if isinstance(fiona_layers, list):
        return fiona_layers
    return None

# ---

def import_geodata(
    file_path : pathlib.Path,
    layer_names : list[str] | None = None,
    bounding_box : geometry.BoundingBox | None = None
) ->  GeoData:
    print(f"Loading: {file_path}")
    geodata = GeoData(layers={})
    if layer_names is None:
        fiona_layers : typing.Any = fiona.listlayers(file_path)
        if isinstance(fiona_layers, list):
            layer_names = fiona_layers
        else:
            layer_names = []
    for layer_name in layer_names:
        rich.print(f" -> {layer_name}")
        collection : fiona.Collection
        with fiona.open(
            fp=file_path, 
            layer=layer_name
        ) as collection:
            iterator = collection
            coordinate_system : geometry.CoordinateSystem
            if isinstance(iterator.crs.data, dict) and 'init' in iterator.crs.data:
                iterator_crs = iterator.crs.data['init']
                assert isinstance(iterator_crs, str)
                coordinate_system = geometry.CoordinateSystem(
                    iterator_crs.upper()
                )
            else:
                coordinate_system = geometry.CoordinateSystem.LV95
            if bounding_box is not None:
                bounding_box = bounding_box.to_coordinate_system(
                    coordinate_system=coordinate_system
                )
                iterator = collection.filter(
                    bbox=bounding_box.to_tuple()
                )
            geo_layer = GeoLayer(
                name=layer_name,
                coordinate_system=coordinate_system,
                features=[],
            )
            for feature in tqdm.tqdm(
                iter(iterator),
                desc=f"Loading geo-layer: {layer_name}"
            ):
                feature_properties : dict[str, str | int | float] = {}
                for property_name, property_value in feature.properties.items():
                    if property_name in TRANSLATE_PROPERTY_NAME:
                        property_name = TRANSLATE_PROPERTY_NAME[property_name]
                    else:
                        assert isinstance(property_name, str)
                        property_name = property_name.lower()
                    if property_value is not None:
                        if (not isinstance(property_value, str) and
                            not isinstance(property_value, int) and
                            not isinstance(property_value, float) 
                        ):
                            property_value = str(property_value)
                        feature_properties[property_name] = property_value
                #rich.print(feature_properties)
                geo_feature = GeoFeature(
                    geometry=feature.geometry,
                    properties=feature_properties
                )
                geo_layer.features.append(geo_feature)
            geodata.layers[layer_name] = geo_layer
    return geodata

# ---