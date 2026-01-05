#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from dataclasses import dataclass
import datetime
import os
import csv
import pathlib

import sqlmodel

from openbeers import config, database
from openbeers.models.layer import LayerType
from openbeers.models.object_type import ObjectType
from openbeers.models.object import Object
from openbeers.models.asset import Asset

from openbeers import layers
from openbeers import units
from openbeers import time_series

# ---

# pyright: strict
# pyright: reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false
# pyright: reportArgumentType=false
# pyright: reportAny=false

# ---

ASSETS_NAMES : list[str] = [
    "dist_dhn_2024_10_08",
    "dist_electricity_2024_10_08",
    "dist_gaz_2024_10_08",
    "prod_pv_2024_11_12",
]

DATA_COLUMN_START : dict[str, int] = {
    "dist_dhn_2024_10_08" : 3,
    "dist_electricity_2024_10_08" : 2,
    "dist_gaz_2024_10_08" : 3,
    "prod_pv_2024_11_12" : 2,
}

FACTOR = 1000.0

# ---

@dataclass
class EnergyLayer:

    layer_name : str
    energy_type : str
    csv_file_path : str
    layer_id : int
    asset_id : int

# ---

def create_energy_layers() -> list[EnergyLayer]:
    energy_layers : list[EnergyLayer] = []
    energy_base_layer_id = layers.create_layer(
        name="energy",
        type=LayerType.data
    )
    with sqlmodel.Session(bind=database.engine) as session:
        assets = session.exec(
            sqlmodel.select(Asset)
            .where(sqlmodel.col(Asset.name).in_(ASSETS_NAMES))
        ).all()
        for asset in assets:
            file_type_tokens = asset.name.split("_")
            layer_name = f"{file_type_tokens[0]}-{file_type_tokens[1]}"
            file_path = os.path.join(config.openbeers_config.data, asset.file_path_relative)
            layer_id = layers.create_layer(
                name=f"energy:{layer_name}",
                type=LayerType.data,
                parent_id=energy_base_layer_id
            )
            asset.layer_id = layer_id
            session.commit()
            if asset.id is None:
                raise RuntimeError("Asset with null id")
            energy_layer = EnergyLayer(
                layer_name=layer_name,
                energy_type=f"energy-{layer_name}",
                csv_file_path=file_path,
                layer_id=layer_id,
                asset_id=asset.id 
            )
            energy_layers.append(energy_layer)
    return energy_layers

# ---

@dataclass
class CommuneEnergyData:

    commune_name : str
    year_row : list[int]
    data_row : list[float]

# ---

def load_energy_data_file(file_path : str) -> list[CommuneEnergyData]:
    energy_data : list[CommuneEnergyData] = []
    year_row : list[int] = []
    file_stem =pathlib. Path(file_path).stem
    data_column_start = DATA_COLUMN_START[file_stem]
    with open(file=file_path, newline='') as csv_file:
        csv_reader = csv.reader(csv_file, delimiter=',')
        for i, row in enumerate(csv_reader):
            if i == 0:
                for j in range(data_column_start, len(row)):
                    year_row.append(int(row[j]))
            else:
                commune_name = str(row[1])
                data_row : list[float] = []
                for j in range(data_column_start, len(row)):
                    try:
                        data_row.append(float(row[j].replace("'", "")) * FACTOR)
                    except Exception as _:
                        data_row.append(-1.0)
                commune_energy_data = CommuneEnergyData(
                    commune_name=commune_name,
                    year_row=year_row,
                    data_row=data_row
                )
                energy_data.append(commune_energy_data)
    return energy_data

# ---

def add_energy_time_series(
    energy_layer : EnergyLayer, 
    energy_data : CommuneEnergyData
) -> int:
    with sqlmodel.Session(database.engine) as session:
        municipality_object_type_id = session.exec(
            sqlmodel.select(ObjectType.id)
            .where(ObjectType.name=='Municipality')
        ).first()
        if municipality_object_type_id is None:
            raise RuntimeError("Cannot find municipality object type")
        municipality_id = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.name == energy_data.commune_name)
            .where(Object.object_type_id == municipality_object_type_id)
        ).first()
        if municipality_id is None:
            raise RuntimeError(f"Cannot find municipality : {energy_data.commune_name}")
        timestamps = [
            datetime.datetime(year=year, month=1, day=1) 
            for year in energy_data.year_row
        ]
        time_series_type_id: int | None = time_series.get_time_series_type_id(
            time_series_type_name=energy_layer.energy_type,
        )
        if time_series_type_id is None:
            time_series_type_id = time_series.create_time_series_type(
                time_series_type_name=energy_layer.energy_type,
                unit_id=units.get_unit_id("kWh")
            )
        timestamps_inc_order = timestamps.copy()
        timestamps_inc_order.reverse()
        data_inc_order = energy_data.data_row.copy()
        data_inc_order.reverse()
        time_series_item_id = time_series.create_time_series(
            time_series_type_id=time_series_type_id,
            data=data_inc_order,
            timestamps=timestamps_inc_order,
            asset_id=energy_layer.asset_id,
            layer_id=energy_layer.layer_id,
            object_id=municipality_id,
        )
        return time_series_item_id

# ---

def import_sefh_data() -> None:
    print('-> Import SEFH data:')
    energy_layers = create_energy_layers()
    for energy_layer in energy_layers:
        print(energy_layer.layer_name)
        energy_data = load_energy_data_file(file_path=energy_layer.csv_file_path)
        for energy_data_item in energy_data:
            _ = add_energy_time_series(
                energy_layer=energy_layer,
                energy_data=energy_data_item
            )
    
# ---
