#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import datetime
import enum
import os
import traceback
import typing

import polars
import rich
import sqlmodel

from openbeers.citysim import output_file
from openbeers import database
from openbeers import time_series
from openbeers import units
from openbeers.models.building import Building
from openbeers.models.simulation import Simulation, SimulationStatus
from openbeers.citysim.citysim_simulation import (
    get_simulation_directory,
    get_simulation_file_name
)
from openbeers.citysim.output_file import CitySimOutputFileType

# ---

# pyright: strict

# ---

@dataclasses.dataclass
class TimeSeriesFileInfo:

    separator : str

# ---

@enum.unique
class TimeSeriesFileType(enum.Enum):

    csv = TimeSeriesFileInfo(separator=",")
    tsv = TimeSeriesFileInfo(separator="\t")

# ---

@dataclasses.dataclass
class TimeSeriesFileColumnInfo:

    object_id : int
    time_series_type_id : int
    unit_id : int

# ---

# def get_day_data() -> dict[str, TimeSeriesData]:
#     day = 31
#     day_hour = 24 * 13
#     file_path = os.path.join(
#         config.openbeers_config.data,
#         "simulations",
#         "run_3_04_04_15h_vdb_41",
#         "val_de_bagnes_41_climate_rcp26_pv_roof_2040",
#         "simulation_TH.out"
#     )
#     dataframe: DataFrame = polars.read_csv(
#         source=file_path,
#         has_header=True,
#         separator="\t"
#     )
#     rich.print(dataframe.columns)
#     rich.print(dataframe.mean())
#     building : str = "26933(Building-902139-CH503730975261)"
#     electric_cons = dataframe[f'{building}:ElectricConsumption(kWh)']
#     pv_prod = dataframe[f'{building}:SolarPVProduction(Wh)']
#     heating = dataframe[f'{building}:0:Heating(Wh)']
#     print(electric_cons.mean())
#     print(pv_prod.mean())
#     ts_pv_hour_day_avg = TimeSeriesData(
#         name="PV production (average)",
#         data=[]
#     )
#     ts_pv_hour_day_max = TimeSeriesData(
#         name="PV production (maximum)",
#         data=[]
#     )
#     ts_el_cons_day_avg = TimeSeriesData(
#         name="Electric Consumption",
#         data=[]
#     )
#     ts_heating_avg = TimeSeriesData(
#         name="Heating",
#         data=[]
#     )
#     for hour in range(24):
#         #pv_hour_day_avg = pv_prod.gather_every(n=24,offset=hour).sum()/365./1000.
#         ts_pv_hour_day_avg.data.append(float(pv_prod[day_hour + hour])/1000.)
#         #pv_hour_day_max = float(pv_prod.gather_every(n=24,offset=hour).max())/1000.
#         #ts_pv_hour_day_max.data.append(pv_hour_day_max)
#         #el_cons_day_avg =  electric_cons.gather_every(n=24,offset=hour).sum()/365.
#         ts_el_cons_day_avg.data.append(float(electric_cons[day_hour + hour]))
#         #heating_day_avg =heating.gather_every(n=24,offset=hour).sum()/365./1000.
#         ts_heating_avg.data.append(float(heating[day_hour + hour])/1000.)
#         #print(f"{hour}\t{pv_hour_day_avg:.3f}\t{pv_hour_day_max:.3f}\t{el_cons_day_avg:.3f}\t{heating_day_avg:.3f}")
#     day_data : dict[str, TimeSeriesData] = {}
#     day_data["pv_hour_day_avg"] = ts_pv_hour_day_avg
#     day_data["pv_hour_day_max"] = ts_pv_hour_day_max
#     day_data["el_cons_day_avg"] = ts_el_cons_day_avg
#     day_data["ts_heating_avg"] = ts_heating_avg

#     # ---

