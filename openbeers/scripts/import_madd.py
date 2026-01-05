#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import typing
import xml.etree.ElementTree as ET

import geopandas
import sqlmodel
import rich
import requests
from requests.models import Response
from pandas.core.series import Series

from openbeers import database
from openbeers.models.attribute import Attribute
from openbeers.models.attribute_type import AttributeType
from openbeers.models.layer import Layer
from openbeers.models.object import Object

# ---

# pyright: strict
# pyright: reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false

# ---

def get_egid_list_from_response(response_xml: bytes | typing.Any):
    """
        from the response of the madd request gets the egid and the
        coordinates of the RegBL (reference -> swiss grid).
    """
    root = ET.fromstring(response_xml)
    ns = {'eCH-0206': 'http://www.ech.ch/xmlns/eCH-0206/2'}
    egid_list: list[str] = []
    coord_list: list[tuple[str, str]] = []
    for building_item in root.findall('.//eCH-0206:buildingItem', ns):
        egid: str | None = None
        egid_element = building_item.find('.//eCH-0206:EGID', ns)
        if egid_element is not None:
            egid = egid_element.text
        east: str | None = None
        east_element = building_item.find('.//eCH-0206:east', ns)
        if east_element is not None:
            east = east_element.text
        north: str | None = None
        north_element =building_item.find('.//eCH-0206:north', ns)
        if north_element is not None:
            north = north_element.text
        if egid is not None and east is not None and north is not None:
            egid_list.append(egid)
            coord_list.append((east, north))
    return egid_list, coord_list

# ---

# Takes the geometry of the MO as argument and the corresponding egrid
def get_egid_list_from_egrids(egrids : list[str]):
    url = 'https://madd.bfs.admin.ch/eCH-0206'
    headers: dict[str, str] = {'Content-Type': 'text/xml'}
    egid_list: list[str] = []
    coord_list: list[tuple[str, str]] = []
    for egrid in egrids:
        rich.print('egrid', egrid)
        madd_request_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
        <eCH-0206:maddRequest 
                xmlns:eCH-0058="http://www.ech.ch/xmlns/eCH-0058/5" 
                xmlns:eCH-0206="http://www.ech.ch/xmlns/eCH-0206/2" 
                xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" 
                xsi:schemaLocation="http://www.ech.ch/xmlns/eCH-0206/2 eCH-0206-2-0.xsd">
            <eCH-0206:requestHeader>
                <eCH-0206:messageId>1710276222297</eCH-0206:messageId>
                <eCH-0206:businessReferenceId>1710276222297</eCH-0206:businessReferenceId>
                <eCH-0206:requestingApplication>
                    <eCH-0058:manufacturer>FSO</eCH-0058:manufacturer>
                    <eCH-0058:product>MADDAssist</eCH-0058:product>
                    <eCH-0058:productVersion>1.0.0</eCH-0058:productVersion>
                </eCH-0206:requestingApplication>
                <eCH-0206:requestDate>2024-03-12T21:43:42</eCH-0206:requestDate>
            </eCH-0206:requestHeader>
            <eCH-0206:requestContext>building</eCH-0206:requestContext>
            <eCH-0206:requestQuery>
                <eCH-0206:condition>
                        <eCH-0206:attributePath>
/eCH-0206:maddResponse/eCH-0206:buildingList/eCH-0206:buildingItem/eCH-0206:realestateIdentificationList/eCH-0206:realestateIdentificationItem/eCH-0206:EGRID
                        </eCH-0206:attributePath>
                        <eCH-0206:operator>equalTo</eCH-0206:operator>
                        <eCH-0206:attributeValue>{egrid}</eCH-0206:attributeValue>
                    </eCH-0206:condition>
            </eCH-0206:requestQuery>
        </eCH-0206:maddRequest>
        '''
        response: Response = requests.post(url, headers=headers, data=madd_request_xml)
        if response.status_code == 200:
            egids, coords = get_egid_list_from_response(response.content)
            if len(egids) > 1:
                for egid, coord in zip(egids, coords):
                    rich.print('egid, coord', egid, coord)
                    # if geom.contains(Point(coord)):
                    #     egid_list.append(egid)
                    #     coord_list.append(coord)
                    #     break
            else:
                if len(egids):
                    egid_list.append(egids[0])
                    coord_list.append(coords[0])
                    print('egid, coord', egids[0], coords[0])
                else:
                    print(f'No EGIDs found for EGRID {egrid}')
        else:
            print(f'MADD Request failed for EGRID {egrid} with status code {response.status_code}')
    return egid_list, coord_list

# ---

def get_EGID(
    geo_pack_path : str,
    layer_ :  int | str | None
) -> Series[typing.Any] | geopandas.GeoDataFrame:
    """
        Takes a geo_pack & layer to add an egid column for each building.
    """
    geo_pack: geopandas.GeoDataFrame = geopandas.read_file(geo_pack_path, layer=layer_)
    if 'RegBL_EGID' in geo_pack.columns:
        column: Series[typing.Any] = geo_pack['RegBL_EGID']
        return column
    else:
        # egrid_full_list: Series[typing.Any]
        # if 'EGRIS_EGRID_2' in geo_pack.columns:
        #     print("Column exists")
        #     list_EGRID = geo_pack['EGRIS_EGRID']
        #     list_EGRID2 = geo_pack['EGRIS_EGRID_2']
        #     egrid_full_list = list_EGRID.fillna(list_EGRID2)
        # else:
        #     egrid_full_list = geo_pack['EGRIS_EGRID']
        egid_list = []
        for _, row in geo_pack.iterrows():
            egrid = row['EGRIS_EGRID']
            #geom = row['geometry']
            #egids, _ = get_egid_list_from_egrids([egrid], geom)
            egids, _ = get_egid_list_from_egrids([egrid])
            egid_list.append(egids[0] if egids else None)
        geo_pack['RegBL_EGID'] = egid_list
        return geo_pack

# ---

def import_madd() -> None:
    with sqlmodel.Session(database.engine) as session:
        layer = session.exec(
            sqlmodel.select(Layer)
            .where(Layer.name == "land_register:land_plots")
        ).first()
        if layer is None:
            raise RuntimeError
        land_plot_objects_ids = session.exec(
            sqlmodel.select(Object.id)
            .where(Object.layer_id == layer.id)
        ).all()
        egrid_attr_type_id = session.exec(
            sqlmodel.select(AttributeType.id)
            .where(AttributeType.name == "egris_egrid")
        ).first()
        if egrid_attr_type_id is None:
            raise RuntimeError
        egrids : list[str] = [
            egrid
            for egrid in session.exec(
                sqlmodel.select(Attribute.value_string)
                .where(sqlmodel.col(Attribute.object_id).in_(land_plot_objects_ids))
                .where(Attribute.attribute_type_id == egrid_attr_type_id)
            ).all()
            if egrid is not None
        ]
        rich.print("egrids to process:")
        rich.print(egrids)
        _ = get_egid_list_from_egrids(egrids)

# ---
