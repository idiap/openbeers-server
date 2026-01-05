#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import enum

import click
import sqlmodel

from openbeers import database
from openbeers import zones
from openbeers.models.climate_scenario import ClimateScenario
from openbeers.models.climate import Climate
from openbeers.models.scenario import Scenario, ScenarioPhotovoltaicType
from openbeers.models.zone import Zone

# ---

@enum.unique
class IPCCClimateScenario(enum.Enum):

    """ Value -> cli file postfix """

    Historical = "Historical"
    Contemporary = "Contemporary"
    RCP26 = "RCP26"
    RCP45 = "RCP45"
    RCP60 = "RCP60"
    RCP85 = "RCP85"

# ---

PRESENT_YEAR = 2025

CLIMATE_SCENARIOS_YEARS : dict[IPCCClimateScenario, list[int]] = {
    IPCCClimateScenario.Contemporary : [2025],
    IPCCClimateScenario.RCP26 : [2040, 2050], 
    IPCCClimateScenario.RCP85 : [2040, 2050],
}

# ---

# LOW photovoltaic parameters

PV_INSTALLATION_INFLECTION_LOW = 2045
PV_INSTALLATION_RATE_LOW = 0.02
PV_INSTALLATION_MIN_LOW = 0.0
PV_INSTALLATION_MAX_LOW = 0.7

# HIGH photovoltaic parameters

PV_INSTALLATION_INFLECTION_HIGH = 2040
PV_INSTALLATION_RATE_HIGH = 0.04
PV_INSTALLATION_MIN_HIGH = 0.0
PV_INSTALLATION_MAX_HIGH = 1.0

# ---

# LOW renovation parameters

RENOVATION_INFLECTION_LOW = 2045
RENOVATION_RATE_LOW = 0.01
RENOVATION_MIN_LOW = 0.0
RENOVATION_MAX_LOW = 0.6
FULL_RENOVATION_INFLECTION_LOW = 2040
FULL_RENOVATION_RATE_LOW = 0.01
FULL_RENOVATION_MIN_LOW = 0.0
FULL_RENOVATION_MAX_LOW = 0.4

# MID renovation parameters

RENOVATION_INFLECTION_MID = 2045
RENOVATION_RATE_MID = 0.02
RENOVATION_MIN_MID = 0.0
RENOVATION_MAX_MID = 0.9
FULL_RENOVATION_INFLECTION_MID = 2045
FULL_RENOVATION_RATE_MID = 0.02
FULL_RENOVATION_MIN_MID = 0.0
FULL_RENOVATION_MAX_MID = 0.7

# HIGH renovation parameters

RENOVATION_INFLECTION_HIGH = 2035
RENOVATION_RATE_HIGH = 0.04
RENOVATION_MIN_HIGH = 0.0
RENOVATION_MAX_HIGH = 1.0
FULL_RENOVATION_INFLECTION_HIGH = 2040
FULL_RENOVATION_RATE_HIGH = 0.04
FULL_RENOVATION_MIN_HIGH = 0.0
FULL_RENOVATION_MAX_HIGH = 1.0

# ---

@dataclasses.dataclass
class ScenarioParameters:

    name : str
    photovoltaic_installation : bool
    photovoltaic_type : ScenarioPhotovoltaicType
    calibration : bool
    future : bool
    visible : bool
    renovation_wall : bool
    renovation_windows : bool
    renovation_roof : bool
    renovation_floor : bool
    renovation_heat_pump : bool
    renovation_start : int
    renovation_rate : float
    renovation_min : float
    renovation_max : float
    full_renovation_wall : bool
    full_renovation_windows : bool
    full_renovation_roof : bool
    full_renovation_floor : bool
    full_renovation_heat_pump : bool
    full_renovation_start : int
    full_renovation_rate : float
    full_renovation_min : float
    full_renovation_max : float
    photovoltaic_installation_start : int
    photovoltaic_installation_rate : float
    photovoltaic_installation_min : float
    photovoltaic_installation_max : float

# ---

