#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers.models.unit import Unit

import typing
if typing.TYPE_CHECKING:
    from openbeers.models.time_series import TimeSeries

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false
# pyright: reportAny=false

# ---

class TimeSeriesType(sqlmodel.SQLModel, table=True):

    __tablename__ = 'time_series_type'

    id: int | None = field.PrimaryKey()
    name : str
    alias : str
    unit_id : int | None = field.ForeignKey('unit.id')

    unit : Unit | None = sqlmodel.Relationship(back_populates='time_series_types')
    time_series : list['TimeSeries'] = sqlmodel.Relationship(back_populates='time_series_type')
    
    @typing.override
    def __str__(self) -> str:
        return f"{self.name}"

# ---
