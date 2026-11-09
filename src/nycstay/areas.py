"""Land area of each neighbourhood polygon, in km².

Livability is scored as 311 complaints per km², so the gold layer (Spark) and the
evidence notebook (pandas) both need the areas. This module uses only Shapely and pandas,
so the app and the notebooks can import it without Spark.
"""

from __future__ import annotations

import math

import pandas as pd
import shapely
from shapely.geometry import shape

# Degrees -> km near NYC (equirectangular projection at 40.7° N). Area error is well under
# 1% across the city, which is plenty for comparing neighbourhoods.
KM_PER_DEG_LAT = 110.57
KM_PER_DEG_LON = 111.32 * math.cos(math.radians(40.7))


def neighbourhood_areas(geojson: dict) -> pd.Series:
    """Land area in km² per neighbourhood name (features with the same name are summed)."""
    scale = [KM_PER_DEG_LON, KM_PER_DEG_LAT]
    areas: dict[str, float] = {}
    for feature in geojson["features"]:
        name = feature["properties"]["neighbourhood"]
        km = shapely.transform(shape(feature["geometry"]), lambda xy: xy * scale)
        areas[name] = areas.get(name, 0.0) + km.area
    return pd.Series(areas, name="area_km2").rename_axis("neighbourhood")
