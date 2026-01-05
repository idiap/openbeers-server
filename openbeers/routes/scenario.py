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

from openbeers.models.scenario import Scenario
from openbeers.models.climate_scenario import ClimateScenario
from openbeers.models.climate import Climate

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/scenario/",
    response_model=list[Scenario],
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_scenario_all() -> list[Scenario]:
    with sqlmodel.Session(database.engine) as session:
        return list(session.exec(
            sqlmodel.select(Scenario)
        ).all())

# ---

@router.get(
    path="/api/climate_scenario/",
    response_model=list[ClimateScenario],
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_climate_scenario_all() -> list[ClimateScenario]:
    with sqlmodel.Session(database.engine) as session:
        return list(session.exec(
            sqlmodel.select(ClimateScenario)
        ).all())

# ---

@router.get(
    path="/api/climate/",
    response_model=list[Climate],
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_climate_all() -> list[Climate]:
    with sqlmodel.Session(database.engine) as session:
        return list(session.exec(
            sqlmodel.select(Climate)
        ).all())

# ---
