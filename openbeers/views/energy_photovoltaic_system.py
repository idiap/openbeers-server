#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class EnergyPhotovoltaicSystemView(ModelView, model=EnergyPhotovoltaicSystem):

    column_list = [
        EnergyPhotovoltaicSystem.id, # type:ignore
        EnergyPhotovoltaicSystem.type, # type:ignore
        EnergyPhotovoltaicSystem.object, # type:ignore
        EnergyPhotovoltaicSystem.photovoltaic_ratio, # type:ignore
        EnergyPhotovoltaicSystem.photovoltaic_surface # type:ignore
    ]
    icon = 'fa-solid fa-solar-panel'

# ---
