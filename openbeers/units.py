#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import importlib.resources
import functools

import pint
import rich
import sqlmodel

from openbeers import database

from openbeers.models.unit import Unit

# ---

# pyright: strict
# pyright: reportPrivateUsage=false

# ---

def get_unit_registry() -> pint.UnitRegistry:
    """ 
        Get the ```pint``` unit registry.
    """
    unit_definition_file = str(importlib.resources.files("openbeers.resources").joinpath("units.txt"))
    return pint.UnitRegistry(filename=unit_definition_file)

# ---

def import_units() -> None:
    """
        Import all units from the registry to the database.
    """
    rich.print("-> Importing units")
    unit_registry = get_unit_registry()
    units : list[str] = []
    with sqlmodel.Session(bind=database.engine) as session:
        for unit_name in unit_registry._units:
            try:
                pint_unit = pint.Unit(unit_name)
            except Exception as _:
                continue
            unit_pp : str = f"{pint_unit:P}"
            if unit_pp not in units:
                units.append(unit_pp)
                unit = Unit(
                    name=f"{pint_unit:P}",
                    symbol=f"{pint_unit:~P}"
                )
                session.add(unit)
        session.commit()

# ---

def get_unit_id(
    unit_str : str,
    create_if_missing : bool = True
) -> int:
    """
        Search a unit in the database, by symbol and name, return its id if found,
        else create a new one provided it is a valid ```pint``` unit and 
        ```create_if_missing``` is set to ```True```.
    """
    with sqlmodel.Session(bind=database.engine) as session:
        unit_id = session.exec(
            sqlmodel.select(Unit.id)
            .where(Unit.name == unit_str)
        ).first()
        if unit_id is not None:
            return unit_id
        unit_id = session.exec(
            sqlmodel.select(Unit.id)
            .where(Unit.symbol == unit_str)
        ).first()
        if unit_id is not None:
            return unit_id
        if not create_if_missing:
            raise RuntimeError(f"Cannot find unit: {unit_str}")
        unit_registry = get_unit_registry()
        if unit_str not in unit_registry:
            raise RuntimeError(f"Not a valid unit: {unit_str}")
        try:
            pint_unit = pint.Unit(unit_str)
        except Exception as e:
            raise RuntimeError(f"Cannot create unit: {unit_str} {str(e)}")
        unit = Unit(
            name=f"{pint_unit:P}",
            symbol=f"{pint_unit:~P}"
        )
        session.add(unit)
        session.commit()
        session.refresh(unit)
        if unit.id is None:
            raise RuntimeError(f"Cannot insert unit in database: {unit_str}")
        return unit.id

# ---

@functools.cache
def get_unit_pretty(
    unit_id : int
) -> str:
    with sqlmodel.Session(bind=database.engine) as session:
        unit_name = session.exec(
            sqlmodel.select(Unit.name)
            .where(Unit.id == unit_id)
        ).first()
        if unit_name is None:
            raise RuntimeError(f"Cannot find unit: {unit_id}")
        unit_registry = get_unit_registry()
        return f"{unit_registry.Unit(unit_name):~#P}"

# ---
