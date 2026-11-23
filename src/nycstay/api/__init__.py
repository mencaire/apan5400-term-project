"""Serve stage: FastAPI REST API (reads MongoDB; pipeline status from PostgreSQL).

The web page lives in `web/` (Vite + React) and calls these routes; in the demo the API
also serves the built page from `web/dist`.
"""

from nycstay.api.main import create_app

__all__ = ["create_app"]
