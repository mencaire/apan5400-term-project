"""Transform stage (Spark): gold tables and the four 0-100 score parts.

Architecture: data/curated -> data/gold (Parquet), called by notebook 02_transform_spark.
Scores are percentile ranks within a room type (100 = best in NYC on that part);
neighbourhoods with fewer than config.MIN_PRICED_LISTINGS priced listings get no score.
The app combines the parts with the user's weights at request time. Livability is 311
complaints per km² of land (not per listing): see notebook 05_evidence.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from pyspark.sql import DataFrame


# TODO(Minqi Peng, package C): implement complaints_monthly; see the docstring.
def complaints_monthly(complaints: DataFrame) -> DataFrame:
    """Gold complaint_monthly: n_complaints per neighbourhood, borough, month, complaint_group.

    Feeds PostgreSQL (complaint_monthly) and the monthly series in MongoDB.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package C): implement neighbourhood_stats; see the docstring.
def neighbourhood_stats(
    listings: DataFrame, open_share: DataFrame, complaints: DataFrame, areas: DataFrame
) -> DataFrame:
    """One row per neighbourhood and room type with the raw inputs to each score.

    Columns: neighbourhood, borough, room_type, n_listings, n_priced, median_price,
    avg_open_share, avg_review_score, n_listings_all, registered_share, n_complaints,
    area_km2, complaints_per_km2. `areas` comes from nycstay.areas.neighbourhood_areas.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package C): implement add_scores; see the docstring.
def add_scores(stats: DataFrame) -> DataFrame:
    """Add score_cost, score_availability, score_reviews, score_livability (0-100, higher = better).

    Cost: lower median_price is better. Availability: higher avg_open_share. Reviews: higher
    avg_review_score. Livability: lower complaints_per_km2.
    """
    raise NotImplementedError
