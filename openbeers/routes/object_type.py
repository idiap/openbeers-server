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

from openbeers.models.object_type import ObjectType

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/object_type/{object_type_id}",
    response_model=ObjectType | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_type(object_type_id : int) -> ObjectType | None:
    with sqlmodel.Session(database.engine) as session:
        object_type_item: ObjectType | None = session.exec(
            sqlmodel.select(ObjectType)
            .where(ObjectType.id == object_type_id)
        ).first()
    return object_type_item

# ---

@router.get(
    path="/api/object_types",
    response_model=list[ObjectType] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_types() -> list[ObjectType]:
    with sqlmodel.Session(database.engine) as session:
        object_types: list[ObjectType] = list(session.exec(
            sqlmodel.select(ObjectType)
        ).all())
    return object_types

# ---
