#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.surface import Surface

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class SurfaceView(ModelView, model=Surface):

    column_list = [
        Surface.id, # type:ignore
        Surface.surface_type, # type:ignore
        Surface.asset_id,  # type:ignore
        Surface.layer_id,  # type:ignore
        Surface.extent_id  # type:ignore
    ]
    icon = 'fa-solid fa-draw-polygon'

# ---
