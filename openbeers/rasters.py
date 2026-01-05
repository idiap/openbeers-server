#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# adapted from https://geoalchemy-2.readthedocs.io/en/0.14.1/gallery/test_insert_raster.html
# adapted from https://geoalchemy-2.readthedocs.io/en/0.14.1/gallery/test_decipher_raster.html

import os
import math
import sys
import struct
import binascii

import geoalchemy2.functions
import torch
import numpy
import pydantic
import geoalchemy2
import sqlmodel
import rasterio # type:ignore
import rasterio.io # type:ignore

from openbeers import config
from openbeers import database
from openbeers import geometry
from openbeers import objects
from openbeers import zones

from openbeers.models.asset import Asset, AssetType
from openbeers.models.extent import Extent
from openbeers.models.layer import Layer, LayerType
from openbeers.models.object import Object
from openbeers.models.raster import Raster, RasterType

# ---

# pyright: strict
# pyright: reportMissingTypeStubs=false
# pyright: reportUnknownArgumentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false
# pyright: reportMissingTypeArgument=false
# pyright: reportAny=false
# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportAttributeAccessIssue=false

# ---

# TODO
# 1) check functions comply to WKB format
# 2) implement no_data 
# 3) clean the code

# ---

_DTYPE = {
    "?": [0, "?", 1],
    "u1": [2, "B", 1],
    "i1": [3, "b", 1],
    "B": [4, "B", 1],
    "i2": [5, "h", 2],
    "u2": [6, "H", 2],
    "i4": [7, "i", 4],
    "u4": [8, "I", 4],
    "f4": [10, "f", 4],
    "f8": [11, "d", 8],
}

_PTYPE = {
    0: ["?", "?", 1],
    1: ["B", "B", 1],
    2: ["B", "B", 1],
    3: ["b", "b", 1],
    4: ["B", "B", 1],
    5: ["h", "i2", 2],
    6: ["H", "u2", 2],
    7: ["i", "i4", 4],
    8: ["I", "u4", 4],
    10: ["f", "f4", 4],
    11: ["d", "f8", 8],
}

_ENDIANNESS : dict[int, str] = {
    0: ">",
    1: "<",
}

# ---

class RasterData(pydantic.BaseModel):

    class Config:

        arbitrary_types_allowed : bool = True

    size_x : int
    size_y : int
    scale_x : float
    scale_y : float
    pos_x : float
    pos_y : float
    srid : int
    num_bands : int
    no_data : float
    dtype : str
    data : torch.Tensor
    #mask : torch.Tensor

    @pydantic.field_serializer('data')
    def serialize_torch_data(self, data : torch.Tensor) -> list[list[list[float]]]:
        #data = data - data.mean()
        return data.tolist()

# ---

def import_geotiff_file(file_path : pydantic.FilePath) -> RasterData:
    with rasterio.open(file_path) as tiff_reader:
        assert isinstance(tiff_reader, rasterio.io.DatasetReader)
        data = tiff_reader.read()
        #mask = tiff_reader.dataset_mask()
        meta = tiff_reader.meta
        transform = tiff_reader.transform.to_gdal()
        srid = int(tiff_reader.crs.to_string().split("EPSG:")[1])
        no_data = tiff_reader.meta.get("nodata")
        geotiff_data = RasterData(
            size_x=meta['width'],
            size_y=meta['height'],
            scale_x=transform[1],
            scale_y=transform[5],
            pos_x=transform[0],
            pos_y=transform[3],
            srid=srid,
            num_bands=tiff_reader.count,
            no_data=no_data,
            dtype=meta['dtype'],
            data=torch.tensor(data),
            #mask=torch.tensor(mask)
        )
        return geotiff_data

# ---

