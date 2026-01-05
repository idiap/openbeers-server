#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import datetime

import sqlmodel

import typing

if typing.TYPE_CHECKING:
    from openbeers.models.dataset import Dataset
    from openbeers.models.feature import Feature
    from openbeers.models.asset import Asset
    from openbeers.models.time_series import TimeSeries

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Interval(sqlmodel.SQLModel, table=True):

    __tablename__ = 'interval'

    id: int | None = field.PrimaryKey()
    begin : datetime.datetime | None
    end : datetime.datetime | None

    datasets : list['Dataset'] = sqlmodel.Relationship(
        back_populates='interval',
        cascade_delete=True
    )
    features : list['Feature'] = sqlmodel.Relationship(
        back_populates='interval',
        cascade_delete=True
    )
    assets : list['Asset'] = sqlmodel.Relationship(
        back_populates='interval',
        cascade_delete=True
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='interval',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"<Interval id={self.id} begin={self.begin} end={self.end}>"
    
# ---
