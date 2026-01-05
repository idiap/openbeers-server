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

from openbeers.models.attribute import Attribute

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/attribute/{attribute_id}",
    response_model=Attribute | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_attribute(attribute_id : int) -> Attribute | None:
    with sqlmodel.Session(database.engine) as session:
        attribute_item: Attribute | None = session.exec(
            sqlmodel.select(Attribute)
            .where(Attribute.id == attribute_id)
        ).first()
    return attribute_item

# ---

@router.get(
    path="/api/attributes/object/{object_id}",
    response_model=list[Attribute],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_attributes_object_id(object_id : int) -> list[Attribute]:
    with sqlmodel.Session(database.engine) as session:
        attributes: list[Attribute] = list(session.exec(
            sqlmodel.select(Attribute)
            .where(Attribute.object_id == object_id)
            .where(Attribute.simulation_id == None)  # noqa: E711
        ).all())
    return attributes

# ---

@router.get(
    path="/api/attributes/object/{object_id}/simulation/{simulation_id}",
    response_model=list[Attribute],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_attributes_object_id_simulation_id(object_id : int, simulation_id : int) -> list[Attribute]:
    with sqlmodel.Session(database.engine) as session:
        attributes: list[Attribute] = list(session.exec(
            sqlmodel.select(Attribute)
            .where(Attribute.object_id == object_id)
            .where(Attribute.simulation_id == simulation_id)  # noqa: E711
        ).all())
    return attributes

# ---
