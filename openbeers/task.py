#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

# inspired by https://derlin.github.io/introduction-to-fastapi-and-celery/03-celery/

import time

import celery.app # type:ignore
import celery.result # type:ignore
import fastapi
import pydantic

from openbeers import redis

# ---

# pyright: strict
# pyright: reportMissingTypeStubs=false
# pyright: reportUnknownMemberType=false
# pyright: reportUntypedFunctionDecorator=false
# pyright: reportAttributeAccessIssue=false
# pyright: reportAny=false
# pyright: reportFunctionMemberAccess=false
# pyright: reportUnknownVariableType=false 
# pyright: reportUnknownArgumentType=false
# pyright: reportArgumentType=false

# ---

CELERY_NAME : str = "openbeers"

# ---

redis_url = redis.get_redis_url()

client = celery.app.Celery(
    CELERY_NAME,
    broker=redis_url, 
    backend=redis_url
)

# ---

@client.task
def dummy_task() -> None:
    print("hello!")
    time.sleep(10)
    print("hello 2!")
    time.sleep(10)
    print("hello 3!")
    time.sleep(10)
    print("hello bye!")

# ---

class TaskOut(pydantic.BaseModel):
    id: str
    status: str

# ---

router = fastapi.APIRouter()

# ---

@router.get("/task_start")
def start() -> TaskOut:
    r = dummy_task.delay()
    return _to_task_out(r)

# ---

@router.get("/task_status")
def status(task_id: str) -> TaskOut:
    r = client.AsyncResult(task_id)
    return _to_task_out(r)

# ---

def _to_task_out(r: celery.result.AsyncResult) -> TaskOut:
    return TaskOut(id=r.task_id, status=r.status)

# ---
