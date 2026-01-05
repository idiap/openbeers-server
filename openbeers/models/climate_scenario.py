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
    from openbeers.models.climate import Climate
    from openbeers.models.scenario import Scenario
    from openbeers.models.time_series import TimeSeries

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class ClimateScenario(sqlmodel.SQLModel, table=True):

    __tablename__ = 'climate_scenario'

    id: int | None = field.PrimaryKey()
    name : str
    climate_file_postfix : str

    climates : list['Climate'] = sqlmodel.Relationship(
        back_populates='climate_scenario',
        cascade_delete=True
    )
    scenarios : list['Scenario'] = sqlmodel.Relationship(
        back_populates='climate_scenario',
        cascade_delete=True
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='climate_scenario',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"<Climate id={self.id} name={self.name}>"

# ---
