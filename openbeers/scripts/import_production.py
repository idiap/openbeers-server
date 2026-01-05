#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import os
import traceback

import polars
from polars.dataframe.frame import DataFrame
import rich
import sqlmodel

from openbeers import attributes, units
from openbeers import config
from openbeers import database
from openbeers import layers
from openbeers import objects
from openbeers.models.attribute import AttributeValueType
from openbeers.models.layer import LayerType
from openbeers.models.object import Object
from openbeers.models.point import Point, PointType
from openbeers.models.power_node import PowerNode
from openbeers.models.power_plant import PowerPlant
from openbeers.scripts.import_world_data import get_canton_zone_id
from openbeers.zones import get_default_extent_id

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportArgumentType=false

# ---

PRODUCTION_FILE = "data_production/photovoltaic_present.csv"

# ---

ATTRIBUTES_COLUMNS : dict[str, AttributeValueType] = {
    "xtf_id" : AttributeValueType.integer,
    "Address" : AttributeValueType.string,
    "PostCode" : AttributeValueType.integer,
    "Municipality" : AttributeValueType.string,
    "BeginningOfOperation" :AttributeValueType.string,
    "InitialPower" : AttributeValueType.float,
    "TotalPower" : AttributeValueType.float,
    "MainCategory" : AttributeValueType.string, 
    "SubCategory" : AttributeValueType.string,
    "PlantCategory" : AttributeValueType.string
}

# ---

ATTRIBUTES_FLOAT_UNIT = "kW"

# ---

COLUMN_MUNICIPALITY_NAME = "Municipality"

# ---

POWER_PLANTS_LAYER_NAME = "power_plants"

# ---

# TODO: link PV instals to municipality

# def import_municipality_plants(
#     municipality_name : str,
#     dataframe: DataFrame
# ) -> None:
#     municipality_zone_id = zones.get_municipality_zone_id(
#         municipality_name=municipality_name,
#         create_if_missing=False
#     )

# ---

def import_power_plants() -> None:
    print("-> Importing power plants")
    file_path = os.path.join(
        config.openbeers_config.data,
        PRODUCTION_FILE
    )
    print(file_path)
    dataframe: DataFrame = polars.read_csv(
        source=file_path,
        has_header=True,
        separator=","
    )
    print(dataframe)
    municipalities_names = (
        dataframe[COLUMN_MUNICIPALITY_NAME]
        .unique()
        .to_list()
    )
    rich.print(municipalities_names)
    canton_zone_id = get_canton_zone_id()
    default_extent_id = get_default_extent_id(
        canton_zone_id=canton_zone_id             
    )
    pv_plant_object_id = objects.get_object_type_id(
        object_type_name="PhotovoltaicPlant",
        create_if_missing=True
    )
    power_plants_layer_id: int | None = layers.get_layer_id(
        layer_name=POWER_PLANTS_LAYER_NAME
    )
    if power_plants_layer_id is None:
        power_plants_layer_id = layers.create_layer(
            name=POWER_PLANTS_LAYER_NAME,
            type=LayerType.geometry,
            parent_id=None
        )
    column_attribute_type_id : dict[str, int] = {}
    kw_unit_id = units.get_unit_id(
        unit_str=ATTRIBUTES_FLOAT_UNIT,
        create_if_missing=True
    )
    with sqlmodel.Session(bind=database.engine) as session:
        for row in dataframe.rows(named=True):
            try:
                xtf_id = int(row["xtf_id"])
                plant_name = f"PhotovoltaicPlant-{xtf_id}"
                print(f"--> adding: {plant_name}")
                plant_object = Object(
                    name=plant_name,
                    object_type_id=pv_plant_object_id,
                    zone_id=canton_zone_id,
                    parent_id=None,
                    layer_id=power_plants_layer_id
                )
                session.add(plant_object)
                session.commit()
                session.refresh(plant_object)
                if plant_object.id is None:
                    raise RuntimeError
                x = float(row["_x"])
                y = float(row["_y"])
                plant_position = Point(
                    point_type=PointType.none,
                    data=f"MULTIPOINT(({x} {y} 0.0))",
                    asset_id=None,
                    layer_id=power_plants_layer_id,
                    extent_id=default_extent_id,
                    object_id=plant_object.id,
                    parent_id=None
                )
                session.add(plant_position)
                session.commit()
                output_power_node: PowerNode = PowerNode(
                    object_id=plant_object.id
                )
                session.add(output_power_node)
                session.commit()
                if output_power_node.id is None:
                    raise RuntimeError
                power_plant: PowerPlant = PowerPlant(
                    object_id=plant_object.id,
                    output_node_id=output_power_node.id
                )
                session.add(power_plant)
                session.commit()
                for column_name, attribute_value_type in ATTRIBUTES_COLUMNS.items():
                    attribute_type_id : int
                    if column_name in column_attribute_type_id:
                        attribute_type_id = column_attribute_type_id[column_name]
                    else:
                        unit_id : int | None = None
                        if attribute_value_type == AttributeValueType.float:
                            unit_id = kw_unit_id
                        attribute_type_id = attributes.get_attribute_type_id(
                            attribute_type_name=column_name,
                            attribute_type_alias=column_name,
                            unit_id=unit_id
                        )
                    if attribute_value_type == AttributeValueType.float:
                        _ = attributes.add_float_attribute(
                            object_id=plant_object.id,
                            attribute_type_id=attribute_type_id,
                            value=float(row[column_name])
                        )
                    elif attribute_value_type == AttributeValueType.integer:
                        _ = attributes.add_integer_attribute(
                            object_id=plant_object.id,
                            attribute_type_id=attribute_type_id,
                            value=int(row[column_name])
                        )
                    elif attribute_value_type == AttributeValueType.string:
                        _ = attributes.add_string_attribute(
                            object_id=plant_object.id,
                            attribute_type_id=attribute_type_id,
                            value=str(row[column_name])
                        )
            except Exception as e:
                print(f"ERROR while processing row: {str(e)}")
                print(traceback.format_exc())

# ---

def delete_power_plants() -> None:
    print("-> Deleting power plants")
    with sqlmodel.Session(bind=database.engine) as session:
        power_plants = session.exec(
            sqlmodel.select(PowerPlant)
        ).all()
        for power_plant in power_plants:
            session.delete(power_plant.output_node)
            for attribute in power_plant.object.attributes:
                session.delete(attribute)
            session.delete(power_plant.object)
            session.delete(power_plant)
        session.commit()
    print("... done")

# ---
