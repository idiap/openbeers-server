#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

import typing
if typing.TYPE_CHECKING:
    from openbeers.models.dataset import Dataset
    from openbeers.models.feature import Feature
    from openbeers.models.raster import Raster
    from openbeers.models.solid import Solid
    from openbeers.models.surface import Surface
    from openbeers.models.curve import Curve
    from openbeers.models.point import Point
    from openbeers.models.zone import Zone

from openbeers import geometry
from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

class Extent(sqlmodel.SQLModel, table=True):

    __tablename__ = 'extent'

    id: int | None = field.PrimaryKey()
    polygon : geometry.Polygon = field.Polygon()
    coordinate_system : geometry.CoordinateSystem = field.Enum(
        enum_type=geometry.CoordinateSystem
    )

    datasets : list['Dataset'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    features : list['Feature'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    rasters : list['Raster'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    solids : list['Solid'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    surfaces : list['Surface'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    curves : list['Curve'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    points : list['Point'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )
    zones : list['Zone'] = sqlmodel.Relationship(
        back_populates='extent',
        cascade_delete=True
    )

    @typing.override
    def __str__(self) -> str:
        return f"<Extent id={self.id}>"
   
# ---
