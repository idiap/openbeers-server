#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.views.base_view import ModelView
from openbeers.models.name_translation import NameTranslation

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class NameTranslationView(ModelView, model=NameTranslation):

    column_list = [
        NameTranslation.id, # type:ignore
        NameTranslation.name, # type:ignore
        NameTranslation.language, # type:ignore
        NameTranslation.translation, # type:ignore
    ]
    icon = 'fa-solid fa-language'

# ---
