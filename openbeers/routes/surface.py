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
from openbeers import geojson
#from openbeers import redis

from openbeers.models.surface import Surface

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false
# pyright: reportAttributeAccessIssue=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/surface/{surface_id}",
    response_model=Surface | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_surface(surface_id : int) -> Surface | None:
    with sqlmodel.Session(database.engine) as session:
        surface: Surface | None  = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.id == surface_id)
        ).first()
        if surface is None:
            return None
        surface_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                        Surface.data
                    )
                )
                .where(Surface.id == surface_id)
            ).first()
        )
        if surface_json is None:
            return None
        surface.data = geojson.GeoJSONMultiPolygon(
            **json.loads(surface_json)
        ) # type:ignore
        return surface

# ---

@router.get(
    path="/api/surface/{surface_id}/proj",
    response_model=Surface | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_surface_proj(surface_id : int) -> Surface | None:
    with sqlmodel.Session(database.engine) as session:
        surface: Surface | None  = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.id == surface_id)
        ).first()
        if surface is None:
            return None
        surface_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Transform(
                        geoalchemy2.functions.ST_SetSRID(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            )),
                            2056
                        ),
                        4326
                    ))
                )
                .where(Surface.id == surface_id)
            ).first()
        )
        if surface_json is None:
            return None
        surface.data = geojson.GeoJSONMultiPolygon(
            **json.loads(surface_json)
        ) # type:ignore
        return surface

# ---

@router.get(
    path="/api/surface/{surface_id}/boundary/proj",
    response_model=Surface | None,
    response_model_exclude_none=True
)
#@redis.cache_response() # TODO: cache not working (serialization)
async def get_surface_boundary_proj(surface_id : int) -> Surface | None:
    with sqlmodel.Session(database.engine) as session:
        surface: Surface | None  = session.exec(
            sqlmodel.select(Surface)
            .where(Surface.id == surface_id)
        ).first()
        if surface is None:
            return None
        boundary_json  = typing.cast(
            str | None,
            session.exec(
                sqlmodel.select(
                    geoalchemy2.functions.ST_AsGeoJSON(
                    geoalchemy2.functions.ST_Transform(
                        geoalchemy2.functions.ST_SetSRID(
                            geoalchemy2.functions.ST_Force2D(
                            geoalchemy2.functions.ST_Boundary(
                            geoalchemy2.functions.ST_GeomFromEWKB(
                                Surface.data
                            ))),
                            2056
                        ),
                        4326
                    ))
                )
                .where(Surface.id == surface_id)
            ).first()
        )
        if boundary_json is None:
            return None
        boundary_data = typing.cast(
            dict[str, typing.Any],
            json.loads(boundary_json)
        )
        if boundary_data["type"] == "LineString":
            surface.data = geojson.GeoJSONLineString(
                **boundary_data
            ) # type:ignore
        else:
            surface.data = geojson.GeoJSONMultiLineString(
                **boundary_data
            ) # type:ignore
        return surface

# ---
