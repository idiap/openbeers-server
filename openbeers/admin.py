#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import importlib.resources

import fastapi
import sqladmin
import sqlalchemy

from openbeers import config

# ---

def setup_admin_app(
    app : fastapi.FastAPI, 
    engine : sqlalchemy.Engine
) -> sqladmin.Admin:
    admin = sqladmin.Admin(
        app=app, 
        engine=engine,
        base_url='/admin',
        title='OpenBEERS',
        logo_url='/static/favicon_white.png',
        templates_dir=str(importlib.resources.files("openbeers.templates"))
    )
    from openbeers.views.map import MapView
    from openbeers.views.actions import ActionsView
    from openbeers.views.docs import DocsView
    from openbeers.views.data_source import DataSourceView
    from openbeers.views.dataset import DatasetView
    from openbeers.views.feature import FeatureView
    from openbeers.views.asset import AssetView
    from openbeers.views.layer import LayerView
    from openbeers.views.extent import ExtentView
    from openbeers.views.interval import IntervalView
    from openbeers.views.zone import ZoneView
    from openbeers.views.building import BuildingView
    from openbeers.views.climate_scenario import ClimateScenarioView
    from openbeers.views.climate import ClimateView
    from openbeers.views.scenario import ScenarioView
    from openbeers.views.simulation import SimulationView
    from openbeers.views.energy_renovation import EnergyRenovationView
    from openbeers.views.energy_photovoltaic_system import EnergyPhotovoltaicSystemView
    from openbeers.views.energy_heat_pump import EnergyHeatPumpView
    from openbeers.views.power_plant import PowerPlantView
    from openbeers.views.power_node import PowerNodeView
    from openbeers.views.point import PointView
    from openbeers.views.curve import CurveView
    from openbeers.views.surface import SurfaceView
    from openbeers.views.solid import SolidView
    from openbeers.views.raster import RasterView
    from openbeers.views.object_type import ObjectTypeView
    from openbeers.views.object import ObjectView
    from openbeers.views.attribute_type import AttributeTypeView
    from openbeers.views.attribute import AttributeView
    from openbeers.views.time_series_type import TimeSeriesTypeView
    from openbeers.views.time_series import TimeSeriesView
    from openbeers.views.units import UnitView
    from openbeers.views.name_translation import NameTranslationView

    if not config.openbeers_config.read_only:
        admin.add_view(MapView)
        admin.add_view(ActionsView)
        admin.add_view(DocsView)
    admin.add_view(DataSourceView)
    admin.add_view(DatasetView)
    admin.add_view(FeatureView)
    admin.add_view(AssetView)
    admin.add_view(LayerView)
    admin.add_view(ExtentView)
    admin.add_view(IntervalView)
    admin.add_view(ZoneView)
    admin.add_view(BuildingView)
    admin.add_view(ClimateScenarioView)
    admin.add_view(ClimateView)
    admin.add_view(ScenarioView)
    admin.add_view(SimulationView)
    admin.add_view(EnergyRenovationView)
    admin.add_view(EnergyPhotovoltaicSystemView)
    admin.add_view(EnergyHeatPumpView)
    admin.add_view(PowerPlantView)
    admin.add_view(PowerNodeView)
    admin.add_view(PointView)
    admin.add_view(CurveView)
    admin.add_view(SurfaceView)
    admin.add_view(SolidView)
    admin.add_view(RasterView)
    admin.add_view(ObjectTypeView)
    admin.add_view(ObjectView)
    admin.add_view(AttributeTypeView)
    admin.add_view(AttributeView)
    admin.add_view(TimeSeriesTypeView)
    admin.add_view(TimeSeriesView)
    admin.add_view(UnitView)
    admin.add_view(NameTranslationView)
    
    return admin

# ---