PRESENT_PV_ROOF: ScenarioParameters = ScenarioParameters(
    name="PV:Roof",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=False,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=2010,
    renovation_rate=0.00,
    renovation_min=0.0,
    renovation_max=0.0,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=2010,
    full_renovation_rate=0.0,
    full_renovation_min=0.0,
    full_renovation_max=0.0,
    photovoltaic_installation_start=2010,
    photovoltaic_installation_rate=0.00,
    photovoltaic_installation_min=0.0,
    photovoltaic_installation_max=0.0
)

# ---

FUTURE_PV_ROOF_LOW_RENOVATION_LOW: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:Low - Renovation:Low",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_LOW,
    renovation_rate=RENOVATION_RATE_LOW,
    renovation_min=RENOVATION_MIN_LOW,
    renovation_max=RENOVATION_MAX_LOW,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_LOW,
    full_renovation_rate=FULL_RENOVATION_RATE_LOW,
    full_renovation_min=FULL_RENOVATION_MIN_LOW,
    full_renovation_max=FULL_RENOVATION_MAX_LOW,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_WALL_LOW_RENOVATION_LOW: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:Low - Renovation:Low",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_LOW,
    renovation_rate=RENOVATION_RATE_LOW,
    renovation_min=RENOVATION_MIN_LOW,
    renovation_max=RENOVATION_MAX_LOW,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_LOW,
    full_renovation_rate=FULL_RENOVATION_RATE_LOW,
    full_renovation_min=FULL_RENOVATION_MIN_LOW,
    full_renovation_max=FULL_RENOVATION_MAX_LOW,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_LOW_RENOVATION_MID: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:Low - Renovation:Mid",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_MID,
    renovation_rate=RENOVATION_RATE_MID,
    renovation_min=RENOVATION_MIN_MID,
    renovation_max=RENOVATION_MAX_MID,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_MID,
    full_renovation_rate=FULL_RENOVATION_RATE_MID,
    full_renovation_min=FULL_RENOVATION_MIN_MID,
    full_renovation_max=FULL_RENOVATION_MAX_MID,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_WALL_LOW_RENOVATION_MID: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:Low - Renovation:Mid",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_MID,
    renovation_rate=RENOVATION_RATE_MID,
    renovation_min=RENOVATION_MIN_MID,
    renovation_max=RENOVATION_MAX_MID,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_MID,
    full_renovation_rate=FULL_RENOVATION_RATE_MID,
    full_renovation_min=FULL_RENOVATION_MIN_MID,
    full_renovation_max=FULL_RENOVATION_MAX_MID,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_LOW_RENOVATION_HIGH: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:Low - Renovation:High",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_HIGH,
    renovation_rate=RENOVATION_RATE_HIGH,
    renovation_min=RENOVATION_MIN_HIGH,
    renovation_max=RENOVATION_MAX_HIGH,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_HIGH,
    full_renovation_rate=FULL_RENOVATION_RATE_HIGH,
    full_renovation_min=FULL_RENOVATION_MIN_HIGH,
    full_renovation_max=FULL_RENOVATION_MAX_HIGH,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_WALL_LOW_RENOVATION_HIGH: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:Low - Renovation:High",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_HIGH,
    renovation_rate=RENOVATION_RATE_HIGH,
    renovation_min=RENOVATION_MIN_HIGH,
    renovation_max=RENOVATION_MAX_HIGH,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_HIGH,
    full_renovation_rate=FULL_RENOVATION_RATE_HIGH,
    full_renovation_min=FULL_RENOVATION_MIN_HIGH,
    full_renovation_max=FULL_RENOVATION_MAX_HIGH,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_LOW,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_LOW,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_LOW,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_LOW
)

# ---

FUTURE_PV_ROOF_HIGH_RENOVATION_LOW: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:High - Renovation:Low",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_LOW,
    renovation_rate=RENOVATION_RATE_LOW,
    renovation_min=RENOVATION_MIN_LOW,
    renovation_max=RENOVATION_MAX_LOW,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_LOW,
    full_renovation_rate=FULL_RENOVATION_RATE_LOW,
    full_renovation_min=FULL_RENOVATION_MIN_LOW,
    full_renovation_max=FULL_RENOVATION_MAX_LOW,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_LOW: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:High - Renovation:Low",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_LOW,
    renovation_rate=RENOVATION_RATE_LOW,
    renovation_min=RENOVATION_MIN_LOW,
    renovation_max=RENOVATION_MAX_LOW,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_LOW,
    full_renovation_rate=FULL_RENOVATION_RATE_LOW,
    full_renovation_min=FULL_RENOVATION_MIN_LOW,
    full_renovation_max=FULL_RENOVATION_MAX_LOW,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

