#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import fastapi

from openbeers.version import VERSION

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/version",
    response_model=str
)
def get_version() -> str:
    return VERSION

# ---
