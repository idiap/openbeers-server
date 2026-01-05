#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing

import sqlmodel

from openbeers.models.zone import Zone
from openbeers.models.layer import Layer
from openbeers.models.object_type import ObjectType

if typing.TYPE_CHECKING:
    from openbeers.models.attribute import Attribute
    from openbeers.models.raster import Raster
    from openbeers.models.solid import Solid
    from openbeers.models.surface import Surface
    from openbeers.models.curve import Curve
    from openbeers.models.point import Point
    from openbeers.models.time_series import TimeSeries
    from openbeers.models.power_plant import PowerPlant
    from openbeers.models.power_node import PowerNode
    from openbeers.models.building import Building
    from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem
    from openbeers.models.energy_heat_pump import EnergyHeatPump
    from openbeers.models.scenario import Scenario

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

class Object(sqlmodel.SQLModel, table=True):

    __tablename__ = 'object'

    id: int | None = field.PrimaryKey()
    name : str
    object_type_id : int = field.ForeignKey('object_type.id')
    zone_id : int = field.ForeignKey('zone.id')
    layer_id : int = field.ForeignKey('layer.id')
    parent_id: int | None = field.NullableForeignKey(foreign_key="object.id")
    scenario_id : int | None  = field.NullableForeignKey("scenario.id")
    scenario_year : int | None = None

    parent: typing.Optional['Object'] = sqlmodel.Relationship(
        back_populates='children',
        sa_relationship_kwargs=dict(remote_side='Object.id')
    ) # use of Optional seems required, the new notation crashes sqlalchemy
    children: list['Object'] = sqlmodel.Relationship(
        back_populates='parent',
        cascade_delete=True
    )
    object_type : ObjectType = sqlmodel.Relationship(
        back_populates='objects'
    )
    zone : Zone = sqlmodel.Relationship(back_populates='objects')
    layer : Layer = sqlmodel.Relationship(back_populates='objects')
    scenario : typing.Optional["Scenario"] = sqlmodel.Relationship(back_populates='objects')
    attributes : list['Attribute'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    power_plants : list['PowerPlant'] =sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    power_nodes : list['PowerNode'] =sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    rasters : list['Raster'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    solids : list['Solid'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    surfaces : list['Surface'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    curves : list['Curve'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    points : list['Point'] = sqlmodel.Relationship(
        back_populates='object',
        cascade_delete=True
    )
    building : typing.Optional['Building'] = sqlmodel.Relationship(
        back_populates='object',
        sa_relationship_kwargs=dict(
            primaryjoin="Building.object_id==Object.id",
            lazy="joined"
        )
    )
    energy_photovoltaic_system : typing.Optional['EnergyPhotovoltaicSystem'] = sqlmodel.Relationship(
        back_populates='object',
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.object_id==Object.id",
            lazy="joined"
        )
    )
    energy_heat_pump : typing.Optional['EnergyHeatPump'] = sqlmodel.Relationship(
        back_populates='object',
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.object_id==Object.id",
            lazy="joined"
        )
    )

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---