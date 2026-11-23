"""Check that this machine is set up like everyone else's. Run with `make doctor`.

Each check prints OK, WARN or FAIL with a one-line fix, so a teammate can get from a
fresh clone to a working setup without guessing. Nothing here changes the machine.
"""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass

from nycstay.config import (
    AIRBNB_SNAPSHOTS,
    PROJECT_ROOT,
    airbnb_snapshot_dir,
    get_settings,
    nyc311_export_dir,
)


@dataclass(frozen=True)
class Check:
    name: str
    status: str  # OK | WARN | FAIL
    detail: str


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


# Tool versions everyone must use. Python and Node come from the files that pin them
# (uv and npm read the same files); Java and uv are installed by hand, so they live here.
JAVA_MAJOR = 17  # Spark 4.0 also runs on 21, but the team standard (and CI) is 17
UV_MIN = (0, 13)  # same as [tool.uv] required-version in pyproject.toml
SETUP_HINT = "see docs/setup.md step 1"


def pinned_python() -> tuple[int, int]:
    """(3, 12) from .python-version."""
    major, minor = (PROJECT_ROOT / ".python-version").read_text().strip().split(".")[:2]
    return int(major), int(minor)


def pinned_node_major() -> int:
    """22 from web/.nvmrc."""
    return int((PROJECT_ROOT / "web" / ".nvmrc").read_text().strip().lstrip("v").split(".")[0])


def parse_version(text: str) -> tuple[int, ...]:
    """First dotted version number in a tool's output: 'v22.23.5' -> (22, 23, 5),
    'openjdk version "17.0.21" ...' -> (17, 0, 21), 'uv 0.13.7 (...)' -> (0, 13, 7)."""
    match = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", text)
    if not match:
        return ()
    return tuple(int(part) for part in match.groups() if part is not None)


def check_python() -> Check:
    want = pinned_python()
    name = f"Python {want[0]}.{want[1]}"
    version = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info[:2] == want:
        return Check(name, "OK", version)
    return Check(name, "FAIL", f"{version}; run `make setup` (uv installs the pinned Python)")


def check_uv() -> Check:
    name = f"uv {UV_MIN[0]}.{UV_MIN[1]}+"
    result = _run(["uv", "--version"])
    if result is None or result.returncode != 0:
        return Check(name, "FAIL", f"not found; {SETUP_HINT}")
    version = parse_version(result.stdout)
    shown = ".".join(map(str, version))
    if version[:2] < UV_MIN:
        return Check(name, "FAIL", f"found {shown}; run `uv self update` or `brew upgrade uv`")
    return Check(name, "OK", shown)


def check_java() -> Check:
    name = f"Java {JAVA_MAJOR} (Spark)"
    result = _run(["java", "-version"])
    if result is None or result.returncode != 0:
        return Check(name, "FAIL", f"not found; {SETUP_HINT}")
    version = parse_version(result.stderr + result.stdout)
    major = version[0] if version else 0
    if major == JAVA_MAJOR:
        return Check(name, "OK", ".".join(map(str, version)))
    if major > JAVA_MAJOR:
        return Check(name, "WARN", f"found Java {major}; Spark runs, but install {JAVA_MAJOR}")
    return Check(name, "FAIL", f"found Java {major}; install {JAVA_MAJOR} ({SETUP_HINT})")


def check_node() -> Check:
    want = pinned_node_major()
    name = f"Node.js {want} (web/)"
    result = _run(["node", "--version"])
    if result is None or result.returncode != 0:
        return Check(name, "FAIL", f"not found; {SETUP_HINT}")
    version = parse_version(result.stdout)
    shown = ".".join(map(str, version))
    if version[0] != want:
        return Check(
            name, "FAIL", f"found {shown}; npm refuses it, install Node {want} ({SETUP_HINT})"
        )
    if not (PROJECT_ROOT / "web" / "node_modules").exists():
        return Check(name, "WARN", f"{shown}; run `make setup` (installs web/node_modules)")
    return Check(name, "OK", shown)


def check_env_file() -> Check:
    if (PROJECT_ROOT / ".env").exists():
        return Check(".env file", "OK", "present")
    return Check(".env file", "FAIL", "missing; run `cp .env.example .env`")


