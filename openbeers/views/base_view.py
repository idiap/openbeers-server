#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqladmin

from openbeers import config

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false

# ---

class ModelView(sqladmin.ModelView):

    can_create = not config.openbeers_config.read_only
    can_edit = not config.openbeers_config.read_only
    can_delete = not config.openbeers_config.read_only

# ---
