import gzip
import json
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


# Package C (transform/scores.py): remove this skip once scores are implemented.
@pytest.mark.skip(reason="skeleton: package C (scores) not implemented yet")
@pytest.mark.spark
def test_livability_scores_complaints_per_km2(spark):
    from nycstay.transform.scores import add_scores, neighbourhood_stats

    # "Busy" has many listings and many complaints on a small area; "Calm" the opposite.
    # Per 100 listings Busy would look quieter (100 vs 500); per km² it is the louder one.
    listings = spark.createDataFrame(
        [(i, "Busy", "Manhattan", "Entire home/apt", 150.0, True, 4.8, False) for i in range(20)]
        + [(100 + i, "Calm", "Queens", "Entire home/apt", 120.0, True, 4.7, False)
           for i in range(5)],
        "id long, neighbourhood string, borough string, room_type string, price double, "
        "price_valid boolean, review_scores_rating double, is_registered boolean",
    )  # fmt: skip
    open_share = spark.createDataFrame(
        [(i, 0.5) for i in range(20)], "id long, open_share_365 double"
    )
    complaints = spark.createDataFrame(
        [("Busy",)] * 20 + [("Calm",)] * 25 + [(None,)] * 3, "neighbourhood string"
    )
    areas = spark.createDataFrame(
        [("Busy", 1.0), ("Calm", 10.0)], "neighbourhood string, area_km2 double"
    )

    rows = {
        r.neighbourhood: r
        for r in add_scores(neighbourhood_stats(listings, open_share, complaints, areas)).collect()
    }
    assert rows["Busy"].complaints_per_km2 == pytest.approx(20.0)
    assert rows["Calm"].complaints_per_km2 == pytest.approx(2.5)
    assert rows["Calm"].score_livability == 100
    assert rows["Busy"].score_livability == 0


# --- Package B: Airbnb cleaning on small hand-made raw files ----------------------------
LISTINGS_CSV = """id,name,host_id,host_name,host_is_superhost,neighbourhood_cleansed,\
neighbourhood_group_cleansed,latitude,longitude,property_type,room_type,accommodates,bedrooms,\
beds,amenities,price,minimum_nights,maximum_nights,availability_365,number_of_reviews,\
estimated_occupancy_l365d,review_scores_rating,license,instant_bookable
1,"Sunny loft
with a view",101,Alice,t,Chelsea,Manhattan,40.74,-73.99,Entire loft,Entire home/apt,2,1,1,\
"[""Wifi"", ""Kitchen""]","$1,250.00",30,365,120,10,60,4.9,OSE-STRREG-0001234,f
2,Room,102,Bob,f,Astoria,Queens,40.76,-73.92,Private room,Private room,\
1,,1,[],$15.00,30,90,0,0,0,,,t
3,No price,103,Cy,,Astoria,Queens,40.77,-73.93,Private room,Private room,\
1,1,1,[],,30,90,0,0,0,,Exempt,f
"""


@pytest.fixture
def raw_snapshot(tmp_path, monkeypatch):
    """A fake raw snapshot folder with tiny gzipped listings, calendar and reviews."""
    from nycstay import config

    monkeypatch.setattr(config, "AIRBNB_RAW_DIR", tmp_path)
    folder = config.airbnb_snapshot_dir("2026-09-14")
    folder.mkdir(parents=True)
    files = {
        "listings.csv.gz": LISTINGS_CSV,
        "calendar.csv.gz": "listing_id,date,available,minimum_nights,maximum_nights\n"
        + "".join(f"1,2026-09-{d:02d},{'t' if d % 4 == 0 else 'f'},30,365\n" for d in range(1, 9))
        + "2,2026-09-15,t,30,90\n",
        "reviews.csv.gz": "listing_id,id,date,reviewer_id,reviewer_name,comments\n"
        + "".join(f"1,{i},2026-0{i}-01,9{i},Name{i},review {i}\n" for i in range(1, 8))
        + '2,50,2026-01-01,99,Zed,"two\nlines"\n',
    }
    for name, text in files.items():
        (folder / name).write_bytes(gzip.compress(text.encode()))
    return "2026-09-14"


