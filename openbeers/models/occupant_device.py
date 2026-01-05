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

class OccupantDevice(sqlmodel.SQLModel, table=True):

    __tablename__ = "occupant_device"

    id : int | None = field.PrimaryKey()
    name : str
    avg_power_attribute_id : int | None = field.ForeignKey("attribute.id")
    convective_fraction_attribute_id : int | None = field.ForeignKey("attribute.id")
    radiative_fraction_attribute_id : int | None = field.ForeignKey("attribute.id")
    usage_profile_id : int | None = field.ForeignKey("usage_profile.id")

# ---
