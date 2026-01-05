#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers import field
from openbeers.models.object import Object
from openbeers.models.power_node import PowerNode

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

class PowerPlant(sqlmodel.SQLModel, table=True):

    __tablename__ = "network_power_plant"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    output_node_id : int | None = field.ForeignKey("network_power_node.id")

    object : Object = sqlmodel.Relationship(back_populates='power_plants')
    output_node : PowerNode = sqlmodel.Relationship(back_populates='power_plant')

# ---
