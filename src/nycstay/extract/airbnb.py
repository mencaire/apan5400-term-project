"""Extract stage: download and inventory Inside Airbnb NYC snapshots.

Architecture: source -> data/raw (raw zone, immutable). Each snapshot lives in its own dated
folder, data/raw/inside_airbnb/nyc/<snapshot>/, saved exactly as published
(CC BY 4.0, https://insideairbnb.com/get-the-data/). Called by notebook 01_extract.

Skeleton: interfaces only. Implement after the job split.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

# file name -> folder on the Inside Airbnb server ("data" = detailed, "visualisations" = small)
SNAPSHOT_FILES: dict[str, str] = {
    "listings.csv.gz": "data",
    "calendar.csv.gz": "data",
    "reviews.csv.gz": "data",
    "neighbourhoods.csv": "visualisations",
    "neighbourhoods.geojson": "visualisations",
}


# TODO(Minqi Peng, package A): implement download_snapshot; see the docstring.
def download_snapshot(snapshot: str, overwrite: bool = False, timeout: int = 300) -> list[Path]:
    """Download every file in SNAPSHOT_FILES for one snapshot into its raw folder.

    URL: config.AIRBNB_URL_TEMPLATE; folder: config.airbnb_snapshot_dir(snapshot).
    Skip files that already exist unless overwrite=True (the raw zone is immutable).
    Write to a .part file and rename when complete. Returns the paths actually saved.
    """
    raise NotImplementedError


# TODO(Minqi Peng, package A): implement inventory; see the docstring.
def inventory(snapshots: tuple[str, ...] | list[str]) -> pd.DataFrame:
    """One row per expected file: snapshot, file, exists (bool), size_mb (float or None)."""
    raise NotImplementedError
