#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

import sqlmodel

from openbeers.models.climate_scenario import ClimateScenario

import typing
if typing.TYPE_CHECKING:
    from openbeers.models.simulation import Simulation
    from openbeers.models.time_series import TimeSeries
    from openbeers.models.energy_renovation import EnergyRenovation
    from openbeers.models.object import Object

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class ScenarioPhotovoltaicType(enum.Enum):

    none = 0
    surfaces = 1
    roof = 2
    wall = 3
    roof_wall = 4

# ---

class Scenario(sqlmodel.SQLModel, table=True):

    __tablename__ = "scenario"

    id: int | None = field.PrimaryKey()
    name : str
    climate_scenario_id : int = field.ForeignKey("climate_scenario.id")
    archived : bool = False
    visible : bool = True
    calibration : bool = False
    future : bool = False
    renovation_wall : bool = False
    renovation_windows : bool = True
    renovation_roof : bool = False
    renovation_floor : bool = False
    renovation_heat_pump : bool = False
    renovation_start : int = 2010 # TODO inflection
    renovation_rate : float = 0.01
    renovation_min : float = 0.0
    renovation_max : float = 1.0
    full_renovation_wall : bool = True
    full_renovation_windows : bool = True
    full_renovation_roof : bool = True
    full_renovation_floor : bool = True
    full_renovation_heat_pump : bool = True
    full_renovation_start : int = 2010 # TODO inflection
    full_renovation_rate : float = 0.01
    full_renovation_min : float = 0.0
    full_renovation_max : float = 0.5
    photovoltaic_installation : bool
    photovoltaic_type : ScenarioPhotovoltaicType = field.Enum(enum_type=ScenarioPhotovoltaicType)
    photovoltaic_installation_start : int = 2010 # TODO inflection
    photovoltaic_installation_rate : float = 0.01
    photovoltaic_installation_min : float = 0.0
    photovoltaic_installation_max : float = 1.0

    climate_scenario : ClimateScenario = sqlmodel.Relationship(back_populates="scenarios")
    simulations : list["Simulation"] = sqlmodel.Relationship(
        back_populates="scenario",
        cascade_delete=True
    )
    time_series : list["TimeSeries"] = sqlmodel.Relationship(
        back_populates="scenario",
        cascade_delete=True
    )
    energy_renovations : list["EnergyRenovation"] = sqlmodel.Relationship(
        back_populates="scenario",
        cascade_delete=True
    )
    objects : list["Object"] = sqlmodel.Relationship(
        back_populates="scenario",
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return self.name

# ---
