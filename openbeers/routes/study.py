#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import fastapi
import sqlmodel

from openbeers import database
from openbeers import redis

from openbeers.models.object import Object
from openbeers.models.object_type import ObjectType
from openbeers.models.surface import Surface

# ---

router = fastapi.APIRouter()

# ---

STUDY_STATE_OBJECT_TYPE_NAME = "Region"
STUDY_MUNICIPALITY_OBJECT_TYPE_NAME = "Municipality"
STUDY_STATE_NAME = "Valais / Wallis"
STUDY_MUNICIPALITIES_NAMES = [
    "Collombey-Muraz",
    "Conthey",
    "Monthey",
    "Sierre",
    "Val de Bagnes"
]

# ---

@router.get(
    path="/api/study/state/surface/id",
    response_model=int | None
)
@redis.cache_response()
async def get_state_study_surface_id() -> int | None:
    with sqlmodel.Session(database.engine) as session:
        state_object_type_id: int | None = session.exec(
            sqlmodel.select(ObjectType.id)
            .where(ObjectType.name == STUDY_STATE_OBJECT_TYPE_NAME)
        ).first()
        if state_object_type_id is None:
            return None
        state_study_object_id: int | None = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.name == STUDY_STATE_NAME)
            .where(Object.object_type_id == state_object_type_id)
        ).first()
        if state_study_object_id is None:
            return None
        state_study_surface_id: int | None = session.exec(
            sqlmodel.select(Surface.id)
            .where(Surface.object_id == state_study_object_id)
        ).first()
        return state_study_surface_id

# ---

@router.get(
    path="/api/study/municipalities/surfaces/ids",
    response_model=list[int]
)
@redis.cache_response()
async def get_municipalities_study_surface_id() -> list[int]:
    with sqlmodel.Session(database.engine) as session:
        municipality_object_type_id: int | None = session.exec(
            sqlmodel.select(ObjectType.id)
            .where(ObjectType.name == STUDY_MUNICIPALITY_OBJECT_TYPE_NAME)
        ).first()
        if municipality_object_type_id is None:
            return []
        municipalities_study_object_id = list(session.exec(
            sqlmodel.select(Object.id)
            .where(sqlmodel.col(Object.name).in_(STUDY_MUNICIPALITIES_NAMES))
            .where(Object.object_type_id == municipality_object_type_id)
        ).all())
        municipalities_study_surface_id = typing.cast(
            list[int],
            list(session.exec(
                sqlmodel.select(Surface.id)
                .where(sqlmodel.col(Surface.object_id).in_(municipalities_study_object_id))
            ).all())
        )
        return municipalities_study_surface_id

# ---
