"""Transform stage (Spark): clean Inside Airbnb listings, calendar and reviews.

Architecture: data/raw/inside_airbnb -> data/curated (Parquet). Called by notebook
02_transform_spark. This is Spark code: the API must never import it.

Every raw file is read as strings (no schema inference) and typed here. multiLine is on
because listing descriptions and review comments contain line breaks; the files are gzipped,
so Spark reads each one in a single task either way.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from nycstay import config

# Listing columns we keep. Host names, URLs, and free-text host bios are dropped (PII).
LISTING_COLUMNS = [
    "id", "name", "host_id", "host_is_superhost", "neighbourhood_cleansed",
    "neighbourhood_group_cleansed", "latitude", "longitude", "property_type", "room_type",
    "accommodates", "bedrooms", "beds", "amenities", "price", "minimum_nights",
    "maximum_nights", "availability_365", "number_of_reviews", "estimated_occupancy_l365d",
    "review_scores_rating", "license", "instant_bookable",
]  # fmt: skip

LONG_COLUMNS = ["id"]
INT_COLUMNS = ["accommodates", "minimum_nights", "maximum_nights", "availability_365",
               "number_of_reviews", "estimated_occupancy_l365d"]  # fmt: skip
DOUBLE_COLUMNS = ["latitude", "longitude", "bedrooms", "beds", "review_scores_rating"]
BOOLEAN_COLUMNS = ["host_is_superhost", "instant_bookable"]  # "t" / "f" in the raw files

REGISTRATION_PREFIX = "OSE-STRREG"  # Local Law 18 registration numbers


def _read(spark: SparkSession, snapshot: str, file_name: str) -> DataFrame:
    path = str(config.airbnb_snapshot_dir(snapshot) / file_name)
    return spark.read.csv(path, header=True, multiLine=True, escape='"')


def parse_price(col: str | Column) -> Column:
    """'$1,234.00' -> 1234.0 as a double column (null when empty)."""
    column = F.col(col) if isinstance(col, str) else col
    cleaned = F.regexp_replace(F.trim(column), r"[$,]", "")
    return F.when(cleaned != "", cleaned).cast("double")


def _flag(col: str) -> Column:
    """'t' -> True, 'f' -> False, anything else -> null."""
    return F.when(F.col(col) == "t", True).when(F.col(col) == "f", False)


def clean_listings(spark: SparkSession, snapshot: str) -> DataFrame:
    """Typed listings for one snapshot (curated zone).

    Keep LISTING_COLUMNS; rename neighbourhood_cleansed -> neighbourhood and
    neighbourhood_group_cleansed -> borough; parse price and add price_valid
    (config.PRICE_MIN..PRICE_MAX); parse amenities to array<string>; replace host_id with
    host_key = sha2(host_id) (PII); add is_registered (license starts with "OSE-STRREG", any case)
    and snapshot_date.
    """
    df = _read(spark, snapshot, "listings.csv.gz").select(*LISTING_COLUMNS)
    typed = {c: F.col(c).cast("long") for c in LONG_COLUMNS}
    typed |= {c: F.col(c).cast("int") for c in INT_COLUMNS}
    typed |= {c: F.col(c).cast("double") for c in DOUBLE_COLUMNS}
    typed |= {c: _flag(c) for c in BOOLEAN_COLUMNS}
    price = parse_price("price")
    typed |= {
        "price": price,
        # False (not null) when there is no price, so filters and shares count it as unpriced.
        "price_valid": F.coalesce(price.between(config.PRICE_MIN, config.PRICE_MAX), F.lit(False)),
        "amenities": F.from_json("amenities", "array<string>"),
        "host_key": F.sha2(F.col("host_id"), 256),  # pseudonymous host id
        # Case-insensitive: 19 hosts in the 2026-09-14 snapshot typed "ose-strreg-…".
        "is_registered": F.coalesce(
            F.upper(F.trim(F.col("license"))).startswith(REGISTRATION_PREFIX), F.lit(False)
        ),
        "snapshot_date": F.lit(snapshot).cast("date"),
    }
    return (
        df.withColumns(typed)
        .drop("host_id")
        .withColumnsRenamed(
            {"neighbourhood_cleansed": "neighbourhood", "neighbourhood_group_cleansed": "borough"}
        )
    )


def availability(spark: SparkSession, snapshot: str) -> DataFrame:
    """Per listing (column id): open_share_365 (share of available nights), calendar_days."""
    calendar = _read(spark, snapshot, "calendar.csv.gz")
    return calendar.groupBy(F.col("listing_id").cast("long").alias("id")).agg(
        F.avg((F.col("available") == "t").cast("double")).alias("open_share_365"),
        F.count("*").cast("int").alias("calendar_days"),
    )


def recent_reviews(spark: SparkSession, snapshot: str, n: int = 5) -> DataFrame:
    """Per listing (column id): recent_reviews, the n newest {date, comments}.

    Never include reviewer names or ids (PII).
    """
    reviews = _read(spark, snapshot, "reviews.csv.gz").select(
        F.col("listing_id").cast("long").alias("listing_id"),
        F.col("id").cast("long").alias("review_id"),  # only used to break ties; dropped below
        F.to_date("date").alias("date"),
        "comments",
    )
    newest_first = Window.partitionBy("listing_id").orderBy(
        F.col("date").desc(), F.col("review_id").desc()
    )
    top = reviews.withColumn("rank", F.row_number().over(newest_first)).where(F.col("rank") <= n)
    # Sort by (rank) inside the array, then keep only date and comments.
    ordered = F.array_sort(F.collect_list(F.struct("rank", "date", "comments")))
    return top.groupBy(F.col("listing_id").alias("id")).agg(
        F.transform(ordered, lambda r: F.struct(r["date"].alias("date"),
                                                r["comments"].alias("comments")))
        .alias("recent_reviews")
    )  # fmt: skip
