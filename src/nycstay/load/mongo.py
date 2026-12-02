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
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from decimal import Decimal
from itertools import islice

import numpy as np
import pandas as pd
import shapely
from pymongo import ASCENDING, GEOSPHERE, IndexModel, MongoClient
from pymongo.database import Database
from pymongo.errors import BulkWriteError
from shapely.geometry import mapping, shape

from nycstay.config import COMPLAINT_GROUPS, get_settings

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
ROOM_TYPES = ("Entire home/apt", "Private room", "Shared room", "Hotel room")
BOROUGHS = ("Bronx", "Brooklyn", "Manhattan", "Queens", "Staten Island")

# Columns of gold neighbourhood_scores that describe one room type. The rest of the row
# (borough, area, complaints, registration) is the same on every room-type row of a
# neighbourhood and goes to the top of the document.
ROOM_TYPE_FIELDS = (
    "room_type",
    "n_listings",
    "n_priced",
    "median_price",
    "avg_open_share",
    "avg_review_score",
)


def get_db(uri: str | None = None, name: str | None = None) -> Database:
    """Database handle from .env settings (MONGO_* variables)."""
    settings = get_settings()
    client = MongoClient(uri or settings.mongo_uri, serverSelectionTimeoutMS=5000)
    return client[name or settings.mongo_db]


def slugify(text: str) -> str:
    """'Bedford-Stuyvesant' -> 'bedford-stuyvesant'; used as the neighbourhood _id.

    Accents are dropped ('Café' -> 'cafe'); every run of other characters (spaces,
    apostrophes, slashes) becomes one hyphen, with none at either end.
    """
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def to_bson_safe(value):
    """Make Spark/pandas values storable: date -> datetime, NaN -> None, numpy -> Python,
    recursing into dicts, lists and arrays."""
    if value is None or value is pd.NA or value is pd.NaT:  # NaT also passes isinstance(datetime)
        return None
    if isinstance(value, dict):
        return {str(k): to_bson_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return [to_bson_safe(v) for v in value]
    if isinstance(value, np.generic):  # np.int64, np.float64, np.bool_, np.datetime64, ...
        if isinstance(value, np.datetime64):
            return to_bson_safe(pd.Timestamp(value))
        return to_bson_safe(value.item())
    if isinstance(value, pd.Timestamp):  # before datetime: Timestamp is a datetime subclass
        return value.to_pydatetime()
    if isinstance(value, datetime):  # before date: datetime is a date subclass
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, Decimal):  # Spark decimals; BSON has no Python Decimal
        return None if value.is_nan() else float(value)
    if isinstance(value, float):
        return None if np.isnan(value) else value
    return value


def neighbourhood_geometries(geojson: dict) -> dict[str, dict]:
    """GeoJSON geometry per neighbourhood name, from Inside Airbnb's neighbourhoods.geojson.

    A neighbourhood drawn as several features is merged into one (Multi)Polygon, and
    invalid rings are repaired, because MongoDB's 2dsphere index rejects self-intersecting
    polygons. Features without a geometry are skipped.
    """
    parts: dict[str, list] = {}
    for feature in geojson["features"]:
        if not feature.get("geometry"):
            continue
        name = feature["properties"]["neighbourhood"]
        parts.setdefault(name, []).append(shapely.make_valid(shape(feature["geometry"])))
    out = {}
    for name, shapes in parts.items():
        merged = shapely.union_all(shapes)
        # make_valid can leave stray lines or points; keep only the polygon parts
        polygons = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "Polygon"]
        polygons += [
            p
            for g in getattr(merged, "geoms", [])
            if g.geom_type == "MultiPolygon"
            for p in g.geoms
        ]
        geom = polygons[0] if len(polygons) == 1 else shapely.MultiPolygon(polygons)
        out[name] = to_bson_safe(mapping(geom))
    return out


def _whole(value):
    """A 0-100 score as an int, or None. pandas reads an int column with nulls as float64
    (70 -> 70.0), so the scores would otherwise reach MongoDB as doubles."""
    return None if value is None or pd.isna(value) else int(value)


