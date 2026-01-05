#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#
#
# Adapted from citysim_db_linker -> @author: Roberto
#

# ---

def get_glazing_ratio(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        value of the glazing ratio.

    '''
    if year < 2000:
      return 0.25
    elif year >= 2000:
      return 0.35
    else:
      raise ValueError('Year is in the wrong format')

# ---

def get_glazing_g_value(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        glazing G value.

    '''
    if year < 2000:
      return 0.47
    elif year >= 2000:
      return 0.49
    else:
      raise ValueError('Year is in the wrong format')

# ---

def get_glazing_u_value(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        glazing U value.

    '''
    if year < 2000:
      return 2.3
    elif year >= 2000:
      return 1.7
    else:
      raise ValueError('Year is in the wrong format')

# ---

def get_roof_u_value(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        roof U value.

    '''
    if year < 1945:
      return 0.7
    elif 1945 < year <= 1960:
      return 0.7
    elif 1960 < year <= 1970:
      return 0.65
    elif 1970 < year <= 1980:
      return 0.60
    elif 1980 < year <= 1990:
      return 0.43
    elif 1990 < year <= 2000:
      return 0.31
    elif 2000 < year <= 2010:
      return 0.25
    elif year > 2010:
      return 0.22
    else:
      raise ValueError('Year is in the wrong format')

# ---

def get_floor_u_value(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        floor U value.

    '''
    if year < 1945:
      return 1.6
    elif 1945 < year <= 1960:
      return 1.5
    elif 1960 < year <= 1970:
      return 1.3
    elif 1970 < year <= 1980:
      return 1.1
    elif 1980 < year <= 1990:
      return 0.68
    elif 1990 < year <= 2000:
      return 0.49
    elif 2000 < year <= 2010:
      return 0.35
    elif year > 2010:
      return 0.25
    else:
      raise ValueError('Year is in the wrong format')

# ---

def get_ventilation_rate(year : int) -> float:
    '''

    Parameters
    ----------
    year : int
        year of construction.

    Returns
    -------
    float
        value of the ventilation rate.

    '''
    if year <= 1945:
      return 0.7
    elif 1945 < year <= 1960:
      return 0.6
    elif 1960 < year <= 1970:
      return 0.55
    elif 1970 < year <= 1980:
      return 0.5
    elif 1980 < year <= 1990:
      return 0.4
    elif 1990 < year <= 2000:
      return 0.35
    elif 2000 < year <= 2010:
      return 0.3
    elif year > 2010:
      return 0.3
    else:
      raise ValueError(f'Year is in the wrong format: {year}')

# ---
