"""Extract stage: download and inventory Inside Airbnb NYC snapshots.

Architecture: source -> data/raw (raw zone, immutable). Each snapshot lives in its own dated
folder, data/raw/inside_airbnb/nyc/<snapshot>/, saved exactly as published
(CC BY 4.0, https://insideairbnb.com/get-the-data/). Called by notebook 01_extract.

Downloads stream to a .part file that is renamed only once complete, so a file in the raw
zone is either whole or absent, and re-running the notebook skips what is already there.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from nycstay import config

# file name -> folder on the Inside Airbnb server ("data" = detailed, "visualisations" = small)
SNAPSHOT_FILES: dict[str, str] = {
    "listings.csv.gz": "data",
    "calendar.csv.gz": "data",
    "reviews.csv.gz": "data",
    "neighbourhoods.csv": "visualisations",
    "neighbourhoods.geojson": "visualisations",
}


def download_snapshot(snapshot: str, overwrite: bool = False, timeout: int = 300) -> list[Path]:
    """Download every file in SNAPSHOT_FILES for one snapshot into its raw folder.

    URL: config.AIRBNB_URL_TEMPLATE; folder: config.airbnb_snapshot_dir(snapshot).
    Skip files that already exist unless overwrite=True (the raw zone is immutable).
    Write to a .part file and rename when complete. Returns the paths actually saved.
    """
    folder = config.airbnb_snapshot_dir(snapshot)
    folder.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    with requests.Session() as session:
        for file, server_folder in SNAPSHOT_FILES.items():
            target = folder / file
            if target.exists() and not overwrite:
                continue
            url = config.AIRBNB_URL_TEMPLATE.format(
                snapshot=snapshot, folder=server_folder, file=file
            )
            _download(session, url, target, timeout)
            saved.append(target)
    return saved


def _download(session: requests.Session, url: str, target: Path, timeout: int) -> None:
    """Stream url to target via target.part; the .part file is removed if anything fails."""
    part = target.with_name(target.name + ".part")
    try:
        with session.get(url, stream=True, timeout=timeout) as response:
            response.raise_for_status()
            with part.open("wb") as fh:
                for chunk in response.iter_content(chunk_size=1 << 20):
                    fh.write(chunk)
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def inventory(snapshots: tuple[str, ...] | list[str]) -> pd.DataFrame:
    """One row per expected file: snapshot, file, exists (bool), size_mb (float or None)."""
    rows = []
    for snapshot in snapshots:
        for file in SNAPSHOT_FILES:
            path = config.airbnb_snapshot_dir(snapshot) / file
            exists = path.is_file()
            size_mb = round(path.stat().st_size / 1e6, 3) if exists else None
            rows.append({"snapshot": snapshot, "file": file, "exists": exists, "size_mb": size_mb})
    return pd.DataFrame(rows, columns=["snapshot", "file", "exists", "size_mb"])
