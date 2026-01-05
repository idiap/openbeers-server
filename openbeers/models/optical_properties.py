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

class OpticalProperties(sqlmodel.SQLModel, table=True):

    __tablename__ = "optical_properties"

    id : int | None = field.PrimaryKey()
    glazing_ratio_attribute_id : int | None = field.ForeignKey("attribute.id")
    glazing_g_value_attribute_id : int | None = field.ForeignKey("attribute.id")
    glazing_u_value_attribute_id : int | None = field.ForeignKey("attribute.id")
    openable_ratio_attribute_id : int | None = field.ForeignKey("attribute.id")
    shortwave_reflectance_attribute_id : int | None = field.ForeignKey("attribute.id")
    shortwave_transmittance_attribute_id : int | None = field.ForeignKey("attribute.id")
    longwave_reflectance_attribute_id : int | None = field.ForeignKey("attribute.id")
    longwave_transmittance_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
