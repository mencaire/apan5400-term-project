"""FR3, FR4: listing search and listing detail.

Each route calls the Repository (read-only MongoDB user); an unknown listing is a 404.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from nycstay.api.deps import Repo
from nycstay.api.schemas import Listing, ListingSummary, RoomType

router = APIRouter(tags=["listings"])


@router.get("/listings", response_model=list[ListingSummary], response_model_exclude_unset=True)
def search_listings(
    repo: Repo,
    neighbourhood: str | None = None,
    room_type: RoomType | None = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    max_min_nights: Annotated[int, Query(ge=1, le=10_000)] = 365,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
):
    """FR3. Priced listings matching the filters, cheapest first -> repo.search_listings."""
    return repo.search_listings(
        neighbourhood=neighbourhood,
        room_type=room_type,
        max_price=max_price,
        max_min_nights=max_min_nights,
        limit=limit,
    )


@router.get("/listings/{listing_id}", response_model=Listing, response_model_exclude_unset=True)
def listing(listing_id: str, repo: Repo):
    """FR4. One listing with amenities and recent reviews; 404 if unknown."""
    result = repo.listing(listing_id)
    if result is None:
        raise HTTPException(404, "Listing not found")
    return result
