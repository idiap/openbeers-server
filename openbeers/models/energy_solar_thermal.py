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

class EnergySolarThermal(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_solar_thermal"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    network_thermal_node_id : int | None = field.ForeignKey("network_thermal_node.id")
    energy_photovoltaic_system_id : int | None = field.ForeignKey("energy_photovoltaic_system.id")
    building_heat_source_id : int | None = field.ForeignKey("building_heat_source.id")
    building_power_source_id : int | None = field.ForeignKey("building_power_source.id")
    building_boundary_id : int | None = field.ForeignKey("building_boundary.id")

# ---
