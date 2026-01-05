#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.layer import Layer

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false


# ---

class LayerView(ModelView, model=Layer):

    column_list = [
        Layer.id, # type:ignore
        Layer.name # type:ignore
    ]
    icon = 'fa-solid fa-layer-group'

# ---
