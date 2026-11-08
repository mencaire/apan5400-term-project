"""Clean Inside Airbnb listings, calendar, and reviews for one snapshot."""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from nycstay.config import PRICE_MAX, PRICE_MIN, airbnb_snapshot_dir

# Listing columns we keep. Host names, URLs, and free-text host bios are dropped (PII).
LISTING_COLUMNS = [
    "id", "name", "host_id", "host_is_superhost", "neighbourhood_cleansed",
    "neighbourhood_group_cleansed", "latitude", "longitude", "property_type", "room_type",
    "accommodates", "bedrooms", "beds", "amenities", "price", "minimum_nights",
    "maximum_nights", "availability_365", "number_of_reviews", "estimated_occupancy_l365d",
    "review_scores_rating", "license", "instant_bookable",
]  # fmt: skip

INT_COLUMNS = ["accommodates", "minimum_nights", "maximum_nights", "availability_365",
               "number_of_reviews", "estimated_occupancy_l365d"]  # fmt: skip
DOUBLE_COLUMNS = ["latitude", "longitude", "bedrooms", "beds", "review_scores_rating"]


def _read(spark: SparkSession, snapshot: str, file_name: str) -> DataFrame:
    """Read one gzipped CSV; multiLine handles descriptions and reviews with line breaks."""
    path = str(airbnb_snapshot_dir(snapshot) / file_name)
    return spark.read.csv(path, header=True, multiLine=True, escape='"')


def parse_price(col: str | Column) -> Column:
    """'$1,234.00' -> 1234.0 (null when empty)."""
    column = F.col(col) if isinstance(col, str) else col
    return F.regexp_replace(column, r"[$,]", "").cast("double")


def clean_listings(spark: SparkSession, snapshot: str) -> DataFrame:
    """Typed listings with price flags, parsed amenities, hashed host id, and snapshot date."""
    df = _read(spark, snapshot, "listings.csv.gz").select(*LISTING_COLUMNS)
    for col in INT_COLUMNS:
        df = df.withColumn(col, F.col(col).cast("int"))
    for col in DOUBLE_COLUMNS:
        df = df.withColumn(col, F.col(col).cast("double"))
    return (
        df.withColumnRenamed("neighbourhood_cleansed", "neighbourhood")
        .withColumnRenamed("neighbourhood_group_cleansed", "borough")
        .withColumn("price", parse_price("price"))
        .withColumn("price_valid", F.col("price").between(PRICE_MIN, PRICE_MAX))
        .withColumn("amenities", F.from_json("amenities", "array<string>"))
        .withColumn("host_is_superhost", F.col("host_is_superhost") == "t")
        .withColumn("instant_bookable", F.col("instant_bookable") == "t")
        .withColumn("host_key", F.sha2(F.col("host_id"), 256))  # pseudonymous host id
        .withColumn(
            "is_registered", F.coalesce(F.col("license").rlike("^OSE-STRREG"), F.lit(False))
        )
        .withColumn("snapshot_date", F.lit(snapshot).cast("date"))
        .drop("host_id")
    )


def availability(spark: SparkSession, snapshot: str) -> DataFrame:
    """Share of the next 365 calendar nights that are open, per listing."""
    calendar = _read(spark, snapshot, "calendar.csv.gz")
    return calendar.groupBy(F.col("listing_id").alias("id")).agg(
        F.avg((F.col("available") == "t").cast("double")).alias("open_share_365"),
        F.count("*").alias("calendar_days"),
    )


def recent_reviews(spark: SparkSession, snapshot: str, n: int = 5) -> DataFrame:
    """The n most recent reviews per listing, without reviewer names or ids (PII)."""
    reviews = _read(spark, snapshot, "reviews.csv.gz").withColumn("date", F.to_date("date"))
    newest_first = Window.partitionBy("listing_id").orderBy(
        F.col("date").desc(), F.col("id").desc()
    )
    return (
        reviews.withColumn("rank", F.row_number().over(newest_first))
        .where(F.col("rank") <= n)
        .groupBy(F.col("listing_id").alias("id"))
        .agg(
            F.sort_array(F.collect_list(F.struct("date", "comments")), asc=False).alias(
                "recent_reviews"
            )
        )
    )
