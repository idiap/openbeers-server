#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.simulation import Simulation

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class SimulationView(ModelView, model=Simulation):

    column_list = [
        Simulation.id, # type:ignore
        Simulation.name, # type:ignore
        Simulation.scenario, # type:ignore
        Simulation.status, # type:ignore
    ]
    icon = 'fa-solid fa-calculator'

# ---
