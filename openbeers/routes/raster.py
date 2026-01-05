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

from openbeers.models.raster import Raster

# ---

router = fastapi.APIRouter()

# ---

# TODO serialize geoalchemy2.elements.RasterElement

@router.get(
    path="/api/raster/{raster_id}",
    response_model=Raster | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def read_raster(raster_id: int) -> Raster | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Raster)
            .where(Raster.id == raster_id)
        ).first()

# ---
