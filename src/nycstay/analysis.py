"""Exploratory analysis of the gold layer: does the livability measure mean what we think?

The gold tables are small (one row per neighbourhood and room type), so this module uses
pandas only and runs without Spark or Java. Notebook 05_evidence calls it.
"""

from __future__ import annotations

import pandas as pd

from nycstay.config import MIN_PRICED_LISTINGS, QUIET_QUANTILE


def livability_table(scores: pd.DataFrame) -> pd.DataFrame:
    """One row per neighbourhood: listings, complaints, and both ways to normalise them.

    complaints_per_km2 is the measure the gold layer scores. complaints_per_100 (per 100
    Airbnb listings) was the original plan; it is rebuilt here only to show why it was
    dropped.
    """
    cols = ["neighbourhood", "borough", "n_listings_all", "n_complaints", "area_km2",
            "complaints_per_km2"]  # fmt: skip
    table = scores[cols].drop_duplicates("neighbourhood").reset_index(drop=True)
    table.insert(4, "complaints_per_100", table["n_complaints"] * 100 / table["n_listings_all"])
    return table


def rank_correlation(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation (Pearson on ranks), rounded to 2 places."""
    return round(float(a.rank().corr(b.rank())), 2)


def price_vs_livability(
    scores: pd.DataFrame, livability: pd.DataFrame, room_type: str = "Entire home/apt"
) -> pd.DataFrame:
    """Median price and complaint density per neighbourhood for one room type.

    Keeps neighbourhoods with enough priced listings to score, and flags those priced at or
    below the citywide median ("affordable") and in the quietest quarter by complaints per
    km² ("quiet").
    """
    rows = scores[(scores["room_type"] == room_type) & (scores["n_priced"] >= MIN_PRICED_LISTINGS)]
    table = rows[["neighbourhood", "borough", "n_priced", "median_price"]].merge(
        livability[["neighbourhood", "complaints_per_100", "complaints_per_km2"]],
        on="neighbourhood",
    )
    table["affordable"] = table["median_price"] <= table["median_price"].median()
    table["quiet"] = table["complaints_per_km2"] <= table["complaints_per_km2"].quantile(
        QUIET_QUANTILE
    )
    return table.sort_values("complaints_per_km2").reset_index(drop=True)