FUTURE_PV_ROOF_HIGH_RENOVATION_MID: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:High - Renovation:Mid",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_MID,
    renovation_rate=RENOVATION_RATE_MID,
    renovation_min=RENOVATION_MIN_MID,
    renovation_max=RENOVATION_MAX_MID,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_MID,
    full_renovation_rate=FULL_RENOVATION_RATE_MID,
    full_renovation_min=FULL_RENOVATION_MIN_MID,
    full_renovation_max=FULL_RENOVATION_MAX_MID,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_MID: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:High - Renovation:Mid",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_MID,
    renovation_rate=RENOVATION_RATE_MID,
    renovation_min=RENOVATION_MIN_MID,
    renovation_max=RENOVATION_MAX_MID,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_MID,
    full_renovation_rate=FULL_RENOVATION_RATE_MID,
    full_renovation_min=FULL_RENOVATION_MIN_MID,
    full_renovation_max=FULL_RENOVATION_MAX_MID,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

FUTURE_PV_ROOF_HIGH_RENOVATION_HIGH: ScenarioParameters = ScenarioParameters(
    name="PV:Roof:High - Renovation:High",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_HIGH,
    renovation_rate=RENOVATION_RATE_HIGH,
    renovation_min=RENOVATION_MIN_HIGH,
    renovation_max=RENOVATION_MAX_HIGH,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_HIGH,
    full_renovation_rate=FULL_RENOVATION_RATE_HIGH,
    full_renovation_min=FULL_RENOVATION_MIN_HIGH,
    full_renovation_max=FULL_RENOVATION_MAX_HIGH,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_HIGH: ScenarioParameters = ScenarioParameters(
    name="PV:Roof+Wall:High - Renovation:High",
    photovoltaic_installation=True,
    photovoltaic_type=ScenarioPhotovoltaicType.roof_wall,
    calibration=False,
    future=True,
    visible=True,
    renovation_wall=False,
    renovation_windows=True,
    renovation_roof=False,
    renovation_floor=False,
    renovation_heat_pump=False,
    renovation_start=RENOVATION_INFLECTION_HIGH,
    renovation_rate=RENOVATION_RATE_HIGH,
    renovation_min=RENOVATION_MIN_HIGH,
    renovation_max=RENOVATION_MAX_HIGH,
    full_renovation_wall=True,
    full_renovation_windows=True,
    full_renovation_roof=True,
    full_renovation_floor=True,
    full_renovation_heat_pump=True,
    full_renovation_start=FULL_RENOVATION_INFLECTION_HIGH,
    full_renovation_rate=FULL_RENOVATION_RATE_HIGH,
    full_renovation_min=FULL_RENOVATION_MIN_HIGH,
    full_renovation_max=FULL_RENOVATION_MAX_HIGH,
    photovoltaic_installation_start=PV_INSTALLATION_INFLECTION_HIGH,
    photovoltaic_installation_rate=PV_INSTALLATION_RATE_HIGH,
    photovoltaic_installation_min=PV_INSTALLATION_MIN_HIGH,
    photovoltaic_installation_max=PV_INSTALLATION_MAX_HIGH
)

# ---

CLIMATE_SCENARIOS_SCENARIO_PARAMETERS : dict[IPCCClimateScenario, list[ScenarioParameters]] = {
    IPCCClimateScenario.Contemporary : [
        PRESENT_PV_ROOF
    ],
    IPCCClimateScenario.RCP26 : [
        FUTURE_PV_ROOF_LOW_RENOVATION_LOW,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_LOW,
        FUTURE_PV_ROOF_LOW_RENOVATION_MID,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_MID,
        FUTURE_PV_ROOF_LOW_RENOVATION_HIGH,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_HIGH,
        FUTURE_PV_ROOF_HIGH_RENOVATION_LOW,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_LOW,
        FUTURE_PV_ROOF_HIGH_RENOVATION_MID,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_MID,
        FUTURE_PV_ROOF_HIGH_RENOVATION_HIGH,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_HIGH
    ],
    IPCCClimateScenario.RCP85 : [
        FUTURE_PV_ROOF_LOW_RENOVATION_LOW,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_LOW,
        FUTURE_PV_ROOF_LOW_RENOVATION_MID,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_MID,
        FUTURE_PV_ROOF_LOW_RENOVATION_HIGH,
        FUTURE_PV_ROOF_WALL_LOW_RENOVATION_HIGH,
        FUTURE_PV_ROOF_HIGH_RENOVATION_LOW,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_LOW,
        FUTURE_PV_ROOF_HIGH_RENOVATION_MID,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_MID,
        FUTURE_PV_ROOF_HIGH_RENOVATION_HIGH,
        FUTURE_PV_ROOF_WALL_HIGH_RENOVATION_HIGH
    ],
}

# ---

def create_climate_scenario(
    ipcc_climate_scenario : IPCCClimateScenario
) -> int:
    print(f"--> creating : {ipcc_climate_scenario.name}")
    with sqlmodel.Session(bind=database.engine) as session:
        climate_scenario = ClimateScenario(
            name=ipcc_climate_scenario.name,
            climate_file_postfix=str(ipcc_climate_scenario.value)
        )
        session.add(climate_scenario)
        session.commit()
        session.refresh(climate_scenario)
        if climate_scenario.id is None:
            raise RuntimeError("Cannot insert climate scenario into db")
        return climate_scenario.id

# ---

def get_climate_scenario_id(
    ipcc_climate_scenario : IPCCClimateScenario
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        climate_scenario_id = session.exec(
            sqlmodel.select(ClimateScenario.id)
            .where(ClimateScenario.name == ipcc_climate_scenario.name)
        ).first()
        if climate_scenario_id is not None:
            return climate_scenario_id
        raise RuntimeError(f"Cannot find climate scenario: {ipcc_climate_scenario.name}")

# ---

def get_climate_scenario_climate_file_postfix(
    climate_scenario_id : int
) -> str:
    with sqlmodel.Session(bind=database.engine) as session:
        climate_file_postfix = session.exec(
            sqlmodel.select(ClimateScenario.climate_file_postfix)
            .where(ClimateScenario.id == climate_scenario_id)
        ).first()
        if climate_file_postfix is not None:
            return climate_file_postfix
        raise RuntimeError(f"Cannot find climate scenario: {climate_scenario_id}")

# ---

def create_climate_file_name(
    municipality_name : str,
    year : int,
    climate_file_postfix : str
) -> str:
    return f"{municipality_name}_{climate_file_postfix}_{year}.cli"

# ---

def get_climate_file_name(
    climate_id : int
) -> str:
    with sqlmodel.Session(bind=database.engine) as session:
        climate_file_name = session.exec(
            sqlmodel.select(Climate.climate_file)
            .where(Climate.id == climate_id)
        ).first()
        if climate_file_name is not None:
            return climate_file_name
        raise RuntimeError(f"Cannot find climate: {climate_id}")

# ---

def create_climate(
    municipality_name : str,
    year : int,
    climate_scenario_id : int
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        climate_file_postfix = get_climate_scenario_climate_file_postfix(
            climate_scenario_id=climate_scenario_id
        )
        climate_file_name = create_climate_file_name(
            municipality_name=municipality_name,
            year=year,
            climate_file_postfix=climate_file_postfix
        )
        municipality_zone_id = zones.get_municipality_zone_id(
            municipality_name=municipality_name
        )
        climate = Climate(
            year=year,
            climate_file=climate_file_name,
            climate_scenario_id=climate_scenario_id,
            zone_id=municipality_zone_id
        )
        session.add(climate)
        session.commit()
        session.refresh(climate)
        if climate.id is None:
            raise RuntimeError("Cannot insert climate into db")
        return climate.id

# ---

# TODO: add municipality zone_id to table

def get_climate_id(
    municipality_name : str,
    year : int,
    climate_scenario_id : int
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        climate_file_postfix = get_climate_scenario_climate_file_postfix(
            climate_scenario_id=climate_scenario_id
        )
        climate_file_name = create_climate_file_name(
            municipality_name=municipality_name,
            year=year,
            climate_file_postfix=climate_file_postfix
        )
        climate_id = session.exec(
            sqlmodel.select(Climate.id)
            .where(Climate.climate_file == climate_file_name)
        ).first()
        if climate_id is not None:
            return climate_id
        raise RuntimeError("Cannot insert climate into db")

# ---

@dataclasses.dataclass
class ScenarioSimulationInfo:

    name : str
    year : int
    photovoltaic_installation : bool
    photovoltaic_type : ScenarioPhotovoltaicType
    scenario_id : int
    climate_id : int
    climate_file_name : str
    municipality_zone_id : int
    horizon_file_name : str
    future : bool
    pv_calibration : bool

# ---

def get_zone_scenarios_info(
    zone_id : int
) -> list[ScenarioSimulationInfo]:
    municipality_zone_id = zones.get_zone_municipality_zone_id(zone_id=zone_id)
    municipality_name = zones.get_municipality_name(
        municipality_zone_id=municipality_zone_id
    )
    zone_scenarios_info : list[ScenarioSimulationInfo] = []
    with sqlmodel.Session(bind=database.engine) as session:
        zone_name = session.exec(
            sqlmodel.select(Zone.name)
            .where(Zone.id == zone_id)
        ).first()
        if zone_name is None:
            raise RuntimeError
        scenarios = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.archived == False) # noqa: E712
        ).all()
        for scenario in scenarios:
            if scenario.id is None:
                raise RuntimeError
            ipcc_climate_scenario: IPCCClimateScenario = \
                IPCCClimateScenario[scenario.climate_scenario.name]
            for year in CLIMATE_SCENARIOS_YEARS[ipcc_climate_scenario]:
                if scenario.climate_scenario.id is None:
                    raise RuntimeError
                climate_id = get_climate_id(
                    municipality_name=municipality_name,
                    year=year,
                    climate_scenario_id=scenario.climate_scenario.id
                )
                scenario_name = scenario.name.replace(":", "_")
                name = f"{zone_name}_{scenario_name}_{year}"
                name = name.replace(" ", "")
                name = name.replace("-", "_")
                name = name.replace("+", "_")
                name = name.lower()
                scenario_simulation_info = ScenarioSimulationInfo(
                    name=name,
                    year=year,
                    photovoltaic_installation=scenario.photovoltaic_installation,
                    photovoltaic_type=scenario.photovoltaic_type,
                    scenario_id=scenario.id,
                    climate_id=climate_id,
                    climate_file_name=get_climate_file_name(climate_id=climate_id),
                    municipality_zone_id=municipality_zone_id,
                    horizon_file_name=f"{municipality_name}.hor",
                    future=scenario.future,
                    pv_calibration=scenario.calibration
                )
                zone_scenarios_info.append(scenario_simulation_info)
    return zone_scenarios_info

# ---

def create_scenario(
    name : str,
    climate_scenario_id : int,
    scenario_parameters : ScenarioParameters,
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        scenario = Scenario(
            name=name,
            climate_scenario_id=climate_scenario_id,
            archived=False,
            visible=scenario_parameters.visible,
            calibration=scenario_parameters.calibration,
            future=scenario_parameters.future,
            renovation_wall=scenario_parameters.renovation_wall,
            renovation_windows=scenario_parameters.renovation_windows,
            renovation_roof=scenario_parameters.renovation_roof,
            renovation_floor=scenario_parameters.renovation_floor,
            renovation_heat_pump=scenario_parameters.renovation_heat_pump,
            renovation_start=scenario_parameters.renovation_start,
            renovation_rate=scenario_parameters.renovation_rate,
            renovation_min=scenario_parameters.renovation_min,
            renovation_max=scenario_parameters.renovation_max,
            full_renovation_wall=scenario_parameters.full_renovation_wall,
            full_renovation_windows=scenario_parameters.full_renovation_windows,
            full_renovation_roof=scenario_parameters.full_renovation_roof,
            full_renovation_floor=scenario_parameters.full_renovation_floor,
            full_renovation_heat_pump=scenario_parameters.full_renovation_heat_pump,
            full_renovation_start=scenario_parameters.full_renovation_start,
            full_renovation_rate=scenario_parameters.full_renovation_rate,
            full_renovation_min=scenario_parameters.full_renovation_min,
            full_renovation_max=scenario_parameters.full_renovation_max,
            photovoltaic_installation=scenario_parameters.photovoltaic_installation,
            photovoltaic_type=scenario_parameters.photovoltaic_type,
            photovoltaic_installation_start=scenario_parameters.photovoltaic_installation_start,
            photovoltaic_installation_rate=scenario_parameters.photovoltaic_installation_rate,
            photovoltaic_installation_min=scenario_parameters.photovoltaic_installation_min,
            photovoltaic_installation_max=scenario_parameters.photovoltaic_installation_max
        )
        session.add(scenario)
        session.commit()
        session.refresh(scenario)
        if scenario.id is None:
            raise RuntimeError("Cannot insert scenario into db")
        return scenario.id

# ---

@click.group(help='Scenarios', chain=True)
@click.pass_context
def scenario(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@scenario.command(help="Create all scenarios")
@click.option(
    '--only-baseline',
    '-b',
    help='Only baseline',
    is_flag=True
)
def create_all(
    only_baseline : bool
) -> None:
    print("-> Creating climate scenarios")
    climate_scenarios : dict[IPCCClimateScenario, int] = {}
    climate_scenarios[IPCCClimateScenario.Contemporary] = create_climate_scenario(
        ipcc_climate_scenario = IPCCClimateScenario.Contemporary
    )
    climate_scenarios[IPCCClimateScenario.RCP26] = create_climate_scenario(
        ipcc_climate_scenario = IPCCClimateScenario.RCP26
    )
    climate_scenarios[IPCCClimateScenario.RCP85] = create_climate_scenario(
        ipcc_climate_scenario = IPCCClimateScenario.RCP85
    )
    print("-> Creating climates")
    municipalities_names = zones.get_municipalities_names()
    for municipality_name in municipalities_names:
        for ipcc_climate_scenario, climate_scenario_id in climate_scenarios.items():
            for year in CLIMATE_SCENARIOS_YEARS[ipcc_climate_scenario]:
                if (not only_baseline) or year == PRESENT_YEAR:
                    print(f"--> Creating climate: {municipality_name} - {ipcc_climate_scenario.name} - {year}")
                    _ = create_climate(
                        municipality_name=municipality_name,
                        year=year,
                        climate_scenario_id=climate_scenario_id
                    )
    print("-> Creating scenarios")
    for ipcc_climate_scenario, climate_scenario_id in climate_scenarios.items():
        for scenario_parameters in CLIMATE_SCENARIOS_SCENARIO_PARAMETERS[ipcc_climate_scenario]:
            if (not only_baseline) or (not scenario_parameters.future):
                scenario_name = f"Climate:{ipcc_climate_scenario.name} - {scenario_parameters.name}"
                print(f"--> Creating scenario: {scenario_name}")
                _ = create_scenario(
                    name=scenario_name,
                    climate_scenario_id=climate_scenario_id,
                    scenario_parameters=scenario_parameters
                )

# ---

@scenario.command(help="Archive all scenarios")
def archive_all() -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        active_scenarios = session.exec(
            sqlmodel.select(Scenario)
            .where(Scenario.archived == False) # noqa: E712
        ).all()
        for scenario in active_scenarios:
            scenario.archived = True
            session.add(scenario)
        session.commit()

# ---

@scenario.command(help="Delete all scenarios")
def delete_all() -> None:
    with sqlmodel.Session(bind=database.engine) as session:
        scenarios = session.exec(
            sqlmodel.select(Scenario)
        ).all()
        for scenario in scenarios:
            for climate in scenario.climate_scenario.climates:
                session.delete(climate)
            session.delete(scenario.climate_scenario)
            session.delete(scenario)
        session.commit()

# ---
