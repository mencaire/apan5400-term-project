# NYC Stay Lens

A web app that ranks NYC's neighbourhoods for people renting for 30+ nights. It combines
Inside Airbnb listings (price, availability, reviews) with NYC 311 complaints (noise,
sanitation, heat, rodents). APAN 5400 term project, Group [#]: Minqi Peng, Jinglin Zhu,
Haosheng Cao, Pinrui Chen.

```
 Sources               Raw zone (bronze)        Spark (silver -> gold)        Stores               Serve
 Inside Airbnb  ──►  data/raw/inside_airbnb ──►  02_transform_spark  ──►  MongoDB (main)   ──►  Flask API
 NYC 311 export ──►  data/raw/nyc_311       ──►  curated/ -> gold/   ──►  PostgreSQL (meta) ──►  Web UI
                     01_extract                                      03_load_databases       04_api_demo
```

Design rationale and the alternatives we compared are in [docs/architecture.md](docs/architecture.md).

## Repository layout

```
├── notebooks/                  The pipeline, run in order (the graded deliverable)
│   ├── 01_extract.ipynb          sources -> data/raw, size + quality report
│   ├── 02_transform_spark.ipynb  raw -> curated (silver) -> gold with PySpark
│   ├── 03_load_databases.ipynb   gold -> MongoDB; run log + checks -> PostgreSQL
│   └── 04_api_demo.ipynb         Flask API + web UI, live demo
├── src/nycstay/                Reusable, tested code the notebooks call
│   ├── config.py                 paths, analysis window, connection settings
│   ├── extract/                  Inside Airbnb download, 311 export + SODA API
│   ├── transform/                Spark session, cleaning, geo join, scores
│   ├── quality.py                data quality checks (shared by every stage)
│   ├── load/                     MongoDB loader, PostgreSQL run logger
│   ├── doctor.py                 `make doctor`: checks a teammate's machine
│   └── api/                      Flask app factory, repository, HTML template
├── sql/001_metadata_schema.sql PostgreSQL tables (run log, checks, monthly counts)
├── tests/                      pytest; Spark tests skip when Java is missing
├── data/                       Not in git; see data/README.md
├── docs/                       architecture.md, setup.md (team setup), course docs
├── proposal/                   Proposal deck and write-up
├── docker-compose.yml          MongoDB 7.0 + PostgreSQL 16, pinned
├── Makefile                    setup, up, test, pipeline, serve, ...
├── pyproject.toml              Dependencies and tool config
└── uv.lock                     Exact package versions (everyone installs the same)
```

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/), Docker Desktop, and **Java 17+ for
Spark**. Windows teammates work inside WSL 2. The full checklist for each OS is in
**[docs/setup.md](docs/setup.md)**.

```bash
make setup      # .venv from uv.lock (identical versions for everyone), kernel, .env
make up         # start MongoDB 7.0 (port 27018) and PostgreSQL 16 (port 5433) in Docker
make doctor     # verify Python, Java, Docker, databases, raw data
make test       # unit tests
make lab        # open the notebooks; run 01 -> 04 in order
```

Then put the raw data in place ([docs/setup.md](docs/setup.md#5-get-the-data-not-in-git)). After notebooks
01-03 have run once, `make serve` starts the app at http://localhost:5000.

## How we work

- **Notebooks tell the story, the package does the work.** Each notebook explains a stage
  and shows its results; logic lives in `src/nycstay` so it can be reused and tested.
  Choose the "Python (nycstay)" kernel.
- **Raw data is immutable.** Nothing writes to `data/raw`. Re-running notebooks only
  rewrites `data/curated`, `data/gold`, and the databases, so every run is reproducible.
- **Every run is logged.** Notebooks record their run and quality checks in PostgreSQL
  (`etl_run`, `dq_check`) and stop if a check fails.
- **Git:** branch per task (`feature/<topic>`), pull request into `main`, one reviewer.
  `nbstripout` strips outputs on commit. Never commit `data/` or `.env`.

| Area | Owner | Main files |
| --- | --- | --- |
| Extract + Spark ETL | TBD | `01_extract`, `02_transform_spark`, `src/nycstay/extract`, `transform` |
| Data stores | TBD | `03_load_databases`, `src/nycstay/load`, `sql/`, `docker-compose.yml` |
| API + web UI | TBD | `04_api_demo`, `src/nycstay/api` |
| Architecture, governance, slides | TBD | `docs/`, `quality.py`, README |

## Data and licenses

- [Inside Airbnb](https://insideairbnb.com/get-the-data/) NYC snapshots 2026-09-14 and
  2025-12-04, CC BY 4.0. Host and reviewer names are dropped; host ids are hashed.
- [NYC 311 Service Requests](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9),
  NYC Open Data terms of use. Analysis window: 2024-09-15 to 2026-09-14.
