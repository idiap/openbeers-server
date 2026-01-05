#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# adapted from https://github.com/stac-utils/stac-pydantic

# ---

# TODO complete specs
# import tests from stac-pydantic

# ---

import collections.abc
import datetime
import enum
import functools
import traceback
import typing
import warnings
import urllib.parse

import requests
import jsonschema
import pydantic
import redis
import redis.lock
import rich

from openbeers import geojson, geometry
from openbeers.models.data_source import DataSource, DataSourceType
from openbeers.redis import get_lock

# ---

# pyright: strict
# pyright: reportAny=false
# pyright: reportIncompatibleVariableOverride=false

# ---

STAC_VERSION = "1.0.0"
STAC_API_VERSION = STAC_VERSION

# ---

SEMVER_REGEX_1 = r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*"
SEMVER_REGEX_2 = r"[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-]"
SEMVER_REGEX_3 = r"[0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
SEMVER_REGEX = SEMVER_REGEX_1 + SEMVER_REGEX_2 + SEMVER_REGEX_3

# ---

MAX_LINK_CHECK = 100

# ---

# Allows for some additional flexibility in the input datetime format. As long as
# the input value has timezone information, it will be converted to UTC timezone.
UtcDatetime = typing.Annotated[
    # Input value must be in a format which has timezone information
    pydantic.AwareDatetime,
    # Convert the input value to UTC timezone
    pydantic.AfterValidator(lambda d: d.astimezone(datetime.timezone.utc)),
]

# ---

class Conformance(pydantic.BaseModel):

    """
        https://github.com/radiantearth/stac-api-spec/blob/master/
        api-spec.md#ogc-api---features-endpoints
    """

    conformsTo: list[pydantic.AnyHttpUrl]

# ---

class STACMimeTypes(str, enum.Enum):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        item-spec/item-spec.md#media-types
    """

    geotiff = "image/tiff; application=geotiff"
    cog = "image/tiff; application=geotiff; profile=cloud-optimized"
    jp2 = "image/jp2"
    png = "image/png"
    jpeg = "image/jpeg"
    geojson = "application/geo+json"
    geojsonseq = "application/geo+json-seq"
    geopackage = "application/geopackage+sqlite3"
    kml = "application/vnd.google-earth.kml+xml"
    kmz = "application/vnd.google-earth.kmz"
    pbf = "application/x-protobuf"
    mvt = "application/vnd.mapbox-vector-tile"
    hdf = "application/x-hdf"
    hdf5 = "application/x-hdf5"
    xml = "application/xml"
    json = "application/json"
    ndjson = "application/ndjson"
    html = "text/html"
    text = "text/plain"
    openapi = "application/vnd.oai.openapi+json;version=3.0"
    openapi_yaml = "application/vnd.oai.openapi;version=3.0"
    jsonschema = "application/schema+json"
    pdf = "application/pdf"
    csv = "text/csv"
    parquet = "application/vnd.apache.parquet"

# ---

class STACAutoValueEnum(enum.Enum):

    # ---

    @typing.override
    @staticmethod
    def _generate_next_value_( # type: ignore
        name: str,
        start: int,
        count: int,
        last_values: list[typing.Any]
    ) -> typing.Any:
        return name

# ---

class STACAssetRoles(str, STACAutoValueEnum):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/extensions/asset/README.md
    """

    thumbnail = enum.auto()
    overview = enum.auto()
    data = enum.auto()
    metadata = enum.auto()


# ---

class STACProviderRoles(str, STACAutoValueEnum):

    licensor = enum.auto()
    producer = enum.auto()
    processor = enum.auto()
    host = enum.auto()

# ---

class STACBaseModel(pydantic.BaseModel):

    # ---

    def to_dict(
        self, by_alias: bool = True, exclude_unset: bool = True, **kwargs: typing.Any
    ) -> dict[str, typing.Any]:
        warnings.warn(
            "`to_dict` method is deprecated. Use `model_dump` instead",
            DeprecationWarning,
        )
        return self.model_dump(by_alias=by_alias, exclude_unset=exclude_unset, **kwargs)

    # ---

    def to_json(
        self, by_alias: bool = True, exclude_unset: bool = True, **kwargs: typing.Any
    ) -> str:
        warnings.warn(
            "`to_json` method is deprecated. Use `model_dump_json` instead",
            DeprecationWarning,
        )
        return self.model_dump_json(
            by_alias=by_alias, exclude_unset=exclude_unset, **kwargs
        )

    # ---

    @typing.override
    def model_dump(
        self, *, by_alias: bool | None = True, exclude_unset: bool = True, **kwargs: typing.Any
    ) -> dict[str, typing.Any]:
        return super().model_dump(
            by_alias=by_alias, exclude_unset=exclude_unset, **kwargs
        )

    # ---

    @typing.override
    def model_dump_json(
        self, *, by_alias: bool | None = True, exclude_unset: bool = True, **kwargs: typing.Any
    ) -> str:
        return super().model_dump_json(
            by_alias=by_alias, exclude_unset=exclude_unset, **kwargs
        )

