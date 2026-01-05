#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.energy_renovation import EnergyRenovation

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class EnergyRenovationView(ModelView, model=EnergyRenovation):

    column_list = [
        EnergyRenovation.id, # type:ignore
        EnergyRenovation.building, # type:ignore
        EnergyRenovation.scenario, # type:ignore
        EnergyRenovation.scenario_year, # type:ignore
        EnergyRenovation.wall_renovation, # type:ignore
        EnergyRenovation.window_renovation, # type:ignore
        EnergyRenovation.roof_renovation, # type:ignore
        EnergyRenovation.floor_renovation # type:ignore
    ]
    icon = 'fa-solid fa-trowel-bricks'

# ---
