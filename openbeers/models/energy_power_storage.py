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

class EnergyPowerStorage(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_power_storage"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    network_power_node_id : int | None = field.ForeignKey("network_power_node.id")
    building_power_source_id : int | None = field.ForeignKey("building_power_source.id")
    power_capacity_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
