#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import fastapi
import fastapi.encoders
import sqlmodel

from openbeers import database
from openbeers import redis

from openbeers.models.dataset import Dataset

# ---

router = fastapi.APIRouter()

# ---

@router.get(path="/api/dataset/schema")
def get_dataset_schema() -> fastapi.responses.JSONResponse:
    """ Get data source schema. """
    return fastapi.responses.JSONResponse(
        content=fastapi.encoders.jsonable_encoder(Dataset.model_json_schema()),
        status_code=200
    )

# ---

@router.get(
    path="/api/dataset/",
    response_model=list[Dataset],
    response_model_exclude_none=True
)
@redis.cache_response()
async def list_datasets() -> list[Dataset]:
    """ List datasets. """
    with sqlmodel.Session(bind=database.engine) as session:
        datasets = session.exec(
            sqlmodel.select(Dataset)
        ).all()
        return list(datasets)

# ---

@router.get(
    path="/api/dataset/{id}",
    response_model=Dataset | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_dataset(id : int) -> Dataset | None:
    """ Query dataset by id. """
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Dataset)
            .where(Dataset.id == id)
        ).first()

# ---
