"""Health check for Docker and the 5-second check before the demo.

Skeleton: answers 501 until package E implements it: repo.ping() for MongoDB and one
status() call for PostgreSQL; "ok" when both answer, "degraded" otherwise (still 200, so
the page can show which store is down).
"""

from __future__ import annotations

from fastapi import APIRouter

from nycstay.api.deps import Repo
from nycstay.api.routes import not_implemented
from nycstay.api.schemas import Health

router = APIRouter(tags=["health"])


# TODO(Pinrui Chen, package E): implement health; see the docstring.
@router.get("/health", response_model=Health, response_model_exclude_unset=True)
def health(repo: Repo):
    """Is each store reachable? {"status": "ok" | "degraded", "mongo": ..., "postgres": ...}"""
    raise not_implemented()
