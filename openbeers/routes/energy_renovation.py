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

from openbeers.models.energy_renovation import EnergyRenovation

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/energy_renovation/{energy_renovation_id}",
    response_model=EnergyRenovation | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_renovation(
    energy_renovation_id : int
) -> EnergyRenovation | None:
    with sqlmodel.Session(database.engine) as session:
        energy_renovation_item: EnergyRenovation | None = session.exec(
            sqlmodel.select(EnergyRenovation)
            .where(EnergyRenovation.id == energy_renovation_id)
        ).first()
    return energy_renovation_item

# ---

@router.get(
    path=(
        "/api/energy_renovation"
        "/building/{building_id}"
        "/scenario/{scenario_id}"
        "/year/{scenario_year}"
    ),
    response_model=EnergyRenovation | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_energy_renovation_building_scenario_year(
    building_id : int,
    scenario_id : int,
    scenario_year : int
) -> EnergyRenovation | None:
    with sqlmodel.Session(database.engine) as session:
        energy_renovation_item: EnergyRenovation | None = session.exec(
            sqlmodel.select(EnergyRenovation)
            .where(EnergyRenovation.building_id == building_id)
            .where(EnergyRenovation.scenario_id == scenario_id)
            .where(EnergyRenovation.scenario_year == scenario_year)
        ).first()
    return energy_renovation_item

# ---
