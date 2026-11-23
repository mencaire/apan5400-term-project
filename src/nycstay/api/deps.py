"""Dependencies injected into routes, so routes never build their own connections.

Production passes MongoRepository and postgres_status to create_app; tests pass fakes.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from nycstay.api.repository import Repository


def get_repo(request: Request) -> Repository:
    return request.app.state.repo


def get_status(request: Request):
    status = request.app.state.status
    if status is None:
        raise HTTPException(503, "PostgreSQL status is not configured")
    return status


Repo = Annotated[Repository, Depends(get_repo)]
