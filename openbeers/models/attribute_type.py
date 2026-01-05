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
    from openbeers.models.attribute import Attribute

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false
# pyright: reportAny=false

# ---

class AttributeType(sqlmodel.SQLModel, table=True):

    __tablename__ = 'attribute_type'

    id: int | None = field.PrimaryKey()
    name : str
    alias : str
    unit_id : int | None = field.ForeignKey('unit.id')

    attributes : list['Attribute'] = sqlmodel.Relationship(back_populates='attribute_type')
    unit : Unit | None = sqlmodel.Relationship(back_populates='attribute_types')

    @typing.override
    def __str__(self) -> str:
        return self.name

# ---
