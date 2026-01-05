#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers import units
from openbeers.models.attribute_type import AttributeType
from openbeers.models.attribute import AttributeValueType
from openbeers.models.attribute import Attribute

from openbeers import database
from openbeers.models.unit import Unit
from openbeers.units import get_unit_registry

# ---

# pyright: strict
# pyright: reportArgumentType=false
# pyright: reportAny=false

# ---

def get_attribute_type_id(
    attribute_type_name : str,
    attribute_type_alias : str | None = None,
    unit_id : int | None = None,
    create_if_missing : bool = True
) -> int:
    """
        Find an attribute type by name, or alias, and return its id. If 
        missing and with ```create_if_missing``` is set to ```True```a new 
        attribute type is created.
    """
    with sqlmodel.Session(database.engine) as session:
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == attribute_type_name)
        ).first()
        if attribute_type_id is not None:
            return attribute_type_id
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.alias == attribute_type_name)
        ).first()
        if attribute_type_id is not None:
            return attribute_type_id
        if not create_if_missing:
            raise RuntimeError(f"Cannot find attribute type: {attribute_type_name}")
        if attribute_type_alias is None:
            attribute_type_alias = attribute_type_name
        attribute_type = AttributeType(
            name=attribute_type_name,
            alias=attribute_type_alias,
            unit_id=unit_id
        )
        session.add(attribute_type)
        session.commit()
        session.refresh(attribute_type)
        if attribute_type.id is None:
            raise RuntimeError(f"Cannot insert attribute type in database: {attribute_type_name}")
        return attribute_type.id

# ---

def add_float_attribute(
    object_id : int,
    attribute_type_id : int,
    value : float
) -> int:
    """ Add a float attribute to an object. """
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_item = Attribute(
            value_string=None,
            value_integer=None,
            value_float=value,
            attribute_type_id=attribute_type_id,
            value_type=AttributeValueType.float,
            object_id=object_id
        )
        session.add(attribute_item)
        session.commit()
        session.refresh(attribute_item)
        if attribute_item.id is None:
            raise RuntimeError(f"Cannot add attribute to database: {attribute_item}")
        return attribute_item.id

# ---

def add_integer_attribute(
    object_id : int,
    attribute_type_id : int,
    value : int
) -> int:
    """ Add a integer attribute to an object. """
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_item = Attribute(
            value_string=None,
            value_integer=value,
            value_float=None,
            attribute_type_id=attribute_type_id,
            value_type=AttributeValueType.integer,
            object_id=object_id
        )
        session.add(attribute_item)
        session.commit()
        session.refresh(attribute_item)
        if attribute_item.id is None:
            raise RuntimeError(f"Cannot add attribute to database: {attribute_item}")
        return attribute_item.id

# ---

def add_string_attribute(
    object_id : int,
    attribute_type_id : int,
    value : str
) -> int:
    """ Add a string attribute to an object. """
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_item = Attribute(
            value_string=value,
            value_integer=None,
            value_float=None,
            attribute_type_id=attribute_type_id,
            value_type=AttributeValueType.string,
            object_id=object_id
        )
        session.add(attribute_item)
        session.commit()
        session.refresh(attribute_item)
        if attribute_item.id is None:
            raise RuntimeError(f"Cannot add attribute to database: {attribute_item}")
        return attribute_item.id

# ---

def get_float_attribute_value(
    object_id : int,
    attribute_type_id : int,
) -> float | None:
    """ Get the value of an object's float attribute. """
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_float)
            .where(Attribute.object_id == object_id)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.value_type == AttributeValueType.float)
        ).first()

# ---

def get_integer_attribute_value(
    object_id : int,
    attribute_type_id : int,
) -> int | None:
    """ Get the value of an object's integer attribute. """
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_integer)
            .where(Attribute.object_id == object_id)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.value_type == AttributeValueType.integer)
        ).first()

# ---

def get_string_attribute_value(
    object_id : int,
    attribute_type_id : int,
) -> str | None:
    """ Get the value of an object's string attribute. """
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_string)
            .where(Attribute.object_id == object_id)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.value_type == AttributeValueType.string)
        ).first()

# ---

def get_float_value_from_attribute_id(
    attribute_id : int
) -> float | None:
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_float)
            .where(Attribute.id == attribute_id)
            .where(Attribute.value_type == AttributeValueType.float)
        ).first()

# ---

def get_integer_value_from_attribute_id(
    attribute_id : int
) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_integer)
            .where(Attribute.id == attribute_id)
            .where(Attribute.value_type == AttributeValueType.integer)
        ).first()

# ---

