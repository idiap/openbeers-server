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
from openbeers.models.zone import Zone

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
class SurfaceType(enum.Enum):

    multipolygon3d = 0
    geometry_collection = 1

# ---

class SurfaceTypeInfoItem(pydantic.BaseModel):

    pass

# ---

@enum.unique
class SurfaceTypeInfo(enum.Enum):

    none = SurfaceTypeInfoItem()

# ---

class Surface(sqlmodel.SQLModel, table=True):

    __tablename__ = 'surface'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    surface_type : SurfaceType = field.Enum(SurfaceType)
    data : geometry.MultiPolygon = field.MultiPolygon3D()
    collection : geometry.MultiPolygon = field.GeometryCollection3D()
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int = field.ForeignKey('layer.id')
    zone_id : int = field.ForeignKey('zone.id')
    extent_id : int = field.ForeignKey('extent.id')
    object_id : int | None = field.NullableForeignKey(foreign_key="object.id")
    parent_id: int | None = field.NullableForeignKey(foreign_key="surface.id")

    parent: typing.Optional['Surface'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Surface.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Surface'] = sqlmodel.Relationship(back_populates='parent')
    asset : Asset | None = sqlmodel.Relationship(back_populates='surfaces')
    layer : Layer = sqlmodel.Relationship(back_populates='surfaces')
    zone : Zone = sqlmodel.Relationship(back_populates='surfaces')
    extent : Extent = sqlmodel.Relationship(back_populates='surfaces')
    object : Object | None = sqlmodel.Relationship(back_populates='surfaces')

    @typing.override
    def __str__(self) -> str:
        return f"<Surface id={self.id} layer_id={self.layer_id} object_id={self.object_id}>"

# ---
