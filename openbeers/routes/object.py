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

from openbeers.models.curve import Curve
from openbeers.models.point import Point
from openbeers.models.object import Object
from openbeers.models.solid import Solid
from openbeers.models.surface import Surface

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/object/{object_id}",
    response_model=Object | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object(object_id : int) -> Object | None:
    with sqlmodel.Session(database.engine) as session:
        object_item: Object | None = session.exec(
            sqlmodel.select(Object)
            .where(Object.id == object_id)
        ).first()
    return object_item

# ---

@router.get(
    path="/api/objects/zone/{zone_id}",
    response_model=list[Object],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_objects_zone_id(zone_id : int) -> list[Object]:
    with sqlmodel.Session(database.engine) as session:
        objects: list[Object] = list(session.exec(
            sqlmodel.select(Object)
            .where(Object.zone_id == zone_id)
        ).all())
    return objects

# ---

@router.get(
    path="/api/object/{object_id}/points_ids",
    response_model=list[int],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_points_ids(object_id : int) -> list[int]:
    with sqlmodel.Session(database.engine) as session:
        ids = typing.cast(
            list[int],
            list(session.exec(
                sqlmodel.select(Point.id)
                .where(Point.object_id == object_id)
            ).all())
        )
    return ids

# ---

@router.get(
    path="/api/object/{object_id}/curves_ids",
    response_model=list[int],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_curves_ids(object_id : int) -> list[int]:
    with sqlmodel.Session(database.engine) as session:
        ids = typing.cast(
            list[int],
            list(session.exec(
                sqlmodel.select(Curve.id)
                .where(Curve.object_id == object_id)
            ).all())
        )
    return ids

# ---

@router.get(
    path="/api/object/{object_id}/surfaces_ids",
    response_model=list[int],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_surfaces_ids(object_id : int) -> list[int]:
    with sqlmodel.Session(database.engine) as session:
        ids = typing.cast(
            list[int],
            list(session.exec(
                sqlmodel.select(Surface.id)
                .where(Surface.object_id == object_id)
            ).all())
        )
    return ids

# ---

@router.get(
    path="/api/object/{object_id}/solids_ids",
    response_model=list[int],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_object_solids_ids(object_id : int) -> list[int]:
    with sqlmodel.Session(database.engine) as session:
        ids = typing.cast(
            list[int],
            list(session.exec(
                sqlmodel.select(Solid.id)
                .where(Solid.object_id == object_id)
            ).all())
        )
    return ids

# ---
