"""Transform stage (Spark): clean NYC 311 requests and group complaint types.

Architecture: data/raw/nyc_311 (16 GB CSV) -> data/curated/nyc311 (Parquet, by month).
Keep KEEP_COLUMNS, type them, filter to config.WINDOW_START..WINDOW_END and NYC_BBOX,
de-duplicate, and add complaint_group + month. Called by notebook 02_transform_spark.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from datetime import date

from pyspark.sql import Column, DataFrame, SparkSession

EXPORT_TIME_FORMAT = "MM/dd/yyyy hh:mm:ss a"  # e.g. "11/04/2026 02:05:23 AM"

# Livability groups (config.COMPLAINT_GROUPS). Matching is case-insensitive on the
# complaint type: anything starting with "noise" is noise, anything unmatched is "other".
NOISE_PREFIX = "noise"
GROUP_TYPES: dict[str, frozenset[str]] = {
    "heat_hot_water": frozenset({"heat/hot water"}),
    "sanitation": frozenset(
        {
            "unsanitary condition",
            "dirty condition",
            "dirty conditions",
            "sanitation condition",
            "missed collection",
            "illegal dumping",
            "litter basket complaint",
        }
    ),
    "rodents_pests": frozenset({"rodent"}),
}


# TODO(Minqi Peng, package B): implement classify_complaint; see the docstring.
def classify_complaint(complaint_type: str | None) -> str:
    """Pure-Python group for one complaint type (same rules as complaint_group_col)."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement complaint_group_col; see the docstring.
def complaint_group_col(col: str = "complaint_type") -> Column:
    """Spark column with the livability group; same rules as classify_complaint()."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement read_export; see the docstring.
def read_export(spark: SparkSession, path: str) -> DataFrame:
    """Read the bulk export as strings and rename KEEP_COLUMNS headers to API field names."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement clean_requests; see the docstring.
def clean_requests(df: DataFrame, start: date, end: date) -> DataFrame:
    """Typed, de-duplicated requests inside [start, end] with coordinates in NYC_BBOX.

    Output adds created_at, closed_at (timestamps), complaint_group and month.
    """
    raise NotImplementedError
