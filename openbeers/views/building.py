#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.building import Building

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class BuildingView(ModelView, model=Building):

    column_list = [
        Building.id, # type:ignore
        Building.object, # type:ignore
        Building.egid, # type:ignore
        Building.egrid, # type:ignore
        Building.uuid, # type:ignore
        Building.area, # type:ignore
        Building.volume, # type:ignore
        Building.geometry_processed # type:ignore
    ]
    icon = 'fa-solid fa-house'

# ---
