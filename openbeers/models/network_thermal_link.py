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

class NetworkThermalLink(sqlmodel.SQLModel, table=True):

    __tablename__ = "network_thermal_link"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    input_node_id : int | None = field.ForeignKey("network_thermal_node.id")
    output_node_id : int | None = field.ForeignKey("network_thermal_node.id")

# ---
