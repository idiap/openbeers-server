#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

import pydantic
import sqlmodel

import typing
if typing.TYPE_CHECKING:
    from openbeers.models.asset import Asset
    from openbeers.models.raster import Raster
    from openbeers.models.solid import Solid
    from openbeers.models.surface import Surface
    from openbeers.models.curve import Curve
    from openbeers.models.point import Point
    from openbeers.models.object import Object
    from openbeers.models.time_series import TimeSeries

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false
# pyright: reportImportCycles=false
# pyright: reportDeprecated=false
# pyright: reportAny=false

# ---

@pydantic.dataclasses.dataclass
class LayerTypeItem:

    description : str

# ---

@enum.unique
class LayerTypeInfo(enum.Enum):

    elevation = LayerTypeItem(description="Elevation layer")
    geometry = LayerTypeItem(description="Geometry layer")
    raster = LayerTypeItem(description="Raster layer")
    data = LayerTypeItem(description="Data layer")

# ---

@enum.unique
class LayerType(enum.Enum):

    elevation = "elevation"
    geometry = "geometry"
    raster = "raster"
    data = "data"

# ---

class Layer(sqlmodel.SQLModel, table=True):

    __tablename__ = 'layer'

    id: int | None = field.PrimaryKey()
    name : str
    type : LayerType = field.Enum(LayerType)
    parent_id: int | None = field.NullableForeignKey(foreign_key="layer.id")

    # use of Optional seems required, the new notation crashes sqlalchemy
    parent: typing.Optional['Layer'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Layer.id')
    )
    children: list['Layer'] = sqlmodel.Relationship(
        back_populates='parent',
        cascade_delete=True
    )
    objects : list['Object'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    assets : list['Asset'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    rasters : list['Raster'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    solids : list['Solid'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    surfaces : list['Surface'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    curves : list['Curve'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    points : list['Point'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='layer',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
