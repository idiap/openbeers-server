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
class EnergyPhotovoltaicSystemType(enum.Enum):

    none = 0
    roof_photovoltaic_system = 1
    wall_photovoltaic_system = 2

# ---

class EnergyPhotovoltaicSystem(sqlmodel.SQLModel, table=True):

    __tablename__ = "energy_photovoltaic_system"

    id : int | None = field.PrimaryKey()
    type : EnergyPhotovoltaicSystemType = field.Enum(EnergyPhotovoltaicSystemType)
    object_id : int = field.ForeignKey("object.id")
    energy_renovation_id : int | None  = field.NullableForeignKey("energy_renovation.id")

    network_power_node_id : int | None = field.NullableForeignKey("network_power_node.id")
    building_power_source_id : int | None = field.NullableForeignKey("building_power_source.id")
    building_boundary_id : int | None = field.NullableForeignKey("building_boundary.id")

    reference_efficiency_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    nominal_operating_cell_temperature_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    reference_temperature_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    maximum_power_voltage_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    voltage_temperature_coefficient_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    photovoltaic_ratio_attribute_id : int | None = field.NullableForeignKey("attribute.id")
    photovoltaic_surface_attribute_id : int | None = field.NullableForeignKey("attribute.id")

    object : Object = sqlmodel.Relationship(
        back_populates="energy_photovoltaic_system",
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.object_id==Object.id",
            lazy="joined"
        )
    )

    energy_renovation : EnergyRenovation | None  = sqlmodel.Relationship(
        back_populates="energy_photovoltaic_systems"
    )

    reference_efficiency : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.reference_efficiency_attribute_id==Attribute.id",
            lazy="joined"
        ))
    nominal_operating_cell_temperature : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.nominal_operating_cell_temperature_attribute_id==Attribute.id",
            lazy="joined"
        ))
    reference_temperature : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.reference_temperature_attribute_id==Attribute.id",
            lazy="joined"
        ))
    maximum_power_voltage : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.maximum_power_voltage_attribute_id==Attribute.id",
            lazy="joined"
        ))
    voltage_temperature_coefficient : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.voltage_temperature_coefficient_attribute_id==Attribute.id",
            lazy="joined"
        ))
    photovoltaic_ratio : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.photovoltaic_ratio_attribute_id==Attribute.id",
            lazy="joined"
        ))
    photovoltaic_surface : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="EnergyPhotovoltaicSystem.photovoltaic_surface_attribute_id==Attribute.id",
            lazy="joined"
        ))

    @typing.override
    def __str__(self) -> str:
        return self.object.name

# ---
