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

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false

# ---

class NameTranslation(sqlmodel.SQLModel, table=True):

    __tablename__ = 'name_translation'

    id: int | None = field.PrimaryKey()
    name : str
    language : str
    translation : str

    @typing.override
    def __str__(self) -> str:
        return f"<NameTranslation id={self.id} name={self.name} translation={self.translation}>"
   
# ---
