#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.attribute import Attribute

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class AttributeView(ModelView, model=Attribute):

    column_list = [ # type:ignore
        Attribute.attribute_type, # type:ignore
        Attribute.value_type, # type:ignore
        Attribute.value_string, # type:ignore
        Attribute.value_integer, # type:ignore
        Attribute.value_float, # type:ignore
        Attribute.object # type:ignore
    ]
    icon = 'fa-solid fa-pen-to-square'

# ---
