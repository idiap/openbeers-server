#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import fastapi
import sqlmodel

from openbeers import redis

from openbeers.models.asset import Asset
from openbeers.database import engine

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/asset/{asset_id}",
    response_model=Asset | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_asset(asset_id: int) -> Asset | None:
    with sqlmodel.Session(engine) as session:
        return session.exec(
            sqlmodel.select(Asset)
            .where(Asset.id == asset_id)
        ).first()

# ---
