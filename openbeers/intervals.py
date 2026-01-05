#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import datetime

import sqlmodel

from openbeers.models.interval import Interval
from openbeers import database

# ---

def create_interval(
    begin : datetime.datetime | None,
    end : datetime.datetime | None,
) -> int:
    """ 
        Create an interval corresponding to the begin and end values, insert
        it in the database and return its id. If a similar interval exists 
        in the database, its index is returned instead.
    """
    with sqlmodel.Session(database.engine) as session:
        interval = Interval(
            begin=begin,
            end=end
        )
        session.add(interval)
        session.commit()
        session.refresh(interval)
        if interval.id is None:
            raise RuntimeError("Cannot add interval to database")
        return interval.id

# ---

def create_interval_from_list(
    interval_list : list[list[str | None]]
) -> int:
    """ Create an interval in the database based on a STAC temporal list. """
    begin : datetime.datetime | None = None
    end : datetime.datetime | None = None
    if len(interval_list) < 1:
        raise RuntimeError("Empty temporal list")
    if len(interval_list[0]) > 0:
        if interval_list[0][0] is not None:
            begin = datetime.datetime.fromisoformat(
                interval_list[0][0]
            )
    if len(interval_list[0]) > 1:
        if interval_list[0][1] is not None:
            end = datetime.datetime.fromisoformat(
                interval_list[0][1]
            )
    return create_interval(
        begin=begin,
        end=end
    )

# ---
