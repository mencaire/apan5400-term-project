from datetime import date, datetime

import pandas as pd
import pytest

from nycstay.load.mongo import (
    json_schema,
    listing_documents,
    neighbourhood_documents,
    neighbourhood_geometries,
    slugify,
    to_bson_safe,
)


def test_slugify():
    assert slugify("Bedford-Stuyvesant") == "bedford-stuyvesant"
    assert slugify("Prospect-Lefferts Gardens") == "prospect-lefferts-gardens"


def test_slugify_punctuation_and_accents():
    assert slugify("Bull's Head") == "bull-s-head"
    assert slugify("  Café / Bar  ") == "cafe-bar"


def test_to_bson_safe_converts_dates_and_nan():
    out = to_bson_safe({"d": date(2026, 9, 14), "x": float("nan"), "l": [date(2025, 1, 1)]})
    assert out == {"d": datetime(2026, 9, 14), "x": None, "l": [datetime(2025, 1, 1)]}


def test_to_bson_safe_converts_numpy_arrays():
    import numpy as np

    assert to_bson_safe({"a": np.array(["wifi", "kitchen"]), "n": np.int64(3)}) == {
        "a": ["wifi", "kitchen"],
        "n": 3,
    }


def test_to_bson_safe_pandas_values():
    import numpy as np

    out = to_bson_safe(
        {
            "ts": pd.Timestamp("2026-09-14"),
            "nat": pd.NaT,
            "na": pd.NA,
            "f": np.float64("nan"),
            "dt": datetime(2026, 1, 2, 3, 4),
            "nested": [{"date": date(2026, 9, 1), "comments": "Great"}],
        }
    )
    assert out == {
        "ts": datetime(2026, 9, 14),
        "nat": None,
        "na": None,
        "f": None,
        "dt": datetime(2026, 1, 2, 3, 4),
        "nested": [{"date": datetime(2026, 9, 1), "comments": "Great"}],
    }
    assert type(out["ts"]) is datetime  # not a pandas Timestamp


def _scores_row(neighbourhood, room_type, **overrides):
    row = {
        "neighbourhood": neighbourhood, "borough": "Queens", "room_type": room_type,
        "n_listings": 40, "n_priced": 30, "median_price": 95.0, "avg_open_share": 0.4,
        "avg_review_score": 4.8, "n_listings_all": 100, "registered_share": 0.1,
        "area_km2": 2.5, "complaints_per_km2": 124.0, "score_cost": 70,
        "score_availability": 50, "score_reviews": 80, "score_livability": 60,
    }  # fmt: skip
    row.update(overrides)
    return row


def test_neighbourhood_documents_shape():
    scores = pd.DataFrame(
        [
            {
                "neighbourhood": "Astoria", "borough": "Queens", "room_type": "Private room",
                "n_listings": 40, "n_priced": 30, "median_price": 95.0, "avg_open_share": 0.4,
                "avg_review_score": 4.8, "n_listings_all": 100, "registered_share": 0.1,
                "area_km2": 2.5, "complaints_per_km2": 124.0, "score_cost": 70,
                "score_availability": 50,
                "score_reviews": 80, "score_livability": 60,
            }
        ]
    )  # fmt: skip
    monthly = pd.DataFrame(
        [("Astoria", date(2024, 9, 1), "noise", 12), ("Astoria", date(2024, 9, 1), "other", 3)],
        columns=["neighbourhood", "month", "complaint_group", "n_complaints"],
    )
    [doc] = neighbourhood_documents(scores, monthly)
    assert doc["_id"] == "astoria"
    assert (doc["area_km2"], doc["complaints_per_km2"]) == (2.5, 124.0)
    assert doc["room_types"][0]["scores"] == {
        "cost": 70,
        "availability": 50,
        "reviews": 80,
        "livability": 60,
    }
    month = doc["complaints_monthly"][0]
    assert month["month"] == datetime(2024, 9, 1)
    assert (month["noise"], month["other"], month["sanitation"]) == (12, 3, 0)


