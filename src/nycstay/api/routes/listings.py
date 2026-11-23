"""FR3, FR4: listing search and listing detail.

Skeleton: each body answers 501 until package E implements it.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from nycstay.api.deps import Repo
from nycstay.api.routes import not_implemented
from nycstay.api.schemas import Listing, ListingSummary, RoomType

router = APIRouter(tags=["listings"])


# TODO(Pinrui Chen, package E): implement search_listings; see the docstring.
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
    raise not_implemented()


# TODO(Pinrui Chen, package E): implement listing; see the docstring.
@router.get("/listings/{listing_id}", response_model=Listing, response_model_exclude_unset=True)
def listing(listing_id: str, repo: Repo):
    """FR4. One listing with amenities and recent reviews; 404 if unknown."""
    raise not_implemented()
