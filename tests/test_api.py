"""API tests run against an in-memory fake repository, so no database is needed."""

import pytest
from fastapi.testclient import TestClient

from nycstay.api import create_app
from nycstay.api.repository import Weights

# Skeleton: these tests are the spec for code not written yet. Remove this line for a
# module once its functions are implemented.
pytestmark = pytest.mark.skip(reason="skeleton: not implemented yet")


class FakeRepo:
    def __init__(self):
        self.last_rank_call = None
        self.nbhd = {"_id": "astoria", "name": "Astoria", "complaints_monthly": [{"noise": 5}]}

    def rank_neighbourhoods(self, room_type, max_price, weights, limit):
        self.last_rank_call = (room_type, max_price, weights, limit)
        return [{"_id": "astoria", "name": "Astoria", "match_score": 81}]

    def neighbourhood(self, neighbourhood_id):
        return self.nbhd if neighbourhood_id == "astoria" else None

    def search_listings(self, **kwargs):
        return [{"_id": "1", "price": 120.0}]

    def listing(self, listing_id):
        return {"_id": listing_id} if listing_id == "1" else None

    def compliance(self):
        return [{"name": "Astoria", "registered_share": 0.1}]

    def map_features(self):
        return {"type": "FeatureCollection", "features": [{"properties": {"id": "astoria"}}]}

    def ping(self):
        return "7.0.14"


@pytest.fixture
def repo():
    return FakeRepo()


@pytest.fixture
def client(repo):
    app = create_app(
        repo, status=lambda: [{"notebook": "03_load_databases", "status": "succeeded"}]
    )
    return TestClient(app)


def test_index_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "NYC Stay Lens" in response.text


def test_ranking_passes_weights(client, repo):
    response = client.get(
        "/api/neighbourhoods?room_type=Private+room&max_price=150&w_cost=5&w_livability=0"
    )
    assert response.status_code == 200
    assert response.json()[0]["match_score"] == 81
    room_type, max_price, weights, _ = repo.last_rank_call
    assert (room_type, max_price) == ("Private room", 150.0)
    assert weights == Weights(cost=5, availability=2, reviews=2, livability=0)


@pytest.mark.parametrize(
    "query",
    ["w_cost=9", "w_cost=abc", "max_price=-1", "room_type=Castle"],
)
def test_ranking_rejects_bad_input(client, query):
    response = client.get(f"/api/neighbourhoods?{query}")
    assert response.status_code == 400
    assert "error" in response.json()


def test_unknown_neighbourhood_is_404(client):
    assert client.get("/api/neighbourhoods/nowhere").status_code == 404


def test_complaints_route(client):
    assert client.get("/api/neighbourhoods/astoria/complaints").json() == [{"noise": 5}]


def test_listing_routes(client):
    assert client.get("/api/listings?max_price=200").status_code == 200
    assert client.get("/api/listings/1").json() == {"_id": "1"}
    assert client.get("/api/listings/999").status_code == 404


def test_pipeline_status(client):
    assert client.get("/api/pipeline/status").json()[0]["status"] == "succeeded"


def test_dates_are_iso_8601():
    from datetime import datetime

    from nycstay.api import create_app

    run = {"notebook": "01_extract", "started_at": datetime(2026, 11, 7, 9, 30)}
    app = create_app(object(), status=lambda: [run])  # type: ignore[arg-type]
    body = TestClient(app).get("/api/pipeline/status").json()
    assert body[0]["started_at"] == "2026-11-07T09:30:00"


def test_health_reports_both_stores(client):
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "mongo": "7.0.14", "postgres": "ok"}


def test_map_features(client):
    body = client.get("/api/map/neighbourhoods").json()
    assert body["features"][0]["properties"]["id"] == "astoria"
