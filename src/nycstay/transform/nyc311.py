"""Transform stage (Spark): clean NYC 311 requests and group complaint types.

Architecture: data/raw/nyc_311 (16 GB CSV) -> data/curated/nyc311 (Parquet, by month).
Keep KEEP_COLUMNS, type them, filter to config.WINDOW_START..WINDOW_END and NYC_BBOX,
de-duplicate, and add complaint_group + month. Called by notebook 02_transform_spark.
"""

from __future__ import annotations

from datetime import date

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from nycstay import config
from nycstay.extract.nyc311 import KEEP_COLUMNS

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


def classify_complaint(complaint_type: str | None) -> str:
    """Pure-Python group for one complaint type (same rules as complaint_group_col)."""
    value = (complaint_type or "").strip().lower()
    if value.startswith(NOISE_PREFIX):
        return "noise"
    for group, types in GROUP_TYPES.items():
        if value in types:
            return group
    return "other"


def complaint_group_col(col: str = "complaint_type") -> Column:
    """Spark column with the livability group; same rules as classify_complaint()."""
    value = F.lower(F.trim(F.coalesce(F.col(col), F.lit(""))))
    expr = F.when(value.startswith(NOISE_PREFIX), "noise")
    for group, types in GROUP_TYPES.items():
        expr = expr.when(value.isin(*sorted(types)), group)
    return expr.otherwise("other")


def read_export(spark: SparkSession, path: str) -> DataFrame:
    """Read the bulk export as strings and rename KEEP_COLUMNS headers to API field names.

    No schema inference (it would scan 16 GB twice) and multiLine off, so Spark can split
    the file across cores; typing happens in clean_requests().
    """
    raw = spark.read.csv(str(path), header=True, multiLine=False, escape='"')
    return raw.select([F.col(f"`{header}`").alias(api) for api, header in KEEP_COLUMNS])


def clean_requests(df: DataFrame, start: date, end: date) -> DataFrame:
    """Typed, de-duplicated requests inside [start, end] with coordinates in NYC_BBOX.

    Output adds created_at, closed_at (timestamps), complaint_group and month.
    Both window days are included, as in extract.nyc311.window_where.
    """
    bbox = config.NYC_BBOX
    typed = df.withColumns(
        {
            "created_at": F.to_timestamp("created_date", EXPORT_TIME_FORMAT),
            "closed_at": F.to_timestamp("closed_date", EXPORT_TIME_FORMAT),
            "latitude": F.col("latitude").cast("double"),
            "longitude": F.col("longitude").cast("double"),
        }
    ).drop("created_date", "closed_date")
    kept = typed.where(
        F.to_date("created_at").between(F.lit(start), F.lit(end))
        & F.col("longitude").between(bbox["min_lon"], bbox["max_lon"])
        & F.col("latitude").between(bbox["min_lat"], bbox["max_lat"])
    )
    return (
        kept.dropDuplicates(["unique_key"])
        .withColumn("complaint_group", complaint_group_col())
        .withColumn("month", F.trunc("created_at", "month"))
    )
