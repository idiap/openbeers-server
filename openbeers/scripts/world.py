#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import click
import sqlmodel

from openbeers import database
from openbeers import geo_data
from openbeers import units

from openbeers.models.zone import Zone, ZoneStatus
from openbeers.scripts.import_data_sources import import_data_sources
from openbeers.scripts.import_dataset_index import import_dataset_index
from openbeers.scripts.import_features import import_features
from openbeers.scripts.import_geography import import_geography
from openbeers.scripts.import_mo import (
    import_mo,
    extract_mo, 
    create_mo_layers
)
from openbeers.scripts.import_world_data import CANTON_ZONE_NAME, get_canton_zone_id

# ---

# pyright: strict

# ---

def is_canton_zone_processed() -> bool:
    """ Returns True if canton base data have been imported. """
    with sqlmodel.Session(bind=database.engine) as session:
        zone_id = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.name == CANTON_ZONE_NAME)
            .where(Zone.status == ZoneStatus.processed)
        ).first()
        if zone_id is not None:
            return True
        return False

# ---

def import_canton_data() -> None:
    """ Import data for the canton zone. """
    print("-> Importing canton zone....")
    canton_zone_id: int = get_canton_zone_id()
    import_data_sources()
    units.import_units()
    import_dataset_index()
    features_ids: list[int] = import_features(
        download_assets=True,
        io_lock= False
    )
    extract_mo()
    create_mo_layers()
    import_geography(zone_id=canton_zone_id)
    geo_data.import_geometry_layer(
        layer_name="swissboundaries3d",
        zone_id=canton_zone_id,
        features_ids=features_ids
    )
    with sqlmodel.Session(bind=database.engine) as session:
        canton_zone = session.exec(
            sqlmodel.select(Zone)
            .where(Zone.name == CANTON_ZONE_NAME)
        ).first()
        if canton_zone is None:
            raise RuntimeError("Error while creating canton zone")
        canton_zone.status = ZoneStatus.processed
        session.add(canton_zone)
        session.commit()
    print("... done")

# ---

@click.group(help='World data', chain=True)
@click.pass_context
def world(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@world.command(help="Import world / country / region.")
def import_data() -> None:
    print("-> Importing world data...")
    if not is_canton_zone_processed():
        import_canton_data()
    print("... world data imported.")

# ---

@world.command(help="Import/update Land Register data")
def import_land_register() -> None:
    import_mo()

# ---
