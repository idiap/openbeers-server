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
    from openbeers.models.attribute_type import AttributeType
    from openbeers.models.time_series_type import TimeSeriesType

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Unit(sqlmodel.SQLModel, table=True):

    __tablename__ = 'unit'

    id: int | None = field.PrimaryKey()
    symbol : str
    name : str

    attribute_types : list['AttributeType'] = sqlmodel.Relationship(back_populates='unit')
    time_series_types : list['TimeSeriesType'] = sqlmodel.Relationship(back_populates='unit')

    @typing.override
    def __str__(self) -> str:
        return self.symbol
    
# ---
