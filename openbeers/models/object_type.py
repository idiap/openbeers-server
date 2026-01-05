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
    from openbeers.models.object import Object

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportAny=false

# ---

class ObjectType(sqlmodel.SQLModel, table=True):

    __tablename__ = 'object_type'

    id: int | None = field.PrimaryKey()
    name : str

    objects : list['Object'] = sqlmodel.Relationship(back_populates='object_type')

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
