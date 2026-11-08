"""NYC 311 service requests: locate the bulk export and query the SODA API.

Two ways in:
  * Bulk export (what we use): the full 2020-present CSV downloaded from NYC Open Data,
    stored unchanged in data/raw/nyc_311/<export date>/. Spark filters it later.
  * SODA API (for checks and incremental refreshes): https://dev.socrata.com/
"""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path

import requests

from nycstay.config import NYC311_SODA_URL, get_settings, nyc311_export_dir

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


def find_export_file(export_date: str | None = None) -> Path:
    """Path of the bulk CSV export for a given download date (the only CSV in its folder)."""
    folder = nyc311_export_dir(export_date) if export_date else nyc311_export_dir()
    files = sorted(folder.glob("*.csv"))
    if len(files) != 1:
        raise FileNotFoundError(f"Expected exactly one CSV in {folder}, found {len(files)}")
    return files[0]


def read_header(path: Path) -> list[str]:
    """Column names of a CSV export (first line only, so it is instant on a 16 GB file)."""
    with path.open(encoding="utf-8") as fh:
        return [name.strip('"') for name in fh.readline().rstrip("\n").split('","')]


def _headers() -> dict[str, str]:
    token = get_settings().socrata_app_token
    return {"X-App-Token": token} if token else {}


def _window_clause(start: date, end: date) -> str:
    return f"created_date between '{start.isoformat()}T00:00:00' and '{end.isoformat()}T23:59:59'"


def count_rows_api(start: date, end: date, timeout: int = 120) -> int:
    """Number of 311 requests created between start and end (inclusive), from the API."""
    response = requests.get(
        NYC311_SODA_URL.replace(".csv", ".json"),
        params={"$select": "count(*) AS n", "$where": _window_clause(start, end)},
        headers=_headers(),
        timeout=timeout,
    )
    response.raise_for_status()
    return int(response.json()[0]["n"])


def fetch_window(
    start: date,
    end: date,
    out_dir: Path,
    page_size: int = 500_000,
    pause_s: float = 1.0,
    timeout: int = 300,
) -> list[Path]:
    """Download a date window from the API as numbered CSV parts (resumable).

    Pages are ordered by unique_key so paging has no gaps or duplicates. Parts already on
    disk are skipped, so a failed run can simply be restarted.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    parts, offset = [], 0
    while True:
        part = out_dir / f"part_{offset // page_size:04d}.csv"
        if part.exists():
            parts.append(part)
            offset += page_size
            continue
        params = {
            "$select": ",".join(API_FIELDS),
            "$where": _window_clause(start, end),
            "$order": "unique_key",
            "$limit": page_size,
            "$offset": offset,
        }
        response = requests.get(NYC311_SODA_URL, params=params, headers=_headers(), timeout=timeout)
        response.raise_for_status()
        if response.text.count("\n") <= 1:  # header only: no more rows
            break
        part.write_text(response.text, encoding="utf-8")
        parts.append(part)
        offset += page_size
        time.sleep(pause_s)  # be polite to the public API
    return parts
