"""Transform stage (Spark): map 311 points to Inside Airbnb neighbourhood polygons.

Architecture: the spatial join inside notebook 02 (7.5M points -> 233 polygons). Planned
approach: each Spark worker loads the polygons into a Shapely STRtree and looks up points
in vectorised batches (mapInPandas), so no heavy spatial library is needed.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyspark.sql import DataFrame
from shapely.strtree import STRtree


@dataclass
class NeighbourhoodIndex:
    """Spatial index over neighbourhood polygons."""

    tree: STRtree
    names: np.ndarray
    boroughs: np.ndarray


# TODO(Minqi Peng, package B): implement build_index; see the docstring.
def build_index(geojson: dict) -> NeighbourhoodIndex:
    """Index a FeatureCollection with 'neighbourhood' / 'neighbourhood_group' properties."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement lookup; see the docstring.
def lookup(
    index: NeighbourhoodIndex, lons: np.ndarray, lats: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Neighbourhood and borough for each point; None where a point is in no polygon."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement assign_neighbourhood; see the docstring.
def assign_neighbourhood(
    df: DataFrame, geojson_path: Path, lon_col: str = "longitude", lat_col: str = "latitude"
) -> DataFrame:
    """Add 'neighbourhood' and 'nbhd_borough' columns to a Spark DataFrame of points."""
    raise NotImplementedError
