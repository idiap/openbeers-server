#
# SPDX-FileCopyrightText: Copyright © <2024-2025> Idiap Research Institute <contact@idiap.ch>
#
# SPDX-FileContributor: David Geissbühler <david.geissbuhler@idiap.ch>
#
# SPDX-License-Identifier: Apache-2.0
#

import re

# ---

def name_regex_match(
    regular_expressions : list[str],
    name : str,
    match_length : bool = True
) -> bool:
    for regular_expression in regular_expressions:
        regex = re.compile(regular_expression)
        if regex.match(name):
            if match_length:
                if len(name) != len(regular_expression):
                    return False
            return True
    return False

# ---
