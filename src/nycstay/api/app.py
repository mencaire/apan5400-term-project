"""Flask app factory: REST routes (JSON) plus the single-page web UI."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from flask import Flask, abort, jsonify, render_template, request
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException

from nycstay.api.repository import Repository, Weights

DEFAULT_ROOM_TYPE = "Entire home/apt"
ROOM_TYPES = ("Entire home/apt", "Private room", "Shared room", "Hotel room")


class IsoJSONProvider(DefaultJSONProvider):
    """Dates as ISO 8601 ('2024-09-01T00:00:00'), not Flask's default HTTP-date strings."""

    sort_keys = False

    @staticmethod
    def default(o: Any) -> Any:
        if isinstance(o, date):  # datetime is a subclass of date
            return o.isoformat()
        return DefaultJSONProvider.default(o)


def _int_arg(name: str, default: int, low: int, high: int) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        abort(400, description=f"{name} must be a whole number")
    if not low <= value <= high:
        abort(400, description=f"{name} must be between {low} and {high}")
    return value


def _float_arg(name: str, default: float | None) -> float | None:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        abort(400, description=f"{name} must be a number")
    if value < 0:
        abort(400, description=f"{name} can't be negative")
    return value


def create_app(repo: Repository, status: Callable[[], list[dict[str, Any]]] | None = None) -> Flask:
    """Build the app around a repository (MongoDB in production, a fake in tests)."""
    app = Flask(__name__)
    app.json = IsoJSONProvider(app)

    @app.errorhandler(HTTPException)
    def _json_error(err: HTTPException):
        return jsonify(error=err.description), err.code

    @app.get("/")
    def index():
        return render_template("index.html", room_types=ROOM_TYPES)

    @app.get("/api/neighbourhoods")
    def rank_neighbourhoods():  # FR1
        room_type = request.args.get("room_type", DEFAULT_ROOM_TYPE)
        if room_type not in ROOM_TYPES:
            abort(400, description=f"room_type must be one of {', '.join(ROOM_TYPES)}")
        weights = Weights(
            cost=_int_arg("w_cost", 3, 0, 5),
            availability=_int_arg("w_availability", 2, 0, 5),
            reviews=_int_arg("w_reviews", 2, 0, 5),
            livability=_int_arg("w_livability", 4, 0, 5),
        )
        max_price = _float_arg("max_price", 100_000.0)
        limit = _int_arg("limit", 20, 1, 250)
        return jsonify(repo.rank_neighbourhoods(room_type, max_price, weights, limit))

    @app.get("/api/neighbourhoods/<neighbourhood_id>")
    def neighbourhood(neighbourhood_id: str):
        doc = repo.neighbourhood(neighbourhood_id)
        if doc is None:
            abort(404, description="Neighbourhood not found")
        return jsonify(doc)

    @app.get("/api/neighbourhoods/<neighbourhood_id>/complaints")
    def complaints(neighbourhood_id: str):  # FR2
        doc = repo.neighbourhood(neighbourhood_id)
        if doc is None:
            abort(404, description="Neighbourhood not found")
        return jsonify(doc.get("complaints_monthly", []))

    @app.get("/api/listings")
    def search_listings():  # FR3
        return jsonify(
            repo.search_listings(
                neighbourhood=request.args.get("neighbourhood") or None,
                room_type=request.args.get("room_type") or None,
                max_price=_float_arg("max_price", None),
                max_min_nights=_int_arg("max_min_nights", 365, 1, 10_000),
                limit=_int_arg("limit", 50, 1, 500),
            )
        )

    @app.get("/api/listings/<listing_id>")
    def listing(listing_id: str):  # FR4
        doc = repo.listing(listing_id)
        if doc is None:
            abort(404, description="Listing not found")
        return jsonify(doc)

    @app.get("/api/compliance")
    def compliance():  # FR5
        return jsonify(repo.compliance())

    @app.get("/api/pipeline/status")
    def pipeline_status():  # FR8
        if status is None:
            abort(503, description="Pipeline status is not configured")
        return jsonify(status())

    return app
