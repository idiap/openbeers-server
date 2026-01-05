#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import click

from openbeers import config
from openbeers.scripts.import_zone_data import delete_zone_data_error, flag_zones, import_zones

# ---

# pyright: strict
# pyright reportAny=false
# pyright reportExplicitAny=false
# pyright reportArgumentType=false
# pyright reportUnknownMemberType=false

# ---

@click.group(help='Zone data', chain=True)
@click.pass_context
def zone(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# # ---

# @zone.command(help='Build cache')
# @click.option('-w', '--num-workers', type=int, default=10)
# def build(
#     num_workers : int
# ) -> None:
#     cache_build(num_workers=num_workers)

# ---

@zone.command(help='Import data for all zones')
@click.option(
    '--rebuild',
    '-r',
    help='Re-import buildings',
    is_flag=True
)
@click.option(
    '--serial',
    '-s',
    help='Single process',
    is_flag=True
)
@click.option(
    '--spawn',
    '-p',
    help='Use spawn() instead of fork()',
    is_flag=True
)
@click.option(
    '--workers',
    '-w',
    help='Number of parallel workers',
    type=int,
    default=config.openbeers_config.data_workers
)
def import_zones_data(
    rebuild : bool,
    serial : bool,
    spawn : bool,
    workers : int
) -> None:
    import_zones(
        rebuild=rebuild,
        serial=serial,
        spawn=spawn,
        workers=workers
    )

# ---

@zone.command(help='Flag zones')
@click.option(
    '--no-buildings',
    '-b',
    help='Flag zones with no buildings',
    is_flag=True
)
@click.option(
    '--no-objects',
    '-o',
    help='Flag zones with no objects',
    is_flag=True
)
@click.option(
    '--no-simulations',
    '-s',
    help='Flag zones with no simulations',
    is_flag=True
)
@click.option(
    '--global-zones',
    '-g',
    help='Flag non-block zones to success',
    is_flag=True
)
def flag(
    no_buildings : bool,
    no_objects : bool,
    no_simulations: bool,
    global_zones: bool,
) -> None:
    flag_zones(
        no_buildings=no_buildings,
        no_objects=no_objects,
        no_simulations=no_simulations,
        global_zones=global_zones
    )

# ---

@zone.command(help='Delete data for zones with error status.')
def delete_error() -> None:
    delete_zone_data_error()

# ---
