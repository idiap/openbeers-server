#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.extent import Extent

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false


# ---

class ExtentView(ModelView, model=Extent):

    column_list = [
        Extent.id, # type:ignore
        Extent.coordinate_system, # type:ignore
    ]
    icon = 'fa-solid fa-crop-simple'
    #form_converter = ExtentConverter

# ---
