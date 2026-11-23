"""Extract stage: NYC 311 service requests (bulk export + SODA API).

Architecture: source -> data/raw (raw zone, immutable). Two ways in:
  * Bulk export (main path): the full 2020-present CSV (~16 GB) from NYC Open Data,
    stored unchanged in data/raw/nyc_311/<export date>/. Spark filters it in notebook 02.
  * SODA API (checks and refreshes only): https://dev.socrata.com/
Called by notebook 01_extract; KEEP_COLUMNS is also used by transform/nyc311.py.

The analysis window is inclusive of both end dates: every request created on any day from
start to end, i.e. created_date >= start and created_date < end + 1 day.
"""

from __future__ import annotations

import csv
import io
import math
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from nycstay import config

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
    """Path of the bulk CSV in config.nyc311_export_dir(export_date).

    Raise FileNotFoundError unless the folder holds exactly one CSV.
    """
    folder = config.nyc311_export_dir(export_date or config.NYC311_EXPORT_DATE)
    files = sorted(folder.glob("*.csv")) if folder.is_dir() else []
    if len(files) != 1:
        found = ", ".join(f.name for f in files) or "none"
        raise FileNotFoundError(f"expected exactly one CSV in {folder}, found {found}")
    return files[0]


def read_header(path: Path) -> list[str]:
    """Column names of a CSV export, reading only the first line (the file is 16 GB)."""
    # utf-8-sig drops a byte-order mark if the export has one; csv handles the quoting.
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader([fh.readline()]), [])


def missing_columns(header: list[str]) -> list[str]:
    """KEEP_COLUMNS export headers that are not in header (an empty list means all present)."""
    present = set(header)
    return [name for _, name in KEEP_COLUMNS if name not in present]


def window_where(start: date, end: date) -> str:
    """SoQL filter for requests created from start to end, both days included."""
    if end < start:
        raise ValueError(f"window end {end} is before start {start}")
    after_end = end + timedelta(days=1)
    return (
        f"created_date >= '{start.isoformat()}T00:00:00'"
        f" AND created_date < '{after_end.isoformat()}T00:00:00'"
    )


def _headers() -> dict[str, str]:
    token = config.get_settings().socrata_app_token
    return {"X-App-Token": token} if token else {}


def _get_csv(session: requests.Session, params: dict[str, str], timeout: int) -> str:
    response = session.get(
        config.NYC311_SODA_URL, params=params, headers=_headers(), timeout=timeout
    )
    response.raise_for_status()
    return response.text


def count_rows_api(start: date, end: date, timeout: int = 120) -> int:
    """Number of 311 requests created between start and end (inclusive), from the SODA API.

    Use config.NYC311_SODA_URL and the optional SOCRATA_APP_TOKEN (X-App-Token header).
    Notebook 01 uses this to cross-check the expected row count.
    """
    params = {"$select": "count(*) AS n", "$where": window_where(start, end)}
    with requests.Session() as session:
        text = _get_csv(session, params, timeout)
    rows = list(csv.DictReader(io.StringIO(text)))
    if len(rows) != 1 or "n" not in rows[0]:
        raise ValueError(f"unexpected count response from the SODA API: {text[:200]!r}")
    return int(rows[0]["n"])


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

    The number of pages comes from count_rows_api, so every part except the last holds
    exactly page_size rows. Each part is written to a .part file and renamed when complete.
    Returns every part path for the window (downloaded now or already on disk), in order.
    """
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    total = count_rows_api(start, end, timeout=timeout)
    n_pages = math.ceil(total / page_size)
    width = max(4, len(str(n_pages)))
    stem = f"nyc311_{start.isoformat()}_{end.isoformat()}"
    base = {
        "$select": ",".join(API_FIELDS),
        "$where": window_where(start, end),
        "$order": "unique_key",
        "$limit": str(page_size),
    }
    parts: list[Path] = []
    with requests.Session() as session:
        for page in range(n_pages):
            target = out_dir / f"{stem}_part{page:0{width}d}.csv"
            parts.append(target)
            if target.exists():
                continue
            text = _get_csv(session, {**base, "$offset": str(page * page_size)}, timeout)
            tmp = target.with_name(target.name + ".part")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(target)
            if pause_s and page < n_pages - 1:
                time.sleep(pause_s)
    return parts
