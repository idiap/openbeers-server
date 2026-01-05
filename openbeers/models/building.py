#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import sqlmodel

from openbeers import field

from openbeers.models.attribute import Attribute
from openbeers.models.object import Object

if typing.TYPE_CHECKING:
    from openbeers.models.energy_renovation import EnergyRenovation

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Building(sqlmodel.SQLModel, table=True):

    __tablename__ = "building"

    id : int | None = field.PrimaryKey()
    object_id : int | None = field.ForeignKey("object.id")
    geometry_processed : bool = False
    egid_attribute_id : int | None = field.ForeignKey("attribute.id")
    egrid_attribute_id : int | None = field.ForeignKey("attribute.id")
    uuid_attribute_id : int | None = field.ForeignKey("attribute.id")
    area_attribute_id : int | None = field.ForeignKey("attribute.id")
    height_attribute_id : int | None = field.ForeignKey("attribute.id")
    altitude_attribute_id : int | None = field.ForeignKey("attribute.id")
    volume_attribute_id : int | None = field.ForeignKey("attribute.id")
    num_floors_attribute_id : int | None = field.ForeignKey("attribute.id")
    construction_period_attribute_id : int | None = field.ForeignKey("attribute.id")
    building_type_attribute_id : int | None = field.ForeignKey("attribute.id")
    sre_attribute_id : int | None = field.ForeignKey("attribute.id")
    floor_height_attribute_id : int | None = field.ForeignKey("attribute.id")
    area_person_attribute_id : int | None = field.ForeignKey("attribute.id")
    habitable_surface_attribute_id : int | None = field.ForeignKey("attribute.id")
    num_occupants_attribute_id : int | None = field.ForeignKey("attribute.id")
    street_object_id : int | None = field.ForeignKey("object.id")
    municipality_object_id : int | None = field.ForeignKey("object.id")
    footprint_object_id : int | None = field.ForeignKey("object.id")
    footprint_surface_id : int | None = field.ForeignKey("surface.id")
    regbl_object_id : int | None = field.ForeignKey("object.id")
    land_plot_object_id : int | None = field.ForeignKey("object.id")
    land_plot_surface_id : int | None = field.ForeignKey("surface.id")
    floor_surface_id : int | None = field.ForeignKey("surface.id")
    wall_surface_id : int | None = field.ForeignKey("surface.id")
    roof_surface_id : int | None = field.ForeignKey("surface.id")
    building_solid_id : int | None = field.ForeignKey("solid.id")
    roof_solid_id : int | None = field.ForeignKey("solid.id")

    object : Object = sqlmodel.Relationship(
        back_populates="building",
        sa_relationship_kwargs=dict(
            primaryjoin="Building.object_id==Object.id",
            lazy="joined"
        )
    )
    egid : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.egid_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    egrid : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.egrid_attribute_id==Attribute.id",
            lazy="joined"
        )
    ) 
    uuid : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.uuid_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    area : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.area_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    height : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.height_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    altitude : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.altitude_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    volume : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.volume_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    num_floors : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.num_floors_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    construction_period : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.construction_period_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    building_type : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.building_type_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    sre : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.sre_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    floor_height : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.floor_height_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    area_person : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.area_person_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    habitable_surface : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.habitable_surface_attribute_id==Attribute.id",
            lazy="joined"
        )
    )
    num_occupants : Attribute | None = sqlmodel.Relationship(
        sa_relationship_kwargs=dict(
            primaryjoin="Building.num_occupants_attribute_id==Attribute.id",
            lazy="joined"
        )
    )

    energy_renovations : list["EnergyRenovation"] = sqlmodel.Relationship(
        back_populates="building",
        cascade_delete=True
    )

    # TODO secondary object and surfaces

    @typing.override
    def __str__(self) -> str:
        return self.object.name
      
# ---
