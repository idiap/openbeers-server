#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from openbeers.attributes import AttributeDictValueType


import json
import typing
import fastapi
import pydantic
import sqlmodel
import geoalchemy2
import geoalchemy2.functions

from openbeers import attributes
from openbeers import database
from openbeers import geojson
from openbeers import geometry
from openbeers import redis

from openbeers.models.power_plant import PowerPlant
from openbeers.models.point import Point

# ---

# pyright: strict
# pyright: reportUnknownArgumentType=false
# pyright: reportAny=false

# ---

router = fastapi.APIRouter()

# ---

@router.get(
    path="/api/power_plants",
    response_model=list[PowerPlant]
)
@redis.cache_response()
async def get_power_plants() -> list[PowerPlant]:
    with sqlmodel.Session(database.engine) as session:
        return list(session.exec(
            sqlmodel.select(PowerPlant)
        ).all())

# ---

@router.get(
    path="/api/power_plants/geojson",
    response_model=geojson.GeoJSONFeatureCollection[
        geojson.GeoJSONFeature[
            geojson.GeoJSONGeometry,
            dict[str, typing.Any] | pydantic.BaseModel
        ]
    ],
    response_model_exclude_none=False
)
@redis.cache_response()
async def get_power_plants_geojson(
    limit : int = 10,
    source_coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.LV95,
    target_coordinate_system : geometry.CoordinateSystem = geometry.CoordinateSystem.WGS84,
) -> geojson.GeoJSONFeatureCollection[
        geojson.GeoJSONFeature[
            geojson.GeoJSONGeometry,
            dict[str, typing.Any] | pydantic.BaseModel
        ]
    ]:
    feature_collection: geojson.GeoJSONFeatureCollection[
        geojson.GeoJSONFeature[
            geojson.GeoJSONGeometry,
            dict[str, typing.Any] | pydantic.BaseModel
        ]
    ] = \
        geojson.GeoJSONFeatureCollection[
        geojson.GeoJSONFeature[
            geojson.GeoJSONGeometry,
            dict[str, typing.Any] | pydantic.BaseModel
        ]
    ](
        type="FeatureCollection",
        features=[]
    )
    with sqlmodel.Session(database.engine) as session:
        power_plants = session.exec(
            sqlmodel.select(PowerPlant)
            .limit(limit)
        ).all()
        for power_plant in power_plants:
            if power_plant.object_id is None:
                continue
            print(power_plant.id)
            point_json: str | None = typing.cast(
                str | None,
                session.exec(
                    sqlmodel.select(
                        geoalchemy2.functions.ST_AsGeoJSON(
                            geoalchemy2.functions.ST_GeomFromWKB(
                                Point.data
                            )
                        )
                    )
                    .where(Point.object_id == power_plant.object_id)
                ).first()
            )
            if point_json is None:
                continue
            multi_point_geojson = geojson.GeoJSONMultiPoint(
                **json.loads(point_json)
            )
            point_coordinates: list[float] = multi_point_geojson.coordinates[0]
            point_coordinates = geometry.point_to_coordinate_system(
                point_coordinates=point_coordinates,
                source_coordinate_system=source_coordinate_system,
                target_coordinate_system=target_coordinate_system
            )
            point_geojson = geojson.GeoJSONPoint(
                type=geojson.GeoJSONGeometryType.point,
                coordinates=point_coordinates
            )
            properties: dict[str, AttributeDictValueType] | None = \
                attributes.get_object_attribute_dict(
                    object_id=power_plant.object_id,
                    serialize_units=True
                )
            feature = geojson.GeoJSONFeature[
                geojson.GeoJSONGeometry,
                dict[str, typing.Any] | pydantic.BaseModel
            ](
                type="Feature",
                geometry=point_geojson,
                properties=properties
            )
            feature_collection.features.append(feature)
    return feature_collection

# ---
