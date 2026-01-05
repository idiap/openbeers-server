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

from openbeers.models.building import Building
from openbeers.models.scenario import Scenario

if typing.TYPE_CHECKING:
    from openbeers.models.energy_heat_pump import EnergyHeatPump
    from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class EnergyRenovation(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_renovation"

    id : int | None = field.PrimaryKey()
    building_id : int = field.ForeignKey("building.id")
    scenario_id : int = field.ForeignKey("scenario.id")
    scenario_year : int
    wall_renovation : bool = False
    window_renovation : bool = False
    roof_renovation : bool = False
    floor_renovation : bool = False

    building : Building = sqlmodel.Relationship(
        back_populates="energy_renovations"
    )
    scenario : Scenario = sqlmodel.Relationship(
        back_populates="energy_renovations"
    )
    energy_photovoltaic_systems : list["EnergyPhotovoltaicSystem"] = sqlmodel.Relationship(
        back_populates="energy_renovation",
        cascade_delete=True
    )
    energy_heat_pumps : list["EnergyHeatPump"] = sqlmodel.Relationship(
        back_populates="energy_renovation",
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"{self.scenario.name} - {self.scenario_year}"
      
# ---
