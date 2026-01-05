#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

import pydantic

# ---

@enum.unique
class ResponseStatus(enum.Enum):

    success = "success"
    error = "error"

# ---

class ResponseMessage(pydantic.BaseModel):

    status : ResponseStatus
    id : int | None = None
    message : str | None = None

# ---
