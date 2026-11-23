"""The API contract (routes, validation, error shape) works before any route is
implemented, so the web page can be built against /api/docs from day one.

These tests are not skipped: they check the FastAPI skeleton itself.
"""

import pytest
from fastapi.testclient import TestClient

from nycstay.api import create_app

ROUTES = {
    ("GET", "/api/neighbourhoods"),
    ("GET", "/api/neighbourhoods/{neighbourhood_id}"),
    ("GET", "/api/neighbourhoods/{neighbourhood_id}/complaints"),
    ("GET", "/api/compliance"),
    ("GET", "/api/map/neighbourhoods"),
    ("GET", "/api/listings"),
    ("GET", "/api/listings/{listing_id}"),
    ("GET", "/api/pipeline/status"),
    ("POST", "/api/ask"),
    ("GET", "/api/health"),
}


@pytest.fixture
def client():
    return TestClient(create_app(repo=object(), status=lambda: []))  # type: ignore[arg-type]


def test_openapi_lists_every_route(client):
    paths = client.get("/api/openapi.json").json()["paths"]
    found = {(method.upper(), path) for path, ops in paths.items() for method in ops}
    assert found >= ROUTES


def test_docs_page(client):
    assert client.get("/api/docs").status_code == 200


def test_home_page_answers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "NYC Stay Lens" in response.text


@pytest.mark.parametrize(
    "query",
    ["w_cost=9", "w_cost=abc", "max_price=-1", "room_type=Castle", "limit=0"],
)
def test_bad_query_is_400_with_error(client, query):
    response = client.get(f"/api/neighbourhoods?{query}")
    assert response.status_code == 400
    assert "error" in response.json()


def test_ask_needs_a_question(client):
    assert client.post("/api/ask", json={"question": ""}).status_code == 400


def test_status_without_postgres_is_503():
    app = create_app(repo=object(), status=None)  # type: ignore[arg-type]
    assert TestClient(app).get("/api/pipeline/status").status_code == 503


def test_unknown_api_path_is_json_404(client):
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    assert "error" in response.json()
