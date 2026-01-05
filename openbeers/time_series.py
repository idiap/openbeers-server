#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import datetime
import math
import typing

import polars
import sqlalchemy
import sqlalchemy.dialects.postgresql
import sqlmodel

from openbeers.models.time_series import TimeSeries
from openbeers.models.time_series_type import TimeSeriesType

from openbeers import database, units

# ---

# pyright: strict
# pyright: reportArgumentType=false
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportUnknownVariableType=false

# ---

@dataclasses.dataclass
class TimeSeriesInfo:

    id : int
    scenario_id : int | None
    simulation_id : int | None
    unit : str
    num_values : int
    value_min : float
    value_max : float
    value_avg : float
    value_sum : float
    time_start : datetime.datetime
    time_delta : datetime.timedelta

# ---

def get_time_series_type_id(
    time_series_type_name : str,
) -> int | None:
    with sqlmodel.Session(database.engine) as session:
        time_series_type_id = session.exec(
            sqlmodel.select(TimeSeriesType.id)
            .where(TimeSeriesType.name == time_series_type_name)
        ).first()
        if time_series_type_id is not None:
            return time_series_type_id
        time_series_type_id = session.exec(
            sqlmodel.select(TimeSeriesType.id)
            .where(TimeSeriesType.alias == time_series_type_name)
        ).first()
        if time_series_type_id is not None:
            return time_series_type_id
    return None

# ---

def create_time_series_type(
    time_series_type_name : str,
    time_series_type_alias : str | None = None,
    unit_id : int | None = None,
) -> int:
    with sqlmodel.Session(database.engine) as session:
        if time_series_type_alias is None:
            time_series_type_alias = time_series_type_name
        time_series_type = TimeSeriesType(
            name=time_series_type_name,
            alias=time_series_type_alias,
            unit_id=unit_id
        )
        session.add(time_series_type)
        session.commit()
        session.refresh(time_series_type)
        if time_series_type.id is None:
            raise RuntimeError(f"Cannot insert time series type in database: {time_series_type_name}")
        return time_series_type.id

# ---

def get_time_series_type_unit_id(
    time_series_type_id : int
) -> int | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(TimeSeriesType.unit_id)
            .where(TimeSeriesType.id == time_series_type_id)
        ).first()

# ---

def create_time_series(
    time_series_type_id : int,
    data : list[float],
    timestamps : list[datetime.datetime],
    asset_id : int | None = None,
    layer_id : int | None = None,
    object_id : int | None = None,
    interval_id : int | None  = None,
    climate_scenario_id : int | None = None,
    scenario_id : int | None = None,
    simulation_id  : int | None = None
) -> int:
    with sqlmodel.Session(database.engine) as session:
        time_series_item: TimeSeries = TimeSeries(
            time_series_type_id=time_series_type_id,
            data=sqlalchemy.dialects.postgresql.array(data),
            timestamp=sqlalchemy.dialects.postgresql.array(timestamps),
            asset_id=asset_id,
            layer_id=layer_id,
            object_id=object_id,
            interval_id=interval_id,
            climate_scenario_id=climate_scenario_id,
            scenario_id=scenario_id,
            simulation_id=simulation_id
        )
        session.add(time_series_item)
        session.commit()
        session.refresh(time_series_item)
        if time_series_item.id is None:
            raise RuntimeError("Cannot insert TimeSeries")
        return time_series_item.id
# ---

