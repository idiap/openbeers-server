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

from openbeers.models.extent import Extent

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/extent/{extent_id}",
    response_model=Extent | None
)
@redis.cache_response()
async def get_extent(extent_id: int) -> Extent | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Extent)
            .where(Extent.id == extent_id)
        ).first()

# ---
