#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import sqlmodel

from openbeers.models.layer import Layer
from openbeers.models.layer import LayerType
from openbeers.models.layer import LayerTypeInfo
from openbeers import database

# ---

def layer_type_description(layer_type : LayerType) -> str:
    """ Returns the layer type description. """
    layer_type_info = LayerTypeInfo[layer_type.name]
    return layer_type_info.value.description

# ---

def create_layer(
    name : str,
    type : LayerType,
    parent_id : int | None = None
) -> int:
    """ 
        Create layer and return layer.id. If the layer exists in the database
        the existing layer.id is returned.
    """
    with sqlmodel.Session(database.engine) as session:
        layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == name)
        ).first()
        if layer is not None:
            if layer.id is None:
                raise RuntimeError(f"Layer has no primary key: {name}")
            return layer.id
        layer = Layer(
            name=name,
            type=type,
            parent_id=parent_id
        )
        session.add(layer)
        session.commit()
        session.refresh(layer)
        if layer.id is None:
            raise RuntimeError(f"Cannot insert layer in database: {name}")
        return layer.id

# ---

def get_layer_id(layer_name : str) -> int | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Layer.id)
            .where(Layer.name == layer_name)
        ).first()

# ---

def get_layer_name(layer_id : int) -> str | None:
    with sqlmodel.Session(database.engine) as session:
        return session.exec(
            sqlmodel.select(Layer.name)
            .where(Layer.id == layer_id)
        ).first()

# ---
