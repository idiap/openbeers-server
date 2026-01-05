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

from openbeers.models.curve import Curve

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/curve/{curve_id}",
    response_model=Curve | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_curve(curve_id : int) -> Curve | None:
    with sqlmodel.Session(database.engine) as session:
        curve: Curve | None  = session.exec(
            sqlmodel.select(Curve)
            .where(Curve.id == curve_id)
        ).first()
        if curve is None:
            return None
        curve_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        Curve.data
                    )
                )
                .where(Curve.id == curve_id)
            ).first()
        )
        if curve_json is None:
            return None
        curve.data = geometry.MultiCurve(**json.loads(curve_json))
        return curve

# ---

@router.get(
    path="/api/curve/{curve_id}/proj",
    response_model=Curve | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_curve_proj(curve_id : int) -> Curve | None:
    with sqlmodel.Session(database.engine) as session:
        curve: Curve | None  = session.exec(
            sqlmodel.select(Curve)
            .where(Curve.id == curve_id)
        ).first()
        if curve is None:
            return None
        curve_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Transform(
                        geoalchemy2.functions.ST_SetSRID(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Curve.data
                            )),
                            2056
                        ),
                        4326
                    ))
                )
                .where(Curve.id == curve_id)
            ).first()
        )
        if curve_json is None:
            return None
        curve.data = geometry.MultiCurve(**json.loads(curve_json))
        return curve

# ---
