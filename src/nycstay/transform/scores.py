"""Transform stage (Spark): gold tables and the four 0-100 score parts.

Architecture: data/curated -> data/gold (Parquet), called by notebook 02_transform_spark.
Scores are percentile ranks within a room type (100 = best in NYC on that part);
neighbourhoods with fewer than config.MIN_PRICED_LISTINGS priced listings get no score.
The app combines the parts with the user's weights at request time. Livability is 311
complaints per km² of land (not per listing): see notebook 05_evidence.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

from nycstay import config


def complaints_monthly(complaints: DataFrame) -> DataFrame:
    """Gold complaint_monthly: n_complaints per neighbourhood, borough, month, complaint_group.

    Feeds PostgreSQL (complaint_monthly) and the monthly series in MongoDB.
    Requests outside every neighbourhood polygon are left out; months with no complaints
    in a group have no row (the loaders fill in zeros).
    """
    return (
        complaints.where(F.col("neighbourhood").isNotNull())
        .groupBy(
            "neighbourhood", F.col("nbhd_borough").alias("borough"), "month", "complaint_group"
        )
        .agg(F.count("*").cast("int").alias("n_complaints"))
    )


def neighbourhood_stats(
    listings: DataFrame, open_share: DataFrame, complaints: DataFrame, areas: DataFrame
) -> DataFrame:
    """One row per neighbourhood and room type with the raw inputs to each score.

    Columns: neighbourhood, borough, room_type, n_listings, n_priced, median_price,
    avg_open_share, avg_review_score, n_listings_all, registered_share, n_complaints,
    area_km2, complaints_per_km2. `areas` comes from nycstay.areas.neighbourhood_areas.

    median_price uses priced listings only (price_valid). n_listings_all, registered_share
    and the complaint columns describe the whole neighbourhood, so they repeat on each of
    its room-type rows. Dividing complaints by land area, not by the number of listings,
    keeps areas with few listings from looking noisy (notebook 05_evidence).
    """
    per_room = (
        listings.join(open_share.select("id", "open_share_365"), "id", "left")
        .groupBy("neighbourhood", "borough", "room_type")
        .agg(
            F.count("*").cast("int").alias("n_listings"),
            F.count(F.when(F.col("price_valid"), True)).cast("int").alias("n_priced"),
            F.percentile_approx(F.when(F.col("price_valid"), F.col("price")), 0.5).alias(
                "median_price"
            ),
            F.avg("open_share_365").alias("avg_open_share"),
            F.avg("review_scores_rating").alias("avg_review_score"),
        )
    )
    per_nbhd = listings.groupBy("neighbourhood").agg(
        F.count("*").cast("int").alias("n_listings_all"),
        F.avg(F.col("is_registered").cast("double")).alias("registered_share"),
    )
    complaint_totals = (
        complaints.where(F.col("neighbourhood").isNotNull())
        .groupBy("neighbourhood")
        .agg(F.count("*").cast("int").alias("n_complaints"))
    )
    return (
        per_room.join(per_nbhd, "neighbourhood", "left")
        .join(complaint_totals, "neighbourhood", "left")
        .join(areas.select("neighbourhood", "area_km2"), "neighbourhood", "left")
        .fillna({"n_complaints": 0})
        .withColumn("complaints_per_km2", F.col("n_complaints") / F.col("area_km2"))
    )


def _pct_rank(col: str, higher_is_better: bool) -> Column:
    """0-100 percentile rank within the room type; null when the row can't be scored.

    A row is scored when it has a value and at least MIN_PRICED_LISTINGS priced listings.
    Unscored rows get their own window partition, so they neither receive a score nor push
    down the ranks of the rows that have one. Ties share a rank.
    """
    usable = F.col(col).isNotNull() & (F.col("n_priced") >= config.MIN_PRICED_LISTINGS)
    window = Window.partitionBy("room_type", usable).orderBy(col)
    rank = F.percent_rank().over(window)
    score = rank if higher_is_better else 1 - rank
    return F.when(usable, F.round(score * 100).cast("int"))


def add_scores(stats: DataFrame) -> DataFrame:
    """Add score_cost, score_availability, score_reviews, score_livability (0-100, higher = better).

    Cost: lower median_price is better. Availability: higher avg_open_share. Reviews: higher
    avg_review_score. Livability: lower complaints_per_km2.
    """
    return stats.withColumns(
        {
            "score_cost": _pct_rank("median_price", higher_is_better=False),
            "score_availability": _pct_rank("avg_open_share", higher_is_better=True),
            "score_reviews": _pct_rank("avg_review_score", higher_is_better=True),
            "score_livability": _pct_rank("complaints_per_km2", higher_is_better=False),
        }
    )
