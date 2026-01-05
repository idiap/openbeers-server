#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import os
import sqlalchemy
import sqlmodel

from openbeers import config
from openbeers import database
from openbeers import geometry
from openbeers import geojson
from openbeers.models.extent import Extent
from openbeers.models.object import Object
from openbeers.models.surface import Surface
from openbeers.models.zone import Zone, ZoneStatus, ZoneType

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false
# pyright: reportUnnecessaryComparison=false
# pyright: reportArgumentType=false

# ---

def get_zone_bounding_box(
    zone_id : int,
    coordinate_system : geometry.CoordinateSystem | None = None
) -> geometry.BoundingBox:
    with sqlmodel.Session(database.engine) as session:
        zone = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            raise RuntimeError("Cannot find zone")
        if zone.extent is None:
            raise RuntimeError("Cannot find zone extent")
        if zone.extent.polygon is None:
            raise RuntimeError("Cannot find zone extent polygon")
        zone_bounding_box = geometry.get_polygon_bounding_box(
            polygon=zone.extent.polygon,
            coordinate_system=zone.extent.coordinate_system
        )
        if coordinate_system is not None:
            return zone_bounding_box.to_coordinate_system(
                coordinate_system=coordinate_system
            )
        return zone_bounding_box

# ---

def create_zone(
    zone_name : str,
    parent_zone_id : int,
    polygon_boundary : geojson.GeoJSONPolygon,
    coordinate_system : geometry.CoordinateSystem,
    zone_type : ZoneType = ZoneType.block,
    zone_status : ZoneStatus = ZoneStatus.created
) -> int:
    with sqlmodel.Session(database.engine) as session:
        polygon_boundary_wkt: str = polygon_boundary.wkt
        extent = Extent(
            polygon=polygon_boundary.wkt, # type:ignore
            coordinate_system=coordinate_system
        )
        session.add(extent)
        session.commit()
        session.refresh(extent)
        if extent.id is None:
            raise RuntimeError(f"cannot insert extent in database: {polygon_boundary_wkt}")
        zone = Zone(
            name=zone_name,
            extent_id=extent.id,
            parent_id=parent_zone_id,
            status=zone_status,
            type=zone_type
        )
        session.add(zone)
        session.commit()
        session.refresh(zone)
        if zone.id is None:
            raise RuntimeError("cannot insert zone in database")
        return zone.id

# ---

def list_zone_files() -> list[str]:
    """ List GeoJSON zones files. """
    data_directory = config.openbeers_config.data
    zone_files_directory = os.path.join(
        data_directory,
        "zones"
    )
    zone_file_names : list[str] = []
    for file in os.listdir(zone_files_directory):
        if file.endswith(".geojson"):
            zone_file_names.append(file)
    return zone_file_names

# ---

# HACK: todo better...

def get_default_extent_id(canton_zone_id : int) -> int:
    with sqlmodel.Session(database.engine) as session:
        canton_extent_id = session.exec(
            sqlmodel.select(Zone.extent_id)
            .where(Zone.id == canton_zone_id)
        ).first()
        if canton_extent_id is None:
            raise RuntimeError("Cannot find canton extent id")
        return canton_extent_id

# ---

def get_municipality_zone_id(
    municipality_name : str,
    canton_zone_id : int | None = None,
    create_if_missing : bool = True
) -> int:
    with sqlmodel.Session(database.engine) as session:
        zone_id = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.name == municipality_name)
        ).first()
        if zone_id is not None:
            return zone_id
        if not create_if_missing:
            raise RuntimeError(f"Cannot find municipality: {municipality_name}")
        if canton_zone_id is None:
            raise RuntimeError("Canton zone id not provided")
        zone = Zone(
            name=municipality_name,
            extent_id=get_default_extent_id(canton_zone_id=canton_zone_id),
            parent_id=canton_zone_id,
            type=ZoneType.municipality,
            status=ZoneStatus.processed
        )
        session.add(zone)
        session.commit()
        session.refresh(zone)
        if zone.id is None:
            raise RuntimeError("Cannot insert municipality zone")
        return zone.id

# ---

