"""Map points (311 requests) to Inside Airbnb neighbourhood polygons.

The 233 polygons are small, so every Spark worker loads them into a Shapely STRtree and
looks up points in vectorised batches (mapInPandas). This avoids a heavy spatial library
while still running in parallel over millions of rows.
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
    """Index a GeoJSON FeatureCollection with 'neighbourhood' / 'neighbourhood_group' props."""
    features = geojson["features"]
    return NeighbourhoodIndex(
        tree=STRtree([shape(f["geometry"]) for f in features]),
        names=np.array([f["properties"]["neighbourhood"] for f in features], dtype=object),
        boroughs=np.array([f["properties"]["neighbourhood_group"] for f in features], dtype=object),
    )


def lookup(
    index: NeighbourhoodIndex, lons: np.ndarray, lats: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Neighbourhood and borough for each point; None where a point is in no polygon."""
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
    geojson_text = Path(geojson_path).read_text(encoding="utf-8")
    schema = StructType(
        [
            *df.schema.fields,
            StructField("neighbourhood", StringType()),
            StructField("nbhd_borough", StringType()),
        ]
    )

    def _map(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
        index = build_index(json.loads(geojson_text))  # built once per task, not per row
        for pdf in batches:
            pdf["neighbourhood"], pdf["nbhd_borough"] = lookup(index, pdf[lon_col], pdf[lat_col])
            yield pdf

    return df.mapInPandas(_map, schema=schema)
