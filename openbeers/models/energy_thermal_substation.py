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
class EnergyThermalSubstationType(str, enum.Enum):

    simple = "simple"
    prosumer = "prosumer"

# ---

class EnergyThermalSubstation(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_thermal_substation"

    id : int | None = field.PrimaryKey()
    type : EnergyThermalSubstationType = field.Enum(EnergyThermalSubstationType)
    object_id : int | None = field.ForeignKey("object.id")
    network_thermal_node_id : int | None = field.ForeignKey("network_thermal_node.id")
    energy_heat_pump_id : int | None = field.ForeignKey("energy_heat_pump.id")
    building_heat_source_id : int | None = field.ForeignKey("building_heat_source.id")
    building_cool_source_id : int | None = field.ForeignKey("building_cool_source.id")
    design_thermal_power_attribute_id : int | None = field.ForeignKey("attribute.id")
    design_epsilon_attribute_id : int | None = field.ForeignKey("attribute.id")
    design_temperature_difference_attribute_id : int | None = field.ForeignKey("attribute.id")
    kv_max_flow_control_valve_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
