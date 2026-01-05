#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import json
from typing import Any, Never
import typing

import requests

from openbeers import config

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportExplicitAny=false

# ---

def health_check() -> Never:
    try:
        local_server = f"http://localhost:{config.openbeers_config.backend_port}"
        health_url = f"{local_server}/api/health"
        response = requests.get(
            str(health_url),
            stream=True
        )
        response_data = response.content.decode(encoding="utf-8")
        data : Any = json.loads(response_data)
        print(data)
        data_dict = typing.cast(dict[str, str], data)
        if data_dict["status"] != "healthy":
            raise RuntimeError
        print("success: backend healthy")
        exit(code=0)
    except Exception as e:
        print("ERROR while checking backend health:")
        print(str(e))
        exit(code=1)

# ---
