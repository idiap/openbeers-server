#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

from collections.abc import Sequence
from openbeers.models.asset import Asset
import os
import glob
import zipfile

import rich
import sqlmodel

from openbeers import assets
from openbeers import config
from openbeers import database

from openbeers.models.asset import AssetType
from openbeers.models.layer import Layer, LayerType
from openbeers.models.object import Object
from openbeers.models.object_type import ObjectType
from openbeers.models.feature import Feature

# ---

# pyright: strict
# pyright: reportAny=false

# ---

MO_FEATURE_NAME = "ch.amtliche.vermessung"
MO_ASSET_FILE = "MO.zip"
MO_BASE_LAYER = "land_register"
MO_LAYERS : dict[str, str] = {
    "land_register:ground_cover" : 
        "MO/*/GEOPACKAGE/MO.gpkg",
    "land_register:land_plots" : 
        "MO/*/GEOPACKAGE/MO.gpkg"
} 

# ---

def extract_mo() -> None:
    print("-> Extracting MO")
    with sqlmodel.Session(bind=database.engine) as session:
        mo_asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.file_name == MO_ASSET_FILE)
        ).first()
        if mo_asset is None:
            raise RuntimeError("Cannot find MO asset")
        mo_zip_file_path = os.path.join(
            config.openbeers_config.data,
            mo_asset.file_path_relative
        )
        mo_directory_path, _ = os.path.splitext(mo_zip_file_path)
        if not os.path.exists(mo_directory_path):
            os.makedirs(mo_directory_path)
            with zipfile.ZipFile(mo_zip_file_path, 'r') as zip_ref:
                zip_ref.extractall(mo_directory_path)

# ---

def create_mo_layers() -> None:
    print("-> Create MO layers")
    with sqlmodel.Session(bind=database.engine) as session:
        mo_base_asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.file_name == "MO.zip")
        ).first()
        if mo_base_asset is None:
            raise RuntimeError("Cannot find MO asset")
        base_layer: Layer | None = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == MO_BASE_LAYER)
        ).first()
        if base_layer is None:
            print(f"--> creating base layer: {MO_BASE_LAYER}")
            base_layer = Layer(
                name=MO_BASE_LAYER,
                type=LayerType.geometry,
                parent_id=None
            )
            session.add(base_layer)
            session.commit()
            session.refresh(base_layer)
        if base_layer.id is None:
            raise RuntimeError("MO base layer has null id")
        mo_base_asset.layer_id = base_layer.id
        session.add(mo_base_asset)
        session.commit()
        packages_root_dir = os.path.join(
            config.openbeers_config.data,
            "packages",
            "ch.amtliche.vermessung"
        )
        for mo_layer_name, mo_asset_path_pattern in MO_LAYERS.items():
            layer: Layer | None = session.exec(
                sqlmodel.select(Layer)
                .where(Layer.name == mo_layer_name)
            ).first()
            if layer is None:
                layer = Layer(
                    name=mo_layer_name,
                    type=LayerType.geometry,
                    parent_id=base_layer.id
                )
                session.add(layer)
                session.commit()
                session.refresh(layer)
            if layer.id is None:
                raise RuntimeError("MO layer has null id")
            mo_asset_path_results: list[str] = glob.glob(
                pathname=mo_asset_path_pattern,
                root_dir=packages_root_dir
            )
            if len(mo_asset_path_results) == 0:
                raise RuntimeError(f"Cannot find MO sub-package files: {mo_asset_path_pattern}")
            mo_asset_path = mo_asset_path_results[0]
            current_asset_found : bool = False
            assets: Sequence[Asset]  = session.exec(
                sqlmodel.select(Asset)
                .where(Asset.name == mo_layer_name)
            ).all()
            for asset in assets:
                # if asset.file_name == mo_asset_path and not current_asset_found:
                #     current_asset_found = True
                # else:
                if True:
                    print("-> deleting deprecated MO asset")
                    session.delete(asset)
                    session.commit()
            if not current_asset_found:
                asset = Asset(
                    name=mo_layer_name,
                    file_name=mo_asset_path,
                    file_type=AssetType.geopackage,
                    file_url=mo_asset_path,
                    feature_id=mo_base_asset.feature_id,
                    layer_id=layer.id,
                    interval_id=None,
                    downloaded=True
                )
                session.add(asset)
                session.commit()

# ---

def fix_mo_land_plots(zone_id : int)  -> None:
    print("-> Fix MO land_plots")
    with sqlmodel.Session(bind=database.engine) as session:
        layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == "land_register:land_plots")
        ).first()
        if layer is None:
            raise RuntimeError
        land_plot_objects = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == layer.id)
            .where(Object.zone_id == zone_id)
        )
        municipality_object_type_id = session.exec(
            sqlmodel.select(ObjectType.id)
            .where(ObjectType.name == "Municipality")
        ).first()
        if municipality_object_type_id is None:
            raise RuntimeError
        municipalities = session.exec(
            sqlmodel.select(Object)
            .where(Object.object_type_id == municipality_object_type_id)
        ).all()
        for land_plot_object in land_plot_objects:
            if land_plot_object.parent_id is None:
                for attribute in land_plot_object.attributes:
                    if attribute.attribute_type.name == "egris_egrid":
                        land_plot_object.name = f"land_plot-{attribute.value_string}"
                        session.commit()
                    elif attribute.attribute_type.name == "commune":
                        commune = attribute.value_string
                        for municipality in municipalities:
                            if commune is not None:
                                if (commune.startswith(municipality.name) or 
                                    municipality.name.startswith(commune)
                                ):
                                    land_plot_object.parent_id = municipality.id

# ---

def fix_mo_ground_cover(zone_id : int)  -> None:
    print("-> Fix MO ground_cover")
    with sqlmodel.Session(bind=database.engine) as session:
        layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == "land_register:ground_cover")
        ).first()
        if layer is None:
            raise RuntimeError
        ground_cover_objects = session.exec(
            sqlmodel.select(Object)
            .where(Object.layer_id == layer.id)
            .where(Object.zone_id == zone_id)
        )
        for ground_cover_object in ground_cover_objects:
            ground_cover_object.name = f"{ground_cover_object.name}-{ground_cover_object.id}"
            if ground_cover_object.parent_id is None:
                for attribute in ground_cover_object.attributes:
                    if attribute.attribute_type.name == "gid":
                        ground_cover_object.name = f"ground_cover-{str(attribute.value_float)}"
                        session.commit()

# ---

def import_mo() -> None:
    """ Re-import MO if not present. """
    with sqlmodel.Session(database.engine) as session:
        mo_feature = session.exec(
            sqlmodel.select(Feature)
            .where(Feature.name == MO_FEATURE_NAME)
        ).first()
        if mo_feature is None:
            raise RuntimeError("Cannot find MO feature")
        mo_asset = session.exec(
            sqlmodel.select(Asset)
            .where(Asset.feature_id == mo_feature.id)
            .where(Asset.file_name == MO_ASSET_FILE)
        ).first()
        if mo_asset is None or mo_asset.id is None:
            rich.print(mo_feature)
            raise RuntimeError("Cannot find base MO asset")
        assets.download_asset(
            asset_id=mo_asset.id,
            io_lock=False
        )
        extract_mo()
        create_mo_layers()

# ---
