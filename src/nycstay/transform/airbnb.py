"""Transform stage (Spark): clean Inside Airbnb listings, calendar and reviews.

Architecture: data/raw/inside_airbnb -> data/curated (Parquet). Called by notebook
02_transform_spark. This is Spark code: the API must never import it.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, SparkSession

# Listing columns we keep. Host names, URLs, and free-text host bios are dropped (PII).
LISTING_COLUMNS = [
    "id", "name", "host_id", "host_is_superhost", "neighbourhood_cleansed",
    "neighbourhood_group_cleansed", "latitude", "longitude", "property_type", "room_type",
    "accommodates", "bedrooms", "beds", "amenities", "price", "minimum_nights",
    "maximum_nights", "availability_365", "number_of_reviews", "estimated_occupancy_l365d",
    "review_scores_rating", "license", "instant_bookable",
]  # fmt: skip


# TODO(Minqi Peng, package B): implement parse_price; see the docstring.
def parse_price(col: str | Column) -> Column:
    """'$1,234.00' -> 1234.0 as a double column (null when empty)."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement clean_listings; see the docstring.
def clean_listings(spark: SparkSession, snapshot: str) -> DataFrame:
    """Typed listings for one snapshot (curated zone).

    Keep LISTING_COLUMNS; rename neighbourhood_cleansed -> neighbourhood and
    neighbourhood_group_cleansed -> borough; parse price and add price_valid
    (config.PRICE_MIN..PRICE_MAX); parse amenities to array<string>; replace host_id with
    host_key = sha2(host_id) (PII); add is_registered (license starts with "OSE-STRREG")
    and snapshot_date.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement availability; see the docstring.
def availability(spark: SparkSession, snapshot: str) -> DataFrame:
    """Per listing (column id): open_share_365 (share of available nights), calendar_days."""
    raise NotImplementedError


# TODO(Minqi Peng, package B): implement recent_reviews; see the docstring.
def recent_reviews(spark: SparkSession, snapshot: str, n: int = 5) -> DataFrame:
    """Per listing (column id): recent_reviews, the n newest {date, comments}.

    Never include reviewer names or ids (PII).
    """
    raise NotImplementedError
