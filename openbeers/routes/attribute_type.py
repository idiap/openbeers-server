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

from openbeers.models.attribute_type import AttributeType

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/attribute_type/{attribute_type_id}",
    response_model=AttributeType | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_attribute_type(attribute_type_id : int) -> AttributeType | None:
    with sqlmodel.Session(database.engine) as session:
        attribute_type_item: AttributeType | None = session.exec(
            sqlmodel.select(AttributeType)
            .where(AttributeType.id == attribute_type_id)
        ).first()
    return attribute_type_item

# ---

@router.get(
    path="/api/attribute_types",
    response_model=list[AttributeType] | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_attribute_types() -> list[AttributeType]:
    with sqlmodel.Session(database.engine) as session:
        attribute_types: list[AttributeType] = list(session.exec(
            sqlmodel.select(AttributeType)
        ).all())
    return attribute_types

# ---
