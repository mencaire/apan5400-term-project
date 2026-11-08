"""Download and inventory Inside Airbnb NYC snapshots.

Each snapshot lives in its own dated folder under data/raw/inside_airbnb/nyc/. Files are
saved exactly as published (CC BY 4.0, https://insideairbnb.com/get-the-data/).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from nycstay.config import AIRBNB_URL_TEMPLATE, airbnb_snapshot_dir

# file name -> folder on the Inside Airbnb server ("data" = detailed, "visualisations" = small)
SNAPSHOT_FILES: dict[str, str] = {
    "listings.csv.gz": "data",
    "calendar.csv.gz": "data",
    "reviews.csv.gz": "data",
    "neighbourhoods.csv": "visualisations",
    "neighbourhoods.geojson": "visualisations",
}


def download_snapshot(snapshot: str, overwrite: bool = False, timeout: int = 300) -> list[Path]:
    """Download every file of one snapshot into its raw folder.

    Existing files are skipped unless overwrite=True, so the raw zone stays immutable.
    Inside Airbnb only keeps recent snapshots online; older ones must come from the
    archive request form, so a 404 here is reported rather than retried.
    """
    out_dir = airbnb_snapshot_dir(snapshot)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for file_name, folder in SNAPSHOT_FILES.items():
        target = out_dir / file_name
        if target.exists() and not overwrite:
            continue
        url = AIRBNB_URL_TEMPLATE.format(snapshot=snapshot, folder=folder, file=file_name)
        with requests.get(url, stream=True, timeout=timeout) as response:
            response.raise_for_status()
            tmp = target.with_suffix(target.suffix + ".part")
            with tmp.open("wb") as fh:
                for chunk in response.iter_content(chunk_size=1 << 20):
                    fh.write(chunk)
            tmp.rename(target)  # only a complete download gets the real name
        saved.append(target)
    return saved


def inventory(snapshots: tuple[str, ...] | list[str]) -> pd.DataFrame:
    """One row per expected file: whether it exists and its size on disk (MB)."""
    rows = []
    for snapshot in snapshots:
        for file_name in SNAPSHOT_FILES:
            path = airbnb_snapshot_dir(snapshot) / file_name
            rows.append(
                {
                    "snapshot": snapshot,
                    "file": file_name,
                    "exists": path.exists(),
                    "size_mb": round(path.stat().st_size / 1e6, 1) if path.exists() else None,
                }
            )
    return pd.DataFrame(rows)
