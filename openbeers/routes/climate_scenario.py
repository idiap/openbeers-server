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

from openbeers.models.climate_scenario import ClimateScenario

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/climate_scenario/{climate_scenario_id}",
    response_model=ClimateScenario | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_climate_scenario(climate_scenario_id : int) -> ClimateScenario | None:
    with sqlmodel.Session(database.engine) as session:
        climate_scenario_item: ClimateScenario | None = session.exec(
            sqlmodel.select(ClimateScenario)
            .where(ClimateScenario.id == climate_scenario_id)
        ).first()
    return climate_scenario_item

# ---

@router.get(
    path="/api/climate_scenarios",
    response_model=list[ClimateScenario] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_climate_scenarios() -> list[ClimateScenario]:
    with sqlmodel.Session(database.engine) as session:
        climate_scenarios: list[ClimateScenario] = list(session.exec(
            sqlmodel.select(ClimateScenario)
        ).all())
    return climate_scenarios

# ---
