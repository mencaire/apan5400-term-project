"""Request and response models: the contract between the API and the web page.

FastAPI validates query values against these and publishes them at /api/docs, so the
front end can be built before MongoDB is loaded. Response models allow extra fields
(MongoDB documents carry more than the page needs); the listed fields are the ones the
page relies on. Field names follow the MongoDB documents (docs/architecture.md §5).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RoomType = Literal["Entire home/apt", "Private room", "Shared room", "Hotel room"]
ROOM_TYPES: tuple[str, ...] = RoomType.__args__
DEFAULT_ROOM_TYPE: RoomType = "Entire home/apt"


class Document(BaseModel):
    """Base for MongoDB documents: keeps `_id` and any extra fields as they are."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)
    id: str | None = Field(default=None, alias="_id")


class Scores(BaseModel):
    cost: float | None = None
    availability: float | None = None
    reviews: float | None = None
    livability: float | None = None


class NeighbourhoodRank(Document):
    """FR1. One row of the ranking."""

    name: str | None = None
    borough: str | None = None
    match_score: float | None = None
    median_price: float | None = None
    n_listings: int | None = None
    complaints_per_km2: float | None = None
    registered_share: float | None = None
    avg_review_score: float | None = None
    avg_open_share: float | None = None
    scores: Scores | None = None


class Neighbourhood(Document):
    """One neighbourhood document (room_types[], complaints_monthly[], ...)."""

    name: str | None = None
    borough: str | None = None
    area_km2: float | None = None
    complaints_per_km2: float | None = None
    registered_share: float | None = None


class ComplaintMonth(BaseModel):
    """FR2. Complaints in one month, one count per complaint group."""

    model_config = ConfigDict(extra="allow")
    month: str | None = None


class ListingSummary(Document):
    """FR3. A listing in search results (no amenities or reviews)."""

    name: str | None = None
    neighbourhood: str | None = None
    room_type: str | None = None
    price: float | None = None
    minimum_nights: int | None = None
    review_scores_rating: float | None = None
    open_share_365: float | None = None
    is_registered: bool | None = None


class Listing(ListingSummary):
    """FR4. One listing with amenities and its 5 newest reviews."""

    amenities: list[str] | None = None
    recent_reviews: list[dict] | None = None


class ComplianceRow(BaseModel):
    """FR5. Registration share for one neighbourhood."""

    model_config = ConfigDict(extra="allow")
    name: str | None = None
    borough: str | None = None
    n_listings: int | None = None
    registered_share: float | None = None


class PipelineRun(BaseModel):
    """FR8. Latest run of one notebook (PostgreSQL view latest_run)."""

    model_config = ConfigDict(extra="allow")
    notebook: str | None = None
    status: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class FeatureCollection(BaseModel):
    """Map. GeoJSON neighbourhood shapes; each feature's properties carry id and name."""

    model_config = ConfigDict(extra="allow")
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict] = []


class Health(BaseModel):
    """Liveness for Docker and the pre-demo check: one entry per store."""

    status: Literal["ok", "degraded"]
    mongo: str
    postgres: str


class AskRequest(BaseModel):
    """FR7. A question for the LLM agent."""

    question: str = Field(min_length=3, max_length=500)


class AskResponse(BaseModel):
    """FR7. The agent's answer and the repository calls it made (shown in the UI)."""

    answer: str
    tool_calls: list[dict] = []
