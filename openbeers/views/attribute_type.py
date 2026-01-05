#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.attribute_type import AttributeType

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class AttributeTypeView(ModelView, model=AttributeType):

    column_list = [ # type:ignore
        AttributeType.name, # type:ignore
        AttributeType.alias, # type:ignore
    ]
    icon = 'fa-regular fa-pen-to-square'

# ---
