#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import os
import requests
import shutil

import sqlmodel
from redis.lock import Lock
import tqdm

from openbeers import config
from openbeers import database
from openbeers import redis

from openbeers.models.asset import AssetTypeInfo
from openbeers.models.asset import AssetType
from openbeers.models.asset import Asset

# ---

#pyright: strict, reportAny=false, reportUnusedCallResult=false

# ---

BLOCK_SIZE = 1024

# ---

def get_asset_type(file_name : str) -> AssetType:
    for asset_type_info in AssetTypeInfo:
        for asset_extension in asset_type_info.value.extensions:
            if file_name.endswith(asset_extension):
                return AssetType[asset_type_info.name]
    raise RuntimeError(f'Could not infer asset type from extension: {file_name}')

# ---

def download_asset(
    asset_id : int,
    io_lock : bool = False,
    io_lock_timeout : float = 1800.,
) -> None:
    with sqlmodel.Session(database.engine) as session:
        asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.id == asset_id)
        ).first()
        if asset is None:
            raise RuntimeError(f"Cannot find asset: {asset_id}")
        file_path = os.path.join(config.openbeers_config.data, asset.file_path_relative)
        if not os.path.exists(file_path):
            data_io_lock: Lock | None = None
            data_io_lock_name: str = ""
            if io_lock:
                data_io_lock_name = f"download:lock:{asset.file_path_relative}"
                print(f"---> creating io lock: {data_io_lock_name}")
                data_io_lock = redis.get_lock(
                    name=data_io_lock_name,
                    timeout=io_lock_timeout
                )
                acquired: bool = data_io_lock.acquire()
                if not acquired:
                    raise RuntimeError(f"Cannot acquire redis lock: {data_io_lock_name}")
            print(f'downloading -> {file_path} ...')
            base_directory_absolute = os.path.join(
                config.openbeers_config.data,
                asset.feature.dataset.base_directory_relative
            )
            if not os.path.exists(base_directory_absolute):
                os.mkdir(base_directory_absolute)
            if (asset.feature.items_url is not None and
                asset.feature.items_url.startswith("file://")
            ): # local file
                local_path = asset.feature.items_url[len("file://"):]
                shutil.copyfile(local_path, file_path)
            else:
                response = requests.get(
                    str(asset.file_url),
                    stream=True
                )
                total_size = int(response.headers.get("content-length", 0))
                with tqdm.tqdm(
                    total=total_size,
                    unit="B",
                    unit_scale=True,
                    desc=f"Downloading: {os.path.basename(file_path)}"
                ) as progress_bar:
                    with open(file_path, "wb") as file:
                        for data in response.iter_content(BLOCK_SIZE):
                            progress_bar.update(len(data))
                            file.write(data)
                asset.downloaded = True
                session.add(asset)
                session.commit()
            if io_lock and data_io_lock is not None:
                data_io_lock.release()
                print(f"... io lock released: {data_io_lock_name}")

# ---