#     file_path = os.path.join(
#         config.openbeers_config.data,
#         "simulations",
#         "run_3_04_04_15h_vdb_41",
#         "basopra/val_de_bagnes_41_climate_rcp26_pv_roof_2050/df_26933(Building-902139-CH503730975261)_NMC_0100_23_1100_SFH100.csv"
#     )
#     dataframe: DataFrame = polars.read_csv(
#         source=file_path,
#         has_header=True,
#         separator=","
#     )
#     rich.print(dataframe.columns)
#     ts_batt_load = TimeSeriesData(
#         name="Battery Load",
#         data=[]
#     )
#     ts_batt_ev_load = TimeSeriesData(
#         name="Battery EV Load",
#         data=[]
#     )
#     batt_load = dataframe['E_PV_batt_EV']
#     batt_ev_load = dataframe['E_batt_EV_load']
#     for hour in range(24):
#         #batt_load_avg = batt_load.gather_every(n=24,offset=hour).sum()/365.
#         ts_batt_load.data.append(float(batt_load[day_hour + hour]))
#         #batt_ev_load_avg = batt_ev_load.gather_every(n=24,offset=hour).sum()/365.
#         ts_batt_ev_load.data.append(float(batt_ev_load[day_hour + hour]))
#     day_data["batt_load"] = ts_batt_load
#     day_data["batt_ev_load"] = ts_batt_ev_load
#     return day_data

# ---

# def main() -> None:
#     print("-> Importing time-series ...")
#     #simulation_name = "baseline_DeepBlue_TH.tsv"
#     file_name = "baseline_DeepBlue_TH.tsv"
#     file_path = os.path.join(
#         config.openbeers_config.data,
#         "simulations",
#         #simulation_name,
#         file_name
#     )
#     dataframe: DataFrame = polars.read_csv(
#         source=file_path,
#         has_header=True,
#         separator="\t"
#     )
#     rich.print(dataframe.columns)
#     rich.print(dataframe.mean())
#     electric_cons = dataframe['3(972640):ElectricConsumption(kWh)']
#     pv_prod = dataframe['3(972640):SolarPVProduction(Wh)']
#     heating = dataframe['3(972640):0:Heating(Wh)']
#     print(electric_cons.mean())
#     print(pv_prod.mean())
#     for hour in range(24):
#         pv_hour_day_avg = pv_prod.gather_every(n=24,offset=hour).sum()/365./1000.
#         pv_hour_day_max = float(pv_prod.gather_every(n=24,offset=hour).max())/1000.
#         el_cons_day_avg =  electric_cons.gather_every(n=24,offset=hour).sum()/365.
#         heating_day_avg =heating.gather_every(n=24,offset=hour).sum()/365./1000.
#         print(f"{hour}\t{pv_hour_day_avg:.3f}\t{pv_hour_day_max:.3f}\t{el_cons_day_avg:.3f}\t{heating_day_avg:.3f}")

# ---

def get_simulation_year(simulation_id : int) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        year = session.exec(
            sqlmodel.select(Simulation.year)
            .where(Simulation.id == simulation_id)
        ).first()
        return year

# ---

def get_default_timestamps(simulation_id : int) -> list[datetime.datetime]:
    year  = get_simulation_year(simulation_id=simulation_id)
    if year is None:
        raise RuntimeError(f"Cannot get simulation year: {simulation_id}")
    start = datetime.datetime(
        year=year,
        month=1,
        day=1,
    )
    start_plus_1 = start + datetime.timedelta(
        days=0,
        hours=1
    )
    return [start, start_plus_1]

# ---

def import_time_series_file(
    simulation_id: int,
    file_path : str,
    file_type : TimeSeriesFileType,
    column_info_parser : typing.Callable[[str], TimeSeriesFileColumnInfo | None],
    asset_id: int | None = None,
    layer_id: int | None = None,
    interval_id: int | None = None,
    climate_scenario_id: int | None = None,
    scenario_id: int | None = None,
) -> None:
    print(f"-> Importing time series file: {file_path}")
    dataframe: polars.DataFrame = polars.read_csv(
        source=file_path,
        has_header=True,
        separator=file_type.value.separator,
        infer_schema=False
    )
    for column in dataframe.columns:
        print(f"--> Importing column: {column}")
        try:
            column_info = column_info_parser(column)
            if column_info is None:
                continue
            rich.print(column_info)
            data_series : polars.Series = dataframe[column]
            data_float = data_series.cast(polars.Float64).to_list()
            data = typing.cast(
                list[float],
                data_float
            )
            timestamps = get_default_timestamps(simulation_id=simulation_id)
            time_series_id = time_series.create_time_series(
                time_series_type_id=column_info.time_series_type_id,
                data=data,
                timestamps=timestamps,
                asset_id=asset_id,
                layer_id=layer_id,
                object_id=column_info.object_id,
                interval_id=interval_id,
                climate_scenario_id=climate_scenario_id,
                scenario_id=scenario_id,
                simulation_id=simulation_id
            )
            print(f"--> Created TimeSeries object : {time_series_id}")
        except Exception as e:
            print(f"ERROR: parsing column {column}: {str(e)}")
            print(traceback.format_exc())
    print("... done importing time series file.")

