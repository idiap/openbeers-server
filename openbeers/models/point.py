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
class PointType(enum.Enum):

    none = 0

# ---

class PointTypeInfoItem(pydantic.BaseModel):

    pass

# ---

@enum.unique
class PointTypeInfo(enum.Enum):

    none = PointTypeInfoItem()

# ---

class Point(sqlmodel.SQLModel, table=True):

    __tablename__ = 'point'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    point_type : PointType = field.Enum(PointType)
    data : geometry.MultiPoint = field.MultiPoint3D()
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int = field.ForeignKey('layer.id')
    extent_id : int = field.ForeignKey('extent.id')
    object_id : int | None = field.NullableForeignKey(foreign_key="object.id")
    parent_id: int | None = field.NullableForeignKey(foreign_key="point.id")

    parent: typing.Optional['Point'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Point.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Point'] = sqlmodel.Relationship(
        back_populates='parent',
        cascade_delete=True
    )
    asset : Asset | None = sqlmodel.Relationship(back_populates='points')
    layer : Layer = sqlmodel.Relationship(back_populates='points')
    extent : Extent = sqlmodel.Relationship(back_populates='points')
    object : Object | None = sqlmodel.Relationship(back_populates='points')

    @typing.override
    def __str__(self) -> str:
        return f"<Point id={self.id} layer_id={self.layer_id} object_id={self.object_id}>"

# ---
