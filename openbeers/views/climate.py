#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.climate import Climate

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class ClimateView(ModelView, model=Climate):

    column_list = [
        Climate.id, # type:ignore
        Climate.year, # type:ignore
        Climate.climate_file, # type:ignore
        Climate.climate_scenario_id # type:ignore
    ]
    icon = 'fa-solid fa-cloud'

# ---
