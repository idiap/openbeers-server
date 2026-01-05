#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.data_source import DataSource

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false


# ---

class DataSourceView(ModelView, model=DataSource):

    column_list = [
        DataSource.name,
        DataSource.title,
        DataSource.type
    ]
    icon = "fa-solid fa-server"

# ---
