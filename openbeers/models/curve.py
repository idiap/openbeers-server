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
class CurveType(enum.Enum):

    none = 0

# ---

class CurveTypeInfoItem(pydantic.BaseModel):

    pass

# ---

@enum.unique
class CurveTypeInfo(enum.Enum):

    none = CurveTypeInfoItem()

# ---

class Curve(sqlmodel.SQLModel, table=True):

    __tablename__ = 'curve'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    curve_type : CurveType = field.Enum(CurveType)
    data : geometry.MultiCurve = field.MultiCurve3D()
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int = field.ForeignKey('layer.id')
    extent_id : int = field.ForeignKey('extent.id')
    object_id : int | None = field.NullableForeignKey(foreign_key="object.id")
    parent_id: int | None = field.NullableForeignKey(foreign_key="curve.id")

    parent: typing.Optional['Curve'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Curve.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Curve'] = sqlmodel.Relationship(
        back_populates='parent',
        cascade_delete=True
    )
    asset : Asset | None = sqlmodel.Relationship(back_populates='curves')
    layer : Layer = sqlmodel.Relationship(back_populates='curves')
    extent : Extent = sqlmodel.Relationship(back_populates='curves')
    object : Object | None = sqlmodel.Relationship(back_populates='curves')

    @typing.override
    def __str__(self) -> str:
        return f"<Curve id={self.id} layer_id={self.layer_id} object_id={self.object_id}>"
        
# ---
