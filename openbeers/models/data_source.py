#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import enum

import sqlmodel

from openbeers import field

import typing
if typing.TYPE_CHECKING:
    from openbeers.models.dataset import Dataset

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class DataSourceType(str, enum.Enum):

    """ Data source type enum. """

    stac = "STAC"
    remote_file = "RemoteFile"
    geo_admin_api = "GeoAdminAPI"
    madd = "MADD"
    csv_file_repo = "CSVFileRepo"

# ---

class DataSource(sqlmodel.SQLModel, table=True):

    """ Data source database element. """

    __tablename__ = "data_source"

    id: int | None = field.PrimaryKey()
    name : str
    title : str
    type : DataSourceType
    url : str | None = None
    path : str | None = None
    metadata_url : str | None = None

    datasets : list["Dataset"] = sqlmodel.Relationship(
        back_populates="data_source",
        cascade_delete=True
    )
    
    @typing.override
    def __str__(self) -> str:
        return self.name
    
# ---
