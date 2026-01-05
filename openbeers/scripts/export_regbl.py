#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import csv
import os

import sqlmodel

from openbeers import attributes
from openbeers import config
from openbeers import database
from openbeers import layers
from openbeers.models.attribute import Attribute, AttributeValueType
from openbeers.models.attribute_type import AttributeType
from openbeers.models.object import Object
from openbeers.scripts.import_buildings import BUILDING_REGISTER_LAYER_NAME

# ---

MISSING_VALUE_PLACEHOLDER = "-"

# ---

def export_zone_regbl_data(
    zone_id : int,
    export_directory : str = "data_export",
    export_prefix : str = "regbl_zone_"
) -> None:
    print(f"-> Exporting Reg BL for zone: {zone_id}")
    with sqlmodel.Session(bind=database.engine) as session:
        building_registry_layer_id: int | None = layers.get_layer_id(
            layer_name=BUILDING_REGISTER_LAYER_NAME
        )
        if building_registry_layer_id is None:
            raise RuntimeError(f"Cannot find layer: {BUILDING_REGISTER_LAYER_NAME}")
        register_entries_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == building_registry_layer_id)
            .where(Object.zone_id == zone_id)
        ).all()
        attribute_type_id_to_name : dict[int, str] = {}
        for register_entry_id in register_entries_ids:
            if register_entry_id is not None:
                attributes_ids = attributes.list_object_attributes_ids(
                    object_id=register_entry_id
                )
                for attribute_id in attributes_ids:
                    attribute_type_id  = session.exec(
                        sqlmodel.select(Attribute.attribute_type_id)
                        .where(Attribute.id == attribute_id)
                    ).first()
                    if attribute_type_id is None:
                        continue
                    if attribute_type_id not in attribute_type_id_to_name:
                        attribute_type_name = session.exec(
                            sqlmodel.select(AttributeType.name)
                            .where(AttributeType.id == attribute_type_id)
                        ).first()
                        if attribute_type_name is not None:
                            attribute_type_id_to_name[attribute_type_id] = attribute_type_name
        attribute_type_ids = attribute_type_id_to_name.keys()
        csv_directory = os.path.join(
            config.openbeers_config.data,
            export_directory
        )
        if not os.path.exists(csv_directory):
            os.mkdir(csv_directory)
        csv_file_path = os.path.join(
            csv_directory,
            f"{export_prefix}{zone_id}"
        )
        with open(csv_file_path, mode="w") as csv_file:
            writer = csv.writer(
                csv_file,
                delimiter=","
            )
            header_row: list[str] = [
                attribute_type_id_to_name[attribute_type_id]
                for attribute_type_id in attribute_type_ids
            ]
            writer.writerow(header_row)
            for register_entry_id in register_entries_ids:
                if register_entry_id is not None:
                    print(f"-> exporting registry entry: {register_entry_id}")
                    row: list[str | int | float] = []
                    for attribute_type_id in attribute_type_ids:
                        attribute = session.exec(
                            sqlmodel.select(Attribute)
                            .where(Attribute.attribute_type_id == attribute_type_id)
                            .where(Attribute.object_id == register_entry_id)
                        ).first()
                        if attribute is None:
                            row.append(MISSING_VALUE_PLACEHOLDER)
                        elif (  attribute.value_type == AttributeValueType.float and
                                attribute.value_float is not None
                        ):
                            row.append(attribute.value_float)
                        elif (  attribute.value_type == AttributeValueType.integer and
                                attribute.value_integer is not None
                        ):
                            row.append(attribute.value_integer)
                        elif (  attribute.value_type == AttributeValueType.string and
                                attribute.value_string is not None
                        
                        ):
                            row.append(attribute.value_string)
                        else:
                            row.append(MISSING_VALUE_PLACEHOLDER)
                    writer.writerow(row)

# ---
