#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import typing

import fastapi
import geoalchemy2
import geoalchemy2.functions
import sqlmodel

from openbeers import database
from openbeers import geometry
#from openbeers import redis

from openbeers.models.point import Point

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/point/{point_id}",
    response_model=Point | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_point(point_id : int) -> Point | None:
    with sqlmodel.Session(database.engine) as session:
        point: Point | None  = session.exec(
            sqlmodel.select(Point)
            .where(Point.id == point_id)
        ).first()
        if point is None:
            return None
        point_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        Point.data
                    )
                )
                .where(Point.id == point_id)
            ).first()
        )
        if point_json is None:
            return None
        point.data = geometry.MultiPoint(**json.loads(point_json))
        return point

# ---

@router.get(
    path="/api/point/{point_id}/proj",
    response_model=Point | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_point_proj(point_id : int) -> Point | None:
    with sqlmodel.Session(database.engine) as session:
        point: Point | None  = session.exec(
            sqlmodel.select(Point)
            .where(Point.id == point_id)
        ).first()
        if point is None:
            return None
        point_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Transform(
                        geoalchemy2.functions.ST_SetSRID(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Point.data
                            )),
                            2056
                        ),
                        4326
                    ))
                )
                .where(Point.id == point_id)
            ).first()
        )
        if point_json is None:
            return None
        point.data = geometry.MultiPoint(**json.loads(point_json))
        return point

# ---
