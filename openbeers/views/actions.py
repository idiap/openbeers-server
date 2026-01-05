#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import traceback

import fastapi
import sqladmin
import sqlmodel
import starlette.requests

from openbeers import config
from openbeers import database
from openbeers.scripts.export_regbl import export_zone_regbl_data
from openbeers.scripts import world
#from openbeers.scripts.municipality import import_global_data
from openbeers.scripts.import_world_data import get_canton_zone_id
from openbeers.simulation import worker_simulation
from openbeers.zones import (
    list_zone_files,
    import_zone_file
)
from openbeers.scripts import import_production
from openbeers.scripts import import_sefh
from openbeers.models.simulation import Simulation
from openbeers.scripts.import_zone_data import (
    delete_zone_data,
    import_all_zones_data_background,
    import_zone_data,
    import_zone_data_background,
    import_zone_buildings_background
)
from openbeers.scripts.import_buildings import delete_zone_buildings
from openbeers.citysim.citysim_simulation import (
    citysim_create_zone_simulations,
    citysim_delete_simulation,
)
from openbeers.models.zone import Zone, ZoneType

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportUnknownMemberType=false
# pyright: reportAny=false
# pyright: reportArgumentType=false

# ---

class ActionsView(sqladmin.BaseView):

    name = "Actions"
    icon = "fa-solid fa-bolt"

    @sqladmin.expose("/actions", methods=["GET", "POST"])
    async def actions_page(self, request : starlette.requests.Request) -> fastapi.responses.HTMLResponse:
        try:
            if config.openbeers_config.read_only:
                raise RuntimeError("Access denied")
            with sqlmodel.Session(database.engine) as session:
                if request.method == "POST":
                    form = await request.form()
                    form_data : dict[str, str]= {str(key): str(value) for key, value in form.multi_items()}
                    if "action-drop-all-tables" in form_data:
                        database.drop_all_tables()
                    elif "action-import-world-data" in form_data:
                        world.import_data()
                    elif "action-import-energy-historical" in form_data:
                        import_sefh.import_sefh_data()
                    elif "action-import-pv-installations" in form_data:
                        import_production.import_power_plants()
                    elif "action-delete-pv-installations" in form_data:
                        import_production.delete_power_plants()
                    elif "action-import-all-data-single" in form_data:
                        import_all_zones_data_background(serial=True)
                    elif "action-import-all-data-multiple" in form_data:
                        import_all_zones_data_background(serial=False)
                    elif "action-import-zone-file" in form_data:
                        if "zone_file" in form_data:
                            zone_file = str(form_data["zone_file"])
                            import_zone_file(
                                file_name=zone_file,
                                canton_zone_id=get_canton_zone_id()
                            )
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-import-zone-data" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            import_zone_data(zone_id=zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-import-zone-data-worker" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            import_zone_data_background(zone_id=zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-export-regbl-zone-data" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            export_zone_regbl_data(zone_id=zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-delete-zone-data" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            delete_zone_data(zone_id=zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-import-zone-buildings" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            import_zone_buildings_background(zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-delete-zone-buildings" in form_data:
                        if "zone_id" in form_data:
                            zone_id = int(form_data["zone_id"])
                            delete_zone_buildings(zone_id)
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-create-zone-simulations" in form_data:
                        if "simulation_zone_id" in form_data:
                            zone_id = int(form_data["simulation_zone_id"])
                            citysim_create_zone_simulations(
                                zone_id=zone_id,
                                include_ground=False
                            )
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-run-simulation" in form_data:
                        if "simulation_id" in form_data:
                            simulation_id = int(form_data["simulation_id"])
                            # citysim_run_simulation(
                            #     simulation_id=simulation_id
                            # )
                            worker_simulation(
                                simulation_id=simulation_id,
                                redirect_io=False,
                                dispose_engine=False
                            )
                        else:
                            raise RuntimeError("Form data error")
                    elif "action-delete-simulation" in form_data:
                        if "simulation_id" in form_data:
                            simulation_id = int(form_data["simulation_id"])
                            citysim_delete_simulation(
                                simulation_id=simulation_id
                            )
                        else:
                            raise RuntimeError("Form data error")
                zone_files = list_zone_files()
                zones = session.exec(
                    sqlmodel.select(Zone)
                    .where(Zone.type == ZoneType.block)
                    .order_by(Zone.id) # type:ignore
                ).all()
                simulations = session.exec(sqlmodel.select(Simulation)).all()
                return await self.templates.TemplateResponse(
                    request=request, 
                    name="actions.html",
                    context={
                        "zone_files" : zone_files,
                        "zones" : zones,
                        "simulations" : simulations,
                    }
                )
        except Exception as e:
            err_msg: str = str(e)
            err_traceback: str = traceback.format_exc()
            err_traceback_list = err_traceback.split("\n")
            return await self.templates.TemplateResponse(
                request,
                "error.html",
                context={
                    "error_message": err_msg,
                    "error_traceback_list": err_traceback_list,
                },
            )

# ---
