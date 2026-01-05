#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.climate_scenario import ClimateScenario

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class ClimateScenarioView(ModelView, model=ClimateScenario):

    column_list = [
        ClimateScenario.id, # type:ignore
        ClimateScenario.name,  # type:ignore
        ClimateScenario.climate_file_postfix  # type:ignore
    ]
    icon = 'fa-solid fa-earth-europe'

# ---
