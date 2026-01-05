#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum
import typing

import geoalchemy2
import pydantic
import sqlmodel

from openbeers.models.asset import Asset
from openbeers.models.layer import Layer
from openbeers.models.extent import Extent
from openbeers.models.object import Object

from openbeers import field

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
class RasterType(enum.Enum):

    none = 0
    elevation = 1

# ---

# TODO: serialize raster data

type RasterField = typing.Annotated[
    geoalchemy2.elements.RasterElement,
        pydantic.WithJsonSchema(
        json_schema={
            "type": "array",
        }
    )
]

# ---

class Raster(sqlmodel.SQLModel, table=True):

    __tablename__ = 'raster_tile'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    type : RasterType = field.Enum(RasterType)
    size_x : int
    size_y : int
    scale_x : float
    scale_y : float
    pos_x : float
    pos_y : float
    data : RasterField = field.Raster()
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int = field.ForeignKey('layer.id')
    extent_id : int = field.ForeignKey('extent.id')
    object_id : int | None = field.NullableForeignKey(foreign_key="object.id")
    parent_id: int | None = field.NullableForeignKey(foreign_key="raster_tile.id")

    parent: typing.Optional['Raster'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Raster.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Raster'] = sqlmodel.Relationship(back_populates='parent')
    asset : Asset | None = sqlmodel.Relationship(back_populates='rasters')
    layer : Layer = sqlmodel.Relationship(back_populates='rasters')
    extent : Extent = sqlmodel.Relationship(back_populates='rasters')
    object : Object | None = sqlmodel.Relationship(back_populates='rasters')

    @typing.override
    def __str__(self) -> str:
        return f"<Raster id={self.id} type={self.type}>"
   
# ---
