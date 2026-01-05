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

from openbeers.models.solid import Solid

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false

# ---

router = fastapi.APIRouter()

# ---

# TODO use ST_Dump to convert to polys then make multi (TBT)

@router.get(
    path="/api/solid/{solid_id}",
    response_model=Solid | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_solid(solid_id : int) -> Solid | None:
    with sqlmodel.Session(database.engine) as session:
        solid: Solid | None  = session.exec(
            sqlmodel.select(Solid)
            .where(Solid.id == solid_id)
        ).first()
        if solid is None:
            return None
        solid_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        Solid.data
                    )
                )
                .where(Solid.id == solid_id)
            ).first()
        )
        if solid_json is None:
            return None
        solid.data = geometry.MultiPolygon(**json.loads(solid_json))
        return solid

# ---

# TODO need to convert to multi-polygon

@router.get(
    path="/api/solid/{solid_id}/proj",
    response_model=Solid | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_solid_proj(solid_id : int) -> Solid | None:
    with sqlmodel.Session(database.engine) as session:
        solid: Solid | None  = session.exec(
            sqlmodel.select(Solid)
            .where(Solid.id == solid_id)
        ).first()
        if solid is None:
            return None
        solid_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Transform(
                        geoalchemy2.functions.ST_SetSRID(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Solid.data
                            )),
                            2056
                        ),
                        4326
                    ))
                )
                .where(Solid.id == solid_id)
            ).first()
        )
        if solid_json is None:
            return None
        solid.data = geometry.MultiPolygon(**json.loads(solid_json))
        return solid

# ---
