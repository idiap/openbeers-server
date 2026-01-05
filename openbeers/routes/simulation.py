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

from openbeers.models.simulation import Simulation

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/simulation/{simulation_id}",
    response_model=Simulation | None,
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_simulation(simulation_id : int) -> Simulation | None:
    with sqlmodel.Session(database.engine) as session:
        simulation_item: Simulation | None = session.exec(
            sqlmodel.select(Simulation)
            .where(Simulation.id == simulation_id)
        ).first()
    return simulation_item

# ---

@router.get(
    path="/api/simulations",
    response_model=list[Simulation] | None,
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_simulations() -> list[Simulation]:
    with sqlmodel.Session(database.engine) as session:
        simulations: list[Simulation] = list(session.exec(
            sqlmodel.select(Simulation)
        ).all())
    return simulations

# ---
