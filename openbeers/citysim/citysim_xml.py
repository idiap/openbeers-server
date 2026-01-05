#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
# Some parts adapted from citysim_db_linker -> @author: Roberto

import csv
import dataclasses
import enum

from xml.etree.ElementTree import Element, SubElement, tostring, parse
from xml.dom.minidom import parseString

from openbeers.citysim import default_values, citysim_dictionaries
from openbeers.citysim.energy import PhotovoltaicType

# ---

# pyright: strict
# pyright: reportAny=false

# ---

@dataclasses.dataclass
class HorizonElement:

    phi : float
    theta : float

# ---

@dataclasses.dataclass
class CompositeLayer:

    name : str
    thickness : float
    conductivity : float
    cp : float
    density : float

# ---

@enum.unique
class CitySimSurfaceClass(enum.Enum):

    """ Enum linking building surface type to CitySim surface type. """

    floor = 33
    wall = 34
    roof = 35
    ground = 37

# ---

@dataclasses.dataclass
class CitySimSurface:

    boundary_vertices : list[list[float]]
    surface_class : CitySimSurfaceClass
    surface_type : int
    glazing_ratio : float | None = None
    glazing_u_value : float | None = None
    glazing_g_value : float | None = None
    openable_ratio : float | None = None
    shortwave_reflectance : float | None = None
    photovoltaic_type : PhotovoltaicType | None = None
    photovoltaic_ratio : float | None = None

# ---

def prettify(element : Element) -> str:
    """ Return a pretty-printed XML string for the Element. """
    raw_string : str = tostring(element, 'utf-8')
    re_parsed = parseString(raw_string)
    return re_parsed.toprettyxml(indent="  ")

# ---

def write_xml_file(
    root : Element,
    file_name : str
) -> None:
    """ Write the XML root to a file. """
    text = prettify(root)
    with open(file_name, "w") as f:
        _ = f.write(text)
    # Remove empty lines.
    filedata = ""
    with open(file_name, "r") as in_file:
        for line in in_file.readlines():
            if line.strip():  # if striped line is non empty
                filedata += line
    with open(file_name, "w") as outfile:
        _ = outfile.write(filedata)

# ---

def get_district_child_from_xml(
    xml_file : str,
    tag : str
) -> list[Element]:
    tree = parse(xml_file)
    root = tree.getroot()
    file_district = root.find('District')
    if not isinstance(file_district, Element):
        raise RuntimeError("Cannot find district in xml file")
    elements = file_district.findall(tag)
    return elements

# ---

def add_child_from_xml_to_district(
    district : Element,
    xml_file : str,
    tag : str
) -> None:
    """ Append district elements to XML file. """
    elements = get_district_child_from_xml(xml_file, tag)
    for element in elements:
        district.append(element)

# ---

def add_composites_from_xml(
    district : Element,
    xml_file : str,
) -> None:
    """ Add composite materials to XML. """
    add_child_from_xml_to_district(district, xml_file, 'Composite')

# ---

def add_far_fields_obstructions_from_xml(
    district : Element,
    xml_file : str,
) -> None:
    """ Add far field obstruction to XML. """
    add_child_from_xml_to_district(district, xml_file, 'FarFieldObstructions')

# ---

def add_profiles_from_xml(
    district : Element,
    xml_file : str,
) -> None:
    """ Add profiles to XML. """
    add_child_from_xml_to_district(district, xml_file, 'OccupancyDayProfile')
    add_child_from_xml_to_district(district, xml_file, 'OccupancyYearProfile')
    add_child_from_xml_to_district(district, xml_file, 'DHWDayProfile')
    add_child_from_xml_to_district(district, xml_file, 'DHWYearProfile')

# ---

def add_root(name : str = "name") -> Element:
    """ Create XML root. """
    citysim = Element("CitySim", attrib={"name" : name})
    return citysim

# ---

def add_simulation_days(
    citysim : Element,
    begin_month : int = 1,
    begin_day : int = 1,
    end_month : int = 12,
    end_day : int = 31
) -> Element:
    """ Add simulation period to XML. """
    dict_simulation = {
        "beginMonth": str(begin_month),
        "beginDay": str(begin_day),
        "endMonth": str(end_month),
        "endDay": str(end_day)
    }
    simulation = SubElement(
        citysim,
        "Simulation",
        dict_simulation
    )
    return simulation

# ---

def add_climate(
    citysim : Element,
    file_name : str
) -> Element:
    """ Add climate to XML. """
    dict_climate = {
        "location": file_name,
        "city": "Unknown"
    }
    climate = SubElement(
        citysim,
        "Climate",
        dict_climate
    )
    return climate

