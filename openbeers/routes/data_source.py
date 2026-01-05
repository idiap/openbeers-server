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
from openbeers.models.data_source import DataSource

# ---

router = fastapi.APIRouter()

# ---

@router.get(path="/api/data_source/schema")
async def get_data_source_schema() -> fastapi.responses.JSONResponse:
    """ Get data source schema. """
    return fastapi.responses.JSONResponse(
        content=fastapi.encoders.jsonable_encoder(DataSource.model_json_schema()),
        status_code=200
    )

# ---

@router.get(
    path="/api/data_source/",
    response_model=list[DataSource],
    response_model_exclude_none=True
)
@redis.cache_response()
async def list_data_sources() -> list[DataSource]:
    """ List data sources. """
    with sqlmodel.Session(bind=database.engine) as session:
        return list(session.exec(
            sqlmodel.select(DataSource)
        ).all())

# ---

@router.get(
    path="/api/data_source/{id}",
    response_model=DataSource | None,
    response_model_exclude_none=True
)
@redis.cache_response()
async def get_data_source(id : int) -> DataSource | None:
    """ Query data source by id. """
    with sqlmodel.Session(bind=database.engine) as session:
        data_source = session.exec(
            sqlmodel.select(DataSource)
            .where(DataSource.id == id)
        ).first()
        return data_source

# ---
