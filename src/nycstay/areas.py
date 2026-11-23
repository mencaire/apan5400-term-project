"""Land area of each neighbourhood polygon, in km².

Livability is scored as 311 complaints per km², so the gold layer (Spark, notebook 02) and
the evidence notebook (pandas, notebook 05) both need the areas. Use only Shapely and
pandas here, so the app and the notebooks can import it without Spark.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

import math

import pandas as pd

# Degrees -> km near NYC (equirectangular projection at 40.7° N). Area error is well under
# 1% across the city, which is plenty for comparing neighbourhoods.
KM_PER_DEG_LAT = 110.57
KM_PER_DEG_LON = 111.32 * math.cos(math.radians(40.7))


# TODO(Minqi Peng, package C): implement neighbourhood_areas; see the docstring.
def neighbourhood_areas(geojson: dict) -> pd.Series:
    """Land area in km² per neighbourhood name; features with the same name are summed.

    Returns a Series named "area_km2" indexed by "neighbourhood".
    """
    raise NotImplementedError