# ---

def add_district(
    citysim : Element
) -> Element:
    """ Add district to XML. """
    district = SubElement(citysim, "District")
    return district

# ---

def load_horizon_file(
    file_path : str
) -> list[HorizonElement]:
    horizon : list[HorizonElement] = []
    with open(file=file_path, newline='') as csv_file:
        csv_reader = csv.reader(csv_file, delimiter='\t')
        for row in csv_reader:
            horizon_element = HorizonElement(
                phi=float(row[0]),
                theta=float(row[1])
            )
            horizon.append(horizon_element)
    return horizon

# ---

def add_far_field_obstructions(
    district : Element,
    horizon_elements : list[HorizonElement]
) -> Element:
    """ Add far field obstruction to XML. """
    far_field_obstructions = SubElement(district, "FarFieldObstructions")
    for horizon_element in horizon_elements:
        dict_horizon = {
            "phi": str(horizon_element.phi),
            "theta": str(horizon_element.theta)
        }
        _ = SubElement(far_field_obstructions, "Point", dict_horizon)
    return far_field_obstructions

# ---

def add_composite(
    district : Element,
    composite_id : int,
    composite_name : str,
    composite_layers : list[CompositeLayer]
) -> Element:
    """ Add far composite to XML. """
    dict_composite = {
        "id": str(composite_id),
        "name": composite_name
    }
    composite = SubElement(
        district,
        "Composite",
        dict_composite
    )
    for composite_layer in composite_layers:
        dict_layer = {
            "Name": composite_layer.name,
            "Thickness": str(composite_layer.thickness),
            "Conductivity": str(composite_layer.conductivity),
            "Cp": str(composite_layer.cp),
            "Density": str(composite_layer.density)
        }
        _ = SubElement(composite, "Layer", dict_layer)
    return composite


# ---

# TODO which version is correct

def get_ventilation_rate(
    construction_year : int,
    renovation : bool = False,
    renovated_ventilation_rate : float = 0.35,
    perez_default : bool = False
) -> float:
    """ Get the ventilation rate. """
    if renovation:
        return renovated_ventilation_rate
    elif perez_default:
        return default_values.get_ventilation_rate(
            year=construction_year
        )
    else:
        construction_year_key : int = max(citysim_dictionaries.THRESHOLDS.keys())
        for year in citysim_dictionaries.THRESHOLDS.keys():
            if construction_year <= year:
                construction_year_key = year
        values: tuple[int, int, int, float, float, float, float] = \
            citysim_dictionaries.THRESHOLDS[construction_year_key]
        n_inf : float = values[3]
        return n_inf

# ---

# TODO renovated ventilation rate

def add_building_element(
    district : Element,
    building_id : str,
    building_key : str,
    construction_year : int,
    volume : float,
    simulate : bool = True,
    temperature_min : float = 21,
    temperature_max : float = 26,
    blinds_lambda : float = 0.017,
    blinds_irradiance_cutoff : float = 300,
    ventilation_rate : float | None = None,
) -> Element:
    """ Add a building to the district. """
    if ventilation_rate is None:
        ventilation_rate = get_ventilation_rate(
            construction_year=construction_year
        )
    dict_building = {
        "Name": building_key,
        "id": building_id,
        "key": building_key,
        "Ninf": str(ventilation_rate),
        "Vi": str(volume),
        "Tmin": str(temperature_min),
        "Tmax": str(temperature_max),
        "BlindsLambda": str(blinds_lambda),
        "BlindsIrradianceCutOff": str(blinds_irradiance_cutoff),
        "Simulate": str(simulate).lower()
    }
    building = SubElement(
        district,
        "Building",
        dict_building
    )
    return building

# ---

def add_heat_tank(
    building : Element,
    volume : float = 0.01, # 10 liters = no storage
    phi : float = 200,
    rho : float = 1000,
    cp : float = 4180,
    temperature_min : float = 20,
    temperature_max : float = 35,
    temperature_crit : float = 90
) -> Element:
    """ Add heat tank to building. """
    dict_tank = {
        "V": str(volume),
        "phi": str(phi),
        "rho": str(rho),
        "Cp": str(cp),
        "Tmin": str(temperature_min),
        "Tmax": str(temperature_max),
        "Tcritical": str(temperature_crit)
    }
    heat_tank = SubElement(building, "HeatTank", dict_tank)
    return heat_tank

# ---

