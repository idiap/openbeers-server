#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import fastapi

from openbeers.routes.response_status import ResponseMessage, ResponseStatus

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/get_token/{password}",
    response_model=ResponseMessage,
    response_model_exclude_none=True
)
def get_token(password : str) -> ResponseMessage:
    if password == "password":
        return ResponseMessage(
            status=ResponseStatus.success,
            message="token1234"
        )
    else:
        return ResponseMessage(
            status=ResponseStatus.error,
            message="Incorrect password"
        )

# ---
