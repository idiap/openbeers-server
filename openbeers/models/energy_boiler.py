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

class EnergyBoiler(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_boiler"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    network_thermal_node_id : int | None = field.ForeignKey("network_thermal_node.id")
    building_heat_source_id : int | None = field.ForeignKey("building_heat_source.id")
    rated_power_attribute_id : int | None = field.ForeignKey("attribute.id")
    thermal_efficiency_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
