"""MongoDB: the main serving store.

Two collections, each shaped so one app page = one query:
  neighbourhoods  223 docs (one per neighbourhood with listings): scores per room type,
                  monthly complaint series, registration share
  listings        ~30K docs: listing facts, amenities, 5 most recent reviews
Collections are rebuilt in a staging collection and swapped in with a rename, so the app
never sees a half-loaded collection.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from itertools import islice

import numpy as np
import pandas as pd
from pymongo import ASCENDING, IndexModel, MongoClient
from pymongo.database import Database

from nycstay.config import COMPLAINT_GROUPS, get_settings

NEIGHBOURHOOD_INDEXES = [
    IndexModel([("borough", ASCENDING)]),
    IndexModel([("room_types.room_type", ASCENDING)]),
]
LISTING_INDEXES = [
    IndexModel([("neighbourhood", ASCENDING), ("room_type", ASCENDING), ("price", ASCENDING)]),
    IndexModel([("minimum_nights", ASCENDING)]),
]
SCORE_PARTS = ("cost", "availability", "reviews", "livability")


def get_db(uri: str | None = None, name: str | None = None) -> Database:
    settings = get_settings()
    client = MongoClient(uri or settings.mongo_uri, serverSelectionTimeoutMS=5000)
    return client[name or settings.mongo_db]


def slugify(text: str) -> str:
    """'Bedford-Stuyvesant' -> 'bedford-stuyvesant'; used as the neighbourhood _id."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def to_bson_safe(value):
    """Make Spark/pandas values storable: date -> datetime, NaN -> None, recurse into containers."""
    if isinstance(value, dict):
        return {k: to_bson_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [to_bson_safe(v) for v in value]
    if isinstance(value, np.ndarray):  # pandas reads Parquet arrays as ndarrays
        return [to_bson_safe(v) for v in value.tolist()]
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, float) and math.isnan(value):
        return None
    if hasattr(value, "item"):  # numpy scalar
        return to_bson_safe(value.item())
    return value


def neighbourhood_documents(scores: pd.DataFrame, monthly: pd.DataFrame) -> list[dict]:
    """Assemble one document per neighbourhood from the gold tables.

    scores:  one row per neighbourhood x room_type (output of transform.scores.add_scores)
    monthly: one row per neighbourhood x month x complaint_group
    """
    series = (
        monthly.pivot_table(
            index=["neighbourhood", "month"], columns="complaint_group",
            values="n_complaints", aggfunc="sum", fill_value=0,
        )
        .reindex(columns=list(COMPLAINT_GROUPS), fill_value=0)
        .reset_index()
        .sort_values(["neighbourhood", "month"])
    )  # fmt: skip
    docs = []
    for name, rows in scores.groupby("neighbourhood", sort=True):
        first = rows.iloc[0]
        room_types = [
            {
                "room_type": r.room_type,
                "n_listings": r.n_listings,
                "n_priced": r.n_priced,
                "median_price": r.median_price,
                "avg_open_share": r.avg_open_share,
                "avg_review_score": r.avg_review_score,
                "scores": {part: getattr(r, f"score_{part}") for part in SCORE_PARTS},
            }
            for r in rows.itertuples()
        ]
        months = series[series["neighbourhood"] == name].drop(columns="neighbourhood")
        docs.append(
            to_bson_safe(
                {
                    "_id": slugify(name),
                    "name": name,
                    "borough": first.borough,
                    "n_listings": first.n_listings_all,
                    "registered_share": first.registered_share,
                    "area_km2": first.area_km2,
                    "complaints_per_km2": first.complaints_per_km2,
                    "room_types": room_types,
                    "complaints_monthly": months.to_dict("records"),
                }
            )
        )
    return docs


def _batches(items: Iterable[dict], size: int) -> Iterator[list[dict]]:
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch


def replace_collection(
    db: Database,
    name: str,
    docs: Iterable[dict],
    indexes: list[IndexModel],
    batch_size: int = 5_000,
) -> int:
    """Load docs into <name>_staging, build indexes, then atomically rename over <name>."""
    staging = db[f"{name}_staging"]
    staging.drop()
    count = 0
    for batch in _batches((to_bson_safe(d) for d in docs), batch_size):
        staging.insert_many(batch, ordered=False)
        count += len(batch)
    if indexes:
        staging.create_indexes(indexes)
    staging.rename(name, dropTarget=True)
    return count
