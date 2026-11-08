from datetime import date

import numpy as np
import pytest

from nycstay.config import COMPLAINT_GROUPS
from nycstay.transform.geo import build_index, lookup
from nycstay.transform.nyc311 import classify_complaint

SQUARES = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"neighbourhood": "West", "neighbourhood_group": "Boro A"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
            },
        },
        {
            "type": "Feature",
            "properties": {"neighbourhood": "East", "neighbourhood_group": "Boro B"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]],
            },
        },
    ],
}


@pytest.mark.parametrize(
    ("complaint_type", "group"),
    [
        ("Noise - Residential", "noise"),
        ("noise", "noise"),
        ("HEAT/HOT WATER", "heat_hot_water"),
        ("UNSANITARY CONDITION", "sanitation"),
        ("Dirty Condition", "sanitation"),
        ("Rodent", "rodents_pests"),
        ("Illegal Parking", "other"),
        (None, "other"),
    ],
)
def test_classify_complaint(complaint_type, group):
    assert classify_complaint(complaint_type) == group
    assert group in COMPLAINT_GROUPS


def test_lookup_assigns_points_to_polygons():
    index = build_index(SQUARES)
    names, boroughs = lookup(index, np.array([0.5, 1.5, 5.0]), np.array([0.5, 0.5, 5.0]))
    assert list(names) == ["West", "East", None]
    assert list(boroughs) == ["Boro A", "Boro B", None]


def test_lookup_handles_missing_coordinates():
    names, _ = lookup(build_index(SQUARES), np.array([np.nan]), np.array([np.nan]))
    assert list(names) == [None]


@pytest.mark.spark
def test_complaint_group_col_matches_python_rules(spark):
    from nycstay.transform.nyc311 import complaint_group_col

    types = ["Noise - Vehicle", "HEAT/HOT WATER", "Rodent", "Illegal Parking"]
    df = spark.createDataFrame([(t,) for t in types], ["complaint_type"])
    got = [r.g for r in df.select(complaint_group_col().alias("g")).collect()]
    assert got == [classify_complaint(t) for t in types]


@pytest.mark.spark
def test_clean_requests_filters_window_and_bbox(spark):
    from nycstay.transform.nyc311 import clean_requests

    rows = [
        ("1", "09/20/2024 10:00:00 AM", None, "Noise - Residential", "40.75", "-73.98"),  # keep
        ("2", "01/01/2020 10:00:00 AM", None, "Noise - Residential", "40.75", "-73.98"),  # too old
        ("3", "09/20/2024 10:00:00 AM", None, "Rodent", "0", "0"),  # outside NYC
        (
            "1",
            "09/20/2024 10:00:00 AM",
            None,
            "Noise - Residential",
            "40.75",
            "-73.98",
        ),  # duplicate
    ]
    # All strings, like read_export(); an explicit schema because closed_date is all null.
    cols = ["unique_key", "created_date", "closed_date", "complaint_type", "latitude", "longitude"]
    schema = ", ".join(f"{c} string" for c in cols)
    out = clean_requests(spark.createDataFrame(rows, schema), date(2024, 9, 15), date(2026, 9, 14))
    result = out.collect()
    assert [r.unique_key for r in result] == ["1"]
    assert result[0].complaint_group == "noise"
    assert result[0].month == date(2024, 9, 1)


@pytest.mark.spark
def test_parse_price(spark):
    from nycstay.transform.airbnb import parse_price

    df = spark.createDataFrame([("$1,234.50",), ("$80.00",), (None,)], ["price"])
    assert [r.p for r in df.select(parse_price("price").alias("p")).collect()] == [
        1234.5,
        80.0,
        None,
    ]
