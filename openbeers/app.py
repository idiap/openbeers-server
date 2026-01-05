#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import importlib.resources

import fastapi
import fastapi.staticfiles
import fastapi.responses
import fastapi.middleware.cors
import uvicorn

from openbeers.admin import setup_admin_app
from openbeers.database import engine
from openbeers.version import VERSION

from openbeers.routes import data_source
from openbeers.routes import dataset
from openbeers.routes import feature
from openbeers.routes import asset
from openbeers.routes import extent
from openbeers.routes import zone
from openbeers.routes import layer
from openbeers.routes import raster
from openbeers.routes import object_type
from openbeers.routes import object
from openbeers.routes import attribute_type
from openbeers.routes import attribute
from openbeers.routes import cityjson
from openbeers.routes import point
from openbeers.routes import curve
from openbeers.routes import surface
from openbeers.routes import solid
from openbeers.routes import building
from openbeers.routes import power_plant
from openbeers.routes import climate_scenario
from openbeers.routes import climate
from openbeers.routes import scenario
from openbeers.routes import energy_photovoltaic_system
from openbeers.routes import energy_heat_pump
from openbeers.routes import energy_renovation
from openbeers.routes import simulation
from openbeers.routes import time_series_type
from openbeers.routes import time_series
from openbeers.routes import unit
from openbeers.routes import study
from openbeers.routes import token
from openbeers.routes import version

from openbeers import config

# ---

# pyright: strict
# pyright: reportImportCycles=false

# ---

app = fastapi.FastAPI(
    title="OpenBEERS",
    description="Open Data for Building Energy Efficiency, Renovation and Storage",
    version=VERSION
)

# ---

# Fixes CORS error with client running on localhost:1234

origins = [
    "http://localhost",
    "http://localhost:5173",
]

app.add_middleware(
    fastapi.middleware.cors.CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---

app.mount(
    '/data', 
    fastapi.staticfiles.StaticFiles(
        directory=config.openbeers_config.data,
        check_dir=True
    ), 
    name='data'
)

# ---

app.mount(
    '/static', 
    fastapi.staticfiles.StaticFiles(
        directory=str(importlib.resources.files("openbeers.static")),
        check_dir=True
    ), 
    name='static'
)

# ---

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    with importlib.resources.path("openbeers.static", "favicon.ico") as path:
        return fastapi.responses.FileResponse(path=path)

# ---

@app.get("/api/health")
def health_app_check() -> dict[str, str]:
    return {"status": "healthy"}

# ---

app.include_router(data_source.router)
app.include_router(dataset.router)
app.include_router(feature.router)
app.include_router(asset.router)
app.include_router(extent.router)
app.include_router(zone.router)
app.include_router(layer.router)
app.include_router(raster.router)
app.include_router(object_type.router)
app.include_router(object.router)
app.include_router(attribute_type.router)
app.include_router(attribute.router)
app.include_router(cityjson.router)
app.include_router(point.router)
app.include_router(curve.router)
app.include_router(surface.router)
app.include_router(solid.router)
app.include_router(building.router)
app.include_router(power_plant.router)
app.include_router(climate_scenario.router)
app.include_router(climate.router)
app.include_router(scenario.router)
app.include_router(energy_photovoltaic_system.router)
app.include_router(energy_heat_pump.router)
app.include_router(energy_renovation.router)
app.include_router(simulation.router)
app.include_router(time_series_type.router)
app.include_router(time_series.router)
app.include_router(unit.router)
app.include_router(study.router)
app.include_router(token.router)
app.include_router(version.router)

# ---

admin_app = setup_admin_app(app=app, engine=engine)

# ---

def run_dev() -> None:
    print("-> Starting development server...")
    uvicorn.run(
        app="openbeers.app:app",
        host=config.openbeers_config.backend_host,
        port=config.openbeers_config.backend_port,
        reload=True,
    )

# ---

def run_prod() -> None:
    print("-> Starting production server...")
    uvicorn.run(
        app="openbeers.app:app",
        host=config.openbeers_config.backend_host,
        port=config.openbeers_config.backend_port,
        #factory=False,
        workers=config.openbeers_config.backend_workers
    )

# ---
