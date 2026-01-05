#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses
import csv
import io

import requests
import rich

from openbeers import objects
from openbeers import layers
from openbeers.models.layer import LayerType

# ---

API_ENDPOINT : str = "https://www.agvchapp.bfs.admin.ch/api/communes/snapshot?date=01-12-2024"
COUNTRY_NAME : str = "Suisse / Schweiz / Svizzera"
REGIONS_NAMES : list[str] = ["Valais / Wallis"]

# ---

@dataclasses.dataclass
class GeographyInfo:

    name : str
    official_id : int | None

# ---

@dataclasses.dataclass
class MunicipalityInfo(GeographyInfo):

    pass

# ---

@dataclasses.dataclass
class DistrictInfo(GeographyInfo):

    municipalities : list[MunicipalityInfo]

# ---

@dataclasses.dataclass
class RegionInfo(GeographyInfo):

    districts : list[DistrictInfo]

# ---

@dataclasses.dataclass
class CountryInfo(GeographyInfo):

    regions : list[RegionInfo]

# ---

def get_geography_structure() -> CountryInfo:

    # ---

    def add_region(
        country : CountryInfo,
        region_name : str,
        region_id : int,
    ) -> CountryInfo:
        if region_name in REGIONS_NAMES:
            region = RegionInfo(
                name=region_name,
                official_id=region_id,
                districts=[]
            )
            country.regions.append(region)
        return country

    # ---

    def add_district(
        country : CountryInfo,
        region_id : int,
        district_name : str,
        district_id : int
    ) -> CountryInfo:
        for region in country.regions:
            if region.official_id == region_id:
                district = DistrictInfo(
                    name=district_name,
                    official_id=district_id,
                    municipalities=[]
                )
                region.districts.append(district)
        return country

    # ---

    def add_municipality(
        country : CountryInfo,
        district_id : int,
        municipality_name : str,
        municipality_id : int
    ) -> CountryInfo:
        for region in country.regions:
            for district in region.districts:
                if district.official_id == district_id:
                    municipality = MunicipalityInfo(
                        name=municipality_name,
                        official_id=municipality_id
                    )
                    district.municipalities.append(municipality)
        return country
    # ---
    
    country : CountryInfo = CountryInfo(
        name=COUNTRY_NAME,
        official_id=None,
        regions=[]
    )
    request = requests.get(url=API_ENDPOINT)
    request_data = request.content.decode(encoding="utf-8")
    csv_file = io.StringIO(request_data)
    csv_reader = csv.reader(csv_file, delimiter=',')
    for i, row in enumerate(csv_reader):
        if i == 0:
            continue
        official_id = int(row[0])
        level = int(row[4])
        parent : int = int(row[5]) if row[5] != "" else -1
        name = row[6]
        short_name = row[7]
        if level == 1:
            country = add_region(
                country=country,
                region_name=name,
                region_id=official_id
            )
        elif level == 2:
            country = add_district(
                country=country,
                region_id=parent,
                district_name=short_name,
                district_id=official_id
            )
        elif level == 3:
            country = add_municipality(
                country=country,
                district_id=parent,
                municipality_name=name,
                municipality_id=official_id
            )
        else:
            raise RuntimeError(f"Level: {level}")
    return country

# ---

def get_region_names(country : CountryInfo) -> list[str]:
    region_names : list[str] = [
        region.name for region in country.regions
    ]
    return region_names

# ---

def get_districts_names(country : CountryInfo) -> list[str]:
    districts_names : list[str] = []
    for region in country.regions:
        for district in region.districts:
            districts_names.append(district.name)
    return districts_names

# ---

def get_municipalities_names(country : CountryInfo) -> list[str]:
    municipalities_names : list[str] = []
    for region in country.regions:
        for district in region.districts:
            for municipality in district.municipalities:
                municipalities_names.append(municipality.name)
    return municipalities_names

# ---

def import_geography(zone_id: int) -> None:
    print("-> Importing geographic objects ...")
    country = get_geography_structure()
    boundaries_layer_id = layers.get_layer_id("swissboundaries3d")
    country_layer_id = layers.create_layer(
        name="swissboundaries3d:country",
        type=LayerType.geometry,
        parent_id=boundaries_layer_id
    )
    region_layer_id = layers.create_layer(
        name="swissboundaries3d:region",
        type=LayerType.geometry,
        parent_id=boundaries_layer_id
    )
    district_layer_id = layers.create_layer(
        name="swissboundaries3d:district",
        type=LayerType.geometry,
        parent_id=boundaries_layer_id
    )
    municipality_layer_id = layers.create_layer(
        name="swissboundaries3d:municipality",
        type=LayerType.geometry,
        parent_id=boundaries_layer_id
    )
    country_object_type_id = objects.get_object_type_id(
        object_type_name="Country"
    )
    region_object_type_id = objects.get_object_type_id(
        object_type_name="Region"
    )
    district_object_type_id = objects.get_object_type_id(
        object_type_name="District"
    )
    municipality_object_type_id = objects.get_object_type_id(
        object_type_name="Municipality"
    )
    country_object_id = objects.create_object(
        object_name=country.name,
        object_type_id=country_object_type_id,
        zone_id=zone_id,
        layer_id=country_layer_id
    )
    for region in country.regions:
        region_object_id = objects.create_object(
            object_name=region.name,
            object_type_id=region_object_type_id,
            zone_id=zone_id,
            layer_id=region_layer_id,
            parent_id=country_object_id
        )
        for district in region.districts:
            district_object_id = objects.create_object(
                object_name=district.name,
                object_type_id=district_object_type_id,
                zone_id=zone_id,
                layer_id=district_layer_id,
                parent_id=region_object_id
            )
            for municipality in district.municipalities:
                _ = objects.create_object(
                    object_name=municipality.name,
                    object_type_id=municipality_object_type_id,
                    zone_id=zone_id,
                    layer_id=municipality_layer_id,
                    parent_id=district_object_id
                )

# ---

if __name__=="__main__":
    country = get_geography_structure()
    rich.print(country)
    rich.print(get_region_names(country))
    rich.print(get_districts_names(country))
    rich.print(get_municipalities_names(country))

# ---
