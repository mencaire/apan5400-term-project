from datetime import date, datetime

import pandas as pd
import pytest

from nycstay.load.mongo import neighbourhood_documents, slugify, to_bson_safe

# Skeleton: these tests are the spec for code not written yet. Remove this line for a
# module once its functions are implemented.
pytestmark = pytest.mark.skip(reason="skeleton: not implemented yet")


def test_slugify():
    assert slugify("Bedford-Stuyvesant") == "bedford-stuyvesant"
    assert slugify("Prospect-Lefferts Gardens") == "prospect-lefferts-gardens"


def test_to_bson_safe_converts_dates_and_nan():
    out = to_bson_safe({"d": date(2026, 9, 14), "x": float("nan"), "l": [date(2025, 1, 1)]})
    assert out == {"d": datetime(2026, 9, 14), "x": None, "l": [datetime(2025, 1, 1)]}


def test_to_bson_safe_converts_numpy_arrays():
    import numpy as np

    assert to_bson_safe({"a": np.array(["wifi", "kitchen"]), "n": np.int64(3)}) == {
        "a": ["wifi", "kitchen"],
        "n": 3,
    }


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


def test_json_schema_requires_api_fields():
    from nycstay.load.mongo import json_schema

    for name, fields in {
        "neighbourhoods": {"_id", "name", "borough", "geometry", "room_types"},
        "listings": {"_id", "neighbourhood", "room_type", "price"},
    }.items():
        schema = json_schema(name)["$jsonSchema"]
        assert fields <= set(schema["required"]) | set(schema["properties"])
