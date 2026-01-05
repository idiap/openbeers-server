#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel
import sqlalchemy.sql.schema

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false
# pyright: reportImportCycles=false
# pyright: reportIncompatibleVariableOverride=false
# pyright: reportAny=false
# pyright: reportMissingTypeArgument=false
# pyright: reportUnknownArgumentType=false

# ---

class UsageProfile(sqlmodel.SQLModel, table=True):

    class Config:

        arbitrary_types_allowed=True

    __tablename__ = "usage_profile"

    id : int | None = field.PrimaryKey()
    name : str
    yearly_profile : sqlmodel.ARRAY = sqlmodel.Field(
        default_factory=list, 
        sa_column=sqlalchemy.sql.schema.Column(
            sqlmodel.ARRAY(item_type=sqlmodel.Float)
        )
    )
    daily_profile : sqlmodel.ARRAY = sqlmodel.Field(
        default_factory=list, 
        sa_column=sqlalchemy.sql.schema.Column(
            sqlmodel.ARRAY(item_type=sqlmodel.Float)
        )
    )

# ---
