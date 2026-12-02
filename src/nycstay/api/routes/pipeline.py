"""FR8: pipeline status from PostgreSQL (latest run per notebook).

Reads the latest_run view through the read-only PostgreSQL role; get_status answers 503
when PostgreSQL is not configured.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from nycstay.api.deps import get_status
from nycstay.api.schemas import PipelineRun

router = APIRouter(tags=["pipeline"])


@router.get("/pipeline/status", response_model=list[PipelineRun], response_model_exclude_unset=True)
def pipeline_status(status: Annotated[Callable[[], list[dict[str, Any]]], Depends(get_status)]):
    """FR8. Latest run per notebook -> status(). Dates come out as ISO 8601."""
    return status()
