#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqladmin
import starlette.requests

# ---

# pyright: strict
# pyright: reportAssignmentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportUnannotatedClassAttribute=false
# pyright: reportAny=false
# pyright: reportUnknownMemberType=false

# ---

class DocsView(sqladmin.BaseView):

    name = 'API Docs'
    icon = 'fa-solid fa-book'

    @sqladmin.expose('/api_docs', methods=['GET'])
    async def docs_page(self, request : starlette.requests.Request):
        return await self.templates.TemplateResponse(
            request, 
            'view_iframe.html',
            context={
                'card_title': 'API Docs',
                'frame_url': '/docs'
            }
        )
    
# ---
