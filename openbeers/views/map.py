#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqladmin
import starlette.requests

from openbeers import zones

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false

# ---

class MapView(sqladmin.BaseView):

    name = 'Map View'
    icon = 'fa-solid fa-map'

    @sqladmin.expose('/map', methods=['GET'])
    async def map_page(self, request : starlette.requests.Request):
        municipalities_names = zones.get_municipalities_names()
        return await self.templates.TemplateResponse(
            request, 
            'map.html',
            context={
                "municipalities_names": municipalities_names
            }
        )
    
# ---
