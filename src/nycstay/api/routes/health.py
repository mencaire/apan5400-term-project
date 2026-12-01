"""Health check for Docker and the 5-second check before the demo.

Skeleton: answers 501 until package E implements it: repo.ping() for MongoDB and one
status() call for PostgreSQL; "ok" when both answer, "degraded" otherwise (still 200, so
the page can show which store is down).
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from nycstay.api.deps import Repo
from nycstay.api.schemas import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, response_model_exclude_unset=True)
def health(repo: Repo, request: Request):
    """Is each store reachable? {"status": "ok" | "degraded", "mongo": ..., "postgres": ...}"""
    try:
        mongo = repo.ping()
    except Exception:
        mongo = "unavailable"
    try:
        status = request.app.state.status
        if status is None:
            raise RuntimeError("PostgreSQL is not configured")
        status()
        postgres = "ok"
    except Exception:
        postgres = "unavailable"
    return {
        "status": "ok" if mongo != "unavailable" and postgres == "ok" else "degraded",
        "mongo": mongo,
        "postgres": postgres,
    }
