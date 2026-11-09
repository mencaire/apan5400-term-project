"""Data access for the API. Routes depend on the Repository interface, not on MongoDB,
so tests can pass an in-memory fake and the LLM agent (stretch goal) can reuse the same
query functions as tools.

Architecture: MongoDB (neighbourhoods, listings) -> Repository -> Flask routes. Must not
import pyspark (the web app runs without Java).

Skeleton: Weights and the Repository interface are kept; MongoRepository is stubs only.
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
        """FR1. Weighted match score (0-100) per neighbourhood for one room type.

        Planned as a MongoDB aggregation: unwind room_types, keep the room type with
        median_price <= max_price and a score, match_score = weighted mean of the four
        score parts, sort by match_score. Return name, borough, match_score,
        complaints_per_km2, registered_share, median_price, n_listings,
        avg_review_score, avg_open_share and scores.
        """
        raise NotImplementedError

    def neighbourhood(self, neighbourhood_id: str) -> dict[str, Any] | None:
        """One neighbourhood document by _id (slug), or None."""
        raise NotImplementedError

    def search_listings(
        self, neighbourhood: str | None = None, room_type: str | None = None,
        max_price: float | None = None, max_min_nights: int | None = None, limit: int = 50,
    ) -> list[dict[str, Any]]:  # fmt: skip
        """FR3. Priced listings matching the filters, cheapest first.

        Leave out recent_reviews and amenities (the detail call returns them). Must use the
        (neighbourhood, room_type, price) index.
        """
        raise NotImplementedError

    def listing(self, listing_id: str) -> dict[str, Any] | None:
        """FR4. One listing document by _id, with amenities and recent reviews, or None."""
        raise NotImplementedError

    def compliance(self) -> list[dict[str, Any]]:
        """FR5. name, borough, n_listings, registered_share per neighbourhood, highest first."""
        raise NotImplementedError


def postgres_status() -> list[dict[str, Any]]:
    """FR8. Latest pipeline run per notebook, from PostgreSQL."""
    from nycstay.load.postgres import connect, latest_runs

    with connect() as conn:
        return latest_runs(conn)
