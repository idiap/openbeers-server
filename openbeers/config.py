#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import pydantic

from openbeers import yaml_model

from openbeers.models.data_source import DataSourceType
from openbeers.models.layer import LayerType

# ---

CONFIG_FILE : str = "config.yml"

# ---

class DataSourceConfig(pydantic.BaseModel):

    """ Data source config class (to be loaded from YAML config file). """

    name : str
    title : str
    type : DataSourceType
    url : str | None = None
    path : str | None = None
    metadata_url : str | None = None
    datasets : list[str]

# ---

class LayerConfig(pydantic.BaseModel):

    """ Layer config class (to be loaded from YAML config file). """

    name : str
    type : LayerType
    asset_filter_regex : list[str] | None = None
    sub_layers_names : dict[str, str] | None = None
    per_type_layer : bool = True
    existing_objects : bool = False
    solid_geometry : bool = False
    translate_objects_names : dict[str, str] | None = None

# ---

class DatasetConfig(pydantic.BaseModel):

    """ Dataset config class (to be loaded from YAML config file). """

    name : str
    title : str | None = None
    description : str | None = None
    provider : str | None = None
    license : str | None = None
    created : str | None = None
    updated : str | None = None
    items_url : str | None = None
    webpage_url : str | None = None
    feature_filter_regex : list[str] | None = None
    layers : list[LayerConfig] | None = None

# ---

class OpenBEERSConfig(pydantic.BaseModel):

    data : str
    database : str
    read_only : bool
    backend_host : str
    backend_port : int
    backend_workers : int
    data_sources : list[DataSourceConfig]
    datasets : list[DatasetConfig]
    citysim_path : str
    data_workers : int
    data_worker_timeout : float
    simulation_workers : int
    simulation_worker_timeout : float
    redis_host : str
    redis_port : int
    redis_db : int
    redis_cache : bool
    remote_enable : bool
    remote_simulations_path : str
    remote_citysim_slurm_host : str

# --- 

def get_config_loader() -> yaml_model.PydanticYAMLModelLoader:
    model_loader = yaml_model.PydanticYAMLModelLoader()
    model_loader.add_model(OpenBEERSConfig, "!openbeers_config")
    model_loader.add_model(DataSourceConfig, "!data_source")
    model_loader.add_model(LayerConfig, "!layer")
    model_loader.add_model(DatasetConfig, "!dataset")
    return model_loader

# --- 

def load_config() -> OpenBEERSConfig:
    model_loader = get_config_loader()
    openbeers_config = model_loader.load_file(file_path=CONFIG_FILE)
    if not isinstance(openbeers_config, OpenBEERSConfig):
        raise RuntimeError("Wrong config file format")
    return openbeers_config

# --- 

openbeers_config = load_config()

# ---

def get_layer_config(layer_name : str) -> LayerConfig | None:
    for dataset_config in openbeers_config.datasets:
        if dataset_config.layers is not None:
            for layer_config in dataset_config.layers:
                if layer_config.name == layer_name:
                    return layer_config
    return None

# ---
