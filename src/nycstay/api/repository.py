"""Data access for the API. Routes depend on the Repository interface, not on MongoDB,
so tests can pass an in-memory fake and the LLM agent (stretch goal) can reuse the same
query functions as tools.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from pymongo.database import Database

from nycstay.load.mongo import SCORE_PARTS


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


class MongoRepository:
    """Repository backed by the neighbourhoods and listings collections."""

    def __init__(self, db: Database):
        self.db = db

    def rank_neighbourhoods(
        self, room_type: str, max_price: float, weights: Weights, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Weighted match score (0-100) per neighbourhood, computed inside MongoDB."""
        w = weights.as_dict()
        total = sum(w.values()) or 1
        weighted = [
            {"$multiply": [{"$ifNull": [f"$room.scores.{part}", 0]}, w[part]]}
            for part in SCORE_PARTS
        ]
        pipeline = [
            {"$unwind": "$room_types"},
            {"$set": {"room": "$room_types"}},
            {
                "$match": {
                    "room.room_type": room_type,
                    "room.median_price": {"$lte": max_price},
                    "room.scores.cost": {"$ne": None},  # skip neighbourhoods without enough data
                }
            },
            {"$set": {"match_score": {"$round": [{"$divide": [{"$add": weighted}, total]}, 0]}}},
            {"$sort": {"match_score": -1, "name": 1}},
            {"$limit": limit},
            {
                "$project": {
                    "name": 1, "borough": 1, "match_score": 1, "complaints_per_km2": 1,
                    "registered_share": 1, "median_price": "$room.median_price",
                    "n_listings": "$room.n_listings", "avg_review_score": "$room.avg_review_score",
                    "avg_open_share": "$room.avg_open_share", "scores": "$room.scores",
                }
            },
        ]  # fmt: skip
        return list(self.db.neighbourhoods.aggregate(pipeline))

    def neighbourhood(self, neighbourhood_id: str) -> dict[str, Any] | None:
        return self.db.neighbourhoods.find_one({"_id": neighbourhood_id})

    def search_listings(
        self, neighbourhood: str | None = None, room_type: str | None = None,
        max_price: float | None = None, max_min_nights: int | None = None, limit: int = 50,
    ) -> list[dict[str, Any]]:  # fmt: skip
        query: dict[str, Any] = {"price_valid": True}
        if neighbourhood:
            query["neighbourhood"] = neighbourhood
        if room_type:
            query["room_type"] = room_type
        if max_price is not None:
            query["price"] = {"$lte": max_price}
        if max_min_nights is not None:
            query["minimum_nights"] = {"$lte": max_min_nights}
        projection = {"recent_reviews": 0, "amenities": 0}
        return list(self.db.listings.find(query, projection).sort("price", 1).limit(limit))

    def listing(self, listing_id: str) -> dict[str, Any] | None:
        return self.db.listings.find_one({"_id": listing_id})

    def compliance(self) -> list[dict[str, Any]]:
        projection = {"name": 1, "borough": 1, "n_listings": 1, "registered_share": 1}
        return list(self.db.neighbourhoods.find({}, projection).sort("registered_share", -1))


def postgres_status() -> list[dict[str, Any]]:
    """Latest pipeline run per notebook, from PostgreSQL."""
    from nycstay.load.postgres import connect, latest_runs

    with connect() as conn:
        return latest_runs(conn)