def test_neighbourhood_documents_room_types_months_and_gaps():
    scores = pd.DataFrame(
        [
            _scores_row("Astoria", "Private room"),
            _scores_row("Astoria", "Entire home/apt", median_price=160.0),
            # too few priced listings: no price and no scores
            _scores_row("Breezy Point", "Entire home/apt", borough="Queens", n_priced=2,
                        median_price=float("nan"), score_cost=None, score_availability=None,
                        score_reviews=None, score_livability=None),
        ]
    )  # fmt: skip
    monthly = pd.DataFrame(
        [
            ("Astoria", date(2024, 10, 1), "noise", 5),
            ("Astoria", date(2024, 9, 1), "noise", 12),
            ("Not In Scores", date(2024, 9, 1), "noise", 99),  # polygon with no listings
        ],
        columns=["neighbourhood", "month", "complaint_group", "n_complaints"],
    )
    docs = {d["_id"]: d for d in neighbourhood_documents(scores, monthly)}

    assert set(docs) == {"astoria", "breezy-point"}  # one doc per neighbourhood with listings
    astoria = docs["astoria"]
    assert [rt["room_type"] for rt in astoria["room_types"]] == ["Entire home/apt", "Private room"]
    assert [m["month"] for m in astoria["complaints_monthly"]] == [
        datetime(2024, 9, 1),
        datetime(2024, 10, 1),
    ]

    # an int score column with nulls arrives as float64; scores must still be ints
    assert type(astoria["room_types"][0]["scores"]["cost"]) is int

    breezy = docs["breezy-point"]
    assert breezy["room_types"][0]["median_price"] is None
    assert breezy["room_types"][0]["scores"]["cost"] is None
    # same months as everyone else, all zeros
    assert [m["noise"] for m in breezy["complaints_monthly"]] == [0, 0]
    assert all(type(m["noise"]) is int for m in breezy["complaints_monthly"])


def test_neighbourhood_documents_rejects_unknown_group():
    scores = pd.DataFrame([_scores_row("Astoria", "Private room")])
    monthly = pd.DataFrame(
        [("Astoria", date(2024, 9, 1), "Noise - Residential", 1)],
        columns=["neighbourhood", "month", "complaint_group", "n_complaints"],
    )
    with pytest.raises(ValueError, match="unknown complaint_group"):
        neighbourhood_documents(scores, monthly)


def test_neighbourhood_documents_top_level_and_geometry():
    scores = pd.DataFrame([_scores_row("Astoria", "Private room", n_listings_all=418)])
    monthly = pd.DataFrame(
        [("Astoria", date(2024, 9, 1), "noise", 1)],
        columns=["neighbourhood", "month", "complaint_group", "n_complaints"],
    )
    square = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
    [doc] = neighbourhood_documents(scores, monthly, {"Astoria": square})
    assert doc["name"] == "Astoria"
    assert doc["n_listings"] == 418  # the API's compliance view reads n_listings
    assert doc["geometry"]["type"] == "Polygon"
    [no_geo] = neighbourhood_documents(scores, monthly)
    assert "geometry" not in no_geo


def _square(x0, y0, size=0.01):
    x1, y1 = x0 + size, y0 + size
    return {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


def test_neighbourhood_geometries_merges_parts_and_skips_empty():
    feature = lambda name, geom: {"properties": {"neighbourhood": name}, "geometry": geom}  # noqa: E731
    geojson = {
        "features": [
            feature("City Island", _square(-73.79, 40.84)),
            feature("City Island", _square(-73.70, 40.80)),  # a separate island
            feature("Astoria", _square(-73.93, 40.76)),
            feature("Nowhere", None),
        ]
    }
    geoms = neighbourhood_geometries(geojson)
    assert set(geoms) == {"City Island", "Astoria"}
    assert geoms["City Island"]["type"] == "MultiPolygon"
    assert len(geoms["City Island"]["coordinates"]) == 2
    assert geoms["Astoria"]["type"] == "Polygon"
    assert isinstance(geoms["Astoria"]["coordinates"][0][0], list)  # BSON-safe, not tuples


def test_neighbourhood_geometries_repairs_bowtie():
    bowtie = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}
    geojson = {"features": [{"properties": {"neighbourhood": "X"}, "geometry": bowtie}]}
    import shapely
    from shapely.geometry import shape

    assert shapely.is_valid(shape(neighbourhood_geometries(geojson)["X"]))


def test_listing_documents_ids_and_empty_lists():
    rows = [
        {"id": 46911, "amenities": ["Wifi"], "recent_reviews": None,
         "snapshot_date": date(2026, 9, 14), "price": float("nan")},
    ]  # fmt: skip
    [doc] = listing_documents(rows)
    assert doc["_id"] == "46911"
    assert doc["recent_reviews"] == []
    assert doc["snapshot_date"] == datetime(2026, 9, 14)
    assert doc["price"] is None


def test_json_schema_unknown_collection():
    with pytest.raises(ValueError):
        json_schema("users")


def test_json_schema_requires_api_fields():
    for name, fields in {
        "neighbourhoods": {"_id", "name", "borough", "geometry", "room_types"},
        "listings": {"_id", "neighbourhood", "room_type", "price"},
    }.items():
        schema = json_schema(name)["$jsonSchema"]
        assert fields <= set(schema["required"]) | set(schema["properties"])
