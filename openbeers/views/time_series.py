#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.time_series import TimeSeries

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class TimeSeriesView(ModelView, model=TimeSeries):

    column_list = [ # type:ignore
        TimeSeries.time_series_type, # type:ignore
        TimeSeries.asset, # type:ignore
        TimeSeries.object, # type:ignore
        TimeSeries.interval, # type:ignore
    ]
    icon = 'fa-solid fa-chart-line'

# ---
