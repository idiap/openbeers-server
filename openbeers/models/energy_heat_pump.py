#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum
import sqlmodel
import typing

from openbeers import field
from openbeers.models.attribute import Attribute
from openbeers.models.energy_renovation import EnergyRenovation
from openbeers.models.object import Object

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class EnergyHeapPumpType(enum.Enum):

    none = 0
    domestic_heat_pump = 1

# ---

class EnergyHeatPump(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_heat_pump"

    id : int | None = field.PrimaryKey()
    type : EnergyHeapPumpType = field.Enum(EnergyHeapPumpType)
    object_id : int = field.ForeignKey("object.id")
    energy_renovation_id : int | None  = field.NullableForeignKey("energy_renovation.id")

    network_power_node_id : int | None = field.NullableForeignKey("network_power_node.id")
    network_thermal_node_id : int | None = field.NullableForeignKey("network_thermal_node.id")
    building_heat_source_id : int | None = field.NullableForeignKey("building_heat_source.id")
    building_cool_source_id : int | None = field.NullableForeignKey("building_cool_source.id")

    rated_power_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    technical_efficiency_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    target_temperature_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    source_temperature_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    depth_minimum_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    depth_maximum_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    thermal_diffusivity_attribute_id : int | None = field.NullableForeignKey("attribute.id")

    object : Object = sqlmodel.Relationship(
        back_populates="energy_heat_pump",
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.object_id==Object.id",
            lazy="joined"
        )
    )
    energy_renovation : EnergyRenovation | None  = sqlmodel.Relationship(
        back_populates="energy_heat_pumps"
    )

    rated_power : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.rated_power_attribute_id==Attribute.id",
            lazy="joined"
        ))
    technical_efficiency : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.technical_efficiency_attribute_id==Attribute.id",
            lazy="joined"
        ))
    target_temperature : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.target_temperature_attribute_id==Attribute.id",
            lazy="joined"
        ))
    source_temperature : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.source_temperature_attribute_id==Attribute.id",
            lazy="joined"
        ))
    depth_minimum : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.depth_minimum_attribute_id==Attribute.id",
            lazy="joined"
        ))
    depth_maximum : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.depth_maximum_attribute_id==Attribute.id",
            lazy="joined"
        ))
    thermal_diffusivity : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyHeatPump.thermal_diffusivity_attribute_id==Attribute.id",
            lazy="joined"
        ))

    @typing.override
    def __str__(self) -> str:
        return self.object.name

# ---
