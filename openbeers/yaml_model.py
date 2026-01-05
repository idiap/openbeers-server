#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import functools
import typing

import pydantic
import yaml 

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportUnknownVariableType=false

# ---

type LoaderType = (
    type[yaml.BaseLoader] |
    type[yaml.SafeLoader] |
    type[yaml.FullLoader] |
    type[yaml.Loader]
)

# ---

type ModelType = (
    pydantic.BaseModel |
    dict[str, ModelType] |
    list[ModelType]
)

# ---

class PydanticYAMLModelLoader:

    # ---

    def __init__(
        self : typing.Self,
        loader : LoaderType = yaml.SafeLoader
    ) -> None:
        self.loader : LoaderType = loader
        self.models_types : list[type[pydantic.BaseModel]] = []

    # ---

    @staticmethod
    def __verify_mapping(
        mapping: dict[typing.Hashable, typing.Any]
    ) -> dict[str, typing.Any]:
        """ Convert dict key to str. """
        str_key_mapping : dict[str, typing.Any] = {}
        for key in mapping.keys():
            str_key = str(key)
            str_key_mapping[str_key] = mapping[key]
        return str_key_mapping

    # ---

    @staticmethod
    def __generic_constructor(
        loader: yaml.SafeLoader, 
        node: yaml.nodes.MappingNode,
        class_ : type[pydantic.BaseModel],
    ) -> pydantic.BaseModel:
        """ Construct a generic ```class_``` from a YAML node tree. """
        mapping = PydanticYAMLModelLoader.__verify_mapping(
            mapping=loader.construct_mapping(node, deep=True)
        )
        return class_(**mapping)

    # ---

    def add_model(
        self : typing.Self,
        class_ : type[pydantic.BaseModel],
        tag : str
    ) -> None:
        """ Add a model and associated tag to the loader. """
        self.loader.add_constructor(
            tag=tag, 
            constructor=functools.partial(
                PydanticYAMLModelLoader.__generic_constructor,
                class_=class_
            )
        )
        self.models_types.append(class_)

    # ---

    def __validate_data(
        self : typing.Self,
        data : typing.Any
    ) -> ModelType:
        """ Validate the data returned by the YAML loader. """
        for model_type in self.models_types:
            if isinstance(data, model_type):
                return data
        if isinstance(data, list):
            for item in data:
                _ = self.__validate_data(data=item)
            return data
        if isinstance(data, dict):
            for key, item in data.items():
                if not isinstance(key, str):
                    raise RuntimeError(f"Key must be a string: {key}")
                _ = self.__validate_data(data=item)
            return data
        raise RuntimeError(f"Type not allowed: {type(data)} ({data})")

    # ---

    def load_file(
        self : typing.Self,
        file_path : str
    ) -> ModelType:
        """ Load a YAML file. """
        with open(file_path, "rb") as file_stream:
            return self.__validate_data(
                data=yaml.load(
                    stream=file_stream,
                    Loader=self.loader
                )
            )

# ---
