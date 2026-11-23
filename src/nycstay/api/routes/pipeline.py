"""FR8: pipeline status from PostgreSQL (latest run per notebook).

Skeleton: answers 501 until package E implements it. get_status already answers 503
when PostgreSQL is not configured.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from nycstay.api.deps import get_status
from nycstay.api.routes import not_implemented
from nycstay.api.schemas import PipelineRun

router = APIRouter(tags=["pipeline"])


# TODO(Pinrui Chen, package E): implement pipeline_status; see the docstring.
@router.get("/pipeline/status", response_model=list[PipelineRun], response_model_exclude_unset=True)
def pipeline_status(status: Annotated[object, Depends(get_status)]):
    """FR8. Latest run per notebook -> status(). Dates come out as ISO 8601."""
    raise not_implemented()
