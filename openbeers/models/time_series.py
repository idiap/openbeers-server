#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing

import pydantic
import sqlalchemy
import sqlalchemy.sql.schema
import sqlmodel

from openbeers.models.asset import Asset
from openbeers.models.layer import Layer
from openbeers.models.interval import Interval
from openbeers.models.object import Object
from openbeers.models.time_series_type import TimeSeriesType
from openbeers.models.climate_scenario import ClimateScenario
from openbeers.models.scenario import Scenario
from openbeers.models.simulation import Simulation

from openbeers import field

# ---

# pyright: strict
# pyright: reportAssignmentType=false, reportUnannotatedClassAttribute=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportImportCycles=false, reportIncompatibleVariableOverride=false
# pyright: reportGeneralTypeIssues=false
# pyright: reportUnknownArgumentType=false
# pyright: reportMissingTypeArgument=false
# pyright: reportAny=false

# ---

type ArrayField = typing.Annotated[
    sqlmodel.ARRAY,
    pydantic.WithJsonSchema(
        json_schema={
            "type": "array",
        }
    )
]

# ---

class TimeSeries(sqlmodel.SQLModel, table=True):

    __tablename__ = 'time_series'

    class Config:

        arbitrary_types_allowed=True

    id: int | None = field.PrimaryKey()
    time_series_type_id : int = field.ForeignKey('time_series_type.id')
    data : ArrayField = sqlmodel.Field(
        default_factory=list, 
        sa_column=sqlalchemy.sql.schema.Column(
            sqlmodel.ARRAY(item_type=sqlmodel.Float)
        )
    )
    timestamp : ArrayField = sqlmodel.Field(
        default_factory=list, 
        sa_column=sqlalchemy.sql.schema.Column(
            sqlmodel.ARRAY(item_type=sqlmodel.DateTime)
        )
    )
    asset_id : int | None = field.ForeignKey('asset.id')
    layer_id : int | None = field.ForeignKey('layer.id')
    object_id : int | None = field.ForeignKey('object.id')
    interval_id : int | None  = field.ForeignKey('interval.id')
    climate_scenario_id : int | None = field.ForeignKey('climate_scenario.id')
    scenario_id : int | None = field.ForeignKey('scenario.id')
    simulation_id  : int | None = field.ForeignKey('simulation.id')

    time_series_type : TimeSeriesType = sqlmodel.Relationship(back_populates='time_series')
    asset : Asset | None = sqlmodel.Relationship(back_populates='time_series')
    layer : Layer | None = sqlmodel.Relationship(back_populates='time_series')
    object : Object | None = sqlmodel.Relationship(back_populates='time_series')
    interval : Interval | None = sqlmodel.Relationship(back_populates='time_series')
    climate_scenario : ClimateScenario | None = sqlmodel.Relationship(back_populates='time_series')
    scenario : Scenario | None = sqlmodel.Relationship(back_populates='time_series')
    simulation: Simulation | None = sqlmodel.Relationship(back_populates='time_series')

    @typing.override
    def __str__(self) -> str:
        return f"<TimeSeries id={self.id}>"
    
# ---
