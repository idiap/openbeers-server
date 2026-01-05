#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.time_series_type import TimeSeriesType

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class TimeSeriesTypeView(ModelView, model=TimeSeriesType):

    column_list = [ # type:ignore
        TimeSeriesType.name, # type:ignore
        TimeSeriesType.alias, # type:ignore
        TimeSeriesType.unit, # type:ignore
    ]
    icon = 'fa-regular fa-bar-chart'

# ---
