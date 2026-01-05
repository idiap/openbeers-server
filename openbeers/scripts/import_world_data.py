#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers import database
from openbeers import extents
from openbeers import geometry

from openbeers.models.zone import Zone, ZoneStatus, ZoneType

# ---

# pyright: strict

# ---

# TEMP: the main canton zone is a small polygon somewhere in the canton
WORLD_ZONE_NAME = "World"
COUNTRY_ZONE_NAME = "Switzerland"
CANTON_ZONE_NAME = "Valais"
canton_zone_polygon_list = [
    [7.340068817138673, 46.23049991617131], 
    [7.340068817138673, 46.230796786066904], 
    [7.340412139892579, 46.230796786066904], 
    [7.340412139892579, 46.23049991617131], 
    [7.340068817138673, 46.23049991617131]
]

# ---

# TODO: better

def create_default_extent() -> int:
    extent_id = extents.create_extent_from_list(
        polygon_coordinates_list=canton_zone_polygon_list,
        coordinate_system=geometry.CoordinateSystem.WGS84
    )
    return extent_id

# ---

def get_world_zone_id() -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        zone_id = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.name == WORLD_ZONE_NAME)
        ).first()
        if zone_id is not None:
            return zone_id
        zone = Zone(
            name=WORLD_ZONE_NAME,
            extent_id=create_default_extent(),
            type=ZoneType.world,
            status=ZoneStatus.processed,
            parent_id=None
        )
        session.add(zone)
        session.commit()
        session.refresh(zone)
        if zone.id is None:
            raise RuntimeError("Cannot create world zone")
        return zone.id

# ---

def get_country_zone_id() -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        zone_id = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.name == COUNTRY_ZONE_NAME)
        ).first()
        if zone_id is not None:
            return zone_id
        world_zone_id = get_world_zone_id()
        zone = Zone(
            name=COUNTRY_ZONE_NAME,
            extent_id=create_default_extent(),
            type=ZoneType.country,
            status=ZoneStatus.processed,
            parent_id=world_zone_id
        )
        session.add(zone)
        session.commit()
        session.refresh(zone)
        if zone.id is None:
            raise RuntimeError("Cannot create country zone")
        return zone.id

# ---

def get_canton_zone_id() -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        zone_id = session.exec(
            sqlmodel.select(Zone.id)
            .where(Zone.name == CANTON_ZONE_NAME)
        ).first()
        if zone_id is not None:
            return zone_id
        country_zone_id = get_country_zone_id()
        zone = Zone(
            name=CANTON_ZONE_NAME,
            extent_id=create_default_extent(),
            type=ZoneType.region,
            status=ZoneStatus.created,
            parent_id=country_zone_id
        )
        session.add(zone)
        session.commit()
        session.refresh(zone)
        if zone.id is None:
            raise RuntimeError("Cannot create canton zone")
        return zone.id

# ---
