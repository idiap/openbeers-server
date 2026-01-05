#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers import config
from openbeers import database

from openbeers.models.data_source import DataSource

# ---

def import_data_sources() -> None:
    """ Import data sources from the YAML config file to the database. """
    print("-> Import data sources")
    with sqlmodel.Session(bind=database.engine) as session:
        existing_data_sources_names = session.exec(
            sqlmodel.select(DataSource.name)
        ).all()
        for config_data_source in config.openbeers_config.data_sources:
            if config_data_source not in existing_data_sources_names:
                data_source = DataSource(
                    name=config_data_source.name,
                    title=config_data_source.title,
                    type=config_data_source.type,
                    url=config_data_source.url,
                    path=config_data_source.path,
                    metadata_url=config_data_source.metadata_url
                )
                session.add(data_source)
        session.commit()
    print("... done.")

# ---
