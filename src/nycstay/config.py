"""Project-wide settings: data paths, the analysis window, and connection details.

Every notebook and module reads settings from here, so a path or a date changes in one
place. Secrets come from environment variables (see .env.example), never from code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# --- Data lake zones (medallion layout) -------------------------------------------------
DATA_DIR = Path(os.getenv("NYCSTAY_DATA_DIR", PROJECT_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"  # bronze: files exactly as downloaded; never edited
CURATED_DIR = DATA_DIR / "curated"  # silver: cleaned, typed Parquet
GOLD_DIR = DATA_DIR / "gold"  # gold: aggregates and documents the app serves

AIRBNB_RAW_DIR = RAW_DIR / "inside_airbnb" / "nyc"
NYC311_RAW_DIR = RAW_DIR / "nyc_311"

# Parquet datasets written by notebook 02 and read by notebook 03 (one folder each).
CURATED_LISTINGS = CURATED_DIR / "airbnb_listings"  # partitioned by snapshot_date
CURATED_AVAILABILITY = CURATED_DIR / "airbnb_availability"  # primary snapshot
CURATED_REVIEWS = CURATED_DIR / "airbnb_recent_reviews"  # primary snapshot
CURATED_311 = CURATED_DIR / "nyc311_requests"  # partitioned by month
GOLD_SCORES = GOLD_DIR / "neighbourhood_scores"  # neighbourhood x room type
GOLD_COMPLAINT_MONTHLY = GOLD_DIR / "complaint_monthly"  # neighbourhood x month x group
GOLD_LISTING_DOCS = GOLD_DIR / "listing_docs"  # one row per listing, Mongo-ready

# --- Sources ----------------------------------------------------------------------------
# Inside Airbnb snapshots we use, newest first. Folder names are scrape dates.
AIRBNB_SNAPSHOTS: tuple[str, ...] = ("2026-09-14", "2025-12-04")
PRIMARY_SNAPSHOT = AIRBNB_SNAPSHOTS[0]  # drives prices, scores, and listing documents
AIRBNB_URL_TEMPLATE = (
    "https://data.insideairbnb.com/united-states/ny/new-york-city/{snapshot}/{folder}/{file}"
)

# Full 311 export from NYC Open Data (2020-present, all columns), downloaded on this date.
NYC311_EXPORT_DATE = "2026-11-06"
NYC311_SODA_URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"

# 311 analysis window: the 24 whole calendar months before the primary snapshot month, so
# complaint counts describe the same period as the listings they are compared with, and
# every month in the monthly series is complete (no half months at either end).
WINDOW_START = date(2024, 9, 1)
WINDOW_END = date(2026, 8, 31)
WINDOW_MONTHS = (
    (WINDOW_END.year - WINDOW_START.year) * 12 + WINDOW_END.month - WINDOW_START.month + 1
)

# NYC bounding box (lon/lat) used to drop 311 points with bad coordinates.
NYC_BBOX = {"min_lon": -74.26, "max_lon": -73.69, "min_lat": 40.49, "max_lat": 40.92}

# Nightly prices outside this range are flagged as outliers and kept out of medians.
PRICE_MIN, PRICE_MAX = 20.0, 2000.0

# A neighbourhood needs at least this many priced listings to get a score (fewer is too noisy).
MIN_PRICED_LISTINGS = 5

# Evidence notebook: "quiet" = the lowest quarter of neighbourhoods by 311 complaints per km2.
QUIET_QUANTILE = 0.25

# Livability groups for 311 complaints (rules live in transform/nyc311.py).
COMPLAINT_GROUPS = ("noise", "sanitation", "heat_hot_water", "rodents_pests", "other")

# --- Web app (FastAPI + the web/ front end) ---------------------------------------------
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
# The built front end (`npm run build` in web/). The API serves it at / when it exists.
WEB_DIST_DIR = PROJECT_ROOT / "web" / "dist"
# Every database call made by the API gives up after this long (MongoDB maxTimeMS,
# PostgreSQL statement_timeout), so one slow query can't hang the demo.
QUERY_TIMEOUT_MS = 2_000

# --- LLM agent chat (FR7, api/agent.py) -------------------------------------------------
# Gemini model the agent uses (GEMINI_API_KEY in .env turns the agent on).
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
AGENT_MAX_STEPS = 6  # model calls per question; the last one must answer without tools
AGENT_MAX_ROWS = 10  # most rows one tool call hands to the model
AGENT_TIMEOUT_MS = 30_000  # one Gemini request gives up after this long


@dataclass(frozen=True)
class Settings:
    """Connection settings read from the environment (.env)."""

    postgres_dsn: str
    mongo_uri: str
    mongo_db: str
    socrata_app_token: str | None
    spark_driver_memory: str
    api_postgres_dsn: str
    api_mongo_uri: str
    # The read-only users themselves (unquoted), for notebook 03 to create them
    api_postgres_user: str = "nycstay_api"
    api_postgres_password: str = "change-me-too"
    api_mongo_user: str = "nycstay_api"
    api_mongo_password: str = "change-me-too"
    gemini_api_key: str | None = None


def get_settings() -> Settings:
    """Build Settings from environment variables, with local Docker defaults."""
    pg_user = os.getenv("POSTGRES_USER", "nycstay")
    pg_password = quote_plus(os.getenv("POSTGRES_PASSWORD", "change-me"))
    pg_host = os.getenv("POSTGRES_HOST", "localhost")
    pg_port = os.getenv("POSTGRES_PORT", "5433")
    pg_db = os.getenv("POSTGRES_DB", "nycstay")

    mongo_user = quote_plus(os.getenv("MONGO_USER", "nycstay"))
    mongo_password = quote_plus(os.getenv("MONGO_PASSWORD", "change-me"))
    mongo_host = os.getenv("MONGO_HOST", "localhost")
    mongo_port = os.getenv("MONGO_PORT", "27018")

    # Defaults match .env.example, for a .env made before these variables existed
    api_pg_user_raw = os.getenv("API_POSTGRES_USER", "nycstay_api")
    api_pg_password_raw = os.getenv("API_POSTGRES_PASSWORD", "change-me-too")
    api_mongo_user_raw = os.getenv("API_MONGO_USER", "nycstay_api")
    api_mongo_password_raw = os.getenv("API_MONGO_PASSWORD", "change-me-too")
    api_pg_user, api_pg_password = quote_plus(api_pg_user_raw), quote_plus(api_pg_password_raw)
    api_mongo_user = quote_plus(api_mongo_user_raw)
    api_mongo_password = quote_plus(api_mongo_password_raw)

    return Settings(
        postgres_dsn=f"postgresql://{pg_user}:{pg_password}@{pg_host}:{pg_port}/{pg_db}",
        mongo_uri=f"mongodb://{mongo_user}:{mongo_password}@{mongo_host}:{mongo_port}/",
        mongo_db=os.getenv("MONGO_DB", "nycstay"),
        socrata_app_token=os.getenv("SOCRATA_APP_TOKEN") or None,
        spark_driver_memory=os.getenv("SPARK_DRIVER_MEMORY", "6g"),
        api_postgres_dsn=(
            f"postgresql://{api_pg_user}:{api_pg_password}@{pg_host}:{pg_port}/{pg_db}"
        ),
        api_mongo_uri=(
            f"mongodb://{api_mongo_user}:{api_mongo_password}"
            f"@{mongo_host}:{mongo_port}/?authSource=admin"
        ),
        api_postgres_user=api_pg_user_raw,
        api_postgres_password=api_pg_password_raw,
        api_mongo_user=api_mongo_user_raw,
        api_mongo_password=api_mongo_password_raw,
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
    )


def airbnb_snapshot_dir(snapshot: str) -> Path:
    """Raw folder for one Inside Airbnb snapshot, e.g. data/raw/inside_airbnb/nyc/2026-09-14."""
    return AIRBNB_RAW_DIR / snapshot


def nyc311_export_dir(export_date: str = NYC311_EXPORT_DATE) -> Path:
    """Raw folder for one 311 export, e.g. data/raw/nyc_311/2026-11-06."""
    return NYC311_RAW_DIR / export_date
