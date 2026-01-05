#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import os
import shutil

from openbeers import config

# ---

def delete_log_files() -> None:
    log_path = os.path.join(
        config.openbeers_config.data,
        "logs"
    )
    if os.path.exists(log_path):
        for file_name in os.listdir(log_path):
            if file_name != ".gitkeep":
                file_path = os.path.join(log_path, file_name)
                try:
                    if os.path.isfile(file_path):
                        os.unlink(file_path)
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                except Exception as _:
                    pass

# ---