def raster_data_to_postgis(
    raster_data : RasterData
) -> geoalchemy2.elements.RasterElement:
    format_string = "bHHddddddIHH"
    endian : str
    if sys.byteorder == "big":
        endian = ">"
        endian_byte = 0
    elif sys.byteorder == "little":
        endian = "<"
        endian_byte = 1
    else:
        raise RuntimeError
    header = bytes()
    VERSION = 0
    skew_x = 0
    skew_y = 0
    fmt = f"{endian}{format_string}"
    header = struct.pack(
        fmt,
        endian_byte,
        VERSION,
        raster_data.num_bands,
        raster_data.scale_x,
        raster_data.scale_y,
        raster_data.pos_x,
        raster_data.pos_y,
        skew_x,
        skew_y,
        raster_data.srid,
        raster_data.size_x,
        raster_data.size_y,
    )
    is_offline = False
    has_nodata_value = False
    is_nodata_value = False
    reserved = False
    dt_short = numpy.dtype(raster_data.dtype).str[1:]
    pix_type, nodata_fmt, _ = _DTYPE[dt_short]
    binary_str = f"{is_offline:b}{has_nodata_value:b}{is_nodata_value:b}{reserved:b}{pix_type:b}"
    binary_decimal = int(binary_str, 2)
    band_header = struct.pack("<b", binary_decimal)
    assert isinstance(nodata_fmt, str)
    nodata = struct.pack(nodata_fmt, int(raster_data.no_data or 0))
    num_pixels = raster_data.size_x * raster_data.size_y
    bands = []
    for _ in range(1, raster_data.num_bands + 1):
        band_array : numpy.ndarray = raster_data.data.numpy()
        band_binary = band_array.reshape(num_pixels).tobytes()
        bands.append(band_header + nodata + band_binary)
    all_bands = bytes()
    for b in bands:
        all_bands += b
    wkb = header + all_bands
    return geoalchemy2.elements.RasterElement(data=wkb)

# ---

def postgis_to_raster_data(
    raster_object : geoalchemy2.elements.RasterElement
) -> RasterData:
    def _format_e(endianness : int, struct_format : str):
        return _ENDIANNESS[endianness] + struct_format
    raw = binascii.unhexlify(raster_object.data)
    endianness = struct.unpack("b", raw[0:1])[0]
    # version = struct.unpack(_format_e(endianness, "H"), raw[1:3])[0]
    num_bands = struct.unpack(_format_e(endianness, "H"), raw[3:5])[0]
    scale_x = struct.unpack(_format_e(endianness, "d"), raw[5:13])[0]
    scale_y = struct.unpack(_format_e(endianness, "d"), raw[13:21])[0]
    ip_x = struct.unpack(_format_e(endianness, "d"), raw[21:29])[0]
    ip_y = struct.unpack(_format_e(endianness, "d"), raw[29:37])[0]
    # skew_x = struct.unpack(_format_e(endianness, "d"), raw[37:45])[0]
    # skew_y = struct.unpack(_format_e(endianness, "d"), raw[45:53])[0]
    srid = struct.unpack(_format_e(endianness, "i"), raw[53:57])[0]
    size_x = struct.unpack(_format_e(endianness, "H"), raw[57:59])[0]
    size_y = struct.unpack(_format_e(endianness, "H"), raw[59:61])[0]
    band_size = size_x * size_y
    bands : list[numpy.ndarray] = []
    offset = 61
    for _ in range(num_bands):
        band_header = raw[offset : offset + 1]
        pix_type = struct.unpack(_format_e(endianness, "b"), band_header)[0]
        _, dtype, _ = _PTYPE[pix_type]
        assert isinstance(dtype, str)
        dt = numpy.dtype(dtype)
        _endianness = _ENDIANNESS[endianness]
        assert _endianness in ['S', '<', '>', '=', '|', 'L', 'B', 'N', 'I']
        dt = dt.newbyteorder(_endianness) # type:ignore
        offset += 4
        band = numpy.frombuffer(raw, dtype=dtype, count=size_y * size_x, offset=offset + 1)
        band = numpy.reshape(band, ((size_y, size_x)))
        bands.append(band)
        offset = offset + 2 + band_size
    no_data = -9999.0 # TODO
    np_bands = numpy.stack(bands)
    data = torch.tensor(np_bands)
    dtype = 'float32' # TODO
    raster_data = RasterData(
        size_x=size_x,
        size_y=size_y,
        scale_x=scale_x,
        scale_y=scale_y,
        pos_x=ip_x,
        pos_y=ip_y,
        srid=srid,
        num_bands=num_bands,
        no_data=no_data,
        dtype=dtype,
        data=data
    )
    return raster_data

# ---

# TODO: fetch from raster
RASTER_CRS = geometry.CoordinateSystem.LV95

# ---

