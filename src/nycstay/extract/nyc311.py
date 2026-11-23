"""Extract stage: NYC 311 service requests (bulk export + SODA API).

Architecture: source -> data/raw (raw zone, immutable). Two ways in:
  * Bulk export (main path): the full 2020-present CSV (~16 GB) from NYC Open Data,
    stored unchanged in data/raw/nyc_311/<export date>/. Spark filters it in notebook 02.
  * SODA API (checks and refreshes only): https://dev.socrata.com/
Called by notebook 01_extract; KEEP_COLUMNS is also used by transform/nyc311.py.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

# Columns we keep, as (API field name, header in the bulk export). The export uses display
# names, and some changed over time, e.g. "Problem (formerly Complaint Type)".
KEEP_COLUMNS: list[tuple[str, str]] = [
    ("unique_key", "Unique Key"),
    ("created_date", "Created Date"),
    ("closed_date", "Closed Date"),
    ("agency", "Agency"),
    ("complaint_type", "Problem (formerly Complaint Type)"),
    ("descriptor", "Problem Detail (formerly Descriptor)"),
    ("status", "Status"),
    ("incident_zip", "Incident Zip"),
    ("borough", "Borough"),
    ("community_board", "Community Board"),
    ("latitude", "Latitude"),
    ("longitude", "Longitude"),
]
API_FIELDS = [api for api, _ in KEEP_COLUMNS]


# TODO(Minqi Peng, package A): implement find_export_file; see the docstring.
def find_export_file(export_date: str | None = None) -> Path:
    """Path of the bulk CSV in config.nyc311_export_dir(export_date).

    Raise FileNotFoundError unless the folder holds exactly one CSV.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package A): implement read_header; see the docstring.
def read_header(path: Path) -> list[str]:
    """Column names of a CSV export, reading only the first line (the file is 16 GB)."""
    raise NotImplementedError


# TODO(Minqi Peng, package A): implement count_rows_api; see the docstring.
def count_rows_api(start: date, end: date, timeout: int = 120) -> int:
    """Number of 311 requests created between start and end (inclusive), from the SODA API.

    Use config.NYC311_SODA_URL and the optional SOCRATA_APP_TOKEN (X-App-Token header).
    Notebook 01 uses this to cross-check the expected row count.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package A): implement fetch_window; see the docstring.
def fetch_window(
    start: date,
    end: date,
    out_dir: Path,
    page_size: int = 500_000,
    pause_s: float = 1.0,
    timeout: int = 300,
) -> list[Path]:
    """Download a date window from the API as numbered CSV parts (resumable).

    Select API_FIELDS, order by unique_key so pages have no gaps or duplicates, and skip
    parts already on disk so a failed run can restart. Optional: the bulk export is the
    main path.
    """
    raise NotImplementedError
