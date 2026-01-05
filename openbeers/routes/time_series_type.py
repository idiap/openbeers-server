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

from openbeers.models.time_series_type import TimeSeriesType

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/time_series_type/{time_series_type_id}",
    response_model=TimeSeriesType | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_type(time_series_type_id : int) -> TimeSeriesType | None:
    with sqlmodel.Session(database.engine) as session:
        time_series_type_item: TimeSeriesType | None = session.exec(
            sqlmodel.select(TimeSeriesType)
            .where(TimeSeriesType.id == time_series_type_id)
        ).first()
    return time_series_type_item

# ---

@router.get(
    path="/api/time_series_types",
    response_model=list[TimeSeriesType] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_time_series_types() -> list[TimeSeriesType]:
    with sqlmodel.Session(database.engine) as session:
        time_series_type_item: list[TimeSeriesType] = list(session.exec(
            sqlmodel.select(TimeSeriesType)
        ).all())
    return time_series_type_item

# ---
