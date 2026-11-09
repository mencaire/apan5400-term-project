"""Load stage: MongoDB, the main serving store.

Architecture: data/gold (Parquet) -> MongoDB, called by notebook 03_load_databases; the
API reads from here. Two collections, each shaped so one app page = one query
(full field list in docs/architecture.md):
  neighbourhoods  one doc per neighbourhood with listings: borough, area_km2,
                  complaints_per_km2, registered_share, room_types[] with median price
                  and scores{cost, availability, reviews, livability}, and
                  complaints_monthly[] (24 months x 5 groups)
  listings        one doc per listing: listing facts, amenities[], recent_reviews[]
                  (5 newest), open_share_365, is_registered, snapshot_date
Collections are rebuilt in a staging collection and swapped in with a rename, so the app
never sees a half-loaded collection.

Skeleton: get_db and the index plan are kept; the rest is interfaces only.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd
from pymongo import ASCENDING, IndexModel, MongoClient
from pymongo.database import Database

from nycstay.config import get_settings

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
    """Database handle from .env settings (MONGO_* variables)."""
    settings = get_settings()
    client = MongoClient(uri or settings.mongo_uri, serverSelectionTimeoutMS=5000)
    return client[name or settings.mongo_db]


def slugify(text: str) -> str:
    """'Bedford-Stuyvesant' -> 'bedford-stuyvesant'; used as the neighbourhood _id."""
    raise NotImplementedError


def to_bson_safe(value):
    """Make Spark/pandas values storable: date -> datetime, NaN -> None, numpy -> Python,
    recursing into dicts, lists and arrays."""
    raise NotImplementedError


def neighbourhood_documents(scores: pd.DataFrame, monthly: pd.DataFrame) -> list[dict]:
    """One document per neighbourhood from the gold tables.

    scores:  one row per neighbourhood x room_type (gold neighbourhood_scores)
    monthly: one row per neighbourhood x month x complaint_group (gold complaint_monthly)
    """
    raise NotImplementedError


def replace_collection(
    db: Database,
    name: str,
    docs: Iterable[dict],
    indexes: list[IndexModel],
    batch_size: int = 5_000,
) -> int:
    """Load docs into <name>_staging in batches, build indexes, then rename over <name>.

    Returns the number of documents loaded.
    """
    raise NotImplementedError
