#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import time
import typing
import click

from openbeers.scripts import cache
from openbeers import database
from openbeers.scripts import zone
from openbeers.scripts import import_buildings
from openbeers.scripts import world
from openbeers.scripts import municipality
from openbeers.scripts import energy
from openbeers.scripts import scenario
from openbeers.scripts import energy_renovation
from openbeers import simulation

# ---

start_time: float | None = None

# ---

def header() -> None:
    click.echo("***********************************************************************************")
    click.echo("                                                                                   ")      
    click.echo("                                                                                   ")   
    click.echo("               ____                   ____  ______ ______ _____   _____            ")
    click.echo("              / __ \\                 |  _ \\|  ____|  ____|  __ \\ / ____|           ")
    click.echo("             | |  | |_ __   ___ _ __ | |_) | |__  | |__  | |__) | (___             ")
    click.echo("             | |  | | '_ \\ / _ \\ '_ \\|  _ <|  __| |  __| |  _  / \\___ \\            ")
    click.echo("             | |__| | |_) |  __/ | | | |_) | |____| |____| | \\ \\ ____) |           ")
    click.echo("              \\____/| .__/ \\___|_| |_|____/|______|______|_|  \\_\\_____/            ")
    click.echo("                    | |                                                            ")
    click.echo("                    |_|                                                            ")
    click.echo("                                                                                   ")
    click.echo("***********************************************************************************")
    click.echo("")

# ---

def footer() -> None:
    global start_time
    if start_time is not None:
        click.echo("")
        click.echo("***********************************************************************************")
        click.echo(f"> total time: {time.time() - start_time}")
        click.echo("***********************************************************************************")

# ---

class RootGroup(click.Group):

    @typing.override
    def format_help(
        self : typing.Self,
        ctx : click.core.Context,
        formatter : click.formatting.HelpFormatter
    ) -> None:
        header()
        super().format_help(ctx, formatter)
        footer()

# ---

@click.group(cls=RootGroup)
@click.pass_context
def cli(context : click.core.Context):
    global start_time
    start_time = time.time()
    header()
    # if context.invoked_subcommand is not None:
    #     click.echo(f'command : {context.invoked_subcommand}')
    _ = context.call_on_close(footer)

# ---

cli.add_command(world.world)
cli.add_command(municipality.municipality)
cli.add_command(energy.energy)
cli.add_command(zone.zone)
cli.add_command(import_buildings.import_building)
cli.add_command(scenario.scenario)
cli.add_command(energy_renovation.energy_renovation)
cli.add_command(simulation.simulation)
cli.add_command(cache.cache)
cli.add_command(database.database)

# ---

if __name__ == '__main__':
    cli()

# ---