def copy_time_series(
    source_object_id : int,
    destination_object_id : int,
    scale : float = 1.0
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        time_series_items = session.exec(
            sqlmodel.select(TimeSeries)
            .where(TimeSeries.object_id == source_object_id)
        ).all()
        for time_series_original in time_series_items:
            try:
                scaled_data : list[float] = []
                if time_series_original.id is None:
                    continue
                time_series_data = get_time_series_data(
                    time_series_id=time_series_original.id
                )
                if time_series_data is None:
                    continue
                for datum in time_series_data:
                    datum = float(datum)
                    scaled_data.append(datum * scale)
                time_series_copy = TimeSeries(
                    time_series_type_id=time_series_original.time_series_type_id,
                    data=scaled_data,
                    timestamp=time_series_original.timestamp,
                    asset_id=time_series_original.asset_id,
                    layer_id=time_series_original.layer_id,
                    object_id=destination_object_id,
                )
                session.add(time_series_copy)
            except Exception as _:
                print(f"WARING: cannot copy time series: {time_series_original.id}")
        session.commit()

# ---

def get_time_series_data(
    time_series_id : int
) -> list[float] | None:
    with sqlmodel.Session(database.engine) as session:
        time_series_data = typing.cast(
            list[float] | None,
            session.exec(
                sqlmodel.select(TimeSeries.data) # type:ignore
                .where(TimeSeries.id == time_series_id)
            ).first()
        )
        if time_series_data is None:
            return None
            #raise RuntimeError(f"cannot find time series: {time_series_id}")
        return time_series_data

# ---

def get_time_series_timestamps(
    time_series_id : int
) -> list[datetime.datetime]:
    with sqlmodel.Session(database.engine) as session:
        time_series_timestamps : list[datetime.datetime] | None = typing.cast(
            list[datetime.datetime] | None,
            session.exec(
                sqlmodel.select(TimeSeries.timestamp) # type:ignore
                .where(TimeSeries.id == time_series_id)
            ).first()
        )
        if time_series_timestamps is None:
            raise RuntimeError(f"cannot find time series: {time_series_id}")
        return time_series_timestamps

# ---

def get_time_series_id(
    time_series_type_id : int,
    object_id : int,
    simulation_id : int | None = None
) -> int | None:
    with sqlmodel.Session(database.engine) as session:
        if simulation_id is None:
            return session.exec(
                sqlmodel.select(TimeSeries.id)
                .where(TimeSeries.time_series_type_id == time_series_type_id)
                .where(TimeSeries.object_id == object_id)
            ).first()
        else:
            return session.exec(
                sqlmodel.select(TimeSeries.id)
                .where(TimeSeries.time_series_type_id == time_series_type_id)
                .where(TimeSeries.object_id == object_id)
                .where(TimeSeries.simulation_id == simulation_id)
            ).first()

# ---

# pyright: reportPossiblyUnboundVariable=false
# TODO: re-write, cleaner

def get_time_series_dataframe(
    time_series_id : int,
    include_timestamps : bool = True
) -> polars.DataFrame | None:
    time_series_data = get_time_series_data(
        time_series_id=time_series_id
    )
    if time_series_data is None:
        return None
    if include_timestamps:
        time_series_timestamps = get_time_series_timestamps(
            time_series_id=time_series_id
        )
        return polars.DataFrame(
            data={
                "timestamps" : time_series_timestamps,
                "data" : time_series_data
            }
        )
    else:
        return polars.DataFrame(
            data={
                "data" : time_series_data
            }
        )

# ---

def get_object_time_series_infos(
    object_id : int | None,
    simulation_id  : int | None = None
) -> dict[str, TimeSeriesInfo]:
    if object_id is not None:
        time_series_info_items : dict[str, TimeSeriesInfo] = {}
        with sqlmodel.Session(database.engine) as session:
            time_series_tuple_ids = session.exec(
                sqlmodel.select(
                    TimeSeries.id,
                    TimeSeries.time_series_type_id,
                    TimeSeries.scenario_id,
                    TimeSeries.simulation_id
                )
                .where(TimeSeries.object_id == object_id)
                .where(TimeSeries.simulation_id == simulation_id)
            ).all()
            for (
                time_series_id, 
                time_series_type_id, 
                time_series_scenario_id, 
                time_series_simulation_id
            ) in time_series_tuple_ids:
                try:
                    if time_series_id is None:
                        continue
                    time_series_type_name: str | None = session.exec(
                        sqlmodel.select(TimeSeriesType.name)
                        .where(TimeSeriesType.id == time_series_type_id)
                    ).first()
                    if time_series_type_name is None:
                        continue
                    dataframe = get_time_series_dataframe(
                        time_series_id=time_series_id,
                        include_timestamps=False
                    )
                    if dataframe is None:
                        continue
                    unit_id = get_time_series_type_unit_id(
                        time_series_type_id=time_series_type_id
                    )
                    unit_pretty = ""
                    if unit_id is not None:
                        unit_pretty = units.get_unit_pretty(unit_id=unit_id)
                    timestamps = get_time_series_timestamps(
                        time_series_id=time_series_id,
                    )
                    time_start : datetime.datetime = timestamps[0]
                    time_second : datetime.datetime = timestamps[1]
                    time_delta : datetime.timedelta = time_second - time_start
                    time_series_info = TimeSeriesInfo(
                        id=time_series_id,
                        scenario_id=time_series_scenario_id,
                        simulation_id=time_series_simulation_id,
                        unit=unit_pretty,
                        num_values=dataframe.height,
                        value_min=dataframe["data"].min(), # type:ignore
                        value_avg=dataframe["data"].mean(), # type:ignore
                        value_max=dataframe["data"].max(), # type:ignore
                        value_sum=dataframe["data"].sum(),
                        time_start=time_start,
                        time_delta=time_delta,
                    )
                    if (
                        math.isnan(time_series_info.value_min) or
                        math.isnan(time_series_info.value_avg) or
                        math.isnan(time_series_info.value_max) or
                        math.isnan(time_series_info.value_sum)
                    ):
                        print(f"WARNING NaN value in time_series: {time_series_id}")
                        continue
                    time_series_info_items[time_series_type_name] = time_series_info
                except Exception as e:
                    print(f"WARNING cannot serialize time_series: {time_series_id}")
                    print(f"-> {str(e)}")
        if len(time_series_info_items) == 0:
            return {}
        return time_series_info_items
    else:
        return {}

# ---

# TODO: what to do with global time series?

def delete_all_time_series() -> None:
    with sqlmodel.Session(database.engine) as session:
        time_series_types = session.exec(
            sqlmodel.select(TimeSeriesType)
        ).all()
        for time_series_type in time_series_types:
            if (
                time_series_type.name == 'energy-dist-dhn' or 
                time_series_type.name == 'energy-dist-electricity' or 
                time_series_type.name == 'energy-dist-gaz' or 
                time_series_type.name == 'energy-prod-pv'
            ):
                continue
            for time_series in time_series_type.time_series:
                session.delete(time_series)
            session.delete(time_series_type)
            session.commit()

# ---
