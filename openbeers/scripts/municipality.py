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

from openbeers.models.zone import Zone
from openbeers.scripts.import_world_data import get_canton_zone_id
from openbeers import zones 

# ---

# pyright: strict

# ---

# TODO: better criterion than number of zones

def are_zone_files_imported() -> bool:
    """ Check if zone files are imported. """
    with sqlmodel.Session(bind=database.engine) as session:
        zone_ids = session.exec(
            sqlmodel.select(Zone.id)
        ).all()
        num_zones = len(zone_ids)
        if num_zones > 3:
            return True
        return False

# ---

@click.group(help='Municipality data', chain=True)
@click.pass_context
def municipality(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@municipality.command(help="List zone definition files")
def list_zone_files() -> None:
    zone_files = zones.list_zone_files()
    click.echo("")
    for zone_file in zone_files:
        click.echo(zone_file)

# ---

@municipality.command(help="Import zone definition file")
@click.argument("file_name")
def import_zone_file(
    file_name : str
) -> None:
    canton_zone_id = get_canton_zone_id()
    zones.import_zone_file(
        file_name=file_name,
        canton_zone_id=canton_zone_id
    )

# ---

@municipality.command(help="Import all zone definition files")
def import_zone_files() -> None:
    click.echo("-> Initializing zones...")
    if not are_zone_files_imported():
        zone_files = zones.list_zone_files()
        canton_zone_id = get_canton_zone_id()
        for zone_file in zone_files:
            zones.import_zone_file(
                file_name=zone_file,
                canton_zone_id=canton_zone_id
            )
    click.echo("... done")

# ---
