#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import requests

import pydantic
import rich
import tqdm

from openbeers.geometry import BoundingBox, CoordinateSystem
from openbeers.models.layer import LayerType

from openbeers.attributes import (
    add_float_attribute,
    add_integer_attribute,
    add_string_attribute,
    get_attribute_type_id
)
from openbeers.layers import create_layer
from openbeers.objects import create_object, get_object_type_id

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

# ---

# TODO use MADD OFS source

# ---

API_URL = "https://api3.geo.admin.ch/rest/services/api/MapServer/"
API_LAYER_NAME = "ch.bfs.gebaeude_wohnungs_register"
LAYER_NAME = "ch.bfs.building_register"
OBJECT_TYPE = "building_register_entry"

# ---

class APIField(pydantic.BaseModel):

    name : str
    type : str
    alias : str
    values : list[typing.Any]

# ---

class APIFields(pydantic.BaseModel):

    id : str
    name : str
    fields : list[APIField]

# ---


class APIGeometry(pydantic.BaseModel):

    type : str
    coordinates : list[float]

# ---

class APIFeature(pydantic.BaseModel):

    type : str
    featureId : str
    bbox : list[float]
    layerBodId : str
    layerName : str
    geometry : APIGeometry
    properties : dict[str, typing.Any]

# ---

def get_api_fields() -> APIFields:
    request_url = API_URL + API_LAYER_NAME
    response = requests.get(request_url)
    api_fields = APIFields(**response.json())
    return api_fields

# ---

# TODO dataset, features, extent and interval

def get_api_features(bounding_box : BoundingBox) -> list[APIFeature]:
    request_url = API_URL
    request_url += "identify?"
    request_url += "geometryType=esriGeometryEnvelope&"
    esri_bounding_box = f"{int(bounding_box.min_x)},"
    esri_bounding_box += f"{int(bounding_box.min_y)},"
    esri_bounding_box += f"{int(bounding_box.max_x)},"
    esri_bounding_box += f"{int(bounding_box.max_y)}"
    request_url += f"geometry={esri_bounding_box}&"
    request_url += "imageDisplay=500,600,96&"
    request_url += f"mapExtent={esri_bounding_box}&"
    request_url += "tolerance=1&"
    request_url += f"layers=all:{API_LAYER_NAME}&"
    request_url += "geometryFormat=geojson"
    response = requests.get(request_url)
    print(request_url)
    json_data = response.json()
    api_features : list[APIFeature] = []
    if (isinstance(json_data, dict) and 
        'results' in json_data and 
        isinstance(json_data['results'], list)
    ):
        json_features = json_data['results']
        for json_feature in json_features:
            api_feature = APIFeature(**json_feature)
            api_features.append(api_feature)
    return api_features

# ---

def import_reg_bl(
    zone_bounding_box : BoundingBox,
    zone_id : int
) -> None:
    zone_bounding_box = zone_bounding_box.to_coordinate_system(CoordinateSystem.LV03)
    api_fields = get_api_fields()
    for api_field in tqdm.tqdm(
        api_fields.fields,
        desc="Building registry"
    ):
        attribute_type_id = get_attribute_type_id(
            attribute_type_name=api_field.name,
            attribute_type_alias=api_field.alias
        )
    api_features = get_api_features(bounding_box=zone_bounding_box)
    reg_bl_object_type_id = get_object_type_id(
        object_type_name=OBJECT_TYPE,
        create_if_missing=True
    )
    layer_id = create_layer(
        name=LAYER_NAME,
        type=LayerType.geometry
    )
    for api_feature in api_features:
        # layer_name = api_feature.layerName
        # layer_name = layer_name.lower()
        # layer_name = layer_name.replace(" ", "")
        # layer_name = layer_name.replace("ö", "oe")
        # layer_name = layer_name.replace("ü", "ue")
        # layer_name = layer_name.replace("ä", "ae")
        # layer_name = f"{api_feature.layerBodId}:{layer_name}"
        # layer_id = create_layer(
        #     name=layer_name,
        #     type=LayerType.geometry
        # )
        object_id = create_object(
            object_name=api_feature.featureId,
            object_type_id=reg_bl_object_type_id,
            zone_id=zone_id,
            layer_id=layer_id
        )
        for property_name, property_value in api_feature.properties.items():
            attribute_type_id = get_attribute_type_id(
                attribute_type_name=property_name
            )
            if (isinstance(property_value, list) and
                len(property_value) == 1
            ):
                property_value = property_value[0]
            if isinstance(property_value, str):
                _ = add_string_attribute(
                    object_id=object_id,
                    attribute_type_id=attribute_type_id,
                    value=property_value,
                )
            elif isinstance(property_value, int):
                _ = add_integer_attribute(
                    object_id=object_id,
                    attribute_type_id=attribute_type_id,
                    value=property_value,
                )
            elif isinstance(property_value, float):
                _ = add_float_attribute(
                    object_id=object_id,
                    attribute_type_id=attribute_type_id,
                    value=property_value,
                )
            elif property_value is None:
                pass
            else:
                rich.print(f"WARNING: cannot import {property_name} = {property_value}")

# ---