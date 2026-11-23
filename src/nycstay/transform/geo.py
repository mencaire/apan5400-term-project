"""Transform stage (Spark): map 311 points to Inside Airbnb neighbourhood polygons.

Architecture: the spatial join inside notebook 02 (7.5M points -> 233 polygons). Each Spark
task loads the polygons into a Shapely STRtree once and looks up points in vectorised
batches (mapInPandas), so no heavy spatial library is needed.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from pyspark.sql import DataFrame
from pyspark.sql.types import StringType, StructField, StructType
from shapely.geometry import shape
from shapely.strtree import STRtree


@dataclass
class NeighbourhoodIndex:
    """Spatial index over neighbourhood polygons."""

    tree: STRtree
    names: np.ndarray
    boroughs: np.ndarray


def build_index(geojson: dict) -> NeighbourhoodIndex:
    """Index a FeatureCollection with 'neighbourhood' / 'neighbourhood_group' properties."""
    features = [f for f in geojson["features"] if f.get("geometry")]
    props = [f["properties"] for f in features]
    return NeighbourhoodIndex(
        tree=STRtree([shape(f["geometry"]) for f in features]),
        names=np.array([p["neighbourhood"] for p in props], dtype=object),
        boroughs=np.array([p["neighbourhood_group"] for p in props], dtype=object),
    )


def lookup(
    index: NeighbourhoodIndex, lons: np.ndarray, lats: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Neighbourhood and borough for each point; None where a point is in no polygon.

    A point must lie inside a polygon ("within"); one exactly on a shared border, or with
    missing coordinates, gets None.
    """
    points = shapely.points(np.asarray(lons, dtype=float), np.asarray(lats, dtype=float))
    point_idx, poly_idx = index.tree.query(points, predicate="within")
    names = np.full(len(points), None, dtype=object)
    boroughs = np.full(len(points), None, dtype=object)
    names[point_idx] = index.names[poly_idx]
    boroughs[point_idx] = index.boroughs[poly_idx]
    return names, boroughs


def assign_neighbourhood(
    df: DataFrame, geojson_path: Path, lon_col: str = "longitude", lat_col: str = "latitude"
) -> DataFrame:
    """Add 'neighbourhood' and 'nbhd_borough' columns to a Spark DataFrame of points."""
    geojson_text = Path(geojson_path).read_text(encoding="utf-8")  # shipped to every task
    schema = StructType(
        [
            *df.schema.fields,
            StructField("neighbourhood", StringType()),
            StructField("nbhd_borough", StringType()),
        ]
    )

    def _map(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
        index = build_index(json.loads(geojson_text))  # once per task, not per row
        for pdf in batches:
            lons = pd.to_numeric(pdf[lon_col], errors="coerce").to_numpy(dtype=float)
            lats = pd.to_numeric(pdf[lat_col], errors="coerce").to_numpy(dtype=float)
            pdf["neighbourhood"], pdf["nbhd_borough"] = lookup(index, lons, lats)
            yield pdf

    return df.mapInPandas(_map, schema=schema)
