#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import click
import sqlalchemy
import sqlmodel
import rich

from openbeers import config, log

# ---

# pyright: strict
# pyright: reportUnusedImport=false, reportCallIssue=false, reportArgumentType=false

# ---

def create_database_engine() -> sqlalchemy.Engine:
    print(f"connecting to: {config.openbeers_config.database}")
    db_engine= sqlmodel.create_engine(
        config.openbeers_config.database,
        pool_pre_ping=True
    )
    print("... connected to database")
    return db_engine

# ---

engine : sqlalchemy.Engine = create_database_engine()

# ---

# import all models here 

from openbeers.models.unit import Unit # noqa: E402, F401
from openbeers.models.attribute_type import AttributeType # noqa: E402, F401
from openbeers.models.attribute import Attribute # noqa: E402, F401
from openbeers.models.extent import Extent # noqa: E402, F401
from openbeers.models.zone import Zone # noqa: E402, F401
from openbeers.models.interval import Interval # noqa: E402, F401
from openbeers.models.data_source import DataSource # noqa: E402, F401
from openbeers.models.dataset import Dataset # noqa: E402, F401
from openbeers.models.feature import Feature # noqa: E402, F401
from openbeers.models.layer import Layer # noqa: E402, F401
from openbeers.models.asset import Asset # noqa: E402, F401
from openbeers.models.object_type import ObjectType # noqa: E402, F401
from openbeers.models.object import Object # noqa: E402, F401
from openbeers.models.raster import Raster # noqa: E402, F401
from openbeers.models.solid import Solid # noqa: E402, F401
from openbeers.models.surface import Surface # noqa: E402, F401
from openbeers.models.curve import Curve # noqa: E402, F401
from openbeers.models.point import Point # noqa: E402, F401
from openbeers.models.climate_scenario import ClimateScenario # noqa: E402, F401
from openbeers.models.climate import Climate # noqa: E402, F401
from openbeers.models.scenario import Scenario # noqa: E402, F401
from openbeers.models.simulation import Simulation # noqa: E402, F401
from openbeers.models.time_series import TimeSeries # noqa: E402, F401
from openbeers.models.material_properties import MaterialProperties # noqa: E402, F401
from openbeers.models.material_layer import MaterialLayer # noqa: E402, F401
from openbeers.models.material import Material # noqa: E402, F401
from openbeers.models.optical_properties import OpticalProperties # noqa: E402, F401
from openbeers.models.building import Building # noqa: E402, F401
from openbeers.models.building_boundary import BuildingBoundary # noqa: E402, F401
from openbeers.models.building_zone import BuildingZone # noqa: E402, F401
from openbeers.models.building_heat_tank import BuildingHeatTank # noqa: E402, F401
from openbeers.models.building_heat_source import BuildingHeatSource # noqa: E402, F401
from openbeers.models.building_cool_source import BuildingCoolSource # noqa: E402, F401
from openbeers.models.building_power_source import BuildingPowerSource # noqa: E402, F401
from openbeers.models.energy_renovation import EnergyRenovation # noqa: E402, F401
from openbeers.models.energy_boiler import EnergyBoiler # noqa: E402, F401
from openbeers.models.energy_combined_heat_power import EnergyCombinedHeatPower # noqa: E402, F401
from openbeers.models.energy_solar_thermal import EnergySolarThermal # noqa: E402, F401
from openbeers.models.energy_thermal_substation import EnergyThermalSubstation # noqa: E402, F401
from openbeers.models.energy_thermal_storage import EnergyThermalStorage # noqa: E402, F401
from openbeers.models.energy_power_storage import EnergyPowerStorage # noqa: E402, F401
from openbeers.models.energy_heat_pump import EnergyHeatPump # noqa: E402, F401
from openbeers.models.energy_photovoltaic_system import EnergyPhotovoltaicSystem # noqa: E402, F401
from openbeers.models.usage_profile import UsageProfile # noqa: E402, F401
from openbeers.models.occupant_device import OccupantDevice # noqa: E402, F401
from openbeers.models.occupant_activity import OccupantActivity # noqa: E402, F401
from openbeers.models.occupant_hot_water_usage import OccupantHotWaterUsage # noqa: E402, F401
from openbeers.models.occupant import Occupant # noqa: E402, F401
from openbeers.models.network_thermal_node import NetworkThermalNode # noqa: E402, F401
from openbeers.models.network_thermal_link import NetworkThermalLink # noqa: E402, F401
from openbeers.models.network_thermal_plant import NetworkThermalPlant # noqa: E402, F401
from openbeers.models.power_node import PowerNode # noqa: E402, F401
from openbeers.models.power_link import PowerLink # noqa: E402, F401
from openbeers.models.power_plant import PowerPlant # noqa: E402, F401
from openbeers.models.name_translation import NameTranslation # noqa: E402, F401

# ---

def create_all_tables() -> None:
    sqlmodel.SQLModel.metadata.create_all(engine)

# ---

def drop_all_tables() -> None:
    rich.print('Deleting all tables...')
    with sqlmodel.Session(engine) as session:
        session.commit()
        session.close_all()
        for table in reversed(sqlmodel.SQLModel.metadata.sorted_tables):
            rich.print(table)
            table_name = str(table)
            try:
                session.exec( # type:ignore
                    sqlmodel.text(f'drop table {table_name} cascade;')
                )
                session.commit()
            except Exception as e:
                rich.print(e)
    sqlmodel.SQLModel.metadata.drop_all(engine)
    rich.print('...done')
    create_all_tables()

# ---

create_all_tables()

# ---

@click.group(help='Database utils', chain=True)
@click.pass_context
def database(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@database.command(help='Init database tables')
def init() -> None:
    click.echo("-> Creating/updating database tables ...")
    create_all_tables()
    click.echo("... done")

# ---

@database.command(help='Reset database tables')
def reset() -> None:
    click.echo("-> Dropping database tables + logs ...")
    log.delete_log_files()
    drop_all_tables()
    click.echo("... done")

# ---
