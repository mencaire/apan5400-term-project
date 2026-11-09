"""Flask app factory: REST routes (JSON) plus the single-page web UI.

Architecture: browser -> these routes -> Repository (MongoDB) and status (PostgreSQL).
The route table below is the API contract; FR numbers match the proposal's functional
requirements. Every route answers 501 until it is implemented.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import Flask, abort, jsonify, render_template
from werkzeug.exceptions import HTTPException

from nycstay.api.repository import Repository

DEFAULT_ROOM_TYPE = "Entire home/apt"
ROOM_TYPES = ("Entire home/apt", "Private room", "Shared room", "Hotel room")
NOT_IMPLEMENTED = "Not implemented yet"


def create_app(repo: Repository, status: Callable[[], list[dict[str, Any]]] | None = None) -> Flask:
    """Build the app around a repository (MongoDB in production, a fake in tests)."""
    app = Flask(__name__)

    @app.errorhandler(HTTPException)
    def _json_error(err: HTTPException):
        return jsonify(error=err.description), err.code

    @app.get("/")
    def index():
        """The web page (templates/index.html)."""
        return render_template("index.html", room_types=ROOM_TYPES)

    @app.get("/api/neighbourhoods")
    def rank_neighbourhoods():
        """FR1. Ranked neighbourhoods -> repo.rank_neighbourhoods.

        Query: room_type (one of ROOM_TYPES, default DEFAULT_ROOM_TYPE), max_price (>= 0),
        w_cost / w_availability / w_reviews / w_livability (0-5), limit (1-250, default 20).
        Invalid values -> 400 with {"error": ...}.
        """
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/neighbourhoods/<neighbourhood_id>")
    def neighbourhood(neighbourhood_id: str):
        """One neighbourhood document -> repo.neighbourhood; 404 if unknown."""
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/neighbourhoods/<neighbourhood_id>/complaints")
    def complaints(neighbourhood_id: str):
        """FR2. The neighbourhood's complaints_monthly series; 404 if unknown."""
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/listings")
    def search_listings():
        """FR3. Listing search -> repo.search_listings.

        Query: neighbourhood, room_type, max_price, max_min_nights (1-10000, default 365),
        limit (1-500, default 50).
        """
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/listings/<listing_id>")
    def listing(listing_id: str):
        """FR4. One listing with amenities and recent reviews; 404 if unknown."""
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/compliance")
    def compliance():
        """FR5. Registration share per neighbourhood -> repo.compliance."""
        abort(501, description=NOT_IMPLEMENTED)

    @app.get("/api/pipeline/status")
    def pipeline_status():
        """FR8. Latest run per notebook -> status(); 503 when status is None."""
        abort(501, description=NOT_IMPLEMENTED)

    return app
