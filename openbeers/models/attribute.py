#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum
import typing

import sqlmodel

from openbeers.models.attribute_type import AttributeType
from openbeers.models.object import Object

from openbeers import field
from openbeers.models.simulation import Simulation

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class AttributeValueType(enum.Enum):

    none = 0
    string = 1
    integer = 2
    float = 3
    
# ---

class Attribute(sqlmodel.SQLModel, table=True):

    __tablename__ = 'attribute'

    id: int | None = field.PrimaryKey()
    value_string : str | None = None
    value_integer : int | None = None
    value_float : float | None = None
    value_type : AttributeValueType = field.Enum(AttributeValueType)
    attribute_type_id : int = field.ForeignKey('attribute_type.id')
    object_id : int = field.ForeignKey('object.id')
    simulation_id : int | None = field.ForeignKey('simulation.id')

    attribute_type : AttributeType = sqlmodel.Relationship(back_populates='attributes')
    object : Object = sqlmodel.Relationship(back_populates='attributes')
    simulation: Simulation | None = sqlmodel.Relationship(back_populates='attributes')

    @typing.override
    def __str__(self) -> str:
        if self.value_type == AttributeValueType.string and self.value_string is not None:
            return f"{self.value_string}"
        elif self.value_type == AttributeValueType.integer and self.value_integer is not None:
            return f"{self.value_integer}"
        elif self.value_type == AttributeValueType.float and self.value_float is not None:
            return f"{self.value_float:.2f}"
        else:
            return "<None>"

# ---
