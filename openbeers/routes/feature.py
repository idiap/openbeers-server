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

from openbeers.models.feature import Feature

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/feature/{feature_id}",
    response_model=Feature | None
)
@redis.cache_response()
async def read_feature(feature_id: int) -> Feature | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Feature)
            .where(Feature.id == feature_id)
        ).first()

# ---
