#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import functools

from collections.abc import Coroutine
from typing import Any, Callable
import typing

import fastapi
import fastapi.encoders
import pydantic
import redis
import redis.lock
import redis.typing

from openbeers import config

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportExplicitAny=false
# pyright: reportUnknownMemberType=false

# ---

client: redis.Redis = redis.Redis(
    host=config.openbeers_config.redis_host,
    port=config.openbeers_config.redis_port,
    db=config.openbeers_config.redis_db
)

# ---

def get_redis_url() -> str:
    host: str =config.openbeers_config.redis_host
    port: int =config.openbeers_config.redis_port
    return f"redis://{host}:{port}"

# ---

def get_lock(
    name : str,
    timeout : float
) -> redis.lock.Lock:
    return redis.lock.Lock(
        redis=client,
        name=name,
        timeout=timeout
    )

# ---

# adapted from https://dev.to/sivakumarmanoharan/
#  caching-in-fastapi-unlocking-high-performance-development-20ej

def cache_response(
    expire : int | None = None
) -> Callable[..., Callable[..., Coroutine[Any, Any, Any]]]:
    def decorator(
        func: Callable[..., Coroutine[Any, Any, Any]]
    ) -> Callable[..., Coroutine[Any, Any, Any]]:
        @functools.wraps(wrapped=func)
        async def wrapper(*args : list[Any], **kwargs: dict[str, Any]) -> Any:
            from openbeers.redis import client as redis_client
            from openbeers import config
            if not config.openbeers_config.redis_cache:
                return await func(*args, **kwargs)
            cache_key: str = f"{func.__name__}:" + ":".join([
                f"{key}={value}"
                for key, value in kwargs.items()
            ])
            cached_value : Any = redis_client.get(name=cache_key)
            if cached_value:
                print(f"Cached response: {cache_key}")
                parsed_value = json.loads(cached_value)
                return parsed_value
            response: pydantic.BaseModel | list[pydantic.BaseModel | None] | None = \
                await func(*args, **kwargs)
            try:
                print(f"Caching response: {cache_key}")
                response_json: str = json.dumps(
                    obj=fastapi.encoders.jsonable_encoder(response)
                )
                if expire is None:
                    _ = redis_client.set(name=cache_key, value=response_json)
                else:
                    time = typing.cast(redis.typing.ExpiryT, expire)
                    _ = redis_client.setex(name=cache_key, value=response_json, time=time)
            except Exception as e:
                raise fastapi.HTTPException(
                    status_code=500,
                    detail=f"Error caching data: {e}"
                )
            return response
        return wrapper
    return decorator

# ---
