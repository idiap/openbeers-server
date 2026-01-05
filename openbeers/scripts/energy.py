#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import click


from openbeers.scripts import import_production
from openbeers.scripts import import_sefh

# ---

# pyright: strict

# ---

@click.group(help='Energy data', chain=True)
@click.pass_context
def energy(
    ctx : click.Context,
) -> None:
    ctx.obj = {}

# ---

@energy.command(help='Import aggregated historical data')
def import_historical_data() -> None:
    import_sefh.import_sefh_data()

# ---

@energy.command(help='Import PV installations')
def import_pv_installations() -> None:
    import_production.import_power_plants()

# ---

@energy.command(help='Delete PV installations')
def delete_pv_installations() -> None:
    import_production.delete_power_plants()

# ---
