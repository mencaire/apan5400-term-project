"""Serve stage: Flask REST API and web UI (reads MongoDB; pipeline status from PostgreSQL)."""

from nycstay.api.app import create_app

__all__ = ["create_app"]
