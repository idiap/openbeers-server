#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import datetime
import rich
import sqlmodel
import tqdm

from openbeers import config
from openbeers import database
from openbeers import extents
from openbeers import geometry
from openbeers import intervals
from openbeers import stac
from openbeers.models.dataset import Dataset
from openbeers.models.data_source import DataSource, DataSourceType

# ---

# pyright: strict
# pyright: reportAny=false

# ---

def import_dataset_index(
    only_config_datasets : bool = True
) -> None:
    """ 
        Import STAC collection index. For non-STAC sources, 
        dataset info is taken from config. When ```only_config_datasets````
        is set to False, all available STAC collections are imported.
    """
    rich.print('-> Importing dataset index')
    with sqlmodel.Session(bind=database.engine) as session:
        data_sources = session.exec(
            sqlmodel.select(DataSource)
        ).all()
        for data_source in data_sources:
            rich.print(f"Fetching data source dataset index: {data_source.name}")
            datasets_names : list[str] | None = None
            if only_config_datasets:
                for source_config in config.openbeers_config.data_sources:
                    if source_config.name == data_source.name:
                        datasets_names = source_config.datasets
            if data_source.type == DataSourceType.stac:
                collections = stac.fetch_source_stac_collections(
                    data_source=data_source,
                    datasets_names=datasets_names
                )
                for collection in tqdm.tqdm(
                    collections,
                    desc="Dataset index"
                ):
                    coordinate_system = geometry.CoordinateSystem.WGS84
                    if collection.crs is not None and len(collection.crs) > 0:
                        crs_opengis : str = collection.crs[0]
                        if crs_opengis.endswith("CRS84"):
                            coordinate_system = geometry.CoordinateSystem.WGS84
                        else:
                            raise RuntimeError(f"Unsupported bounding box CRS: {crs_opengis}")
                    extent_id = extents.create_extent_from_bbox_list(
                        bbox=collection.extent.spatial.bbox,
                        coordinate_system=coordinate_system
                    )
                    interval_id = intervals.create_interval_from_list(
                        interval_list=collection.extent.temporal.interval
                    )
                    items_url : str | None = None
                    webpage_url : str | None = None
                    for link in collection.links.link_iterator():
                        if link.rel == stac.STACRelations.items:
                            items_url = link.href
                        if link.rel == stac.STACRelations.alternate:
                            webpage_url = link.href
                    if data_source.id is None:
                        raise RuntimeError
                    provider : str
                    if collection.providers is not None and len(collection.providers) > 0:
                        provider = collection.providers[0].name
                    else:
                        provider = "n/a"
                    with sqlmodel.Session(database.engine) as session:
                        dataset = Dataset(
                            name=collection.id,
                            title=collection.title if collection.title is not None else "n/a",
                            description=collection.description,
                            provider=provider,
                            license=collection.license,
                            created=collection.created,
                            updated=collection.updated,
                            items_url=items_url,
                            webpage_url=webpage_url,
                            data_source_id=data_source.id,
                            extent_id=extent_id,
                            interval_id=interval_id
                        )
                        session.add(dataset)
                        session.commit()
            else:
                if datasets_names is None:
                    continue
                for dataset_name in datasets_names:
                    for dataset_config in config.openbeers_config.datasets:
                        if dataset_config.name == dataset_name:
                            if data_source.id is None:
                                continue
                            dataset = Dataset(
                                name=dataset_name,
                                title=(
                                    dataset_config.title 
                                    if dataset_config.title is not None
                                    else "n/a"
                                ),
                                description=(
                                    dataset_config.description 
                                    if dataset_config.description is not None 
                                    else "n/a"
                                ),
                                provider=(
                                    dataset_config.provider
                                    if dataset_config.provider is not None
                                    else "n/a"
                                ),
                                license=(
                                    dataset_config.license
                                    if dataset_config.license is not None
                                    else "n/a"
                                ),
                                created=(
                                    datetime.datetime.fromisoformat(dataset_config.created)
                                    if dataset_config.created is not None
                                    else None
                                ),
                                updated=(
                                    datetime.datetime.fromisoformat(dataset_config.updated)
                                    if dataset_config.updated is not None
                                    else None
                                ),
                                items_url=dataset_config.items_url,
                                webpage_url=dataset_config.webpage_url,
                                data_source_id=data_source.id,
                                extent_id=None,
                                interval_id=None
                            )
                            session.add(dataset)
                            session.commit()
    rich.print("... done")

# ---
  