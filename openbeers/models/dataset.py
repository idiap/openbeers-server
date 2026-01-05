#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import datetime
import os
import typing

import sqlmodel

from openbeers.models.data_source import DataSource
from openbeers.models.interval import Interval
from openbeers.models.extent import Extent
from openbeers import field

if typing.TYPE_CHECKING:
    from openbeers.models.feature import Feature

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Dataset(sqlmodel.SQLModel, table=True):

    """ Represent a dataset in the database. """

    __tablename__ = "dataset"

    id : int | None = field.PrimaryKey()
    name : str
    title : str
    description : str
    provider : str
    license : str
    created : datetime.datetime | None
    updated : datetime.datetime | None
    items_url : str | None
    webpage_url : str | None
    data_source_id : int = field.ForeignKey("data_source.id")
    extent_id : int | None = field.ForeignKey("extent.id")
    interval_id : int | None = field.ForeignKey("interval.id")

    data_source : DataSource = sqlmodel.Relationship(back_populates="datasets")
    features : list["Feature"] = sqlmodel.Relationship(
        back_populates="dataset",
        cascade_delete=True
    )
    extent : Extent | None = sqlmodel.Relationship(back_populates="datasets")
    interval : Interval | None = sqlmodel.Relationship(back_populates="datasets")

    @property
    def base_directory_relative(self) -> str:
        return os.path.join("packages", self.name)

    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