# ---

def get_building_object_id(building_id : int) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Building.object_id)
            .where(Building.id == building_id)
        ).first()

# ---

# examples:
# 26930(Building-902138-CH895237183088):0:Ta(celsius)
# 26930(Building-902138-CH895237183088):SolarThermalProduction(Wh)

def column_parser_citysim_building(column_name : str) -> TimeSeriesFileColumnInfo | None:
    if (
        column_name in output_file.COLUMN_NAME_SKIP or
        column_name.isspace() or
        column_name == ""
    ):
        return None
    tokens = column_name.split("(")
    if len(tokens) != 3:
        raise RuntimeError(f"Unsupported column format: {column_name}")
    building_id_str : str = tokens[0]
    building_id = int(building_id_str)
    building_object_id = get_building_object_id(building_id=building_id)
    unit_tokens = tokens[2].split(")")
    if len(unit_tokens) != 2:
        raise RuntimeError(f"Unsupported unit format: {unit_tokens}")
    unit_str = unit_tokens[0]
    for input, output in output_file.UNIT_STR_REPLACE_RULES.items():
        unit_str = unit_str.replace(input, output)
    unit_id: int = units.get_unit_id(
        unit_str=unit_str,
        create_if_missing=True
    )
    middle_tokens : list[str] = tokens[1].split(":")
    time_series_type_name : str
    if len(middle_tokens) == 3:
        thermal_zone_id = int(middle_tokens[1])
        if thermal_zone_id != 0:
            raise RuntimeError("Multiple Thermal zones not (yet) supported")
        time_series_type_name = middle_tokens[2]
    elif len(middle_tokens) == 2:
        time_series_type_name = middle_tokens[1]
    else:
        raise RuntimeError(f"Unsupported column format (middle tokens): {column_name}")
    time_series_type_id : int | None = time_series.get_time_series_type_id(
        time_series_type_name=time_series_type_name
    )
    if time_series_type_id is None:
        time_series_type_id = time_series.create_time_series_type(
            time_series_type_name=time_series_type_name,
            time_series_type_alias=None,
            unit_id=unit_id
        )
    if building_object_id is None:
        raise RuntimeError(f"Cannot find object_id for building: building_id={building_id_str}")
    return TimeSeriesFileColumnInfo(
        object_id=building_object_id,
        time_series_type_id=time_series_type_id,
        unit_id=unit_id
    )

# ---

def import_simulation_time_series(simulation_id : int) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        simulation = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation is None:
            raise RuntimeError(f"Cannot find simulation: simulation_id={simulation_id}")
        if (
            simulation.status == SimulationStatus.completed_processing or 
            simulation.status == SimulationStatus.running_basopra or
            simulation.status == SimulationStatus.completed_basopra
        ):
            raise RuntimeError(f"Time series already imported for simulation_id={simulation_id}")
        output_file_types: list[CitySimOutputFileType] = [
            output_file.CitySimOutputFileType.building_data
        ]
        simulation_directory: str = get_simulation_directory(
            simulation_id=simulation_id,
            create_if_missing=False
        )
        simulation_file_name = get_simulation_file_name()
        simulation_file_prefix = simulation_file_name.split(".")[0]
        simulation_path_prefix: str = os.path.join(
            simulation_directory,
            simulation_file_prefix
        )
        for output_file_type in output_file_types:
            output_file_path = simulation_path_prefix + output_file_type.value.postfix
            if output_file_type.value.data_type == output_file.CitySimOutputDataType.building_time_series:
                import_time_series_file(
                    simulation_id=simulation_id,
                    file_path=output_file_path,
                    file_type=TimeSeriesFileType.tsv,
                    column_info_parser=column_parser_citysim_building
                )
            else:
                raise RuntimeError(f"Unsupported output file type:; {output_file_type.name}")

# ---

def delete_simulation_time_series(simulation_id : int) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        simulation = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
        if simulation is None:
            raise RuntimeError(f"Cannot find simulation: simulation_id={simulation_id}")
        for time_series in simulation.time_series:
            session.delete(time_series)
        session.commit()

# ---

def import_all_simulation_time_series() -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        simulations_ids = session.exec(
            sqlmodel.select(Simulation.id)
            .where(Simulation.status == SimulationStatus.processing)
        ).all()
        for simulation_id in simulations_ids:
            if simulation_id is not None:
                import_simulation_time_series(simulation_id=simulation_id)

# ---
