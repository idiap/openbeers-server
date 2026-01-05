#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.energy_heat_pump import EnergyHeatPump

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class EnergyHeatPumpView(ModelView, model=EnergyHeatPump):

    column_list = [
        EnergyHeatPump.id, # type:ignore
        EnergyHeatPump.object, # type:ignore
        EnergyHeatPump.type, # type:ignore
        EnergyHeatPump.rated_power, # type:ignore
        EnergyHeatPump.target_temperature # type:ignore
    ]
    icon = 'fa-solid fa-temperature-arrow-up'

# ---
