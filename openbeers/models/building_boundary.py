#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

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

@enum.unique
class BuildingBoundaryType(str, enum.Enum):

    wall = "wall"
    roof = "roof"
    floor = "floor"  # noqa: F811
    ground = "ground"
    window = "window"
    door = "door"
    shading = "shading"

# ---

class BuildingBoundary(sqlmodel.SQLModel, table=True):

    __tablename__ = "building_boundary"

    id : int | None = field.PrimaryKey()
    type : BuildingBoundaryType
    building_id : int = field.ForeignKey("building.id")
    building_zone_a_id : int = field.ForeignKey("building_zone.id")
    building_zone_b_id : int | None = field.ForeignKey("building_zone.id")
    boundary_surface_id : int | None = field.ForeignKey("surface.id")
    area_attribute_id : int | None = field.ForeignKey("attribute.id")
    azimuth_attribute_id : int | None = field.ForeignKey("attribute.id")
    inclination_attribute_id : int | None = field.ForeignKey("attribute.id")
    optical_properties_id : int | None = field.ForeignKey("optical_properties.id")
    material_id : int = field.ForeignKey("material.id")

# ---
