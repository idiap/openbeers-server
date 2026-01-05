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

class BuildingHeatSource(sqlmodel.SQLModel, table=True):

    __tablename__ = "building_heat_source"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    network_thermal_node_id : int | None = field.ForeignKey("network_thermal_node.id")
    building_id : int | None = field.ForeignKey("building.id")
    building_zone_id : int | None = field.ForeignKey("building_zone.id")
    begin_day : int
    end_day : int

# ---
