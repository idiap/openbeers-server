#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import dataclasses

# ---

@dataclasses.dataclass
class PhotovoltaicType:

    id : int
    name : str
    type : str
    brand : str
    model : str
    Etampref : float
    Pmp : int
    Vmp : float
    muVoc : float 
    Tcnoct : float
    Tref : float
    Ac : float

# ---

PHOTOVOLTAIC_YEAR_TYPE : dict[int, PhotovoltaicType] = {
    2025 : PhotovoltaicType(
        id=18,
        name="JA Solar Deep Blue JAM54D41-455/LB",
        type="TOPCON",
        brand="JA Solar",
        model="JAM54D41-455/LB",
        Etampref=0.227715418,
        Pmp=455,
        Vmp=33,
        muVoc=-0.1027,
        Tcnoct=45,
        Tref=25,
        Ac=1.998108
    ),
    2022 : PhotovoltaicType(
        id=17,
        name="Longi LR4-60HPB-375M",
        type="PERC",
        brand="Longi",
        model="LR4-60HPB-375M",
        Etampref=0.205852811,
        Pmp=375,
        Vmp=35.4,
        muVoc=-0.10971,
        Tcnoct=45,
        Tref=25,
        Ac=1.821690
    ),
    2017 : PhotovoltaicType(
        id= 16,
        name="JA Solar JAM6 60-270/SI",
        type="Mono-c-Si",
        brand="JA Solar",
        model="JAM6 60-270/SI",
        Etampref=0.16512247,
        Pmp=270,
        Vmp=31.33,
        muVoc=-0.126918,
        Tcnoct=45,
        Tref=25,
        Ac=1.635150
    )
}

# ---

def get_photovoltaic_year_type(
    year : int
) -> PhotovoltaicType:
    for pv_year, pv_type in PHOTOVOLTAIC_YEAR_TYPE.items():
        if year >= pv_year:
            return pv_type
    return PHOTOVOLTAIC_YEAR_TYPE[2020]

# ---