def add_dhw_tank(
    building : Element,
    volume : float = 0.05, # 50 liters, should be adjusted per occupant
    phi : float = 2.5,
    rho : float = 1000,
    cp : float = 4180,
    temperature_min : float = 50,
    temperature_max : float = 70,
    temperature_crit : float = 90,
    temperature_inlet : float = 5
) -> Element:
    """ Add domestic hot water tank. """
    dict_tank = {
        "V": str(volume),
        "phi": str(phi),
        "rho": str(rho),
        "Cp": str(cp),
        "Tmin": str(temperature_min),
        "Tmax": str(temperature_max),
        "Tcritical": str(temperature_crit),
        "Tinlet": str(temperature_inlet)
    }
    dhw_tank = SubElement(building, "DHWTank", dict_tank)
    return dhw_tank

# ---

def add_cool_tank(
    building : Element,
    volume : float = 0.01, # 10 liters = no storage
    phi : float = 20,
    rho : float = 1000,
    cp : float = 4180,
    temperature_min : float = 5,
    temperature_max : float = 20
) -> Element:
    """ Add cool tank. """
    dict_tank = {
        "V": str(volume),
        "phi": str(phi),
        "rho": str(rho),
        "Cp": str(cp),
        "Tmin": str(temperature_min),
        "Tmax": str(temperature_max)
    }
    cool_tank = SubElement(building, "CoolTank", dict_tank)
    return cool_tank

# ---

def add_heat_source(
    building : Element,
    begin_day : int = 258,
    end_day : int = 135
) -> Element:
    """ 
        Start heating: 15 September
        End heating: 15 May
    """
    dict_heat_source = {
        "beginDay": str(begin_day),
        "endDay": str(end_day)
    }
    heat_source = SubElement(building, "HeatSource", dict_heat_source)
    return heat_source

# ---

def add_boiler(
    heat_source : Element,
    power_max : float = 10e6, # default "infinite" max power
    eta_th : float = 0.96
):
    """ Add boiler. """
    dict_boiler = {
        "name": "Boiler2",
        "Pmax": str(power_max),
        "eta_th": str(eta_th)
    }
    boiler = SubElement(heat_source, "Boiler", dict_boiler)
    return boiler

# ---

def add_heat_pump(
    heat_source : Element,
    power_max : float = 10e6, # default "infinite" max power
    technical_efficiency : float = 0.3,
    target_temperature : float = 55.0,
    temperature_source : str="ground",
    depth : float = 5.0,
    z1 : float = 10.0,
    thermal_diffusivity : float = 0.07
):
    """ Add boiler. """
    dict_heat_pump = {
        "name": "HeatPump2",
        "Pmax": str(power_max),
        "eta_tech": str(technical_efficiency),
        "Ttarget": str(target_temperature),
        "Tsource": str(temperature_source),
        "depth": str(depth),
        "z1": str(z1),
        "alpha": str(thermal_diffusivity)
    }
    heat_pump = SubElement(heat_source, "HeatPump", dict_heat_pump)
    return heat_pump

# ---

def add_zone(
    building : Element,
    net_volume : float,
    zone_id : int = 0,
    psi : float = 0.2,
    ground_floor : bool = True
) -> Element:
    """ Add thermal zone. """
    dict_zone = {
        "id": str(zone_id),
        "volume": str(net_volume),
        "Psi": str(psi),
        "groundFloor": str(ground_floor).lower()
    }
    zone = SubElement(building, "Zone", dict_zone)
    return zone

# ---

# def add_imposed_heat_demand(
#     building : Element,
#     values,
#     start_day : int = 1,
#     start_hour : int = 1,
#     end_day : int = 365,
#     end_hour : int = 24
# ) -> Element:
#     count = 0
#     demand_dict = {}
#     for i in range(start_day, end_day + 1):
#         if start_day == end_day:
#             daily_hours_range = range(start_hour, end_hour + 1)
#         elif i == start_day and start_day != end_day:
#             daily_hours_range = range(start_hour, 25)
#         elif i == end_day and start_day != end_day:
#             daily_hours_range = range(1, end_hour + 1)
#         else:
#             daily_hours_range = range(1, 25)
#         for j in daily_hours_range:
#             key = 'd{}h{}'.format(i, j)
#             value = values.loc[count]
#             demand_dict[key] = str(value)
#             count += 1
#     heat_demand = SubElement(building, "ImposedHeatDemand", demand_dict)
#     return heat_demand

# ---

def add_occupants(
    zone : Element,
    number_of_occupants : int = 5,
    building_type : int = 1,
    activity_type : int | None = None,
    dhw_type : int | None = 1,
    stochastic : bool = False
) -> Element:
    dict_occupants = {
        "n": str(number_of_occupants),
        "type": str(building_type),
        "stochastic": str(stochastic).lower(),
        "activityType":  str(activity_type),
    }
    if activity_type is not None:
        dict_occupants["activityType"] = str(activity_type)
    if dhw_type:
        dict_occupants["DHWType"] = str(dhw_type)
    occupants = SubElement(zone, "Occupants", dict_occupants)
    return occupants

