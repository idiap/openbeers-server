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

from openbeers.models.building import Building
from openbeers.models.object import Object

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/building/{building_id}",
    response_model=Building | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_building(building_id : int) -> Building | None:
    with sqlmodel.Session(database.engine) as session:
        building_item: Building | None = session.exec(
            sqlmodel.select(Building)
            .where(Building.id == building_id)
        ).first()
    return building_item

# ---

@router.get(
    path="/api/buildings/zone/{zone_id}",
    response_model=list[Building],
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_buildings_zone_id(zone_id : int) -> list[Building]:
    with sqlmodel.Session(database.engine) as session:
        objects_ids = typing.cast(
            list[int],
            session.exec(
                sqlmodel.select(Object.id)
                .where(Object.zone_id == zone_id)
            ).all()
        )
        buildings: list[Building] = list(session.exec(
            sqlmodel.select(Building)
            .where(
                sqlmodel.col(Building.object_id)
                .in_(objects_ids)
            )
        ).all())
    return buildings

# ---
