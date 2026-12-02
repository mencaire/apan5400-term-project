"""FR1, FR2, FR5: neighbourhood ranking, detail, complaint trend, registration share.

Signatures, validation and response models are the contract (api/schemas.py); each route
calls the Repository (read-only MongoDB user) and answers 404 when it returns None.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from nycstay.api.deps import Repo
from nycstay.api.repository import Weights
from nycstay.api.schemas import (
    DEFAULT_ROOM_TYPE,
    ComplaintMonth,
    ComplianceRow,
    FeatureCollection,
    Neighbourhood,
    NeighbourhoodRank,
    RoomType,
)

router = APIRouter(tags=["neighbourhoods"])

Weight = Annotated[int, Query(ge=0, le=5)]


@router.get(
    "/neighbourhoods", response_model=list[NeighbourhoodRank], response_model_exclude_unset=True
)
def rank_neighbourhoods(
    repo: Repo,
    room_type: RoomType = DEFAULT_ROOM_TYPE,
    max_price: Annotated[float, Query(ge=0)] = 10_000,
    w_cost: Weight = 3,
    w_availability: Weight = 2,
    w_reviews: Weight = 2,
    w_livability: Weight = 4,
    limit: Annotated[int, Query(ge=1, le=250)] = 20,
):
    """FR1. Neighbourhoods ranked by a weighted match score (0-100).

    Build `Weights(cost=w_cost, ...)` and call repo.rank_neighbourhoods(room_type,
    max_price, weights, limit). The defaults match `Weights()`.
    """
    weights = Weights(w_cost, w_availability, w_reviews, w_livability)
    return repo.rank_neighbourhoods(room_type, max_price, weights, limit)


@router.get(
    "/neighbourhoods/{neighbourhood_id}",
    response_model=Neighbourhood,
    response_model_exclude_unset=True,
)
def neighbourhood(neighbourhood_id: str, repo: Repo):
    """One neighbourhood document -> repo.neighbourhood; 404 if unknown."""
    result = repo.neighbourhood(neighbourhood_id)
    if result is None:
        raise HTTPException(404, "Neighbourhood not found")
    return result


@router.get(
    "/neighbourhoods/{neighbourhood_id}/complaints",
    response_model=list[ComplaintMonth],
    response_model_exclude_unset=True,
)
def complaints(neighbourhood_id: str, repo: Repo):
    """FR2. The neighbourhood's complaints_monthly series; 404 if unknown."""
    result = repo.neighbourhood(neighbourhood_id)
    if result is None:
        raise HTTPException(404, "Neighbourhood not found")
    series = []
    for month in result.get("complaints_monthly", []):
        value = month.get("month")
        month_label = value.strftime("%Y-%m") if isinstance(value, date) else value
        series.append({**month, "month": month_label})
    return series


@router.get(
    "/map/neighbourhoods", response_model=FeatureCollection, response_model_exclude_unset=True
)
def map_features(repo: Repo):
    """Neighbourhood shapes for the map -> repo.map_features (GeoJSON, ~1-2 MB)."""
    return repo.map_features()


@router.get("/compliance", response_model=list[ComplianceRow], response_model_exclude_unset=True)
def compliance(repo: Repo):
    """FR5. Registration share per neighbourhood -> repo.compliance."""
    return repo.compliance()
