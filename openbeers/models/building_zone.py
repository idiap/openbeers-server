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

class BuildingZone(sqlmodel.SQLModel, table=True):

    __tablename__ = "building_zone"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    building_id : int | None = field.ForeignKey("building.id")
    infiltration_rate_attribute_id : int | None = field.ForeignKey("attribute.id")
    volume_attribute_id : int | None = field.ForeignKey("attribute.id")
    volume_solid_id : int | None = field.ForeignKey("solid.id")
    ground_floor : bool

# ---
