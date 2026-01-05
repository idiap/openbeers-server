#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.dataset import Dataset

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false


# ---

class DatasetView(ModelView, model=Dataset):

    column_list = [
        Dataset.name,
        Dataset.title,
        Dataset.provider
    ]
    icon = 'fa-solid fa-database'

# ---
