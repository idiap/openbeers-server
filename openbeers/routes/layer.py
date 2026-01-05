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

from openbeers.models.layer import Layer

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/layer/{layer_id}",
    response_model=Layer | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_layer(layer_id : int) -> Layer | None:
    with sqlmodel.Session(database.engine) as session:
        layer_item: Layer | None = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.id == layer_id)
        ).first()
    return layer_item

# ---

@router.get(
    path="/api/layers/all",
    response_model=list[Layer],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_layers() -> list[Layer]:
    with sqlmodel.Session(database.engine) as session:
        layers=  list(
            session.exec(
                sqlmodel.select(Layer)
            ).all()
        )
    return layers

# ---
