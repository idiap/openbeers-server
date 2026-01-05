#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel
import tqdm

from openbeers.models.data_source import DataSourceType
from openbeers.models.dataset import Dataset
from openbeers.models.feature import Feature
from openbeers.models.asset import Asset, AssetType
from openbeers.models.zone import Zone

from openbeers import assets
from openbeers import config

from openbeers import database
from openbeers import extents
from openbeers import geometry
from openbeers import intervals
from openbeers import layers
from openbeers import stac
from openbeers.scripts.regex_match import name_regex_match

# ---

# pyright: strict
# pyright: reportAny=false

# ---

MAX_FEATURE_LINKS = 100

# ---

def get_dataset_config(dataset_name : str) -> config.DatasetConfig | None:
    """ Get the dataset config for a given dataset name. """
    for dataset_config in config.openbeers_config.datasets:
        if dataset_config.name == dataset_name:
            return dataset_config
    return None

# ---

def import_zone_features(
    zone_id : int,
    dataset_name : str,
    check_bounding_box : bool = False,
    import_all_assets : bool = False,
    download_assets : bool = False,
    io_lock : bool = False
) -> list[int]:
    """ 
        Import features and assets for a given dataset and return the list 
        of imported feature id.
    """
    features_ids : list[int] = []
    with sqlmodel.Session(database.engine) as session:
        dataset = session.exec(
            sqlmodel.select(Dataset)
            .where(Dataset.name == dataset_name)
        ).first()
        if dataset is None:
            return []
        dataset_config = get_dataset_config(dataset_name=dataset_name)
        zone = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.id == zone_id)
        ).first()
        if zone is None:
            return []
        zone_bbox = geometry.get_polygon_bounding_box(
            zone.extent.polygon,
            coordinate_system=zone.extent.coordinate_system
        )
        data_source_type = dataset.data_source.type

        # --- STAC data source ---

        if data_source_type == DataSourceType.stac:
            items_url : str = str(dataset.items_url)
            stac_feature_items = stac.fetch_stac_feature_collection(
                items_url=items_url,
                bounding_box=zone_bbox,
                io_lock=io_lock
            )
            for stac_feature_item in tqdm.tqdm(
                stac_feature_items,
                desc="Import features"
            ):
                if stac_feature_item.type != "Feature":
                    raise RuntimeError
                import_feature_item : bool = True
                if check_bounding_box:
                    if dataset.extent is not None and stac_feature_item.bbox is not None:
                        # Bounding box CRS not included in data 
                        # -> inherit from dataset's extent
                        coordinate_system = dataset.extent.coordinate_system
                        feature_bounding_box = geometry.bounding_box_from_list(
                            list(stac_feature_item.bbox),
                            coordinate_system=coordinate_system
                        )
                        if not geometry.is_bounding_box_in_polygon(
                            bounding_box=feature_bounding_box,
                            polygon=zone.extent.polygon
                        ):
                            import_feature_item = False
                if import_feature_item:
                    if stac_feature_item.id is None:
                        raise RuntimeError("STAC Feature has none id")
                    name : str = stac_feature_item.id
                    feature = session.exec(
                        sqlmodel.select(Feature)
                        .where(Feature.name == name)
                    ).first()
                    if feature is None:
                        if (
                            dataset_config is not None and 
                            dataset_config.feature_filter_regex is not None
                        ):
                            if not name_regex_match(
                                regular_expressions=dataset_config.feature_filter_regex,
                                name=name
                            ):
                                continue
                        interval_id : int
                        if stac_feature_item.properties.start_datetime is not None:
                            interval_id = intervals.create_interval(
                                begin=stac_feature_item.properties.start_datetime,
                                end=stac_feature_item.properties.end_datetime
                            )
                        else:
                            interval_id = intervals.create_interval(
                                begin=stac_feature_item.properties.datetime,
                                end=None
                            )
                        extent_id : int | None = None
                        if stac_feature_item.bbox is not None:
                            extent_id = extents.create_extent_from_geojson_bbox(
                                bbox=stac_feature_item.bbox
                            )
                        feature_url : str | None = None
                        webpage_url : str | None = None
                        stac_feature_item.links
                        for link in stac_feature_item.links.link_iterator():
                            if link.rel == stac.STACRelations.self:
                                feature_url = link.href
                            elif link.rel == stac.STACRelations.alternate:
                                webpage_url = link.href
                        feature = Feature(
                            name=name,
                            items_url=feature_url,
                            webpage_url=webpage_url,
                            dataset=dataset,
                            interval_id=interval_id,
                            extent_id=extent_id
                        )
                        session.add(feature)
                        session.commit()
                        session.refresh(feature)
                    if feature.id is None:
                        raise RuntimeError(f"Cannot insert feature in database: {name}")
                    features_ids.append(feature.id)
                    for asset_name, asset_item in stac_feature_item.assets.items():
                        asset = session.exec(
                            sqlmodel.select(Asset)
                            .where(Asset.name == asset_name)
                        ).first()
                        if asset is None:
                            asset_type = assets.get_asset_type(asset_name)
                            layer_id : int | None = None
                            if dataset_config is not None and dataset_config.layers is not None:
                                for layer_config in dataset_config.layers:
                                    if (
                                        layer_config.asset_filter_regex is not None and
                                        name_regex_match(
                                            regular_expressions=layer_config.asset_filter_regex,
                                            name=asset_name
                                        )
                                    ):
                                        layer_id = layers.create_layer(
                                            name=layer_config.name,
                                            type=layer_config.type
                                        )
                                        break
                            if layer_id is not None or import_all_assets:
                                asset = Asset(
                                    name=asset_name,
                                    file_name=asset_name,
                                    file_url=asset_item.href,
                                    file_type=asset_type,
                                    downloaded=False,
                                    feature_id=feature.id,
                                    interval_id=feature.interval_id,
                                    layer_id=layer_id
                                )
                                session.add(asset)
                                session.commit()
                                session.refresh(asset)
                                if asset.id is None:
                                    raise RuntimeError(f"Cannot insert asset in database: {asset_name}")
                        if download_assets and asset is not None and asset.id is not None:
                            assets.download_asset(
                                asset_id=asset.id,
                                io_lock=io_lock
                            )

        # --- remote file data source ---

        elif data_source_type == DataSourceType.remote_file:
            if dataset_config is None:
                raise RuntimeError(f"Cannot find config for dataset: {dataset.name}")
            if dataset.id is None:
                raise RuntimeError("Dataset has no id")
            feature = session.exec(
                sqlmodel.select(Feature)
                .where(Feature.name == dataset_config.name)
            ).first()
            if feature is None:
                feature = Feature(
                    name=dataset_config.name,
                    items_url=dataset_config.items_url,
                    webpage_url=dataset_config.webpage_url,
                    dataset_id=dataset.id,
                    interval_id=None,
                    extent_id=None
                )
                session.add(feature)
                session.commit()
                session.refresh(feature)
                if feature.id is None:
                    raise RuntimeError("Cannot insert feature")
                
                file_name : str
                file_url : str
                if dataset_config.items_url is not None:
                    file_name = dataset_config.items_url.split("/")[-1]
                    file_url = dataset_config.items_url
                else:
                    file_name = ""
                    file_url = ""
                
                asset = Asset(
                    name=dataset_config.name,
                    file_name=file_name,
                    file_type=assets.get_asset_type(file_name),
                    file_url=file_url,
                    downloaded=False,
                    feature_id=feature.id,
                    layer_id=None,
                )
                session.add(asset)
                session.commit()
                session.refresh(asset)
                if asset.id is None:
                    raise RuntimeError(f"Cannot insert asset in database: {dataset.name}")
                if download_assets:
                    assets.download_asset(
                        asset_id=asset.id,
                        io_lock=io_lock
                    )
            elif feature.id is None:
                raise RuntimeError("Feature with null id")
            features_ids.append(feature.id)

        # --- csv file data source ---

        elif data_source_type == DataSourceType.csv_file_repo:
            if dataset_config is None:
                raise RuntimeError(f"Cannot find config for dataset: {dataset.name}")
            if dataset.id is None:
                raise RuntimeError("Dataset has no id")
            file_item_url : str = f"file://{dataset.data_source.path}/{dataset.name}.csv"
            feature = session.exec(
                sqlmodel.select(Feature)
                .where(Feature.name == dataset.name)
            ).first()
            if feature is None:
                feature = Feature(
                    name=dataset.name,
                    items_url=file_item_url,
                    webpage_url=dataset.webpage_url,
                    dataset_id=dataset.id,
                    interval_id=None,
                    extent_id=None
                )
                session.add(feature)
                session.commit()
                session.refresh(feature)
                if feature.id is None:
                    raise RuntimeError("Cannot insert feature")
                asset = Asset(
                    name=dataset.name,
                    file_name=f"{dataset.name}.csv",
                    file_type=AssetType.csv,
                    file_url=file_item_url,
                    downloaded=False,
                    feature_id=feature.id,
                    layer_id=None,
                )
                session.add(asset)
                session.commit()
                session.refresh(asset)
                if asset.id is None:
                    raise RuntimeError(f"Cannot insert asset in database: {dataset.name}")
                if download_assets:
                    assets.download_asset(
                        asset_id=asset.id,
                        io_lock=io_lock
                    )
            elif feature.id is None:
                raise RuntimeError("Feature with null id")
            features_ids.append(feature.id)
        else:
            pass # GeoAdminAPI and MADD -> no feature nor asset
    return features_ids