def load_zone_raster_layer(
    zone_id : int, 
    layer_id : int
) -> RasterData:
    with sqlmodel.Session(database.engine) as session:
        zone_bounding_box = zones.get_zone_bounding_box(
            zone_id=zone_id,
            coordinate_system= geometry.CoordinateSystem.WGS84
        )
        zone_bounding_polygon = zone_bounding_box.to_wkt_polygon()
        extents_in_zone_ids = session.exec(
            sqlmodel.select(Extent.id)
            .where(geoalchemy2.functions.ST_Intersects(
                geoalchemy2.functions.ST_GeomFromEWKB(Extent.polygon),
                zone_bounding_polygon,
            ))
        ).all()
        tiles = session.exec(
            sqlmodel.select(Raster)
            .where(Raster.layer_id == layer_id)
            .where(sqlmodel.col(Raster.extent_id).in_(extents_in_zone_ids))
        ).all()
        print(f"-> loading {len(tiles)} raster tiles")
        if len(tiles) < 1:
            raise RuntimeError(f'Missing tile data for layer.id={layer_id} zone.id={zone_id}')
        rasters : list[RasterData] = []
        raster_scale_x : float | None = None
        raster_scale_y : float | None = None
        raster_num_bands : int | None = None
        raster_dtype : torch.dtype | None = None
        raster_srid : int | None = None
        EPSILON : float = 0.0001
        for tile in tiles:
            raster_data = postgis_to_raster_data(
                raster_object=tile.data
            )
            rasters.append(raster_data)
            if raster_scale_x is None:
                raster_scale_x = raster_data.scale_x
            elif abs(raster_scale_x - raster_data.scale_x) > EPSILON:
                raise RuntimeError("Raster scale mismatch")
            if raster_scale_y is None:
                raster_scale_y = raster_data.scale_y
            elif abs(raster_scale_x - raster_data.scale_x) > EPSILON:
                raise RuntimeError("Raster scale mismatch")
            if raster_num_bands is None:
                if raster_data.data.ndim != 3:
                    raise RuntimeError("Raster dimension error")
                raster_num_bands = raster_data.data.shape[0]
            elif raster_num_bands != raster_data.data.shape[0]:
                raise RuntimeError("Raster num_bands mismatch")
            if raster_dtype is None:
                raster_dtype = raster_data.data.dtype
            elif raster_dtype != raster_data.data.dtype:
                raise RuntimeError("Raster dtype mismatch")
            if raster_srid is None:
                raster_srid = raster_data.srid
        if raster_scale_x is None or raster_scale_y is None:
            raise RuntimeError("Cannot fetch raster scale")
        if raster_num_bands is None:
            raise RuntimeError("Cannot fetch raster num bands")
        if raster_dtype is None:
            raise RuntimeError("Cannot fetch raster dtype")
        if raster_srid is None:
            raise RuntimeError("Cannot fetch raster srid")
        zone_bounding_box = zone_bounding_box.to_coordinate_system(
            coordinate_system=RASTER_CRS
        )
        zone_box_origin_x : float = zone_bounding_box.min_x
        zone_box_origin_y : float = zone_bounding_box.max_y
        zone_box_side_x : float = zone_bounding_box.max_x - zone_bounding_box.min_x
        zone_box_side_y : float = zone_bounding_box.max_y - zone_bounding_box.min_y
        zone_box_ratio_x : float = zone_box_side_x / raster_scale_x
        zone_box_ratio_y : float = zone_box_side_y / raster_scale_y
        zone_box_size_x : int = math.floor(abs(zone_box_ratio_x))
        zone_box_size_y : int = math.floor(abs(zone_box_ratio_y))
        output_raster_data = torch.zeros(
            size=(
                raster_num_bands,
                zone_box_size_y,
                zone_box_size_x
            ),
            dtype=raster_dtype
        )
        for raster in rasters:
            raster_origin_x : float = raster.pos_x
            raster_origin_y : float = raster.pos_y
            raster_origin_relative_x : float = raster_origin_x - zone_box_origin_x
            raster_origin_relative_y : float = raster_origin_y - zone_box_origin_y
            raster_origin_i_x : int = math.floor(raster_origin_relative_x / raster_scale_x)
            raster_origin_i_y : int = math.floor(raster_origin_relative_y / raster_scale_y)
            raster_corner_i_x : int = raster_origin_i_x +  raster.size_x
            raster_corner_i_y : int = raster_origin_i_y +  raster.size_x
            tile_origin_j_x = max(0, -raster_origin_i_x)
            tile_origin_j_y = max(0, -raster_origin_i_y)
            tile_corner_j_x = min(raster.size_x, zone_box_size_x - raster_origin_i_x)
            tile_corner_j_y = min(raster.size_y, zone_box_size_y - raster_origin_i_y)
            raster_origin_i_x = max(0, min(raster_origin_i_x, zone_box_size_x))
            raster_origin_i_y = max(0, min(raster_origin_i_y, zone_box_size_y))
            raster_corner_i_x = max(0, min(raster_corner_i_x, zone_box_size_x))
            raster_corner_i_y = max(0, min(raster_corner_i_y, zone_box_size_y))
            tile_origin_j_x = max(0, min(tile_origin_j_x, raster.size_x))
            tile_origin_j_y = max(0, min(tile_origin_j_y, raster.size_y))
            tile_corner_j_x = max(0, min(tile_corner_j_x, raster.size_x))
            tile_corner_j_y = max(0, min(tile_corner_j_y, raster.size_y))
            output_raster_data[
                :,
                raster_origin_i_y:raster_corner_i_y,
                raster_origin_i_x:raster_corner_i_x
            ] = raster.data[
                :,
                tile_origin_j_y:tile_corner_j_y,
                tile_origin_j_x:tile_corner_j_x
            ]
    print("... done")
    return RasterData(
        size_x=zone_box_size_x,
        size_y=zone_box_size_y,
        scale_x=raster_scale_x,
        scale_y=raster_scale_y,
        pos_x=zone_box_origin_x,
        pos_y=zone_box_origin_y,
        srid=raster_srid,
        num_bands=raster_num_bands,
        no_data=0.0,
        dtype=str(raster_dtype),
        data=output_raster_data
    )

