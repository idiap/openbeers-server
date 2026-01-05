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

class MaterialProperties(sqlmodel.SQLModel, table=True):

    __tablename__ = "material_properties"

    id : int | None = field.PrimaryKey()
    name : str
    conductivity_attribute_id : int | None = field.ForeignKey("attribute.id")
    density_attribute_id : int | None = field.ForeignKey("attribute.id")
    permeance_attribute_id : int | None = field.ForeignKey("attribute.id")
    specific_heat_attribute_id : int | None = field.ForeignKey("attribute.id")
    non_renewable_energy_attribute_id : int | None = field.ForeignKey("attribute.id")
    global_warming_potential_attribute_id : int | None = field.ForeignKey("attribute.id")
    eco_points_attribute_id : int | None = field.ForeignKey("attribute.id")

# ---
