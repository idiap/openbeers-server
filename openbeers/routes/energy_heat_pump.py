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

from openbeers.models.energy_heat_pump import EnergyHeatPump

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/energy_heat_pump/{energy_heat_pump_id}",
    response_model=EnergyHeatPump | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_heat_pump(
    energy_heat_pump_id : int
) -> EnergyHeatPump | None:
    with sqlmodel.Session(database.engine) as session:
        energy_heat_pump_item: EnergyHeatPump | None = session.exec(
            sqlmodel.select(EnergyHeatPump)
            .where(EnergyHeatPump.id == energy_heat_pump_id)
        ).first()
    return energy_heat_pump_item

# ---

@router.get(
    path="/api/energy_heat_pumps/energy_renovation/{energy_renovation_id}",
    response_model=list[EnergyHeatPump],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_heat_pump_energy_renovation(
    energy_renovation_id : int
) -> list[EnergyHeatPump]:
    with sqlmodel.Session(database.engine) as session:
        energy_heat_pumps : list[EnergyHeatPump] = list(session.exec(
            sqlmodel.select(EnergyHeatPump)
            .where(EnergyHeatPump.energy_renovation_id == energy_renovation_id)
        ).all())
    return energy_heat_pumps

# ---
