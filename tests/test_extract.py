"""Extract stage (package A). No network: HTTP calls go to a fake requests.Session."""

from __future__ import annotations

from datetime import date

import pytest
import requests

from nycstay import config
from nycstay.extract import airbnb, nyc311


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200, fail_after: int | None = None):
        self.body, self.status, self.fail_after = body, status, fail_after

    @property
    def text(self) -> str:
        return self.body.decode()

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(f"{self.status}")

    def iter_content(self, chunk_size: int = 1):
        yield self.body[: self.fail_after]
        if self.fail_after is not None:
            raise requests.ConnectionError("connection dropped")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeSession:
    """Records every GET; `respond(url, params)` decides the response."""

    def __init__(self, respond):
        self.respond, self.calls = respond, []

    def get(self, url, params=None, headers=None, **kwargs):
        self.calls.append({"url": url, "params": params or {}, "headers": headers or {}})
        return self.respond(url, params or {})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def raw_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "AIRBNB_RAW_DIR", tmp_path / "inside_airbnb" / "nyc")
    monkeypatch.setattr(config, "NYC311_RAW_DIR", tmp_path / "nyc_311")
    return tmp_path


def use_session(monkeypatch, module, respond) -> FakeSession:
    session = FakeSession(respond)
    monkeypatch.setattr(module.requests, "Session", lambda: session)
    return session


# --- Inside Airbnb ----------------------------------------------------------------------
def test_download_snapshot_saves_every_file(raw_dirs, monkeypatch):
    session = use_session(monkeypatch, airbnb, lambda url, p: FakeResponse(url.encode()))
    saved = airbnb.download_snapshot("2026-09-14")

    folder = config.airbnb_snapshot_dir("2026-09-14")
    assert sorted(p.name for p in saved) == sorted(airbnb.SNAPSHOT_FILES)
    assert not list(folder.glob("*.part"))
    listings_url = session.calls[0]["url"]
    assert listings_url == (
        "https://data.insideairbnb.com/united-states/ny/new-york-city/"
        "2026-09-14/data/listings.csv.gz"
    )
    assert (folder / "listings.csv.gz").read_text() == listings_url
    geojson = (folder / "neighbourhoods.geojson").read_text()
    assert "/visualisations/neighbourhoods.geojson" in geojson


def test_download_snapshot_skips_existing_files(raw_dirs, monkeypatch):
    folder = config.airbnb_snapshot_dir("2026-09-14")
    folder.mkdir(parents=True)
    (folder / "listings.csv.gz").write_text("already here")
    session = use_session(monkeypatch, airbnb, lambda url, p: FakeResponse(b"new"))

    saved = airbnb.download_snapshot("2026-09-14")
    assert len(saved) == len(airbnb.SNAPSHOT_FILES) - 1
    assert (folder / "listings.csv.gz").read_text() == "already here"
    assert not any(c["url"].endswith("listings.csv.gz") for c in session.calls)

    airbnb.download_snapshot("2026-09-14", overwrite=True)
    assert (folder / "listings.csv.gz").read_text() == "new"


@pytest.mark.parametrize("response", [FakeResponse(b"", 404), FakeResponse(b"half", fail_after=2)])
def test_failed_download_leaves_nothing_behind(raw_dirs, monkeypatch, response):
    use_session(monkeypatch, airbnb, lambda url, p: response)
    with pytest.raises(requests.RequestException):
        airbnb.download_snapshot("2026-09-14")
    assert list(config.airbnb_snapshot_dir("2026-09-14").iterdir()) == []


def test_inventory_lists_every_expected_file(raw_dirs):
    folder = config.airbnb_snapshot_dir("2026-09-14")
    folder.mkdir(parents=True)
    (folder / "listings.csv.gz").write_bytes(b"x" * 2_500_000)

    table = airbnb.inventory(["2026-09-14", "2025-12-04"])
    assert list(table.columns) == ["snapshot", "file", "exists", "size_mb"]
    assert len(table) == 2 * len(airbnb.SNAPSHOT_FILES)
    assert table["exists"].sum() == 1
    row = table[table["exists"]].iloc[0]
    assert (row["snapshot"], row["file"], row["size_mb"]) == ("2026-09-14", "listings.csv.gz", 2.5)
    assert table.loc[~table["exists"], "size_mb"].isna().all()


# --- NYC 311 export ---------------------------------------------------------------------
def test_find_export_file_needs_exactly_one_csv(raw_dirs):
    with pytest.raises(FileNotFoundError):
        nyc311.find_export_file("2026-11-06")  # folder missing
    folder = config.nyc311_export_dir("2026-11-06")
    folder.mkdir(parents=True)
    (folder / "notes.txt").write_text("not a csv")
    with pytest.raises(FileNotFoundError):
        nyc311.find_export_file("2026-11-06")
    (folder / "export.csv").write_text("a,b\n")
    assert nyc311.find_export_file("2026-11-06") == folder / "export.csv"
    (folder / "second.csv").write_text("a,b\n")
    with pytest.raises(FileNotFoundError, match="exactly one"):
        nyc311.find_export_file("2026-11-06")


