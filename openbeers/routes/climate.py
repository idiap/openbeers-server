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

from openbeers.models.climate import Climate

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/climate/{climate_id}",
    response_model=Climate | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_climate(climate_id : int) -> Climate | None:
    with sqlmodel.Session(database.engine) as session:
        climate_item: Climate | None = session.exec(
            sqlmodel.select(Climate)
            .where(Climate.id == climate_id)
        ).first()
    return climate_item

# ---

@router.get(
    path="/api/climates",
    response_model=list[Climate] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_climates() -> list[Climate]:
    with sqlmodel.Session(database.engine) as session:
        climates: list[Climate] = list(session.exec(
            sqlmodel.select(Climate)
        ).all())
    return climates

# ---
