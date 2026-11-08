"""Clean NYC 311 requests: keep 12 columns, type them, filter to the window, group complaints."""

from __future__ import annotations

from datetime import date

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from nycstay.config import NYC_BBOX
from nycstay.extract.nyc311 import KEEP_COLUMNS

EXPORT_TIME_FORMAT = "MM/dd/yyyy hh:mm:ss a"  # e.g. "11/04/2026 02:05:23 AM"

# Livability groups. Matching is case-insensitive on the complaint type.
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
    """Pure-Python version of complaint_group_col(), used in tests and quick checks."""
    value = (complaint_type or "").strip().lower()
    if value.startswith(NOISE_PREFIX):
        return "noise"
    for group, types in GROUP_TYPES.items():
        if value in types:
            return group
    return "other"


def complaint_group_col(col: str = "complaint_type") -> Column:
    """Spark column with the livability group; same rules as classify_complaint()."""
    value = F.lower(F.trim(F.col(col)))
    expr = F.when(value.startswith(NOISE_PREFIX), "noise")
    for group, types in GROUP_TYPES.items():
        expr = expr.when(value.isin(*sorted(types)), group)
    return expr.otherwise("other")


def read_export(spark: SparkSession, path: str) -> DataFrame:
    """Read the bulk export as strings and rename the kept columns to API field names.

    Everything is read as string (no schema inference), which is fast and safe on a 16 GB
    file; typing happens in clean_requests().
    """
    raw = spark.read.csv(path, header=True, multiLine=False, escape='"')
    return raw.select([F.col(f"`{header}`").alias(api) for api, header in KEEP_COLUMNS])


def clean_requests(df: DataFrame, start: date, end: date) -> DataFrame:
    """Typed, de-duplicated requests inside [start, end] with valid NYC coordinates."""
    typed = (
        df.withColumn("created_at", F.to_timestamp("created_date", EXPORT_TIME_FORMAT))
        .withColumn("closed_at", F.to_timestamp("closed_date", EXPORT_TIME_FORMAT))
        .withColumn("latitude", F.col("latitude").cast("double"))
        .withColumn("longitude", F.col("longitude").cast("double"))
        .drop("created_date", "closed_date")
    )
    in_window = typed.where(F.to_date("created_at").between(F.lit(start), F.lit(end)))
    in_nyc = in_window.where(
        F.col("longitude").between(NYC_BBOX["min_lon"], NYC_BBOX["max_lon"])
        & F.col("latitude").between(NYC_BBOX["min_lat"], NYC_BBOX["max_lat"])
    )
    return (
        in_nyc.dropDuplicates(["unique_key"])
        .withColumn("complaint_group", complaint_group_col())
        .withColumn("month", F.trunc("created_at", "month"))
    )
