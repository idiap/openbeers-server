#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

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

@enum.unique
class BuildingHeatTankType(str, enum.Enum):

    heat_tank = "heat_tank"
    cool_tank = "cool_tank"
    domestic_hot_water_tank = "domestic_hot_water_tank"

# ---

class BuildingHeatTank(sqlmodel.SQLModel, table=True):

    __tablename__ = "building_heat_tank"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    building_id : int | None = field.ForeignKey("building.id")
    specific_heat_attribute_id : int | None = field.ForeignKey("attribute.id")
    volume_attribute_id : int | None = field.ForeignKey("attribute.id")
    thermal_losses_attribute_id : int | None = field.ForeignKey("attribute.id")
    density_attribute_id : int | None = field.ForeignKey("attribute.id")
    critical_temperature_attribute_id : int | None = field.ForeignKey("attribute.id")
    maximum_temperature_attribute_id : int | None = field.ForeignKey("attribute.id")
    minimum_temperature_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
