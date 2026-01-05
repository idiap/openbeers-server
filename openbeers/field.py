#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import pydantic
import typing

import geoalchemy2
import sqlmodel
import sqlalchemy
import sqlalchemy_utils # type:ignore

from openbeers import geometry

# ---

# pyright: strict
# pyright: reportMissingTypeStubs=false
# pyright: reportAny=false

# ---

def PrimaryKey() -> int | None:
    return sqlmodel.Field(default=None, primary_key=True)

# ---

def ForeignKey(
    foreign_key : str
) -> int:
    return sqlmodel.Field(
        foreign_key=foreign_key,
        index=True
    )

# ---

def NullableForeignKey(
    foreign_key : str
) -> int:
    return sqlmodel.Field(
        foreign_key=foreign_key,
        index=True,
        default=None
    )

# ---

# TODO: something nicer, maybe w/ generics
def Enum(enum_type : type) -> typing.Any:
    return sqlmodel.Field(
        sqlalchemy.Column(
            sqlalchemy_utils.ChoiceType(
                enum_type, 
                impl=sqlalchemy.Integer()
            ), 
            nullable=False
        )
    )

# ---

def HttpUrl() -> pydantic.HttpUrl:
    return sqlmodel.Field(sa_type=sqlmodel.AutoString)

# ---

def MultiPoint3D() -> geometry.MultiPoint:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.Geometry('MULTIPOINTZ'))
    )

# ---

def MultiCurve3D() -> geometry.MultiCurve:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.Geometry('MULTILINESTRINGZ'))
    )

# ---

def Polygon() -> geometry.Polygon:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.Geometry('POLYGON'))
    )

# ---

def MultiPolygon() -> geometry.MultiPolygon:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.types.Geometry('MULTIPOLYGON'))
    )

# ---

def MultiPolygon3D() -> geometry.MultiPolygon:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.types.Geometry('MULTIPOLYGONZ')),
    )

# ---

def GeometryCollection3D() -> geometry.MultiPolygon:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.types.Geometry('GEOMETRYCOLLECTIONZ')),
    )

# ---

def Raster() -> geoalchemy2.elements.RasterElement:
    return sqlmodel.Field(
        sa_column=sqlalchemy.Column(geoalchemy2.types.Raster)
    )

# ---