def get_zone_municipality_zone_id(
    zone_id : int
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        zone: Zone | None = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            raise RuntimeError(f"Cannot load zone {zone_id}")
        if zone.type == ZoneType.municipality and zone.id is not None:
            return zone.id
        elif (
            (zone.type == ZoneType.block or
            zone.type == ZoneType.neighborhood) and
            zone.parent_id is not None
        ):
            return get_zone_municipality_zone_id(zone_id=zone.parent_id)
        raise RuntimeError("Cannot find parent municipality zone")

# ---

def get_municipality_name(
    municipality_zone_id : int
) -> str:
    with sqlmodel.Session(bind=database.engine) as session:
        municipality_name = session.exec(
            sqlmodel.select(Zone.name)
            .where(Zone.id == municipality_zone_id)
            .where(Zone.type == ZoneType.municipality)
        ).first()
        if municipality_name is not None:
            return municipality_name
        raise RuntimeError(f"Cannot find municipality zone: {municipality_zone_id}")

# ---

def get_municipalities_names() -> list[str]:
    with sqlmodel.Session(bind=database.engine) as session:
        municipalities_names = session.exec(
            sqlmodel.select(Zone.name)
            .where(Zone.type == ZoneType.municipality)
        ).all()
        return list(municipalities_names)

# ---

def import_zone_file(
    file_name : str,
    canton_zone_id : int,
    coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.WGS84
) -> None:
    """ Import a GeoJSON zone file. """
    data_directory = config.openbeers_config.data
    zone_file_path = os.path.join(
        data_directory,
        "zones",
        file_name
    )
    print(f"-> Importing zone file: {zone_file_path}")
    with open(zone_file_path) as json_file:
        json_data = json.load(json_file)
        feature_collection = \
            geojson.GeoJSONFeatureCollection(**json_data)
        if feature_collection.name is not None:
            municipality_zone_id: int = get_municipality_zone_id(
                municipality_name=feature_collection.name,
                canton_zone_id=canton_zone_id
            )
            index : int = 1
            for feature in feature_collection.features:
                if (isinstance(feature, geojson.GeoJSONFeature) and
                    feature.geometry is not None and
                    isinstance(feature.geometry, geojson.GeoJSONPolygon)
                ):
                    zone_name : str | None = None
                    if (
                        isinstance(feature.properties, dict) and
                        "zone_name" in feature.properties and 
                        isinstance(feature.properties["zone_name"], str)
                    ):
                        zone_name = feature.properties["zone_name"]
                    if zone_name is None:
                        zone_name = f"{os.path.splitext(file_name)[0]}-{index}"
                        index += 1
                    zone_polygon = feature.geometry
                    _ = create_zone(
                        zone_name=zone_name,
                        parent_zone_id=municipality_zone_id,
                        polygon_boundary=zone_polygon,
                        coordinate_system=coordinate_system
                    )
                    print(f"  -> created zone: {zone_name}")
        else:
            raise RuntimeError("Zone file has no municipality name...")
    print("...done")

# ---

def get_zone_status(
    zone_id : int
) -> ZoneStatus:
    with sqlmodel.Session(bind=database.engine) as session:
        zone: Zone | None  = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            raise RuntimeError(f"Zone {zone_id} does not exists")
        return zone.status

# ---

def set_zone_status(
    zone_id : int,
    zone_status : ZoneStatus
) -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        zone: Zone | None  = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            raise RuntimeError(f"Zone {zone_id} does not exists")
        zone.status = zone_status
        session.add(zone)
        session.commit()
        session.flush()

# ---

def get_zone_type(
    zone_id : int
) -> ZoneType:
    with sqlmodel.Session(bind=database.engine) as session:
        zone: Zone | None  = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            raise RuntimeError(f"Zone {zone_id} does not exists")
        return zone.type

# ---

def get_zones_bounding_boxes(
    coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.LV95
) -> list[geometry.BoundingBox]:
    zones_bounding_boxes : list[geometry.BoundingBox] = []
    with sqlmodel.Session(bind=database.engine) as session:
        zones_ids = session.exec(
            sqlmodel.select(Zone.id)
        ).all()
        for zone_id in zones_ids:
            if zone_id is not None:
                bbox = get_zone_bounding_box(
                    zone_id=zone_id,
                    coordinate_system=coordinate_system
                )
                zones_bounding_boxes.append(bbox)
    return zones_bounding_boxes

# ---

def get_zone_objects_ids(
    zone_id : int,
    layer_id : int | None = None
) -> list[int]:
    with sqlmodel.Session(bind=database.engine) as session:
        if layer_id is not None:
            object_ids = session.exec(
                sqlmodel.select(Object.id) # type: ignore
                    .where(Object.zone_id == zone_id)
                    .where(Object.layer_id == layer_id)
            ).all()
        else:
            object_ids = session.exec(
                sqlmodel.select(Object.id) # type: ignore
                    .where(Object.zone_id == zone_id)
            ).all()
        return [
            object_id
            for object_id in object_ids
            if object_id is not None
        ]

# ---

def get_zone_num_objects(
    zone_id : int,
    layer_id : int | None = None
) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        if layer_id is not None:
            return session.exec(
                sqlmodel.select(sqlalchemy.func.count(Object.id)) # type: ignore
                    .where(Object.zone_id == zone_id)
                    .where(Object.layer_id == layer_id)
            ).first()
        else:
            return session.exec(
                sqlmodel.select(sqlalchemy.func.count(Object.id)) # type: ignore
                    .where(Object.zone_id == zone_id)
            ).first()

# ---

# TODO: other geometries as well

def get_zone_num_surfaces(
    zone_id : int,
    layer_id : int | None = None
) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        objects_ids = get_zone_objects_ids(
            zone_id=zone_id
        ) # count surfaces that are not in the same layer as the object
        if layer_id is not None:
            return session.exec(
                sqlmodel.select(sqlalchemy.func.count(Surface.id)) # type: ignore
                    .where(sqlmodel.col(Surface.object_id)
                        .in_(objects_ids))
                    .where(Surface.layer_id == layer_id)
            ).first()
        else:
            return session.exec(
                sqlmodel.select(sqlalchemy.func.count(Surface.id)) # type: ignore
                    .where(sqlmodel.col(Surface.object_id)
                        .in_(objects_ids))
            ).first()

# ---
