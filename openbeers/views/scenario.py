#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.scenario import Scenario

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class ScenarioView(ModelView, model=Scenario):

    column_list = [
        Scenario.id, # type:ignore
        Scenario.name, # type:ignore
        Scenario.archived, # type:ignore
        Scenario.visible, # type:ignore
        Scenario.calibration, # type:ignore
        Scenario.future, # type:ignore
        Scenario.photovoltaic_installation,  # type:ignore
        Scenario.photovoltaic_type,  # type:ignore
    ]
    icon = 'fa-solid fa-video-camera'

# ---