def check_docker() -> Check:
    if shutil.which("docker") is None:
        return Check("Docker", "FAIL", "not installed; install Docker Desktop")
    result = _run(["docker", "info", "--format", "{{.ServerVersion}}"])
    if result is None or result.returncode != 0:
        return Check("Docker", "FAIL", "installed but not running; start Docker Desktop")
    return Check("Docker", "OK", f"engine {result.stdout.strip()}")


def _port_open(host: str, port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(2)
        return sock.connect_ex((host, port)) == 0


def check_mongo() -> Check:
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError

    settings = get_settings()
    try:
        client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=3000)
        version = client.server_info()["version"]
        counts = {c: client[settings.mongo_db][c].estimated_document_count()
                  for c in ("neighbourhoods", "listings")}  # fmt: skip
    except PyMongoError as exc:
        hint = "run `make up`" if "refused" in str(exc).lower() else "check MONGO_* in .env"
        return Check("MongoDB", "FAIL", f"{type(exc).__name__}; {hint}")
    loaded = ", ".join(f"{k}={v:,}" for k, v in counts.items())
    status = "OK" if all(counts.values()) else "WARN"
    note = "" if status == "OK" else " (empty until notebook 03 runs)"
    return Check("MongoDB", status, f"{version}; {loaded}{note}")


def check_postgres() -> Check:
    import psycopg

    try:
        with psycopg.connect(get_settings().postgres_dsn, connect_timeout=3) as conn:
            version = conn.execute("SHOW server_version").fetchone()[0]
            has_schema = conn.execute("SELECT to_regclass('etl_run') IS NOT NULL").fetchone()[0]
    except psycopg.OperationalError as exc:
        text = str(exc).lower()
        hint = "run `make up`" if "refused" in text else "check POSTGRES_* in .env"
        if "password" in text:
            hint = "password differs from the volume; run `make reset-db`"
        if "role" in text and "does not exist" in text:
            hint = "another PostgreSQL owns this port; pick a free POSTGRES_PORT in .env"
        return Check("PostgreSQL", "FAIL", hint)
    status = "OK" if has_schema else "WARN"
    return Check(
        "PostgreSQL",
        status,
        version + ("" if has_schema else "; schema missing, run `make reset-db`"),
    )


def check_airbnb_data() -> Check:
    from nycstay.extract.airbnb import SNAPSHOT_FILES

    missing = [f"{s}/{f}" for s in AIRBNB_SNAPSHOTS for f in SNAPSHOT_FILES
               if not (airbnb_snapshot_dir(s) / f).exists()]  # fmt: skip
    if missing:
        return Check("Inside Airbnb raw files", "WARN",
                     f"{len(missing)} missing; run notebook 01 (downloads them)")  # fmt: skip
    return Check("Inside Airbnb raw files", "OK", f"{len(AIRBNB_SNAPSHOTS)} snapshots")


def check_311_data() -> Check:
    folder = nyc311_export_dir()
    files = sorted(folder.glob("*.csv")) if folder.exists() else []
    if len(files) != 1:
        return Check(
            "NYC 311 export",
            "WARN",
            f"no CSV in {folder.relative_to(PROJECT_ROOT)}; see docs/setup.md step 4",
        )
    return Check("NYC 311 export", "OK", f"{files[0].stat().st_size / 1e9:.1f} GB")


CHECKS: list[Callable[[], Check]] = [
    check_python, check_uv, check_java, check_node, check_env_file,
    check_docker, check_mongo, check_postgres, check_airbnb_data, check_311_data,
]  # fmt: skip


def main() -> int:
    results = []
    for check in CHECKS:
        try:
            results.append(check())
        except Exception as exc:  # a broken check should not hide the others
            results.append(Check(check.__name__, "FAIL", f"{type(exc).__name__}: {exc}"))
    width = max(len(r.name) for r in results)
    for r in results:
        print(f"  [{r.status:<4}] {r.name:<{width}}  {r.detail}")
    failed = sum(r.status == "FAIL" for r in results)
    print(f"\n{failed} problem(s) found." if failed else "\nAll required checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
