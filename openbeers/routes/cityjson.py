#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import collections.abc

import fastapi

from openbeers import cityjson
from openbeers import redis

# ---

# pyright: strict
# pyright: reportAny=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/cityjson/zone/{zone_id}",
    response_model=cityjson.CityModel | None,
    response_model_exclude_none=False
)
@redis.cache_response()
async def get_cityjson_zone(zone_id : int) -> cityjson.CityModel | None:
    city_model: cityjson.CityModel | None = cityjson.get_cityjson_city(zone_id)
    return city_model

# ---

@router.get(
    path="/api/cityjson/zone/{zone_id}/features",
    response_model=cityjson.CityModel | cityjson.CityFeature,
    response_model_exclude_none=True,

)
#@redis.cache_streaming_response()
async def get_cityjson_zone_features(
    zone_id : int
) -> fastapi.responses.StreamingResponse:
    async def get_feature(
        zone_id : int
    ) -> collections.abc.AsyncGenerator[str, int]:
        async for city_model_feature in cityjson.yield_cityjson_zone_features(
            zone_id=zone_id
        ):
            yield city_model_feature.model_dump_json(
                exclude_none=True,
                by_alias=True
            ) + "\n"
    content_stream = get_feature(zone_id=zone_id)
    return fastapi.responses.StreamingResponse(
        content=content_stream,
        media_type='text/event-stream'
    )

# ---

@router.get(
    path="/api/cityjson/zone/{zone_id}/layer/{layer_id}/features",
    response_model=cityjson.CityModel | cityjson.CityFeature,
    response_model_exclude_none=True,

)
#@redis.cache_streaming_response()
async def get_cityjson_zone_layer_features(
    zone_id : int,
    layer_id : int
) -> fastapi.responses.StreamingResponse:
    async def get_feature(
        zone_id : int
    ) -> collections.abc.AsyncGenerator[str, int]:
        async for city_model_feature in cityjson.yield_cityjson_zone_layer_features(
            zone_id=zone_id,
            layer_id=layer_id
        ):
            yield city_model_feature.model_dump_json(
                exclude_none=True,
                by_alias=True
            ) + "\n"
    content_stream = get_feature(zone_id=zone_id)
    return fastapi.responses.StreamingResponse(
        content=content_stream,
        media_type='text/event-stream'
    )

# ---
