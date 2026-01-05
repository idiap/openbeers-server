#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing

import sqlmodel

from openbeers import field
from openbeers.models.object import Object

if typing.TYPE_CHECKING:
    from openbeers.models.power_plant import PowerPlant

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

class PowerNode(sqlmodel.SQLModel, table=True):

    __tablename__ = "network_power_node"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")

    object : Object = sqlmodel.Relationship(back_populates='power_nodes')
    power_plant : "PowerPlant" = sqlmodel.Relationship(back_populates='output_node')

# ---
