"""Exploratory analysis of the gold layer: does the livability measure mean what we think?

The gold tables are small (one row per neighbourhood and room type), so this module uses
pandas only and runs without Spark or Java. Notebook 05_evidence calls it; the tests in
tests/test_analysis.py are the spec.
"""

from __future__ import annotations

import pandas as pd

from nycstay import config

# Columns that are the same on every room-type row of a neighbourhood in the gold table.
_NEIGHBOURHOOD_COLUMNS = [
    "neighbourhood",
    "borough",
    "n_listings_all",
    "n_complaints",
    "area_km2",
    "complaints_per_km2",
]


def livability_table(scores: pd.DataFrame) -> pd.DataFrame:
    """One row per neighbourhood: listings, complaints, and two ways to normalise them.

    Columns: neighbourhood, borough, n_listings_all, n_complaints, complaints_per_100
    (per 100 Airbnb listings, the dropped alternative, for comparison), area_km2,
    complaints_per_km2 (the measure the gold layer scores).
    """
    table = (
        scores[_NEIGHBOURHOOD_COLUMNS]
        .drop_duplicates(subset="neighbourhood")
        .reset_index(drop=True)
    )
    # A neighbourhood without listings has no per-listing rate (NaN, not a division error).
    listings = table["n_listings_all"].where(table["n_listings_all"] > 0)
    table["complaints_per_100"] = table["n_complaints"] / listings * 100
    return table[
        [
            "neighbourhood",
            "borough",
            "n_listings_all",
            "n_complaints",
            "complaints_per_100",
            "area_km2",
            "complaints_per_km2",
        ]
    ]


def rank_correlation(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation (Pearson on ranks), rounded to 2 places."""
    return round(float(a.rank().corr(b.rank())), 2)


def price_vs_livability(
    scores: pd.DataFrame, livability: pd.DataFrame, room_type: str = "Entire home/apt"
) -> pd.DataFrame:
    """Median price and complaint density per neighbourhood for one room type.

    Keep neighbourhoods with at least config.MIN_PRICED_LISTINGS priced listings. Flag
    "affordable" (median price at or below the median across neighbourhoods) and "quiet"
    (complaints_per_km2 in the lowest config.QUIET_QUANTILE). Sort by complaints_per_km2.
    """
    kept = scores.loc[
        (scores["room_type"] == room_type) & (scores["n_priced"] >= config.MIN_PRICED_LISTINGS),
        ["neighbourhood", "borough", "n_priced", "median_price"],
    ]
    rows = kept.merge(
        livability[["neighbourhood", "complaints_per_km2"]], on="neighbourhood", how="left"
    )
    # Both cutoffs come from the neighbourhoods kept for this room type.
    price_cutoff = rows["median_price"].median()
    quiet_cutoff = rows["complaints_per_km2"].quantile(config.QUIET_QUANTILE)
    rows["affordable"] = rows["median_price"] <= price_cutoff
    rows["quiet"] = rows["complaints_per_km2"] <= quiet_cutoff
    return rows.sort_values("complaints_per_km2").reset_index(drop=True)
