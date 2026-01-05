#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum
import typing

import pydantic
import sqlmodel

from openbeers.models.asset import Asset
from openbeers.models.layer import Layer
from openbeers.models.extent import Extent
from openbeers.models.object import Object

from openbeers import field
from openbeers import geometry

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false
# pyright: reportImportCycles=false
# pyright: reportDeprecated=false
# pyright: reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class SolidType(enum.Enum):

    none = 0

# ---

class SolidTypeInfoItem(pydantic.BaseModel):

    pass

# ---

@enum.unique
class SolidTypeInfo(enum.Enum):

    none = SolidTypeInfoItem()

# ---

class Solid(sqlmodel.SQLModel, table=True):

    __tablename__ = 'solid'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    solid_type : SolidType = field.Enum(SolidType)
    data : geometry.MultiPolygon = field.MultiPolygon3D()
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int = field.ForeignKey('layer.id')
    extent_id : int = field.ForeignKey('extent.id')
    object_id : int | None = field.NullableForeignKey(foreign_key="object.id")
    parent_id: int | None = field.NullableForeignKey(foreign_key="solid.id")

    parent: typing.Optional['Solid'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Solid.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Solid'] = sqlmodel.Relationship(back_populates='parent')
    asset : Asset | None = sqlmodel.Relationship(back_populates='solids')
    layer : Layer = sqlmodel.Relationship(back_populates='solids')
    extent : Extent = sqlmodel.Relationship(back_populates='solids')
    object : Object | None = sqlmodel.Relationship(back_populates='solids')

    @typing.override
    def __str__(self) -> str:
        return f"<Solid id={self.id} layer_id={self.layer_id} object_id={self.object_id}>"

# ---
