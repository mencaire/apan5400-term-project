"""Data access for the API. Routes depend on the Repository interface, not on MongoDB,
so tests can pass an in-memory fake and the LLM agent chat (FR7) can reuse the same
query functions as tools.

Architecture: MongoDB (neighbourhoods, listings) -> Repository -> FastAPI routes. Must not
import pyspark (the web app runs without Java). Every query passes
max_time_ms=QUERY_TIMEOUT_MS (config.py), so a slow query fails fast instead of hanging
the page; in production the connection uses the read-only user (sql/002, load/mongo.py).

Skeleton: Weights and the Repository interface are kept; MongoRepository is stubs only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from pymongo import MongoClient
from pymongo.database import Database

from nycstay.config import QUERY_TIMEOUT_MS, get_settings
from nycstay.load.mongo import SCORE_PARTS


def get_api_db() -> Database:
    """Open the serving database with the read-only user created by notebook 03."""
    settings = get_settings()
    return MongoClient(settings.api_mongo_uri, serverSelectionTimeoutMS=5000)[settings.mongo_db]


@dataclass(frozen=True)
class Weights:
    """How much the user cares about each score part (0-5 each)."""

    cost: int = 3
    availability: int = 2
    reviews: int = 2
    livability: int = 4

    def as_dict(self) -> dict[str, int]:
        return {part: getattr(self, part) for part in SCORE_PARTS}


class Repository(Protocol):
    def rank_neighbourhoods(
        self, room_type: str, max_price: float, weights: Weights, limit: int
    ) -> list[dict[str, Any]]: ...
    def neighbourhood(self, neighbourhood_id: str) -> dict[str, Any] | None: ...
    def search_listings(
        self,
        neighbourhood: str | None,
        room_type: str | None,
        max_price: float | None,
        max_min_nights: int | None,
        limit: int,
    ) -> list[dict[str, Any]]: ...  # fmt: skip
    def listing(self, listing_id: str) -> dict[str, Any] | None: ...
    def compliance(self) -> list[dict[str, Any]]: ...
    def map_features(self) -> dict[str, Any]: ...
    def ping(self) -> str: ...


class MongoRepository:
    """Repository backed by the neighbourhoods and listings collections."""

    def __init__(self, db: Database):
        self.db = db

    def rank_neighbourhoods(
        self, room_type: str, max_price: float, weights: Weights, limit: int = 20
    ) -> list[dict[str, Any]]:
        """FR1. Weighted match score (0-100) per neighbourhood for one room type.

        Planned as a MongoDB aggregation: unwind room_types, keep the room type with
        median_price <= max_price and a score, match_score = weighted mean of the four
        score parts, sort by match_score. Return name, borough, match_score,
        complaints_per_km2, registered_share, median_price, n_listings,
        avg_review_score, avg_open_share and scores.
        """
        parts = weights.as_dict()
        total = sum(parts.values())
        weighted = {
            "$add": [
                {"$multiply": [f"$room_types.scores.{part}", weight]}
                for part, weight in parts.items()
            ]
        }
        pipeline = [
            {"$match": {"room_types.room_type": room_type}},
            {
                "$project": {
                    "name": 1,
                    "borough": 1,
                    "complaints_per_km2": 1,
                    "registered_share": 1,
                    "room_types": 1,
                }
            },
            {"$unwind": "$room_types"},
            {
                "$match": {
                    "room_types.room_type": room_type,
                    "room_types.median_price": {"$ne": None, "$lte": max_price},
                    **{f"room_types.scores.{part}": {"$ne": None} for part in SCORE_PARTS},
                }
            },
            {"$addFields": {"match_score": {"$divide": [weighted, total]} if total else 0}},
            {"$sort": {"match_score": -1, "name": 1}},
            {"$limit": limit},
            {
                "$project": {
                    "_id": 1,
                    "name": 1,
                    "borough": 1,
                    "match_score": 1,
                    "complaints_per_km2": 1,
                    "registered_share": 1,
                    "median_price": "$room_types.median_price",
                    "n_listings": "$room_types.n_listings",
                    "avg_review_score": "$room_types.avg_review_score",
                    "avg_open_share": "$room_types.avg_open_share",
                    "scores": "$room_types.scores",
                }
            },
        ]
        return list(self.db.neighbourhoods.aggregate(pipeline, maxTimeMS=QUERY_TIMEOUT_MS))

    def neighbourhood(self, neighbourhood_id: str) -> dict[str, Any] | None:
        """One neighbourhood document by _id (slug), or None."""
        return self.db.neighbourhoods.find_one(
            {"_id": neighbourhood_id}, {"geometry": 0}, max_time_ms=QUERY_TIMEOUT_MS
        )

    def search_listings(
        self, neighbourhood: str | None = None, room_type: str | None = None,
        max_price: float | None = None, max_min_nights: int | None = None, limit: int = 50,
    ) -> list[dict[str, Any]]:  # fmt: skip
        """FR3. Priced listings matching the filters, cheapest first.

        Leave out recent_reviews and amenities (the detail call returns them). Must use the
        (neighbourhood, room_type, price) index.
        """
        query: dict[str, Any] = {"price": {"$gte": 0}}
        if neighbourhood:
            match = self.db.neighbourhoods.find_one(
                {"_id": neighbourhood}, {"name": 1}, max_time_ms=QUERY_TIMEOUT_MS
            )
            query["neighbourhood"] = match["name"] if match else neighbourhood
        if room_type:
            query["room_type"] = room_type
        if max_price is not None:
            query["price"]["$lte"] = max_price
        if max_min_nights is not None:
            query["minimum_nights"] = {"$lte": max_min_nights}
        summary_fields = {
            "_id": 1,
            "name": 1,
            "neighbourhood": 1,
            "room_type": 1,
            "price": 1,
            "minimum_nights": 1,
            "review_scores_rating": 1,
            "open_share_365": 1,
            "is_registered": 1,
        }
        cursor = self.db.listings.find(query, summary_fields, max_time_ms=QUERY_TIMEOUT_MS)
        return list(cursor.sort("price", 1).limit(limit))

    def listing(self, listing_id: str) -> dict[str, Any] | None:
        """FR4. One listing document by _id, with amenities and recent reviews, or None."""
        return self.db.listings.find_one({"_id": listing_id}, max_time_ms=QUERY_TIMEOUT_MS)

    def compliance(self) -> list[dict[str, Any]]:
        """FR5. name, borough, n_listings, registered_share per neighbourhood, highest first."""
        cursor = self.db.neighbourhoods.find(
            {},
            {"_id": 0, "name": 1, "borough": 1, "n_listings": 1, "registered_share": 1},
            max_time_ms=QUERY_TIMEOUT_MS,
        )
        return list(cursor.sort([("registered_share", -1), ("name", 1)]))

    def map_features(self) -> dict[str, Any]:
        """Map. GeoJSON FeatureCollection of every neighbourhood: geometry plus properties
        {id, name, borough}. Project only those fields (geometry is the bulk of each doc)."""
        cursor = self.db.neighbourhoods.find(
            {},
            {"_id": 1, "name": 1, "borough": 1, "geometry": 1},
            max_time_ms=QUERY_TIMEOUT_MS,
        )
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": row["geometry"],
                    "properties": {
                        "id": row["_id"],
                        "name": row["name"],
                        "borough": row["borough"],
                    },
                }
                for row in cursor
                if row.get("geometry")
            ],
        }

    def ping(self) -> str:
        """Health check: the MongoDB server version, or raise if it is unreachable."""
        return self.db.command({"buildInfo": 1, "maxTimeMS": QUERY_TIMEOUT_MS})["version"]


def postgres_status() -> list[dict[str, Any]]:
    """FR8. Latest pipeline run per notebook, from PostgreSQL."""
    from psycopg.conninfo import make_conninfo

    from nycstay.load.postgres import connect, latest_runs

    dsn = make_conninfo(
        get_settings().api_postgres_dsn,
        options=f"-c statement_timeout={QUERY_TIMEOUT_MS}",
    )
    with connect(dsn) as conn:
        return latest_runs(conn)