# ---

def import_features(
    dataset_names : list[str] | None = None,
    zone_id : int | None = None,
    download_assets : bool = False,
    io_lock : bool = False
) -> list[int]:
    """ 
        Import all features from selected datasets. If no dataset name are specified,
        all datasets in database are selected. The ids of the imported features is 
        returned as an array.
    """
    features_ids : list[int] = []
    with sqlmodel.Session(database.engine) as session:
        import_dataset_names : list[str] = []
        zone_ids : list[int | None]
        if zone_id is None:
            zone_ids = list(session.exec(sqlmodel.select(Zone.id)).all())
        else:
            zone_ids = [zone_id]
        database_dataset_names = session.exec(
            sqlmodel.select(Dataset.name)
        ).all()
        if dataset_names is None:
            import_dataset_names = list(database_dataset_names)
        else:
            for dataset_name in dataset_names:
                if dataset_name in database_dataset_names:
                    import_dataset_names.append(dataset_name)
        for zone_id in zone_ids:
            for dataset_name in import_dataset_names:
                if zone_id is not None:
                    dataset_features_ids = import_zone_features(
                        zone_id=zone_id,
                        dataset_name=dataset_name,
                        download_assets=download_assets,
                        io_lock=io_lock
                    )
                    features_ids += dataset_features_ids
    return features_ids

# ---
