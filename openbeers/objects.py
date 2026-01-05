#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers.layers import get_layer_id
from openbeers.models.object import Object
from openbeers.models.object_type import ObjectType
from openbeers import database

# ---

def get_object_type_id(
    object_type_name : str, 
    create_if_missing : bool = True
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        object_type_id = session.exec(
            sqlmodel.select(ObjectType.id)
            .where(ObjectType.name == object_type_name)
        ).first()
        if object_type_id is not None:
            return object_type_id
        if create_if_missing:
            object_type = ObjectType(
                name=object_type_name
            )
            session.add(object_type)
            session.commit()
            session.refresh(object_type)
            if object_type.id is not None:
                return object_type.id
            else:
                raise RuntimeError(f"Cannot create ObjectType: {object_type_name}")
        raise RuntimeError(f"Cannot find ObjectType: {object_type_name}")

# ---

def create_object(
    object_name : str,
    object_type_id : int,
    zone_id : int,
    layer_id : int,
    parent_id : int | None = None
) -> int:
    with sqlmodel.Session(bind=database.engine) as session:
        object_item = Object(
            name=object_name,
            object_type_id=object_type_id,
            zone_id=zone_id,
            layer_id=layer_id,
            parent_id=parent_id
        )
        session.add(object_item)
        session.commit()
        session.refresh(object_item)
        if object_item.id is None:
            raise RuntimeError(f"Cannot add object to database: {object_name}")
        return object_item.id

# ---

def get_object_id(
    object_name : str,
    layer_name : str | None = None
) -> int | None:
    with sqlmodel.Session(bind=database.engine) as session:
        if layer_name is None:
            return session.exec(
                sqlmodel.select(Object.id)
                .where(Object.name == object_name)
            ).first()
        else:
            layer_id = get_layer_id(layer_name=layer_name)
            if layer_id is not None:
                return session.exec(
                    sqlmodel.select(Object.id)
                    .where(Object.name == object_name)
                    .where(Object.layer_id == layer_id)
                ).first()
            return None

# ---