def neighbourhood_documents(
    scores: pd.DataFrame, monthly: pd.DataFrame, geometries: dict[str, dict] | None = None
) -> list[dict]:
    """One document per neighbourhood from the gold tables.

    scores:     one row per neighbourhood x room_type (gold neighbourhood_scores)
    monthly:    one row per neighbourhood x month x complaint_group (gold complaint_monthly)
    geometries: GeoJSON geometry per neighbourhood name (neighbourhood_geometries); the
                document gets no `geometry` field when it is None or lacks the name

    Only neighbourhoods in `scores` (those with listings) get a document. `n_listings` is
    the neighbourhood's total listings (gold n_listings_all), as the API's compliance view
    expects. Every document has the same months (all months in `monthly`, oldest first),
    and every month has all five complaint groups, with 0 where the gold table has no row.
    Missing values (no score when a room type has too few priced listings) become None.
    """
    unknown = set(monthly["complaint_group"]) - set(COMPLAINT_GROUPS)
    if unknown:
        raise ValueError(f"unknown complaint_group values in gold monthly: {sorted(unknown)}")

    # neighbourhood x month table with one column per complaint group, zeros filled in.
    months = sorted(pd.to_datetime(monthly["month"]).unique())
    series = (
        monthly.assign(month=pd.to_datetime(monthly["month"]))
        .pivot_table(
            index=["neighbourhood", "month"],
            columns="complaint_group",
            values="n_complaints",
            aggfunc="sum",
            fill_value=0,
        )
        .reindex(columns=list(COMPLAINT_GROUPS), fill_value=0)
    )
    with_complaints = set(series.index.get_level_values("neighbourhood"))
    geometries = geometries or {}

    docs = []
    for name, rows in scores.groupby("neighbourhood", sort=True):
        first = rows.iloc[0]
        doc = {
            "_id": slugify(name),
            "name": name,
            "borough": first["borough"],
            "n_listings": first["n_listings_all"],
            "registered_share": first["registered_share"],
            "area_km2": first["area_km2"],
            "complaints_per_km2": first["complaints_per_km2"],
        }
        if name in geometries:
            doc["geometry"] = geometries[name]
        doc["room_types"] = [
            {
                **{field: row[field] for field in ROOM_TYPE_FIELDS},
                "scores": {part: _whole(row[f"score_{part}"]) for part in SCORE_PARTS},
            }
            for _, row in rows.sort_values("room_type").iterrows()
        ]
        counts = (
            series.loc[name]
            if name in with_complaints
            else pd.DataFrame(columns=list(COMPLAINT_GROUPS))
        ).reindex(months, fill_value=0)
        doc["complaints_monthly"] = [
            {"month": month, **{group: int(counts.at[month, group]) for group in COMPLAINT_GROUPS}}
            for month in months
        ]
        docs.append(to_bson_safe(doc))
    return docs


def listing_documents(rows: Iterable[dict]) -> Iterator[dict]:
    """Gold listing_docs rows (pyarrow to_pylist) -> MongoDB documents.

    _id is the listing id as a string (URLs and the API use strings); a listing with no
    reviews or amenities gets an empty list rather than null, so the page can loop over it.
    """
    for row in rows:
        doc = to_bson_safe(row)
        doc["_id"] = str(row["id"])
        for field in ("amenities", "recent_reviews"):
            if doc.get(field) is None:
                doc[field] = []
        yield doc


# --- Validators -------------------------------------------------------------------------
_NUMBER = ["double", "int", "long", "decimal"]


def _number(minimum: float | None = None, maximum: float | None = None, null: bool = True):
    spec: dict = {"bsonType": _NUMBER + (["null"] if null else [])}
    if minimum is not None:
        spec["minimum"] = minimum
    if maximum is not None:
        spec["maximum"] = maximum
    return spec


_SCORE = {"bsonType": ["int", "null"], "minimum": 0, "maximum": 100}
_SHARE = _number(0, 1)

