# Team setup guide

Goal: every teammate runs **the same versions** of Python packages, MongoDB, PostgreSQL,
and Spark, on macOS or Windows, with one checklist. Budget about 30 minutes, plus
download time for the data.

## What is pinned, and where

| Piece | How it is kept the same for everyone | File |
|---|---|---|
| Python 3.12 | uv reads it and installs it if missing | `.python-version` |
| Python packages (PySpark 4.0, pymongo, Flask…) | exact versions locked, installed with `uv sync` | `uv.lock` |
| MongoDB 7.0.14, PostgreSQL 16.4 | Docker images pinned to exact tags; nobody installs them locally | `docker-compose.yml` |
| Database schema | applied automatically on first start | `sql/001_metadata_schema.sql` |
| Ports, users, passwords | one template, copied to a private `.env` | `.env.example` |
| Java 17 (for Spark) | installed once per laptop (step 2) | n/a |

You do **not** install MongoDB or PostgreSQL yourself. Docker runs them in containers.
Their data lives in Docker volumes on your laptop, so each teammate has a private copy
and nobody can break anyone else's database.

## 1. Install the tools

| | macOS | Windows |
|---|---|---|
| Shell | Terminal | **WSL 2 (Ubuntu)**: `wsl --install` in an admin PowerShell, then reboot. Do every later step *inside* Ubuntu, and clone the repo under `~/`, not `/mnt/c/` (much faster). |
| Docker | [Docker Desktop](https://www.docker.com/products/docker-desktop/) | Docker Desktop with "Use the WSL 2 based engine" and WSL integration for Ubuntu turned on |
| uv | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| make, git | `xcode-select --install` | `sudo apt update && sudo apt install -y make git` |

Why WSL on Windows: Spark on native Windows needs extra Hadoop binaries (`winutils.exe`),
and `make` is missing there. Inside WSL, the setup is the same as on Linux and macOS.

## 2. Install Java 17 (Spark needs it)

| macOS | Windows (inside WSL) |
|---|---|
| `brew install openjdk@17` and then `sudo ln -sfn $(brew --prefix)/opt/openjdk@17/libexec/openjdk.jdk /Library/Java/JavaVirtualMachines/openjdk-17.jdk` | `sudo apt install -y openjdk-17-jre-headless` |

Check with `java -version`. It should print version 17 or 21.

## 3. Get the code and the environment

```bash
git clone <repo-url> apan5400-term-project && cd apan5400-term-project
make setup     # .venv from uv.lock, Jupyter kernel "Python (nycstay)", .env from template
make up        # starts MongoDB and PostgreSQL in Docker (first run pulls ~1.6 GB of images)
make doctor    # checks everything below and tells you how to fix what fails
```

Expected `make doctor` output on a ready machine: `OK` on every line. MongoDB shows `WARN
... empty` until notebook 03 has run, and that is fine.

## 4. Ports and passwords

The containers are published on **5433 (PostgreSQL)** and **27018 (MongoDB)**, not the
usual 5432 and 27017. Many laptops already run a local PostgreSQL or MongoDB on the
default ports. If they did, `localhost:5432` would reach that server instead of ours,
which gives confusing errors like `role "nycstay" does not exist`. If 5433 or 27018 is
also taken, change `POSTGRES_PORT` or `MONGO_PORT` in your `.env` and run `make up` again.

The passwords in `.env` only protect databases on your own laptop and are never
committed, so the default `change-me` is fine. If you change a password **after** the
first `make up`, run `make reset-db`. The volume keeps the old password otherwise.

## 5. Get the data (not in git)

| Data | Size | How |
|---|---|---|
| Inside Airbnb, snapshots 2026-09-14 and 2025-12-04 | ~330 MB | Notebook 01 downloads them into `data/raw/inside_airbnb/nyc/<date>/` |
| NYC 311 export, 2020 to present, downloaded 2026-11-06 | 16 GB | Copy it from the team drive into `data/raw/nyc_311/2026-11-06/`. Do not re-export it: a new export has different rows, and our numbers would no longer match. |

Raw files are never edited. See [data/README.md](../data/README.md).

**Shortcut for teammates who work on the app, not the pipeline:** one person runs
notebooks 01-02 (Spark, 16 GB input) and shares the folder `data/gold/` (a few MB) on the
team drive. Everyone else copies it into their own `data/gold/` and runs only notebook
03 to fill their local MongoDB and PostgreSQL. You do not need Java or the 311 file for
that path.

## 6. Daily use

| Command | What it does |
|---|---|
| `make up` / `make down` | start or stop the databases (data is kept) |
| `make lab` | JupyterLab; pick the kernel "Python (nycstay)" |
| `make serve` | API and web page at http://localhost:5000 |
| `make mongo-shell`, `make psql` | database shells inside the containers |
| `make test`, `make lint` | run before every push |
| `make reset-db` | wipe both databases, then re-run notebook 03 |

GUI clients (optional):
- MongoDB Compass: `mongodb://nycstay:change-me@localhost:27018/?authSource=admin`
- DBeaver or pgAdmin: host `localhost`, port `5433`, database, user, and password from `.env`

## 7. Team rules that keep environments identical

1. Add a package with `uv add <name>` (or `uv add --optional dev <name>`). This updates
   `pyproject.toml` and `uv.lock` together. Commit both. Teammates run `make setup` after
   pulling.
2. Never `pip install` into the project's `.venv` by hand. It drifts from the lock file.
3. Change a database version only in `docker-compose.yml`, in its own commit, and tell the
   team. Everyone then runs `make reset-db` and notebook 03.
4. Schema changes go in a new numbered file in `sql/` (`002_...sql`) and must be safe to
   run twice. Every notebook run applies the schema, so a teammate's existing database
   picks the change up.
5. Notebook outputs are stripped on commit (nbstripout), so diffs stay readable and data
   never lands in git.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Unable to locate a Java Runtime` / Spark `JAVA_GATEWAY_EXITED` | Step 2; open a new terminal afterwards |
| `connection refused` on 5433/27018 | `make up`; Docker Desktop must be running |
| `password authentication failed` | You changed `.env` after the first start: `make reset-db` |
| `role "nycstay" does not exist` | Another PostgreSQL owns the port: set a free `POSTGRES_PORT` |
| Spark `OutOfMemoryError` | Set `SPARK_DRIVER_MEMORY=4g` in `.env` on 8 GB laptops; close other apps |
| Notebook can't import `nycstay` | Kernel is wrong: choose "Python (nycstay)" |
| Apple Silicon image warnings | None expected: both images are multi-arch |
