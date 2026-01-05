#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

import sqlmodel

from openbeers.models.climate import Climate
from openbeers.models.scenario import Scenario

import typing

from openbeers.models.zone import Zone
if typing.TYPE_CHECKING:
    from openbeers.models.time_series import TimeSeries
    from openbeers.models.attribute import Attribute

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class SimulationStatus(enum.Enum):

    created = 0                 # created in database
    ready = 1                   # XML has been generated
    running = 2                 # simulation is running
    completed_citysim = 3       # simulation is completed
    processing = 4              # simulation result processing
    completed_processing = 5    # processing is completed
    running_basopra = 6         # basopra to run / running
    completed_basopra = 7       # simulation has finished
    error = 8                   # error

# ---

class Simulation(sqlmodel.SQLModel, table=True):

    __tablename__ = 'simulation'

    id: int | None = field.PrimaryKey()
    name : str
    year : int | None = None
    scenario_id : int = field.ForeignKey(foreign_key="scenario.id")
    climate_id : int = field.ForeignKey(foreign_key="climate.id")
    zone_id : int = field.ForeignKey('zone.id')
    horizon_file : str
    status : SimulationStatus = field.Enum(enum_type=SimulationStatus)

    zone : Zone = sqlmodel.Relationship(back_populates='simulations')
    scenario : Scenario = sqlmodel.Relationship(back_populates='simulations')
    climate : Climate = sqlmodel.Relationship(back_populates='simulations')
    attributes : list['Attribute'] = sqlmodel.Relationship(
        back_populates='simulation',
        cascade_delete=True
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='simulation',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"<Simulation id={self.id} name={self.name}>"
    
# ---
