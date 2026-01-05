#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import fastapi
import pydantic
import sqlmodel

from openbeers import database
from openbeers import redis

from openbeers import config
from openbeers import geometry
from openbeers import geojson
from openbeers import extents
from openbeers import zones

from openbeers.models.zone import Zone, ZoneStatus, ZoneType
from openbeers.simulation import get_zone_simulations_status

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportCallIssue=false
# pyright: reportUnknownMemberType=false
# pyright: reportArgumentType=false
# pyright: reportUnknownArgumentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportInvalidTypeForm=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/zone/{zone_id}",
    response_model=Zone | None,
    response_model_exclude_none=True
)
@redis.cache_response(expire=60)
async def read_zone(zone_id: int) -> Zone | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()

# ---

class MapCoordinate(pydantic.BaseModel):

    lat : float
    lng : float

# ---

class MapZone(pydantic.BaseModel):

    name : str
    municipality_name : str
    coordinates : list[MapCoordinate]

# ---

@router.post("/api/zone/new")
async def new_zone(map_zone : MapZone) -> dict[str, str | int] | dict[str, str]:
    try:
        if config.openbeers_config.read_only:
            raise RuntimeError("Access denied")
        polygon_coordinates : list[list[float]] = [
            [float(coordinate.lng), float(coordinate.lat)]
            for coordinate in map_zone.coordinates
        ]
        polygon_coordinates += [[
            float(map_zone.coordinates[0].lng), 
            float(map_zone.coordinates[0].lat)
        ]]
        polygon_boundary : geojson.GeoJSONPolygon = geojson.GeoJSONPolygon(
            type=geojson.GeoJSONGeometryType.polygon,
            coordinates=[polygon_coordinates]
        )
        parent_zone_id: int = zones.get_municipality_zone_id(
            municipality_name=map_zone.municipality_name,
            canton_zone_id=None,
            create_if_missing=False
        )
        zone_id: int = zones.create_zone(
            zone_name=map_zone.name,
            parent_zone_id=parent_zone_id,
            polygon_boundary=polygon_boundary,
            coordinate_system=geometry.CoordinateSystem.WGS84,
            zone_type=ZoneType.block,
            zone_status=ZoneStatus.created
        )
        return {'status': 'ok', 'zone_id' : zone_id} # type: ignore
    except Exception as e:
        return {'status': 'error', 'message' : str(e)}

# ---

# no cache
@router.get(
    path="/api/zones/processed",
    response_model=list[Zone],
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_processed_zones() -> list[Zone]:
    with sqlmodel.Session(database.engine) as session:
        zones = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.status == ZoneStatus.processed)
            .order_by(Zone.id) # type: ignore
        ).all()
        return list(zones)

# ---

# no cache
@router.get(
    path="/api/zones/all",
    response_model=list[Zone],
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_all_zones() -> list[Zone]:
    with sqlmodel.Session(database.engine) as session:
        zones = session.exec(
            sqlmodel.select(Zone)
            .order_by(Zone.id) # type: ignore
        ).all()
        return list(zones)

# ---

type ZoneFeature = geojson.GeoJSONFeature[
    geojson.GeoJSONPolygon,
    dict[str, typing.Any]
]

type ZoneFeatureCollection = geojson.GeoJSONFeatureCollection[
    geojson.GeoJSONFeature[geojson.GeoJSONGeometry,
    dict[str, typing.Any] | pydantic.BaseModel]
]

# ---

@router.get(
    path="/api/zones/polygons",
    response_model=ZoneFeatureCollection,
    response_model_exclude_none=True
)
@redis.cache_response(expire=300)
async def get_zones_features() -> ZoneFeatureCollection:
    with sqlmodel.Session(database.engine) as session:
        zones_ids_names_extents_ids = session.exec(
            sqlmodel.select(Zone.id, Zone.name, Zone.extent_id)
            .order_by(Zone.id) # type: ignore
        ).all()
        zones_features : list[ZoneFeature] = []
        for zone_id, zone_name, extent_id in zones_ids_names_extents_ids:
            if zone_id is not None:
                extent_polygon = extents.get_extent_polygon(
                    extent_id=extent_id,
                    coordinate_system = geometry.CoordinateSystem.WGS84
                )
                if extent_polygon is not None:
                    zone_feature = geojson.GeoJSONFeature(
                        type="Feature",
                        geometry=extent_polygon,
                        properties={
                            "zone_id":zone_id,
                            "zone_name":zone_name,
                            "simulation_status": get_zone_simulations_status(zone_id=zone_id)
                        }
                    )
                    zones_features.append(zone_feature)
        return geojson.GeoJSONFeatureCollection(
            type="FeatureCollection",
            features=zones_features # type: ignore
        )

# ---