@pytest.mark.spark
def test_clean_listings_types_and_privacy(spark, raw_snapshot):
    from nycstay.transform.airbnb import clean_listings

    df = clean_listings(spark, raw_snapshot)
    assert "host_id" not in df.columns and "host_name" not in df.columns
    rows = {r.id: r for r in df.collect()}
    assert len(rows) == 3
    loft, room, unpriced = rows[1], rows[2], rows[3]
    assert loft.name == "Sunny loft\nwith a view"  # multi-line field kept in one row
    assert (loft.neighbourhood, loft.borough) == ("Chelsea", "Manhattan")
    assert loft.price == 1250.0 and loft.price_valid is True
    assert loft.amenities == ["Wifi", "Kitchen"]
    assert loft.host_is_superhost is True and loft.instant_bookable is False
    assert loft.is_registered is True and loft.accommodates == 2
    assert len(loft.host_key) == 64 and loft.host_key != room.host_key
    assert loft.snapshot_date == date(2026, 9, 14)
    assert room.price == 15.0 and room.price_valid is False  # below PRICE_MIN
    assert room.bedrooms is None and room.is_registered is False
    assert unpriced.price is None and unpriced.price_valid is False
    assert unpriced.host_is_superhost is None


@pytest.mark.spark
def test_availability_open_share(spark, raw_snapshot):
    from nycstay.transform.airbnb import availability

    rows = {r.id: r for r in availability(spark, raw_snapshot).collect()}
    assert rows[1].calendar_days == 8 and rows[1].open_share_365 == pytest.approx(0.25)
    assert rows[2].calendar_days == 1 and rows[2].open_share_365 == 1.0


@pytest.mark.spark
def test_recent_reviews_newest_first_without_reviewer(spark, raw_snapshot):
    from nycstay.transform.airbnb import recent_reviews

    df = recent_reviews(spark, raw_snapshot, n=3)
    assert df.schema["recent_reviews"].dataType.elementType.fieldNames() == ["date", "comments"]
    rows = {r.id: r.recent_reviews for r in df.collect()}
    assert [r.comments for r in rows[1]] == ["review 7", "review 6", "review 5"]
    assert rows[1][0].date == date(2026, 7, 1)
    assert [r.comments for r in rows[2]] == ["two\nlines"]


# --- Package B: 311 export and spatial join ----------------------------------------------
@pytest.mark.spark
def test_read_export_renames_display_headers(spark, tmp_path):
    from nycstay.extract.nyc311 import API_FIELDS, KEEP_COLUMNS
    from nycstay.transform.nyc311 import read_export

    headers = [h for _, h in KEEP_COLUMNS] + ["Agency Name"]
    row = [f"v{i}" for i in range(len(headers))]
    path = tmp_path / "export.csv"
    path.write_text(",".join(f'"{h}"' for h in headers) + "\n" + ",".join(row) + "\n")
    df = read_export(spark, str(path))
    assert df.columns == API_FIELDS
    assert df.first().complaint_type == "v4"


@pytest.mark.spark
def test_clean_requests_keeps_both_window_days(spark):
    from nycstay.transform.nyc311 import clean_requests

    rows = [
        ("1", "09/15/2024 12:00:01 AM", "09/16/2024 01:00:00 PM", "Rodent", "40.75", "-73.98"),
        ("2", "09/14/2026 11:59:59 PM", None, "HEAT/HOT WATER", "40.75", "-73.98"),
        ("3", "09/15/2026 12:00:00 AM", None, "Noise", "40.75", "-73.98"),  # day after the end
        ("4", "09/20/2024 10:00:00 AM", None, "Noise", "N/A", "-73.98"),  # no latitude
    ]
    cols = ["unique_key", "created_date", "closed_date", "complaint_type", "latitude", "longitude"]
    df = spark.createDataFrame(rows, ", ".join(f"{c} string" for c in cols))
    out = clean_requests(df, date(2024, 9, 15), date(2026, 9, 14)).orderBy("unique_key")
    result = out.collect()
    assert [r.unique_key for r in result] == ["1", "2"]
    assert [r.complaint_group for r in result] == ["rodents_pests", "heat_hot_water"]
    assert result[0].closed_at.hour == 13 and result[1].closed_at is None
    assert result[1].month == date(2026, 9, 1)


@pytest.mark.spark
def test_assign_neighbourhood_in_spark(spark, tmp_path):
    from nycstay.transform.geo import assign_neighbourhood

    path = tmp_path / "squares.geojson"
    path.write_text(json.dumps(SQUARES))
    df = spark.createDataFrame(
        [("a", 0.5, 0.5), ("b", 1.5, 0.5), ("c", 9.0, 9.0), ("d", None, None)],
        "key string, longitude double, latitude double",
    )
    out = assign_neighbourhood(df, path)
    assert out.columns == ["key", "longitude", "latitude", "neighbourhood", "nbhd_borough"]
    rows = {r.key: (r.neighbourhood, r.nbhd_borough) for r in out.collect()}
    assert rows == {
        "a": ("West", "Boro A"),
        "b": ("East", "Boro B"),
        "c": (None, None),
        "d": (None, None),
    }
