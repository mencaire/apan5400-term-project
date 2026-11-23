"""API routes, one module per resource. Each module exposes `router`; main.py mounts
them all under /api."""

from fastapi import HTTPException

NOT_IMPLEMENTED = "Not implemented yet"


def not_implemented() -> HTTPException:
    """Skeleton helper: `raise not_implemented()` in a route that is not written yet."""
    return HTTPException(501, NOT_IMPLEMENTED)
