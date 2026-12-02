"""Loader tests against the real databases (make up). Skipped when they aren't running,
as in CI. They use their own MongoDB database and PostgreSQL database (nycstay_test), so
they never touch the data notebook 03 loaded.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import psycopg
import pytest
from psycopg.conninfo import make_conninfo
from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError

from nycstay.config import QUERY_TIMEOUT_MS, get_settings
from nycstay.load import mongo, postgres

TEST_DB = "nycstay_test"


@pytest.fixture(scope="module")
def mdb():
    client = MongoClient(get_settings().mongo_uri, serverSelectionTimeoutMS=1500)
    try:
        client.admin.command("ping")
    except PyMongoError:
        pytest.skip("MongoDB is not running (make up)")
    client.drop_database(TEST_DB)
    yield client[TEST_DB]
    client.drop_database(TEST_DB)
    client.close()


@pytest.fixture(scope="module")
def pg_dsn():
    dsn = get_settings().postgres_dsn
    try:
        with psycopg.connect(make_conninfo(dsn, dbname="postgres", connect_timeout=2)) as conn:
            conn.autocommit = True
            if not conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)
            ).fetchone():
                conn.execute(f"CREATE DATABASE {TEST_DB}")
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running (make up)")
    return make_conninfo(dsn, dbname=TEST_DB)


@pytest.fixture
def pg(pg_dsn):
    conn = postgres.connect(pg_dsn)
    postgres.apply_schema(conn)
    yield conn
    conn.close()


def _listing(i: int, **overrides) -> dict:
    doc = {
        "_id": str(i), "id": i, "neighbourhood": "Astoria", "borough": "Queens",
        "room_type": "Private room", "price": 90.0 + i, "minimum_nights": 30,
        "latitude": 40.76, "longitude": -73.92, "amenities": ["Wifi"],
        "recent_reviews": [{"date": datetime(2026, 9, 1), "comments": "Quiet street"}],
    }  # fmt: skip
    doc.update(overrides)
    return doc


# --- MongoDB ----------------------------------------------------------------------------
def test_replace_collection_loads_indexes_and_swaps(mdb):
    assert mongo.replace_collection(mdb, "listings", [_listing(1), _listing(2)], []) == 2
    n = mongo.replace_collection(
        mdb, "listings", (_listing(i) for i in range(10, 13)), mongo.LISTING_INDEXES, batch_size=2
    )
    assert n == 3
    assert sorted(d["_id"] for d in mdb.listings.find()) == ["10", "11", "12"]
    assert "listings_staging" not in mdb.list_collection_names()
    assert "neighbourhood_1_room_type_1_price_1" in mdb.listings.index_information()


def test_replace_collection_rejects_bad_doc_and_keeps_live_data(mdb):
    mongo.replace_collection(mdb, "listings", [_listing(1)], [])
    with pytest.raises(ValueError, match="'3'"):
        mongo.replace_collection(
            mdb, "listings", [_listing(2), _listing(3, price=-5.0)], mongo.LISTING_INDEXES
        )
    assert [d["_id"] for d in mdb.listings.find()] == ["1"]  # old data still served
    assert "listings_staging" not in mdb.list_collection_names()


def test_listing_validator_blocks_reviewer_names(mdb):
    review = {"date": datetime(2026, 9, 1), "comments": "ok", "reviewer_name": "Pat"}
    with pytest.raises(ValueError):
        mongo.replace_collection(mdb, "listings", [_listing(1, recent_reviews=[review])], [])


def test_neighbourhood_docs_load_with_geo_index(mdb):
    scores = pd.DataFrame(
        [
            {
                "neighbourhood": "Astoria", "borough": "Queens", "room_type": "Private room",
                "n_listings": 40, "n_priced": 30, "median_price": 95.0, "avg_open_share": 0.4,
                "avg_review_score": 4.8, "n_listings_all": 100, "registered_share": 0.1,
                "area_km2": 2.5, "complaints_per_km2": 124.0, "score_cost": 70,
                "score_availability": 50, "score_reviews": None, "score_livability": 60,
            }
        ]
    )  # fmt: skip
    monthly = pd.DataFrame(
        [("Astoria", date(2024, 9, 1), "noise", 12)],
        columns=["neighbourhood", "month", "complaint_group", "n_complaints"],
    )
    square = [[[-73.93, 40.76], [-73.92, 40.76], [-73.92, 40.77], [-73.93, 40.77], [-73.93, 40.76]]]
    geoms = {"Astoria": {"type": "Polygon", "coordinates": square}}
    docs = mongo.neighbourhood_documents(scores, monthly, geoms)
    assert mongo.replace_collection(mdb, "neighbourhoods", docs, mongo.NEIGHBOURHOOD_INDEXES) == 1
    point = {"type": "Point", "coordinates": [-73.925, 40.765]}
    hit = mdb.neighbourhoods.find_one({"geometry": {"$geoIntersects": {"$geometry": point}}})
    assert hit["_id"] == "astoria"


def test_replace_collection_refuses_empty_load(mdb):
    mongo.replace_collection(mdb, "listings", [_listing(1)], [])
    with pytest.raises(ValueError, match="no documents"):
        mongo.replace_collection(mdb, "listings", [], [])
    assert mdb.listings.count_documents({}) == 1  # live data kept
    assert "listings_staging" not in mdb.list_collection_names()


def test_neighbourhood_validator_requires_geometry(mdb):
    doc = {"_id": "astoria", "name": "Astoria", "borough": "Queens", "room_types": []}
    with pytest.raises(ValueError):
        mongo.replace_collection(mdb, "neighbourhoods", [doc], [])


def test_readonly_user_can_read_but_not_write(mdb):
    mongo.replace_collection(mdb, "listings", [_listing(1)], [])
    mongo.create_readonly_user(mdb, "nycstay_test_ro", "first-pass")
    mongo.create_readonly_user(mdb, "nycstay_test_ro", "pw-2")  # idempotent; new password
    settings = get_settings()
    host = settings.mongo_uri.rsplit("@", 1)[1]
    ro = MongoClient(f"mongodb://nycstay_test_ro:pw-2@{host}", serverSelectionTimeoutMS=2000)
    try:
        assert ro[TEST_DB].listings.count_documents({}) == 1
        with pytest.raises(OperationFailure):
            ro[TEST_DB].listings.insert_one({"_id": "x"})
        with pytest.raises(OperationFailure):
            ro[TEST_DB].listings.drop()
    finally:
        ro.close()
        mdb.client.admin.command("dropUser", "nycstay_test_ro")


# --- PostgreSQL -------------------------------------------------------------------------
def _monthly(n_noise: int = 12) -> pd.DataFrame:
    return pd.DataFrame(
        [
            ("Astoria", "Queens", date(2024, 9, 1), "noise", n_noise),
            ("Astoria", "Queens", date(2024, 9, 1), "other", 3),
        ],
        columns=["neighbourhood", "borough", "month", "complaint_group", "n_complaints"],
    )


def test_load_complaint_monthly_replaces_rows(pg):
    assert postgres.load_complaint_monthly(pg, _monthly()) == 2
    assert postgres.load_complaint_monthly(pg, _monthly(7)) == 2
    rows = pg.execute("SELECT complaint_group, n_complaints FROM complaint_monthly").fetchall()
    assert sorted((r["complaint_group"], r["n_complaints"]) for r in rows) == [
        ("noise", 7),
        ("other", 3),
    ]


def test_load_complaint_monthly_bad_rows_keep_old_data(pg):
    postgres.load_complaint_monthly(pg, _monthly())
    duplicate = pd.concat([_monthly(), _monthly()])
    with pytest.raises(psycopg.errors.UniqueViolation):
        postgres.load_complaint_monthly(pg, duplicate)
    assert pg.execute("SELECT count(*) AS n FROM complaint_monthly").fetchone()["n"] == 2


def test_latest_runs_counts_checks(pg_dsn, pg):
    from nycstay.quality import row_count_between

    with postgres.RunLogger("99_test", snapshot="2026-09-14", dsn=pg_dsn) as run:
        run.check([row_count_between("t", 5, 1, 10), row_count_between("t", 5, 1, 10)])
    runs = {r["notebook"]: r for r in postgres.latest_runs(pg)}
    assert runs["99_test"]["status"] == "succeeded"
    assert (runs["99_test"]["n_checks"], runs["99_test"]["n_failed"]) == (2, 0)


def test_readonly_role_selects_only_with_timeout(pg_dsn, pg):
    postgres.load_complaint_monthly(pg, _monthly())
    postgres.create_readonly_role(pg, "nycstay_test_ro", "first-pass")
    postgres.create_readonly_role(pg, "nycstay_test_ro", "pw-2")  # idempotent; new password
    ro_dsn = make_conninfo(pg_dsn, user="nycstay_test_ro", password="pw-2")
    try:
        with psycopg.connect(ro_dsn) as ro:
            assert ro.execute("SELECT count(*) FROM complaint_monthly").fetchone()[0] == 2
            timeout = "SELECT setting FROM pg_settings WHERE name = 'statement_timeout'"  # ms
            assert ro.execute(timeout).fetchone()[0] == str(QUERY_TIMEOUT_MS)
            with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
                ro.execute("DELETE FROM complaint_monthly")
    finally:
        # Roles are server-wide: revoke its grants in this database, then drop it.
        pg.rollback()
        pg.execute("DROP OWNED BY nycstay_test_ro")
        pg.execute("DROP ROLE nycstay_test_ro")
        pg.commit()