# ---

def import_raster_asset(
    asset_id : int,
    layer_id : int,
    extent_id : int,
    object_id : int | None = None
) -> int:
    """ Loads a raster asset, insert it in database and returns it's id. """
    with sqlmodel.Session(database.engine) as session:
        asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.id == asset_id)
        ).first()
        if asset is None:
            raise RuntimeError(f"Cannot find asset by id: {asset_id}")
        if asset.file_type == AssetType.tiff_raster:
            file_path = os.path.join(config.openbeers_config.data, asset.file_path_relative)
            geotiff_data = import_geotiff_file(
                file_path=pydantic.FilePath(file_path)
            )
            raster = Raster(
                type=RasterType.elevation,
                size_x=geotiff_data.size_x,
                size_y=geotiff_data.size_y,
                scale_x=geotiff_data.scale_x,
                scale_y=geotiff_data.scale_y,
                pos_x=geotiff_data.pos_x,
                pos_y=geotiff_data.pos_y,
                data=raster_data_to_postgis(geotiff_data),
                asset_id=asset.id,
                layer_id=layer_id,
                extent_id=extent_id,
                object_id=object_id,
                parent_id=None
            )
            session.add(raster)
            session.commit()
            session.refresh(raster)
            if raster.id is None:
                raise RuntimeError()
            return raster.id
        else:
            raise RuntimeError(f"Unsupported asset type: {asset.file_type}")

# ---

def import_raster_layer(
    layer_name : str,
    zone_id : int,
    features_ids : list[int]
) -> None:
    """ Import a raster elevation layer's assets. """
    with sqlmodel.Session(bind=database.engine) as session:
        layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == layer_name)
        ).first()
        if layer is None or layer.id is None:
            raise RuntimeError(f"Cannot find layer by name: {layer_name}")
        layer_config = config.get_layer_config(layer_name=layer_name)
        if layer_config is None:
            raise RuntimeError(f"Cannot find config for raster layer: {layer_name}")
        if layer_config.type != LayerType.elevation:
            raise RuntimeError(f"Only elevation layers supported: {layer_name}")
        if layer.type == LayerType.elevation:
            elevation_object_type_id = objects.get_object_type_id(
                object_type_name="Elevation Model"
            )
            elevation_object = Object(
                name=f"Elevation-{layer_name}",
                object_type_id=elevation_object_type_id,
                layer_id=layer.id,
                zone_id=zone_id,
                parent_id=None
            )
            session.add(elevation_object)
            session.commit()
            session.refresh(elevation_object)
            assets = session.exec(
                sqlmodel.select(Asset)
                .where(Asset.layer_id == layer.id)
                .where(sqlmodel.col(Asset.feature_id)
                    .in_(features_ids)
                )
            )
            for layer_asset in assets:
                extent_id : int
                if (layer_asset.feature.extent is not None and
                    layer_asset.feature.extent.id is not None
                ):
                    extent_id=layer_asset.feature.extent.id
                else:
                    raise RuntimeError("Asset feature has no extent")
                if layer_asset.id is None:
                    continue
                _ = import_raster_asset(
                    asset_id=layer_asset.id,
                    layer_id=layer.id,
                    extent_id=extent_id,
                    object_id=elevation_object.id
                )

# ---
