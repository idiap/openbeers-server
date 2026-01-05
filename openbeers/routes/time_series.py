#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import fastapi
import sqlmodel

from openbeers import database
from openbeers import redis

from openbeers.models.time_series import TimeSeries
from openbeers.time_series import TimeSeriesInfo, get_object_time_series_infos
from openbeers.routes.response_status import ResponseMessage, ResponseStatus

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/time_series/{time_series_id}",
    response_model=TimeSeries | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series(time_series_id : int) -> TimeSeries | None:
    with sqlmodel.Session(database.engine) as session:
        time_series_item: TimeSeries | None = session.exec(
            sqlmodel.select(TimeSeries)
            .where(TimeSeries.id == time_series_id)
        ).first()
    return time_series_item

# ---

@router.get(
    path="/api/time_series/info/object/{object_id}",
    response_model=dict[str, TimeSeriesInfo],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_info_object(
    object_id : int
) -> dict[str, TimeSeriesInfo]:
    return get_object_time_series_infos(
        object_id=object_id
    )

# ---

@router.get(
    path="/api/time_series/info/object/{object_id}/simulation/{simulation_id}",
    response_model=dict[str, TimeSeriesInfo],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_info_object_simulation(
    object_id : int,
    simulation_id : int
) -> dict[str, TimeSeriesInfo]:
    return get_object_time_series_infos(
        object_id=object_id,
        simulation_id=simulation_id
    )

# ---

@router.get(
    path="/api/time_series/{time_series_type_id}/object/{object_id}/simulation/{simulation_id}",
    response_model=TimeSeries | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_type_id_object_id_simulation_id(
    time_series_type_id : int,
    object_id : int,
    simulation_id : int
) -> TimeSeries | None:
    with sqlmodel.Session(database.engine) as session:
        time_series_item: TimeSeries | None = session.exec(
            sqlmodel.select(TimeSeries)
            .where(TimeSeries.time_series_type_id == time_series_type_id)
            .where(TimeSeries.object_id == object_id)
            .where(TimeSeries.simulation_id == simulation_id)
        ).first()
    return time_series_item

# ---

@router.get(
    path="/api/time_series_s/object/{object_id}/simulation/{simulation_id}",
    response_model=list[TimeSeries],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_object_id_simulation_id(
    object_id : int,
    simulation_id : int
) -> list[TimeSeries]:
    with sqlmodel.Session(database.engine) as session:
        time_series_items: list[TimeSeries] = list(session.exec(
            sqlmodel.select(TimeSeries)
            .where(TimeSeries.object_id == object_id)
            .where(TimeSeries.simulation_id == simulation_id)
        ).all())
    return time_series_items

# ---

@router.post(
    path="/api/time_series/add/{token}",
    response_model=ResponseMessage,
    response_model_exclude_none=True
)
async def add_time_series(time_series : TimeSeries, token : str) -> ResponseMessage:
    try:
        if token != "token1234":
            raise RuntimeError("Incorrect token")
        with sqlmodel.Session(database.engine) as session:
            time_series.id = None
            session.add(time_series)
            session.commit()
            session.refresh(time_series)
        return ResponseMessage(
            status=ResponseStatus.success,
            id=time_series.id
        )
    except Exception as e:
        return ResponseMessage(
            status=ResponseStatus.error,
            message=f"ERROR: {str(e)}"
        )

# ---
