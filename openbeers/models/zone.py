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

from openbeers.models.extent import Extent
from openbeers import field

if typing.TYPE_CHECKING:
    from openbeers.models.object import Object
    from openbeers.models.surface import Surface
    from openbeers.models.simulation import Simulation
    from openbeers.models.climate import Climate

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportDeprecated=false
# pyright: reportAny=false

# ---

@enum.unique
class ZoneType(enum.Enum):

    none = 0
    world = 1
    country = 2
    region = 3
    district = 4
    municipality = 5
    neighborhood = 6
    block = 7

# ---

@enum.unique
class ZoneStatus(enum.Enum):
     
    created = 0
    processing_data = 1
    processed_data = 2
    processing_buildings = 3
    processed_buildings = 4
    processing_geometry = 5
    processed_geometry = 6
    processing_information = 7
    processed = 8
    error = 9

# ---

class Zone(sqlmodel.SQLModel, table=True):

    __tablename__ = 'zone'

    id: int | None = field.PrimaryKey()
    name : str
    extent_id : int = field.ForeignKey('extent.id')
    parent_id: int | None = field.NullableForeignKey(foreign_key="zone.id")
    type : ZoneType = field.Enum(enum_type=ZoneType)
    status : ZoneStatus = field.Enum(enum_type=ZoneStatus)

    parent: typing.Optional['Zone'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Zone.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Zone'] = sqlmodel.Relationship(
        back_populates='parent',
        cascade_delete=True
    )
    extent : Extent = sqlmodel.Relationship(back_populates='zones')
    objects : list['Object'] = sqlmodel.Relationship(
        back_populates='zone',
        cascade_delete=True
    )
    surfaces : list['Surface'] = sqlmodel.Relationship(
        back_populates='zone',
        cascade_delete=True
    )
    simulations : list['Simulation'] = sqlmodel.Relationship(
        back_populates='zone',
        cascade_delete=True
    )
    climates : list['Climate'] = sqlmodel.Relationship(
        back_populates='zone',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
