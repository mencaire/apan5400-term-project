"""Load stage: MongoDB, the main serving store.

Architecture: data/gold (Parquet) -> MongoDB, called by notebook 03_load_databases; the
API reads from here. Two collections, each shaped so one app page = one query
(full field list in docs/architecture.md):
  neighbourhoods  one doc per neighbourhood with listings: borough, area_km2,
                  complaints_per_km2, registered_share, room_types[] with median price
                  and scores{cost, availability, reviews, livability},
                  complaints_monthly[] (24 months x 5 groups), and geometry (GeoJSON
                  polygon from neighbourhoods.geojson, for the map and $geoIntersects)
  listings        one doc per listing: listing facts, amenities[], recent_reviews[]
                  (5 newest), open_share_365, is_registered, snapshot_date
Collections are rebuilt in a staging collection and swapped in with a rename, so the app
never sees a half-loaded collection. The staging collection is created with a $jsonSchema
validator (json_schema below), so a malformed document fails the load, not the demo.

Skeleton: get_db and the index plan are kept; the rest is interfaces only.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd
from pymongo import ASCENDING, GEOSPHERE, IndexModel, MongoClient
from pymongo.database import Database

from nycstay.config import get_settings

NEIGHBOURHOOD_INDEXES = [
    IndexModel([("borough", ASCENDING)]),
    IndexModel([("room_types.room_type", ASCENDING)]),
    IndexModel([("geometry", GEOSPHERE)]),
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


# TODO(Haosheng Cao, package D): implement slugify; see the docstring.
def slugify(text: str) -> str:
    """'Bedford-Stuyvesant' -> 'bedford-stuyvesant'; used as the neighbourhood _id."""
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement to_bson_safe; see the docstring.
def to_bson_safe(value):
    """Make Spark/pandas values storable: date -> datetime, NaN -> None, numpy -> Python,
    recursing into dicts, lists and arrays."""
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement neighbourhood_documents; see the docstring.
def neighbourhood_documents(scores: pd.DataFrame, monthly: pd.DataFrame) -> list[dict]:
    """One document per neighbourhood from the gold tables.

    scores:  one row per neighbourhood x room_type (gold neighbourhood_scores)
    monthly: one row per neighbourhood x month x complaint_group (gold complaint_monthly)
    """
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement json_schema; see the docstring.
def json_schema(collection: str) -> dict:
    """$jsonSchema validator for "neighbourhoods" or "listings" (data quality: validity).

    Require the fields the API and the page rely on, with their BSON types, e.g. for
    neighbourhoods: _id string, name string, borough string, geometry object,
    room_types array; for listings: _id string, neighbourhood string, room_type string,
    price double or null. Ranges where they matter (scores 0-100, price >= 0).
    """
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement create_readonly_user; see the docstring.
def create_readonly_user(db: Database, user: str, password: str) -> None:
    """Create (or update) a MongoDB user with only the `read` role on this database.

    The API and the agent connect as this user (API_MONGO_USER / API_MONGO_PASSWORD in
    .env), so a bug or a prompt injection can't change data. Idempotent.
    """
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement replace_collection; see the docstring.
def replace_collection(
    db: Database,
    name: str,
    docs: Iterable[dict],
    indexes: list[IndexModel],
    batch_size: int = 5_000,
) -> int:
    """Load docs into <name>_staging (created with validator=json_schema(name)) in
    batches, build indexes, then rename over <name>.

    Returns the number of documents loaded.
    """
    raise NotImplementedError
