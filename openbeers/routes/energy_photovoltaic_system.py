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

from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/energy_photovoltaic_system/{energy_photovoltaic_system_id}",
    response_model=EnergyPhotovoltaicSystem | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_renovation(
    energy_photovoltaic_system_id : int
) -> EnergyPhotovoltaicSystem | None:
    with sqlmodel.Session(database.engine) as session:
        energy_photovoltaic_system_item: EnergyPhotovoltaicSystem | None = session.exec(
            sqlmodel.select(EnergyPhotovoltaicSystem)
            .where(EnergyPhotovoltaicSystem.id == energy_photovoltaic_system_id)
        ).first()
    return energy_photovoltaic_system_item

# ---

@router.get(
    path="/api/energy_photovoltaic_systems/energy_renovation/{energy_renovation_id}",
    response_model=list[EnergyPhotovoltaicSystem],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_photovoltaic_system_energy_renovation(
    energy_renovation_id : int
) -> list[EnergyPhotovoltaicSystem]:
    with sqlmodel.Session(database.engine) as session:
        energy_photovoltaic_systems : list[EnergyPhotovoltaicSystem] = list(session.exec(
            sqlmodel.select(EnergyPhotovoltaicSystem)
            .where(EnergyPhotovoltaicSystem.energy_renovation_id == energy_renovation_id)
        ).all())
    return energy_photovoltaic_systems

# ---
