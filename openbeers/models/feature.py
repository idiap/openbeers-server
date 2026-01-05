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

from openbeers.models.dataset import Dataset
from openbeers.models.interval import Interval
from openbeers.models.extent import Extent

if typing.TYPE_CHECKING:
    from openbeers.models.asset import Asset

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Feature(sqlmodel.SQLModel, table=True):

    __tablename__ = "feature"
    
    id: int | None = field.PrimaryKey()
    name : str
    items_url : str | None
    webpage_url : str | None
    dataset_id : int = field.ForeignKey("dataset.id")
    interval_id : int | None = field.ForeignKey("interval.id")
    extent_id : int | None = field.ForeignKey("extent.id")

    dataset : Dataset = sqlmodel.Relationship(back_populates="features")
    interval : Interval | None = sqlmodel.Relationship(back_populates="features")
    extent : Extent | None = sqlmodel.Relationship(back_populates="features")
    assets : list["Asset"] = sqlmodel.Relationship(
        back_populates="feature",
        cascade_delete=True
    )

    @property
    def feature_directory_relative(self) -> str:
        return self.dataset.base_directory_relative

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
