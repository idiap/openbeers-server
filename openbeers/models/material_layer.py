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

class MaterialLayer(sqlmodel.SQLModel, table=True):

    __tablename__ = "material_layer"

    id : int | None = field.PrimaryKey()
    material_id : int = field.ForeignKey("material.id")
    material_properties_id : int | None = field.ForeignKey("material_properties.id")
    thickness : int | None = field.ForeignKey("attribute.id")
    area_fraction : int | None = field.ForeignKey("attribute.id")

# ---