def test_find_export_file_defaults_to_config_date(raw_dirs):
    folder = config.nyc311_export_dir()
    folder.mkdir(parents=True)
    (folder / "export.csv").write_text("a\n")
    assert nyc311.find_export_file() == folder / "export.csv"


def test_read_header_parses_quoted_names_and_bom(tmp_path):
    path = tmp_path / "export.csv"
    path.write_text(
        '﻿"Unique Key","Problem (formerly Complaint Type)","City, State"\n1,Noise,"NY, NY"\n',
        encoding="utf-8",
    )
    assert nyc311.read_header(path) == [
        "Unique Key",
        "Problem (formerly Complaint Type)",
        "City, State",
    ]


def test_missing_columns():
    full = [name for _, name in nyc311.KEEP_COLUMNS] + ["Agency Name"]
    assert nyc311.missing_columns(full) == []
    assert nyc311.missing_columns(full[1:]) == ["Unique Key"]


# --- SODA API ---------------------------------------------------------------------------
def test_window_where_includes_both_end_days():
    where = nyc311.window_where(date(2024, 9, 15), date(2026, 9, 14))
    assert where == (
        "created_date >= '2024-09-15T00:00:00' AND created_date < '2026-09-15T00:00:00'"
    )
    with pytest.raises(ValueError):
        nyc311.window_where(date(2026, 1, 2), date(2026, 1, 1))


def test_count_rows_api_parses_csv_and_sends_token(monkeypatch):
    monkeypatch.setenv("SOCRATA_APP_TOKEN", "test-token")
    session = use_session(monkeypatch, nyc311, lambda url, p: FakeResponse(b'"n"\n"7512345"\n'))

    assert nyc311.count_rows_api(date(2024, 9, 15), date(2026, 9, 14)) == 7_512_345
    call = session.calls[0]
    assert call["url"] == config.NYC311_SODA_URL
    assert call["headers"] == {"X-App-Token": "test-token"}
    assert "2026-09-15T00:00:00" in call["params"]["$where"]


def test_count_rows_api_rejects_unexpected_response(monkeypatch):
    use_session(monkeypatch, nyc311, lambda url, p: FakeResponse(b"<html>error</html>"))
    with pytest.raises(ValueError):
        nyc311.count_rows_api(date(2024, 9, 15), date(2026, 9, 14))


def soda_fake(total: int):
    """Fake SODA endpoint holding `total` rows with unique_key 1..total."""

    def respond(url, params):
        if params["$select"].startswith("count("):
            return FakeResponse(f'"n"\n"{total}"\n'.encode())
        offset, limit = int(params["$offset"]), int(params["$limit"])
        keys = range(offset + 1, min(offset + limit, total) + 1)
        return FakeResponse(("unique_key\n" + "".join(f"{k}\n" for k in keys)).encode())

    return respond


def test_fetch_window_pages_and_resumes(tmp_path, monkeypatch):
    monkeypatch.delenv("SOCRATA_APP_TOKEN", raising=False)
    start, end, out = date(2026, 1, 1), date(2026, 1, 31), tmp_path / "api"
    session = use_session(monkeypatch, nyc311, soda_fake(total=25))

    parts = nyc311.fetch_window(start, end, out, page_size=10, pause_s=0)
    assert [p.name for p in parts] == [
        f"nyc311_2026-01-01_2026-01-31_part000{i}.csv" for i in range(3)
    ]
    keys = [int(line) for p in parts for line in p.read_text().splitlines()[1:]]
    assert keys == list(range(1, 26))
    page_params = [c["params"] for c in session.calls if "$offset" in c["params"]]
    assert [p["$offset"] for p in page_params] == ["0", "10", "20"]
    assert all(p["$order"] == "unique_key" for p in page_params)
    assert page_params[0]["$select"] == ",".join(nyc311.API_FIELDS)

    parts[1].unlink()  # simulate a run that stopped after part 0
    session.calls.clear()
    assert nyc311.fetch_window(start, end, out, page_size=10, pause_s=0) == parts
    assert [c["params"].get("$offset") for c in session.calls if "$offset" in c["params"]] == ["10"]
    assert not list(out.glob("*.part"))


def test_fetch_window_empty_window_writes_nothing(tmp_path, monkeypatch):
    use_session(monkeypatch, nyc311, soda_fake(total=0))
    assert nyc311.fetch_window(date(2026, 1, 1), date(2026, 1, 1), tmp_path, pause_s=0) == []