# ---

def add_surfaces(
    zone : Element,
    surfaces : list[CitySimSurface],
    center_coordinates_2d : tuple[float, float],
    citysim_building_id : int
) -> None:
    for i, surface in enumerate(surfaces):
        if surface.surface_class == CitySimSurfaceClass.floor:
            dict_surface = {
                "id": str(i),
                "type": str(surface.surface_type)
            }
            surface_element = SubElement(
                zone,
                "Floor",
                dict_surface
            )
        elif surface.surface_class == CitySimSurfaceClass.wall:
            dict_surface = {
                "id": f"{citysim_building_id}-{i}",
                "type": str(surface.surface_type),
                "ShortWaveReflectance": str(surface.shortwave_reflectance),
                "GlazingRatio": str(surface.glazing_ratio),
                "GlazingUValue": str(surface.glazing_u_value),
                "GlazingGValue": str(surface.glazing_g_value),
                "OpenableRatio": str(surface.openable_ratio)
            }
            surface_element = SubElement(
                zone,
                "Wall",
                dict_surface
            )
        elif surface.surface_class == CitySimSurfaceClass.roof:
            dict_surface = {
                "id": str(i),
                "type": str(surface.surface_type),
                "ShortWaveReflectance": str(surface.shortwave_reflectance),
                "GlazingRatio": str(surface.glazing_ratio),
                "GlazingUValue": str(surface.glazing_u_value),
                "GlazingGValue": str(surface.glazing_g_value),
                "OpenableRatio": str(surface.openable_ratio)
            }
            surface_element = SubElement(
                zone,
                "Roof",
                dict_surface
            )
        else:
            raise ValueError("Invalid surface class.")
        center_x = center_coordinates_2d[0]
        center_y = center_coordinates_2d[1]
        for v_i, coordinates in enumerate(surface.boundary_vertices):
            point_name = "V{}".format(v_i)
            x = f"{(coordinates[0] - center_x):.3f}"
            y = f"{(coordinates[1] - center_y):.3f}"
            z = f"{coordinates[2]:.3f}"
            dict_point = {"x": x, "y": y, "z": z}
            _ = SubElement(surface_element, point_name, dict_point)
        if surface.photovoltaic_type is not None and surface.photovoltaic_ratio is not None:
            _ = SubElement(
                surface_element,
                "PV",
                attrib={
                    "pvRatio" : str(surface.photovoltaic_ratio),
                    #"id" : str(surface.photovoltaic_type.id),
                    "name" : str(surface.photovoltaic_type.name),
                    "Etampref" : str(surface.photovoltaic_type.Etampref),
                    #"type" : str(surface.photovoltaic_type.type),
                    #"brand" : str(surface.photovoltaic_type.brand),
                    #"model" : str(surface.photovoltaic_type.model),
                    #"Pmp" : str(surface.photovoltaic_type.Pmp),
                    "Vmp" : str(surface.photovoltaic_type.Vmp),
                    "muVoc" : str(surface.photovoltaic_type.muVoc),
                    "Tcnoct" : str(surface.photovoltaic_type.Tcnoct),
                    "Tref" : str(surface.photovoltaic_type.Tref),
                    #"Ac" : str(surface.photovoltaic_type.Ac),
                }
            )

# ---

def add_ground(
    ground_surface : Element,
    surfaces : list[CitySimSurface],
    center_coordinates_2d : tuple[float, float],
    composite_type : int,
    detailed_simulation : bool = False,
    ShortWaveReflectance : float = 0.3
) -> Element:
    for i, surface in enumerate(surfaces):
        dict_surface = {
            "id": str(i),
            "ShortWaveReflectance":str(ShortWaveReflectance),
            "type":str(composite_type),
            "detailedSimulation":str(detailed_simulation).lower()
        }
        surface_element = SubElement(ground_surface, "Ground", dict_surface)
        center_x = center_coordinates_2d[0]
        center_y = center_coordinates_2d[1]
        for v_i, coordinates in enumerate(surface.boundary_vertices):
            point_name = "V{}".format(v_i)
            x = f"{(coordinates[0] - center_x):.3f}"
            y = f"{(coordinates[1] - center_y):.3f}"
            z = f"{(coordinates[2]):.3f}"
            dict_point = {"x": x, "y": y, "z": z}
            _ = SubElement(surface_element, point_name, dict_point)
    return ground_surface

# ---
