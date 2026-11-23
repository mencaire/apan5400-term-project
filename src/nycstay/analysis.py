"""Exploratory analysis of the gold layer: does the livability measure mean what we think?

The gold tables are small (one row per neighbourhood and room type), so this module uses
pandas only and runs without Spark or Java. Notebook 05_evidence calls it.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

import pandas as pd


# TODO(Jinglin Zhu, package F): implement livability_table; see the docstring.
def livability_table(scores: pd.DataFrame) -> pd.DataFrame:
    """One row per neighbourhood: listings, complaints, and two ways to normalise them.

    Columns: neighbourhood, borough, n_listings_all, n_complaints, complaints_per_100
    (per 100 Airbnb listings, the dropped alternative, for comparison), area_km2,
    complaints_per_km2 (the measure the gold layer scores).
    """
    raise NotImplementedError


# TODO(Jinglin Zhu, package F): implement rank_correlation; see the docstring.
def rank_correlation(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation (Pearson on ranks), rounded to 2 places."""
    raise NotImplementedError


# TODO(Jinglin Zhu, package F): implement price_vs_livability; see the docstring.
def price_vs_livability(
    scores: pd.DataFrame, livability: pd.DataFrame, room_type: str = "Entire home/apt"
) -> pd.DataFrame:
    """Median price and complaint density per neighbourhood for one room type.

    Keep neighbourhoods with at least config.MIN_PRICED_LISTINGS priced listings. Flag
    "affordable" (median price at or below the median across neighbourhoods) and "quiet"
    (complaints_per_km2 in the lowest config.QUIET_QUANTILE). Sort by complaints_per_km2.
    """
    raise NotImplementedError
