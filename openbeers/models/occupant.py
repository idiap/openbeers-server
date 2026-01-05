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

class Occupant(sqlmodel.SQLModel, table=True):

    __tablename__ = "occupant"

    id : int | None = field.PrimaryKey()
    name : str
    building_zone_id : int | None = field.ForeignKey("building_zone.id")
    number_attribute_id : int | None = field.ForeignKey("attribute.id")
    sensible_heat_attribute_id : int | None = field.ForeignKey("attribute.id")
    sensible_heat_radiant_fraction_attribute_id : int | None = field.ForeignKey("attribute.id")
    occupant_profile_id : int | None = field.ForeignKey("usage_profile.id")
    occupant_activity_id : int | None = field.ForeignKey("occupant_activity.id")
    occupant_hot_water_usage_id : int | None = field.ForeignKey("occupant_hot_water_usage.id")
    stochastic : bool

# ---
