"""Exploratory analysis of the gold layer: does the livability measure mean what we think?

The gold tables are small (one row per neighbourhood and room type), so this module uses
pandas only and runs without Spark or Java. Notebook 05_evidence calls it.

Still to do (package F, Jinglin Zhu): the three functions below. Not needed for the Dec 4
slides (the deck quotes the per-km² finding as text and has no chart from here); due with
the Dec 14 submission. Leave time to run notebook 05 before `make submission`. The tests in
tests/test_analysis.py are the spec.
"""

from __future__ import annotations

import pandas as pd


# TODO(Jinglin Zhu, package F): implement livability_table; see the docstring.
# The gold table has one row per neighbourhood x room type (514 rows, 223 neighbourhoods);
# n_listings_all, n_complaints, area_km2 and complaints_per_km2 are the same on every row
# of a neighbourhood, so keep one row each. complaints_per_100 = n_complaints /
# n_listings_all * 100. Expect 223 rows.
def livability_table(scores: pd.DataFrame) -> pd.DataFrame:
    """One row per neighbourhood: listings, complaints, and two ways to normalise them.

    Columns: neighbourhood, borough, n_listings_all, n_complaints, complaints_per_100
    (per 100 Airbnb listings, the dropped alternative, for comparison), area_km2,
    complaints_per_km2 (the measure the gold layer scores).
    """
    raise NotImplementedError


# TODO(Jinglin Zhu, package F): implement rank_correlation; see the docstring.
# Rank both series with .rank(), then .corr() (Pearson on the ranks); no scipy needed.
def rank_correlation(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation (Pearson on ranks), rounded to 2 places."""
    raise NotImplementedError


# TODO(Jinglin Zhu, package F): implement price_vs_livability; see the docstring.
# Take the scores rows for room_type with n_priced >= config.MIN_PRICED_LISTINGS, join
# complaints_per_km2 from `livability` on neighbourhood, then compute both cutoffs on the
# rows you kept: affordable = median_price <= their median; quiet = complaints_per_km2 <=
# their config.QUIET_QUANTILE quantile. Import config here (from nycstay import config).
# Return neighbourhood, borough, n_priced, median_price, complaints_per_km2, affordable,
# quiet, so the notebook can count matches by borough.
def price_vs_livability(
    scores: pd.DataFrame, livability: pd.DataFrame, room_type: str = "Entire home/apt"
) -> pd.DataFrame:
    """Median price and complaint density per neighbourhood for one room type.

    Keep neighbourhoods with at least config.MIN_PRICED_LISTINGS priced listings. Flag
    "affordable" (median price at or below the median across neighbourhoods) and "quiet"
    (complaints_per_km2 in the lowest config.QUIET_QUANTILE). Sort by complaints_per_km2.
    """
    raise NotImplementedError
