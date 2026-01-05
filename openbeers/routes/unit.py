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

from openbeers.models.unit import Unit

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/unit/{unit_id}",
    response_model=Unit | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_unit(unit_id : int) -> Unit | None:
    with sqlmodel.Session(database.engine) as session:
        unit_item: Unit | None = session.exec(
            sqlmodel.select(Unit)
            .where(Unit.id == unit_id)
        ).first()
    return unit_item

# ---

@router.get(
    path="/api/units",
    response_model=list[Unit] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_units() -> list[Unit]:
    with sqlmodel.Session(database.engine) as session:
        units: list[Unit] = list(session.exec(
            sqlmodel.select(Unit)
        ).all())
    return units

# ---