def get_string_value_from_attribute_id(
    attribute_id : int
) -> str | None:
    with sqlmodel.Session(bind=database.engine) as session:
        return session.exec(
            sqlmodel.select(Attribute.value_string)
            .where(Attribute.id == attribute_id)
            .where(Attribute.value_type == AttributeValueType.string)
        ).first()

# ---

def get_object_attribute_id(
    object_id : int,
    attribute_type_name: str
) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == attribute_type_name)
        ).first()
        if attribute_type_id is None:
            return None
        return session.exec(
            sqlmodel.select(Attribute.id)
            .where(Attribute.attribute_type_id == attribute_type_id)
            .where(Attribute.object_id == object_id)
        ).first()

# ---

type AttributeDictValueType = str | float | int | list[float | int | str]

# ---

def get_object_attribute_dict(
    object_id : int | None,
    simulation_id : int | None = None,
    serialize_units : bool = False
) -> dict[str, AttributeDictValueType] | None:
    if object_id is not None:
        with sqlmodel.Session(database.engine) as session:
            attributes = session.exec(
                sqlmodel.select(Attribute)
                .where(Attribute.object_id == object_id)
                .where(Attribute.simulation_id == simulation_id)
            ).all()
            attribute_dict : dict[str, AttributeDictValueType] = {}
            for attribute in attributes:
                attribute_name: str = attribute.attribute_type.name
                attribute_value: str | int | float | None = None
                if attribute.value_type == AttributeValueType.string:
                    attribute_value = attribute.value_string
                elif attribute.value_type == AttributeValueType.integer:
                    attribute_value = attribute.value_integer
                elif attribute.value_type == AttributeValueType.float:
                    if serialize_units and attribute.attribute_type.unit is not None:
                        unit_pretty = units.get_unit_pretty(
                            unit_id=attribute.attribute_type.unit_id
                        )
                        attribute_value = f"{attribute.value_float:.2f} {unit_pretty}"
                    else:
                        attribute_value = attribute.value_float
                if attribute_value is not None:
                    attribute_dict[attribute_name] = attribute_value
            return attribute_dict
    else:
        return {}

# ---

def get_objects_attributes_units_pretty(
    objects_ids : list[int]
) -> dict[str, str]:
    with sqlmodel.Session(bind=database.engine) as session:
        attribute_type_ids = session.exec(
            sqlmodel.select(Attribute.attribute_type_id)
            .where(sqlmodel.col(Attribute.object_id).in_(objects_ids))
            .where(Attribute.value_type == AttributeValueType.float)
        ).all()
        type_name_unit_id_items = session.exec(
            sqlmodel.select(AttributeType.name, AttributeType.unit_id)
            .where(sqlmodel.col(AttributeType.id).in_(attribute_type_ids))
            .where(AttributeType.unit_id != None)  # noqa: E711
        ).all()
        attribute_type_name_to_unit_id = {
            attribute_type_name : unit_id
            for attribute_type_name, unit_id in type_name_unit_id_items
            if unit_id is not None
        }
        units_ids = [
            unit_id
            for _, unit_id in attribute_type_name_to_unit_id.items()
        ]
        unit_id_name_items = session.exec(
            sqlmodel.select(Unit.id, Unit.name)
            .where(sqlmodel.col(Unit.id).in_(units_ids))
        ).all()
        unit_registry = get_unit_registry()
        unit_id_to_pint_unit = {
            unit_id : unit_registry.Unit(unit_name)
            for unit_id, unit_name in unit_id_name_items
            if unit_id is not None
        }
        attribute_type_to_unit_pretty = {
            attribute_type_name : f"{unit_id_to_pint_unit[unit_id]:~#P}"
            for attribute_type_name, unit_id in attribute_type_name_to_unit_id.items()
        }
        return attribute_type_to_unit_pretty

# ---

def list_object_attributes_ids(
    object_id : int
) -> list[int]:
    with sqlmodel.Session(bind=database.engine) as session:
        attributes_ids = session.exec(
            sqlmodel.select(Attribute.id)
            .where(Attribute.object_id == object_id)
        ).all()
        return [
            attribute_id
            for attribute_id in attributes_ids
            if attribute_id is not None
        ]

# ---

# ---

def copy_attributes(
    source_object_id : int,
    destination_object_id : int
) -> None:
    """ Copy attribute from one object to another. """
    with sqlmodel.Session(bind=database.engine) as session:
        attributes = session.exec(
            sqlmodel.select(Attribute)
            .where(Attribute.object_id == source_object_id)
        ).all()
        for attribute in attributes:
            new_attribute = Attribute(
                value_string=attribute.value_string,
                value_float=attribute.value_integer,
                value_integer=attribute.value_integer,
                value_type=attribute.value_type,
                attribute_type_id=attribute.attribute_type_id,
                object_id=destination_object_id
            )
            session.add(new_attribute)
        session.commit()

# ---
