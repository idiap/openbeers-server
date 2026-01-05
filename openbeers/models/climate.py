#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

import typing

if typing.TYPE_CHECKING:
    from openbeers.models.climate_scenario import ClimateScenario
    from openbeers.models.zone import Zone
    from openbeers.models.simulation import Simulation

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Climate(sqlmodel.SQLModel, table=True):

    __tablename__ = 'climate'

    id: int | None = field.PrimaryKey()
    year : int
    climate_file : str 
    climate_scenario_id : int = field.ForeignKey(foreign_key="climate_scenario.id")
    zone_id : int = field.ForeignKey(foreign_key="zone.id")

    climate_scenario : 'ClimateScenario' = sqlmodel.Relationship(back_populates='climates')
    zone : 'Zone' = sqlmodel.Relationship(back_populates='climates')
    simulations : list['Simulation'] = sqlmodel.Relationship(
        back_populates='climate',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"<Climate id={self.id} file={self.climate_file}>"

# ---
