#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.solid import Solid

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class SolidView(ModelView, model=Solid):

    column_list = [
        Solid.id, # type:ignore
        Solid.solid_type, # type:ignore
        Solid.asset_id,  # type:ignore
        Solid.layer_id,  # type:ignore
        Solid.extent_id  # type:ignore
    ]
    icon = 'fa-solid fa-cubes'

# ---