# ---

class STACProvider(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#provider-object
    """

    name : str = pydantic.Field(..., min_length=1)
    description : str | None = None
    roles : list[str] | None = None
    url : str | None = None

# ---

class STACCommonMetadata(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        item-spec/common-metadata.md
    """

    title : str | None = None
    description : str | None = None
    datetime : UtcDatetime | None = pydantic.Field(...)
    created : UtcDatetime | None = None
    updated : UtcDatetime | None = None
    start_datetime : UtcDatetime | None = None
    end_datetime : UtcDatetime | None = None
    license : str | None = None
    providers : list[STACProvider] | None = None
    platform : str | None = None
    instruments : list[str] | None = None
    constellation : str | None = None
    mission : str | None = None
    gsd : float | None = pydantic.Field(None, gt=0)

    # ---

    @pydantic.model_validator(mode="after")
    def validate_datetime_or_start_end(self) -> typing.Self:
        # When datetime is null, start_datetime and end_datetime must be specified
        if not self.datetime and (not self.start_datetime or not self.end_datetime):
            raise ValueError(
                "start_datetime and end_datetime must be specified when datetime is null"
            )

        return self

    # ---

    @pydantic.model_validator(mode="after")
    def validate_start_end(self) -> typing.Self:
        # Using one of start_datetime or end_datetime requires the use of the other
        if (self.start_datetime and not self.end_datetime) or (
            not self.start_datetime and self.end_datetime
        ):
            raise ValueError(
                "use of start_datetime or end_datetime requires the use of the other"
            )
        return self

# ---

class STACAsset(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        item-spec/item-spec.md#asset-object
    """

    href : str = pydantic.Field(..., min_length=1)
    type : str | None = None
    title : str | None = None
    description : str | None = None
    roles : list[str] | None = None

    # ---

    class Config:

        populate_by_name : bool = True
        use_enum_values : bool = True
        extra : str = "allow"

# ---

class STACLink(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#link-object
    """

    href : str = pydantic.Field(..., alias="href", min_length=1)
    rel : str = pydantic.Field(..., alias="rel", min_length=1)
    type : STACMimeTypes | None = None
    title : str | None = None
    label : str | None = pydantic.Field(default=None, alias="label:assets")

    # ---

    class Config:

        use_enum_values : bool =True
        extra : str = "allow"

    # ---

    def resolve(self, base_url: str) -> None:
        """resolve a link to the given base URL"""
        self.href = urllib.parse.urljoin(base_url, self.href)

# ---

class STACLinks(pydantic.RootModel[list[STACLink]]):

    root : list[STACLink]

    # ---

    def link_iterator(self) -> collections.abc.Iterator[STACLink]:
        """Produce iterator to iterate through links"""
        return iter(self.root)

    # ---

    def resolve(self, base_url: str) -> None:
        """resolve all links to the given base URL"""
        for link in self.link_iterator():
            link.resolve(base_url)

    # ---

    def append(self, link: STACLink) -> None:
        self.root.append(link)

    # ---

    def __len__(self) -> int:
        return len(self.root)

    # ---

    def __getitem__(self, idx: int) -> STACLink:
        return self.root[idx]

# ---

class STACCatalogBase(STACBaseModel):

    """
    https://github.com/radiantearth/stac-spec/blob/v1.0.0/
    catalog-spec/catalog-spec.md
    """

    id : str | None = pydantic.Field(..., alias="id", min_length=1)
    description : str = pydantic.Field(..., alias="description", min_length=1)
    stac_version : str = pydantic.Field(STAC_VERSION, pattern=SEMVER_REGEX)
    links : STACLinks
    stac_extensions : list[pydantic.AnyUrl] | None = []
    title : str | None = None
    type : str

    # ---

    class Config:

        use_enum_values : bool = True
        extra : str = "allow"

# ---

class STACCatalog(STACCatalogBase):

    type : typing.Literal["Catalog"]

# ---


class STACSpatialExtent(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#spatial-extent-object
    """

    bbox : list[list[float | int]]

# ---


class STACTimeInterval(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#temporal-extent-object
    """

    interval : list[list[str | None]]

# ---

class STACExtent(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#extent-object
    """

    spatial : STACSpatialExtent
    temporal : STACTimeInterval

# ---

class STACRange(STACBaseModel):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#stats-object
    """

    minimum : float | int | str
    maximum : float | int | str

# ---

class STACRelations(str, STACAutoValueEnum):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md#relation-types
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        best-practices.md#using-relation-types
    """

    self = enum.auto()
    root = enum.auto()
    parent = enum.auto()
    child = enum.auto()
    children = enum.auto()
    items = enum.auto()
    license = enum.auto()
    derived_from = enum.auto()
    collection = enum.auto()
    alternate = enum.auto()
    previous = enum.auto()
    prev = enum.auto()
    next = enum.auto()
    conformance = enum.auto()
    docs = enum.auto()
    tiles = enum.auto()
    search = enum.auto()
    preview = enum.auto()
    canonical = enum.auto()
    via = enum.auto()
    data = enum.auto()
    service_desc = "service-desc"
    service_doc = "service-doc"
    queryables = "http://www.opengis.net/def/rel/ogc/1.0/queryables"

# ---

class STACCollection(STACCatalogBase):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        collection-spec/collection-spec.md
    """

    # map.geo.admin has no type field
    type : typing.Literal["Collection"] | None = None # type:ignore

    assets : dict[str, STACAsset] | None = None
    license : str = pydantic.Field(..., alias="license", min_length=1)
    extent : STACExtent
    title : str | None = None
    keywords : list[str] | None = None
    providers : list[STACProvider] | None = None
    summaries : dict[str, STACRange | list[typing.Any] | dict[str, typing.Any]] | None = None

    # present in map.geo.admin STAC implementation
    created : UtcDatetime | None = None
    updated : UtcDatetime | None = None
    crs : list[str] | None = None

    # ---

    @pydantic.model_validator(mode="after")
    def required_links(self) -> typing.Self:
        links_rel : list[str] = []
        for link in self.links.root:
            links_rel.append(link.rel)

        required_rels = [STACRelations.root, STACRelations.self]

        for rel in required_rels:
            assert (
                rel in links_rel
            ), f"STAC API COLLECTIONS conform Collection pages must include a `{rel}` link."

        return self

# ---

class STACItemProperties(STACCommonMetadata):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        item-spec/item-spec.md#properties-object
    """

    # https://data.geo.admin.ch/api/stac/static/spec/v0.9/api.html#tag/Data/operation/getFeature
    created : UtcDatetime | None = None
    datetime : UtcDatetime | None = None
    start_datetime : UtcDatetime | None = None
    end_datetime : UtcDatetime | None = None
    updated : UtcDatetime | None = None

    # ---

    class Config:

        extra: str = "allow"

# ---

class STACItem(
    geojson.GeoJSONFeature[
        geojson.GeoJSONGeometry,
        dict[str, typing.Any] | pydantic.BaseModel
    ], 
    STACBaseModel
):

    """
        https://github.com/radiantearth/stac-spec/blob/v1.0.0/
        item-spec/item-spec.md
    """

    id : str | None = pydantic.Field(default=None, alias="id", min_length=1)
    stac_version : str = pydantic.Field(STAC_VERSION, pattern=SEMVER_REGEX)
    properties : STACItemProperties
    assets : dict[str, STACAsset]
    links : STACLinks
    stac_extensions : list[pydantic.AnyUrl] = []
    collection : str | None = None

    # ---

    # TODO: check if needed, now from GeoJSONFeature
    # @pydantic.model_validator(mode="before")
    # @typing.override
    # @classmethod
    # def validate_bbox(cls, values: dict[str, typing.Any]) -> dict[str, typing.Any]:
    #     if isinstance(values, dict):
    #         if values.get("geometry") and values.get("bbox") is None:
    #             raise ValueError("bbox is required if geometry is not null")
    #     return values

    # ---

    # https://github.com/developmentseed/geojson-pydantic/issues/147
    @pydantic.model_serializer(mode="wrap")
    def _serialize(self, handler : typing.Any):
        data = handler(self)
        for field in self.__geojson_exclude_if_none__:
            if field in data and data[field] is None:
                del data[field]
        return data

    # ---

    @pydantic.model_validator(mode="after")
    def required_links(self) -> typing.Self:
        links_rel : list[str] = []
        for link in self.links.root:
            links_rel.append(link.rel)

        required_rels = [
            STACRelations.root,
            STACRelations.self,
            STACRelations.collection
        ]

        for rel in required_rels:
            assert (
                rel in links_rel
            ), f"STAC API FEATURE conform Item pages must include a `{rel}` link."

        return self

# ---

class STACItemCollection(
    geojson.GeoJSONFeatureCollection[
        geojson.GeoJSONFeature[
            geojson.GeoJSONGeometry,
            dict[str, typing.Any] | pydantic.BaseModel
        ]
    ],
    STACBaseModel
):

    """
        This is a less strict implementation of ItemCollection.
        It only implements the FeatureCollection Specs
        not enforcing required links as specified in STAC-API-FEATURES specs.
        Use `stac_pydantic.api.ItemCollection` to enforce link relationships and extra fields.
    """

    features : collections.abc.Sequence[STACItem] # type: ignore
    links : STACLinks | None = None
    numberMatched : int | None = None
    numberReturned : int | None = None

    # ---

    @pydantic.model_validator(mode="after")
    def required_links(self) -> typing.Self:
        if self.links:
            links_rel = [link.rel for link in self.links.root]
            if STACRelations.self in links_rel:
                self_href = [link for link in self.links.root if link.rel == "self"][0]
                item_collection_type = urllib.parse.urlparse(self_href.href).path.split("/")[-1]

                if item_collection_type == "items":
                    required_links = [
                        STACRelations.root,
                        STACRelations.self,
                        STACRelations.collection,
                    ]
                    for link in required_links:
                        assert (
                            link in links_rel
                        ), f"STAC API FEATURES conform Items pages must include a `{link}` link."

                if item_collection_type == "search":
                    required_links = [STACRelations.root]
                    for link in required_links:
                        assert (
                            link in links_rel
                        ), f"STAC API FEATURES conform Items pages must include a `{link}` link."

        return self
# ---

class STACCollections(STACBaseModel):

    """
        https://github.com/radiantearth/stac-api-spec/tree/v1.0.0/
        ogcapi-features#endpoints
        https://github.com/radiantearth/stac-api-spec/tree/v1.0.0/
        ogcapi-features#collections-collections
    """

    links: STACLinks
    collections: list[STACCollection]
    numberMatched: int | None = None
    numberReturned: int | None = None

    # ---

    @pydantic.model_validator(mode="after")
    def required_links(self) -> typing.Self:
        links_rel : list[str] = []
        for link in self.links.root:
            links_rel.append(link.rel)

        required_rels = [STACRelations.root, STACRelations.self]

        for rel in required_rels:
            assert (
                rel in links_rel
            ), f"STAC API COLLECTIONS conform Collections pages must include a `{rel}` link."

        return self

# ---

@functools.lru_cache(maxsize=128)
def _fetch_and_cache_schema(url: str) -> typing.Any:
    """Fetch the remote JSON schema, if not already cached."""
    req = requests.get(url)
    return req.json()

# ---

def validate_extensions(
    stac_obj: STACItem | STACCollection | STACCatalog | dict[str, typing.Any],
    reraise_exception: bool = False,
) -> bool:
    """
        Fetch the remote JSON schema, if not already cached, and validate the STAC
        object against that schema.
    """
    assert requests is not None, "requests must be installed to validate extensions"
    assert jsonschema is not None, "jsonschema must be installed to validate extensions"

    if isinstance(stac_obj, dict):
        stac_dict = stac_obj
    else:
        stac_dict = stac_obj.model_dump(mode="json")
    try:
        if stac_dict["stac_extensions"]:
            for ext in stac_dict["stac_extensions"]:
                schema = _fetch_and_cache_schema(ext)
                jsonschema.validate(instance=stac_dict, schema=schema)
    except Exception:
        if reraise_exception:
            raise
        return False
    return True

# ---

class LandingPage(STACCatalog):

    """
        https://github.com/radiantearth/stac-api-spec/tree/v1.0.0/core
        https://github.com/radiantearth/stac-api-spec/tree/v1.0.0/
        ogcapi-features#landing-page-
        https://github.com/radiantearth/stac-api-spec/tree/v1.0.0/
        item-search#link-relations
    """

    conformsTo: list[str] = [
        "https://api.stacspec.org/v1.0.0/core",
        "http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/core",
    ]
    links: STACLinks

    # ---

    @pydantic.model_validator(mode="after")
    def required_links(self) -> "LandingPage":
        links_rel : list[str] = []
        for link in self.links.root:
            links_rel.append(link.rel)
        required_core_rels = [
            STACRelations.root,
            STACRelations.self,
            STACRelations.service_desc
        ]
        for rel in required_core_rels:
            if rel not in links_rel:
                raise RuntimeError(
                    f"STAC API conform Landing pages must include a `{rel}` link."
                )
        if (
            f"https://api.stacspec.org/v{STAC_API_VERSION}/collections"
            in self.conformsTo
        ):
            required_collections_rels = [STACRelations.data]
            for rel in required_collections_rels:
                assert (
                    rel in links_rel
                ), f"STAC API COLLECTION conform Landing pages must include a `{rel}` link."

        if (
            f"https://api.stacspec.org/v{STAC_API_VERSION}/item-search"
            in self.conformsTo
        ):
            required_feature_rels = [STACRelations.search]
            for rel in required_feature_rels:
                if rel not in links_rel:
                    raise RuntimeError(
                        f"STAC API ITEM SEARCH conform Landing pages must include a `{rel}` link."
                    )

        return self

# ---

def fetch_source_stac_collections(
    data_source : DataSource,
    datasets_names : list[str] | None = None,
) -> list[STACCollection]:
    """ Fetch collections from a STAC data source. """
    collections : list[STACCollection] = []
    if data_source.type != DataSourceType.stac:
        return collections
    fetch_url : str | None = data_source.url
    print(f"-> Fetching STAC catalog: {data_source.name}")
    for _ in range(MAX_LINK_CHECK):
        if fetch_url is None:
            break
        print(f' -> Fetching: {fetch_url}')
        response = requests.get(fetch_url)
        data : typing.Any = response.json()
        if not isinstance(data, dict):
            break
        data = typing.cast(dict[str, typing.Any], data)
        stac_collections = STACCollections(**data)
        for stac_collection in stac_collections.collections:
            if datasets_names is None or stac_collection.id in datasets_names:
                collections.append(stac_collection)
        fetch_url = None
        for stac_link in stac_collections.links.link_iterator():
            if stac_link.rel == "next":
                fetch_url = stac_link.href
    print("... done.")
    return collections

# ---

def fetch_stac_feature_collection(
    items_url : str,
    bounding_box : geometry.BoundingBox | None = None,
    io_lock : bool = False,
    io_lock_timeout : float = 60
) -> list[STACItem]:
    """ Fetch a STAC Collection's items. """
    params: dict[str, typing.Any] = {}
    if bounding_box is not None:
        params['bbox'] = ','.join([str(value) for value in bounding_box.to_list()])
    # TODO handle time interval properly
    time_start : str = ".."
    time_now : str = datetime.datetime.now(datetime.timezone.utc).isoformat()
    time_now = time_now.split('.')[0] + "Z"
    time_interval = time_start + "/" + time_now
    params['datetime'] = time_interval
    feature_items : list[STACItem] = []
    fetch_url : str | None = items_url
    data_io_lock_name : str = "stac:fetch"
    data_io_lock : redis.lock.Lock | None = None
    if io_lock:
        print(f"---> creating io lock: {data_io_lock_name}")
        data_io_lock = get_lock(
            name=data_io_lock_name,
            timeout=io_lock_timeout
        )
        acquired: bool = data_io_lock.acquire()
        if not acquired:
            raise RuntimeError(f"Cannot acquire redis lock: {data_io_lock_name}")
    for _ in range(MAX_LINK_CHECK):
        if fetch_url is None:
            break
        response = requests.get(
            url=items_url,
            params=params
        )
        try:
            data = response.json()
            feature_collection = STACItemCollection(**data)
            assert feature_collection.type == "FeatureCollection"
        except Exception as e:
            rich.print(f"ERROR: while fetching STAC feature: {items_url}")
            rich.print(response)
            rich.print(str(e))
            rich.print(traceback.format_exc())
            if io_lock and data_io_lock is not None:
                try:
                    data_io_lock.release()
                except Exception as _:
                    pass
                print(f"... io lock released: {data_io_lock_name}")
            raise RuntimeError(str(e))
        feature_items = feature_items + list(feature_collection.features)
        fetch_url = None
        if feature_collection.links is not None:
            for link in feature_collection.links.link_iterator():
                if link.rel == STACRelations.next:
                    fetch_url = link.href
    if io_lock and data_io_lock is not None:
        try:
            data_io_lock.release()
        except Exception as _:
            pass
        print(f"... io lock released: {data_io_lock_name}")
    return feature_items

# ---
