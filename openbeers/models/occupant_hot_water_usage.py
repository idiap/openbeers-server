#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false
# pyright: reportImportCycles=false
# pyright: reportIncompatibleVariableOverride=false
# pyright: reportAny=false
# pyright: reportMissingTypeArgument=false
# pyright: reportUnknownArgumentType=false

# ---

class OccupantHotWaterUsage(sqlmodel.SQLModel, table=True):

    __tablename__ = "occupant_hot_water_usage"

    id : int | None = field.PrimaryKey()
    name : str
    water_consumption_attribute_id : int | None = field.ForeignKey("attribute.id")
    usage_profile_id : int | None = field.ForeignKey("usage_profile.id")

# ---
