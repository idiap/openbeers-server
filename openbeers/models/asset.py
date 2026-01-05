#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import os
import enum

import pydantic
import sqlmodel

from openbeers.models.feature import Feature
from openbeers import field

import typing

from openbeers.models.interval import Interval
from openbeers.models.layer import Layer
if typing.TYPE_CHECKING:
    from openbeers.models.raster import Raster
    from openbeers.models.solid import Solid
    from openbeers.models.surface import Surface
    from openbeers.models.curve import Curve
    from openbeers.models.point import Point
    from openbeers.models.time_series import TimeSeries

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportAny=false

# ---

@enum.unique
class AssetType(enum.Enum):

    tiff_raster = 1
    tiff_raster_zip = 2
    gdb = 3
    gdb_zip = 4
    geopackage = 5
    geopackage_zip = 6
    shapefile = 7
    shapefile_zip = 8
    interlis = 9
    interlis_zip = 10
    xyz = 11
    xyz_zip = 12
    dwg = 13
    dwg_zip = 14
    esri_ascii_grid = 15
    esri_ascii_grid_zip = 16
    dxf = 17
    dxf_zip = 18
    csv = 19
    csv_zip = 20
    gdbp = 21
    gdbp_zip = 22
    zip_archive = 23

# ---

@enum.unique
class AssetCompression(enum.Enum):

    none = 0
    zip = 1

# ---

@pydantic.dataclasses.dataclass
class AssetTypeItem:

    extensions : set[str]
    compression : AssetCompression

# ---

@enum.unique
class AssetTypeInfo(enum.Enum):

    tiff_raster = AssetTypeItem(extensions={'.tif', '.tiff'}, compression=AssetCompression.none)
    tiff_raster_zip = AssetTypeItem(extensions={'.tif.zip', '.tiff.zip'}, compression=AssetCompression.zip)
    gdb = AssetTypeItem(extensions={'.gdb'}, compression=AssetCompression.none)
    gdb_zip = AssetTypeItem(extensions={'.gdb.zip'}, compression=AssetCompression.zip)
    geopackage = AssetTypeItem(extensions={'.gpkg'}, compression=AssetCompression.none)
    geopackage_zip = AssetTypeItem(extensions={'.gpkg.zip'}, compression=AssetCompression.zip)
    shapefile = AssetTypeItem(extensions={'.shp'}, compression=AssetCompression.none)
    shapefile_zip = AssetTypeItem(extensions={'.shp.zip'}, compression=AssetCompression.zip)
    interlis = AssetTypeItem(extensions={'.xtf'}, compression=AssetCompression.none)
    interlis_zip = AssetTypeItem(extensions={'.xtf.zip'}, compression=AssetCompression.zip)
    xyz = AssetTypeItem(extensions={'.xyz'}, compression=AssetCompression.none)
    xyz_zip = AssetTypeItem(extensions={'.xyz.zip'}, compression=AssetCompression.zip)
    dwg = AssetTypeItem(extensions={'.dwg'}, compression=AssetCompression.none)
    dwg_zip = AssetTypeItem(extensions={'.dwg.zip'}, compression=AssetCompression.zip)
    esri_ascii_grid = AssetTypeItem(extensions={'.esriasciigrid'}, compression=AssetCompression.none)
    esri_ascii_grid_zip = AssetTypeItem(extensions={'.esriasciigrid.zip'}, compression=AssetCompression.zip)
    dxf = AssetTypeItem(extensions={'.dxf'}, compression=AssetCompression.none)
    dxf_zip = AssetTypeItem(extensions={'.dxf.zip'}, compression=AssetCompression.zip)
    csv = AssetTypeItem(extensions={'.csv'}, compression=AssetCompression.none)
    csv_zip = AssetTypeItem(extensions={'.csv.zip'}, compression=AssetCompression.zip)
    gdbp = AssetTypeItem(extensions={'.gdbp'}, compression=AssetCompression.none)
    gdbp_zip = AssetTypeItem(extensions={'.gdbp.zip'}, compression=AssetCompression.zip)
    zip_archive = AssetTypeItem(extensions={'.zip'}, compression=AssetCompression.zip)

# ---

class Asset(sqlmodel.SQLModel, table=True):

    __tablename__ = 'asset'

    id: int | None = field.PrimaryKey()
    name : str
    file_name : str
    file_type : AssetType = field.Enum(AssetType)
    file_url : str
    downloaded : bool
    feature_id : int = field.ForeignKey('feature.id')
    layer_id : int | None = field.ForeignKey('layer.id')
    interval_id : int | None = field.ForeignKey('interval.id')

    feature : Feature = sqlmodel.Relationship(back_populates='assets')
    layer : Layer | None = sqlmodel.Relationship(back_populates='assets')
    interval : Interval = sqlmodel.Relationship(back_populates='assets')
    rasters : list['Raster'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )
    solids : list['Solid'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )
    surfaces : list['Surface'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )
    curves : list['Curve'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )
    points : list['Point'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )
    time_series : list['TimeSeries'] = sqlmodel.Relationship(
        back_populates='asset',
        cascade_delete=False
    )

    @property
    def file_path_relative(self) -> str:
        return os.path.join(self.feature.feature_directory_relative, self.file_name)

    @typing.override
    def __str__(self) -> str:
        return f"<Asset id={self.id} name={self.name} layer_id={self.layer_id}>"

# ---
