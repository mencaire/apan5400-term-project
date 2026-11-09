"""Gold layer: neighbourhood statistics and the four 0-100 score parts.

Scores are percentile ranks within a room type, so 100 = best of NYC's neighbourhoods on
that part. The app combines them with the user's weights at request time.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

from nycstay.config import MIN_PRICED_LISTINGS


def complaints_monthly(complaints: DataFrame) -> DataFrame:
    """311 counts per neighbourhood, month, and complaint group (for PostgreSQL + charts)."""
    return (
        complaints.where(F.col("neighbourhood").isNotNull())
        .groupBy(
            "neighbourhood", F.col("nbhd_borough").alias("borough"), "month", "complaint_group"
        )
        .agg(F.count("*").alias("n_complaints"))
    )


def neighbourhood_stats(
    listings: DataFrame, open_share: DataFrame, complaints: DataFrame, areas: DataFrame
) -> DataFrame:
    """One row per neighbourhood and room type with the raw inputs to each score.

    `areas` has one row per neighbourhood with its land area (`neighbourhood`, `area_km2`,
    from `nycstay.areas.neighbourhood_areas`). Livability is complaints per km² of land:
    dividing by the number of Airbnb listings instead mostly measured how few listings an
    area has (notebook 05_evidence).
    """
    per_room = (
        listings.join(open_share, "id", "left")
        .groupBy("neighbourhood", "borough", "room_type")
        .agg(
            F.count("*").alias("n_listings"),
            F.sum(F.col("price_valid").cast("int")).alias("n_priced"),
            F.percentile_approx(F.when(F.col("price_valid"), F.col("price")), 0.5).alias(
                "median_price"
            ),
            F.avg("open_share_365").alias("avg_open_share"),
            F.avg("review_scores_rating").alias("avg_review_score"),
        )
    )
    per_nbhd = listings.groupBy("neighbourhood").agg(
        F.count("*").alias("n_listings_all"),
        F.avg(F.col("is_registered").cast("double")).alias("registered_share"),
    )
    complaint_totals = (
        complaints.where(F.col("neighbourhood").isNotNull())
        .groupBy("neighbourhood")
        .agg(F.count("*").alias("n_complaints"))
    )
    return (
        per_room.join(per_nbhd, "neighbourhood", "left")
        .join(complaint_totals, "neighbourhood", "left")
        .join(areas.select("neighbourhood", "area_km2"), "neighbourhood", "left")
        .fillna({"n_complaints": 0})
        .withColumn("complaints_per_km2", F.col("n_complaints") / F.col("area_km2"))
    )


def _pct_rank(col: str, higher_is_better: bool) -> Column:
    """0-100 percentile rank within room type; null input or too few listings -> null.

    Rows without a usable value get their own window partition, so they neither receive a
    score nor push down the ranks of the neighbourhoods that have one.
    """
    usable = F.col(col).isNotNull() & (F.col("n_priced") >= MIN_PRICED_LISTINGS)
    window = Window.partitionBy("room_type", usable).orderBy(col)
    rank = F.percent_rank().over(window)
    score = rank if higher_is_better else 1 - rank
    return F.when(usable, F.round(score * 100).cast("int"))


def add_scores(stats: DataFrame) -> DataFrame:
    """Add cost, availability, reviews, and livability score parts (0-100, higher = better)."""
    return (
        stats.withColumn("score_cost", _pct_rank("median_price", higher_is_better=False))
        .withColumn("score_availability", _pct_rank("avg_open_share", higher_is_better=True))
        .withColumn("score_reviews", _pct_rank("avg_review_score", higher_is_better=True))
        .withColumn("score_livability", _pct_rank("complaints_per_km2", higher_is_better=False))
    )