_SCHEMAS = {
    "neighbourhoods": {
        "bsonType": "object",
        "required": [
            "_id",
            "name",
            "borough",
            "geometry",
            "room_types",
            "complaints_monthly",
            "area_km2",
            "complaints_per_km2",
        ],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
            "name": {"bsonType": "string", "minLength": 1},
            "borough": {"enum": list(BOROUGHS)},
            "n_listings": _number(0, null=False),
            "registered_share": _SHARE,
            "area_km2": _number(0, null=False),
            "complaints_per_km2": _number(0, null=False),
            "geometry": {
                "bsonType": "object",
                "required": ["type", "coordinates"],
                "properties": {
                    "type": {"enum": ["Polygon", "MultiPolygon"]},
                    "coordinates": {"bsonType": "array", "minItems": 1},
                },
            },
            "room_types": {
                "bsonType": "array",
                "minItems": 1,
                "items": {
                    "bsonType": "object",
                    "required": ["room_type", "scores"],
                    "properties": {
                        "room_type": {"enum": list(ROOM_TYPES)},
                        "n_listings": _number(0, null=False),
                        "n_priced": _number(0, null=False),
                        "median_price": _number(0),
                        "avg_open_share": _SHARE,
                        "avg_review_score": _number(0, 5),
                        "scores": {
                            "bsonType": "object",
                            "required": list(SCORE_PARTS),
                            "properties": {part: _SCORE for part in SCORE_PARTS},
                        },
                    },
                },
            },
            "complaints_monthly": {
                "bsonType": "array",
                "items": {
                    "bsonType": "object",
                    "required": ["month", *COMPLAINT_GROUPS],
                    "properties": {
                        "month": {"bsonType": "date"},
                        **{
                            g: {"bsonType": ["int", "long"], "minimum": 0} for g in COMPLAINT_GROUPS
                        },
                    },
                },
            },
        },
    },
    "listings": {
        "bsonType": "object",
        "required": [
            "_id",
            "id",
            "neighbourhood",
            "borough",
            "room_type",
            "price",
            "minimum_nights",
        ],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^[0-9]+$"},
            "id": {"bsonType": ["long", "int"]},
            "neighbourhood": {"bsonType": "string", "minLength": 1},
            "borough": {"enum": list(BOROUGHS)},
            "room_type": {"enum": list(ROOM_TYPES)},
            "price": _number(0),
            # 8 of 29,918 listings in the 2026-09-14 snapshot have no minimum stay
            "minimum_nights": {"bsonType": ["int", "long", "null"], "minimum": 1},
            "latitude": _number(40.4, 41.0, null=False),
            "longitude": _number(-74.3, -73.6, null=False),
            "review_scores_rating": _number(0, 5),
            "open_share_365": _SHARE,
            "is_registered": {"bsonType": "bool"},
            "amenities": {"bsonType": "array", "items": {"bsonType": "string"}},
            "recent_reviews": {
                "bsonType": "array",
                "maxItems": 5,
                "items": {
                    "bsonType": "object",
                    "required": ["date", "comments"],
                    # privacy: a review carries its date and text only, never a name
                    "additionalProperties": False,
                    "properties": {
                        "date": {"bsonType": "date"},
                        "comments": {"bsonType": ["string", "null"]},
                    },
                },
            },
        },
    },
}


def json_schema(collection: str) -> dict:
    """$jsonSchema validator for "neighbourhoods" or "listings" (data quality: validity).

    Require the fields the API and the page rely on, with their BSON types, e.g. for
    neighbourhoods: _id string, name string, borough string, geometry object,
    room_types array; for listings: _id string, neighbourhood string, room_type string,
    price double or null. Ranges where they matter (scores 0-100, price >= 0).
    """
    if collection not in _SCHEMAS:
        raise ValueError(f"no validator for collection {collection!r}; expected {list(_SCHEMAS)}")
    return {"$jsonSchema": _SCHEMAS[collection]}


# --- Loading ----------------------------------------------------------------------------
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
    """Load docs into <name>_staging (created with validator=json_schema(name)) in
    batches, build indexes, then rename over <name>.

    Returns the number of documents loaded. If a document fails the validator, or there
    are no documents at all, raises ValueError and the live collection is left as it was.
    """
    staging_name = f"{name}_staging"
    db.drop_collection(staging_name)
    staging = db.create_collection(
        staging_name,
        validator=json_schema(name),
        validationLevel="strict",
        validationAction="error",
    )
    count = 0
    try:
        for batch in _batches(docs, batch_size):
            try:
                staging.insert_many(batch, ordered=True)
            except BulkWriteError as exc:
                error = exc.details["writeErrors"][0]
                bad = batch[error["index"]]
                details = error.get("errInfo", {}).get("details", error.get("errmsg"))
                raise ValueError(
                    f"{name}: document {bad.get('_id')!r} rejected by the database: {details}"
                ) from exc
            count += len(batch)
        if count == 0:  # an empty gold file must not wipe the data the app serves
            raise ValueError(f"{name}: no documents to load; the live collection is unchanged")
        if indexes:
            staging.create_indexes(indexes)  # e.g. a 2dsphere index rejects a broken polygon
    except Exception:
        staging.drop()  # the live collection was never touched
        raise
    staging.rename(name, dropTarget=True)
    return count


def create_readonly_user(db: Database, user: str, password: str) -> None:
    """Create (or update) a MongoDB user with only the `read` role on this database.

    The API and the agent connect as this user (API_MONGO_USER / API_MONGO_PASSWORD in
    .env), so a bug or a prompt injection can't change data. Idempotent.

    The user is defined in the admin database (MongoDB's default authSource), so the API
    connects with the same URI shape as MONGO_* and only the name and password differ.
    """
    admin = db.client.admin
    roles = [{"role": "read", "db": db.name}]
    if admin.command("usersInfo", user)["users"]:
        admin.command("updateUser", user, pwd=password, roles=roles)
    else:
        admin.command("createUser", user, pwd=password, roles=roles)
