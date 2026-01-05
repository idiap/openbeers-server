#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.object import Object

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class ObjectView(ModelView, model=Object):

    column_list = [
        Object.id, # type:ignore
        Object.name, # type:ignore
        Object.object_type, # type:ignore
    ]
    icon = 'fa-solid fa-tree-city'

# ---
