# Architecture

How the repository is organised and why. For setting up a laptop, see
[setup.md](setup.md). For how to run things, see the [README](../README.md).

## 1. Requirements that shaped the design

| Requirement (course / professor) | Design answer |
|---|---|
| End-to-end implementation in Python notebooks (highly recommended) | Four numbered notebooks are the pipeline; `make pipeline` runs 01-03 headless |
| Big data processing | PySpark over a 16 GB, 7.5M-row (in window) 311 export plus 10.9M calendar rows |
| A data store chosen for the use case; "PostgreSQL should not be the main focus" | MongoDB is the serving store; PostgreSQL holds only metadata and one small fact table |
| ETL with data quality | Medallion zones (raw → curated → gold), quality checks at every stage, logged runs |
| Group of four working in parallel | Package split by stage, one owner per area, pinned environment, tests, pre-commit, CI on every pull request |
| Live demo of an API or interface; the whole repo is submitted as a .zip (lecturer, Nov 23) | FastAPI with interactive docs at `/api/docs`, a React page in `web/`, and one Docker image for the demo (v2, see [architecture-v2-proposal.md](architecture-v2-proposal.md)) |
| Scalability and cloud cost (30% of the rubric) | Each local component has a direct managed-cloud equivalent (section 8) |

## 2. Pipeline

```mermaid
flowchart LR
  subgraph Sources
    A[Inside Airbnb<br/>2 snapshots]
    B[NYC 311 export<br/>16 GB CSV]
    C[SODA API<br/>row count]
  end
  subgraph Lake["data/ (Parquet lake)"]
    R[(raw<br/>bronze)]
    S[(curated<br/>silver)]
    G[(gold)]
  end
  A & B -->|01_extract| R
  C -.->|cross-check| R
  R -->|02_transform_spark| S -->|02_transform_spark| G
  G -->|03_load_databases| M[(MongoDB<br/>neighbourhoods, listings)]
  G -->|03_load_databases| P[(PostgreSQL<br/>complaint_monthly)]
  M --> F[FastAPI<br/>/api/*, docs at /api/docs<br/>04_api_demo]
  P --> F
  F --> W[web/ page<br/>React + MapLibre]
  R & S & G -. run log + checks .-> L[(PostgreSQL<br/>etl_run, dq_check)]
```

| Notebook | Reads | Writes | Spark |
|---|---|---|---|
| `01_extract` | web, team drive | `data/raw/...` | no |
| `02_transform_spark` | `data/raw` | `data/curated`, `data/gold` | yes |
| `03_load_databases` | `data/gold` | MongoDB, PostgreSQL | no (pandas) |
| `04_api_demo` | MongoDB, PostgreSQL | nothing | no |
| `05_evidence` | `data/gold` | nothing (charts) | no (pandas) |

The **gold zone is the hand-off point**. Notebook 03 needs only `data/gold/` (a few MB), so
teammates working on the app can copy it from the team drive and skip Spark entirely.

## 3. Data zones (medallion layout)

| Zone | Path | Format | Rules |
|---|---|---|---|
| raw (bronze) | `data/raw/<source>/<date>/` | exactly as published (CSV, CSV.gz, GeoJSON) | immutable; dated folders; nothing writes here except 01 |
| curated (silver) | `data/curated/<dataset>/` | Parquet, partitioned (`snapshot_date`, `month`) | typed, de-duplicated, filtered to the window, PII dropped |
| gold | `data/gold/<dataset>/` | Parquet | aggregated and shaped for the stores |

Why: raw files stay as evidence of what we received, so any downstream bug can be fixed
by re-running from raw. Parquet is columnar and compressed, so the 16 GB CSV becomes a much
smaller dataset that later steps read in seconds. Partitioning by month means a query on
one month reads one folder. All paths are defined once, in `src/nycstay/config.py`.

Two data facts the design accounts for:
- The **2025-12-04 snapshot has no prices** (0% priced). The 2026-09-14 snapshot (64%
  priced) drives prices, scores, and listing pages. The older one is kept for
  registration and supply comparison.
- The 311 export uses display names that changed over time (for example "Problem (formerly
  Complaint Type)"). `extract/nyc311.KEEP_COLUMNS` maps them to stable API field names in
  one place, and notebook 01 fails fast if a column goes missing.

## 4. Code organisation: notebooks tell the story, the package does the work

```
src/nycstay/
├── config.py        single source for paths, window, thresholds, connection settings
├── extract/         download / locate raw files            (requests; no Spark)
├── transform/       Spark session, cleaning, geo join, scores  (the only Spark code)
├── quality.py       CheckResult rules, shared by all stages     (pure Python + Spark helpers)
├── areas.py         km² per neighborhood polygon                (Shapely; used by transform + analysis)
├── analysis.py      evidence checks on the gold layer           (pandas; notebook 05)
├── load/            MongoDB loader, PostgreSQL run logger       (pymongo, psycopg)
├── api/             FastAPI: main.py (factory), routes/, schemas.py (contract),
│                    deps.py, repository.py                     (no Spark import)
└── doctor.py        environment self-check for teammates

web/                 the page (Vite + React + MapLibre, JavaScript); only displays data
├── src/api.js       the only file that calls the API
└── src/components/  one file per part of the page, one owner each
```

The page holds no business logic: ranking, scoring and filtering run in Python and
MongoDB behind the API, so the graded implementation stays in Python. In the demo,
FastAPI serves the built page (`web/dist`) and the API from one process on port 8000.

We considered three options:

| Option | Pros | Cons |
|---|---|---|
| Logic only in notebooks | easy to start | copy-paste between notebooks, untestable, merge conflicts in JSON |
| Spark jobs submitted from scripts (`spark-submit`) | production-like | the course asks for notebooks; harder to present results |
| **Hybrid (chosen)**: notebooks call a package | notebooks stay short and readable; logic is unit-tested and reused by the API | one more concept for teammates (edit `.py`, the notebook reloads it via `%autoreload`) |

Rules that keep the layers clean:
1. **Dependencies point one way:** `extract → transform → load → api`. `config` and `quality`
   are shared. The API never imports Spark, so the web app starts in under a second and
   doesn't need Java.
2. **Pure functions where possible.** Example: `classify_complaint` (Python) and
   `complaint_group_col` (Spark) apply the same rules. The Python one is tested without
   Spark.
3. **Dependency injection for stores.** Routes depend on a `Repository` protocol
   (FastAPI `Depends`, in `api/deps.py`). Production passes `MongoRepository`, and tests
   pass an in-memory fake. The LLM agent chat (FR7) reuses the same query methods as its
   tools.
4. **No hard-coded paths or secrets.** Everything comes from `config.py` and `.env`.
5. **One API contract.** `api/schemas.py` (Pydantic) validates every query value (bad
   input is a 400 with `{"error": ...}`) and documents every response at `/api/docs`, so
   the page and the API can be built in parallel.

## 5. Data stores

**MongoDB (main serving store).** Documents are shaped so one app page needs one query.

| Collection | Docs | Shape | Indexes |
|---|---|---|---|
| `neighbourhoods` | 223 | `_id` slug, borough, `room_types[]` (median price, open share, review score, `scores{cost, availability, reviews, livability}`), `area_km2`, `complaints_per_km2`, `complaints_monthly[]` (24 months × 5 groups), `registered_share`, `geometry` (GeoJSON, for the map) | `borough`, `room_types.room_type`, `geometry` (2dsphere) |
| `listings` | ~30K | listing facts, `amenities[]`, `recent_reviews[]` (5 newest), `open_share_365`, `is_registered` | `(neighbourhood, room_type, price)`, `minimum_nights` |

- Ranking (FR1) runs as an aggregation pipeline inside MongoDB. The user's weights are
  applied at request time, so moving a slider changes no stored data.
- Loads go into `<name>_staging`, build indexes, then `rename(dropTarget=True)`. Readers
  never see a half-loaded collection, and a failed load leaves the old data in place.
- Notebook 03 checks that the main listing query uses an index (`IXSCAN`).
- Both collections get a `$jsonSchema` validator (`load/mongo.json_schema`) on the staging
  collection, so a malformed document fails the load instead of the demo.
- The API and the agent connect as read-only users (MongoDB `read` role, PostgreSQL
  SELECT-only role) and every query has a timeout (`QUERY_TIMEOUT_MS` in `config.py`).

**PostgreSQL (metadata, deliberately small).**

| Table | Purpose |
|---|---|
| `etl_run` | one row per notebook run: snapshot, status, timings, rows out (lineage) |
| `dq_check` | every quality check result, linked to its run |
| `complaint_monthly` | neighborhood × month × group counts (<100K rows) for SQL reporting |
| view `latest_run` | latest run per notebook, served at `/api/pipeline/status` (FR8) |

The schema is in `sql/001_metadata_schema.sql`. It is idempotent: it runs when the
container starts and again before every run.

## 6. Data quality and lineage

- Every check returns a `CheckResult(check_name, table_name, passed, observed, expected)`.
  Rules are plain functions (`row_count_between`, `no_duplicates`, `max_null_rate`,
  `min_share`), and Spark helpers compute their inputs in a single pass.
- `RunLogger.check(results)` writes them to `dq_check`. If any failed, it marks the run
  `failed` and stops the notebook. Bad data never reaches the stores.
- Checks per stage: files present and columns present (01); row counts, unique keys, null
  rates, priced share (02); store counts equal gold counts and index use (03).
- Privacy: host and reviewer names are never loaded, `host_id` is replaced by a SHA-256
  key, and only review text and date are kept.

## 7. Reproducibility and teamwork

| Concern | Mechanism |
|---|---|
| Same Python packages | `uv.lock` + `uv sync` (`make setup`) |
| Same databases | pinned images `mongo:7.0.14`, `postgres:16.4` in Docker Compose |
| Port clashes with local installs | host ports 5433 / 27018, overridable in `.env` |
| "Works on my machine" | `make doctor` checks Python, Java, Docker, both databases, raw data |
| Readable notebook diffs | `nbstripout` pre-commit hook strips outputs |
| Code style | `ruff` (lint + format, notebooks included) in pre-commit |
| Same web packages | `web/package-lock.json` + `npm ci` (`make setup`) |
| Regressions | `pytest`: pure-function tests, Spark tests (skip without Java), API tests with a fake repository, API contract tests |
| A broken `main` | GitHub Actions CI (`.github/workflows/ci.yml`): ruff, pytest with Java 17, `npm run build` on every pull request |
| Same demo everywhere | `docker/api.Dockerfile` (page + API, no pyspark), `make app` |
| Submission | `make submission`: the notebooks + `git archive` .zip of the repo |
| One-command tasks | `Makefile`: `setup`, `up`, `doctor`, `pipeline`, `serve`, `web-dev`, `web-build`, `app`, `test`, `lint`, `submission` |

## 8. Scaling path (for the scalability and cost section)

| Local component | Cloud equivalent | Changes needed |
|---|---|---|
| `data/` Parquet lake | S3 / GCS bucket with the same zone prefixes | `NYCSTAY_DATA_DIR=s3a://...` |
| Spark `local[*]` | AWS EMR Serverless / Databricks job | `get_spark()` master and config only |
| Notebooks run in order | the same notebooks scheduled (e.g. Databricks Workflows, or Airflow running papermill) | none in the notebooks |
| MongoDB container | MongoDB Atlas | `MONGO_*` in the environment |
| PostgreSQL container | Amazon RDS / Cloud SQL | `POSTGRES_*` in the environment |
| FastAPI + page container (`docker/api.Dockerfile`) | the same image on Cloud Run / App Runner | none; set `MONGO_*`, `POSTGRES_*` |
| Page served by FastAPI | static files on S3 + CloudFront (optional) | `npm run build` output uploaded |

Monthly 311 refreshes can use the SODA API (`extract.nyc311.fetch_window`, resumable and
paged) instead of re-downloading the full export.

## 9. What we borrowed, and from where

| Source | What we took | What we left out |
|---|---|---|
| [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/) | immutable raw data, `data/{raw,…}` zones, numbered notebooks, code in an installable `src` package, Makefile | its `models/`, `reports/` folders (we have no ML model) |
| [alexioannides/pyspark-example-project](https://github.com/alexioannides/pyspark-example-project) | transformations as pure functions separate from I/O, so they can be unit-tested with a local SparkSession | `spark-submit` job packaging (notebooks are the course format) |
| [ekampf/PySpark-Boilerplate](https://github.com/ekampf/PySpark-Boilerplate) and the post [Best Practices Writing Production-Grade PySpark Jobs](https://medium.com/developerzen/best-practices-writing-production-grade-pyspark-jobs-cb688ac4d20f) | `jobs / shared / config / tests` split, which became `transform / quality / config / tests` | zip-based dependency shipping |
| [ahmed-mohammed2001/Medallion-Architecture-DWH-on-PostgreSQL](https://github.com/ahmed-mohammed2001/Medallion-Architecture-DWH-on-PostgreSQL) | bronze / silver / gold naming and per-layer checks | putting all layers in PostgreSQL (ours live in Parquet; PostgreSQL is metadata only) |
| [Thimeth29/Big_Data_Assignment02](https://github.com/Thimeth29/Big_Data_Assignment02) | a course-style Spark + database pipeline told through notebooks | logic inside notebook cells |
| [Nitinx12/Walmart_DBT](https://github.com/Nitinx12/Walmart_DBT) | layered models and tests on every layer | dbt itself (a SQL-warehouse tool; our transforms are Spark) |
| [nbstripout](https://github.com/kynan/nbstripout), [ruff-pre-commit](https://github.com/astral-sh/ruff-pre-commit), [pre-commit-hooks](https://github.com/pre-commit/pre-commit-hooks) | the pre-commit setup | n/a |

| [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) | FastAPI layout (`main.py`, `deps.py`, `routes/`, Pydantic models), a separate Node-built `frontend/`, Docker Compose with health checks, CI workflow | TypeScript, generated client, router and UI kit, auth, Traefik (too much to learn before Dec 4) |
| [maplibre/maplibre-gl-js](https://github.com/maplibre/maplibre-gl-js), [visgl/react-map-gl](https://github.com/visgl/react-map-gl) | the map component | Mapbox (needs a key) |
| [RyadAbdullahAlshwish/hybrid-elt-bigdata-pipeline](https://github.com/RyadAbdullahAlshwish/hybrid-elt-bigdata-pipeline) | `$jsonSchema` validation on MongoDB loads | its own orchestration script |

Deliberately not used: Airflow and dbt (setup cost outweighs the benefit for four
notebooks run by hand), and Delta Lake or Iceberg (plain Parquet is enough without
concurrent writers).

## 10. Implementation map (skeleton for the job split)

The code is a **skeleton**: the architecture, the interfaces and the setup are in place,
and the pipeline logic is not written yet. Each stubbed function has its signature and a
docstring saying what it must do, and raises `NotImplementedError`. Every API route
answers 501, and every web component shows a placeholder. Each notebook keeps its markdown
and setup cell; every step cell is a `# TODO` that names the functions to call.

**Every stub is tagged with its owner**: `# TODO(Name, package X)` above each function or
route, `// TODO(Name, package H)` above each web component, and `# TODO(Name, ...)` in each
notebook cell. `git grep -n "TODO(Your Name"` lists your work; the README section "What
each person implements" lists it by file.

**Already in place (shared by everyone):** `config.py` (paths, window, thresholds),
`quality.py` (checks), `load/postgres.py` (`connect`, `apply_schema`, `RunLogger`),
`transform/spark.py` (`get_spark`), `load/mongo.py` (`get_db`, index plan),
`api/repository.py` (`Weights`, `Repository` protocol), `doctor.py`, `sql/`,
`docker-compose.yml`, `Makefile`. Added Nov 23 (v2): the FastAPI app (`api/main.py`,
`deps.py`, `schemas.py`, route signatures and validation), `web/` (layout, state,
`api.js`, `CreditsFooter`), `docker/api.Dockerfile`, CI, `scripts/make_submission.sh`.

**Work packages.** The tests are the spec: they are skipped with a `pytestmark` line at
the top of each file; delete that line when the module is done.

| # | Package | Owner | Files to implement | Notebook | Tests to un-skip | Needs |
|---|---|---|---|---|---|---|
| A | Extract | Minqi Peng | `extract/airbnb.py`, `extract/nyc311.py` | 01 | `test_extract.py` (written) | the raw data |
| B | Spark cleaning + spatial join | Minqi Peng | `transform/airbnb.py`, `transform/nyc311.py`, `transform/geo.py` | 02 §1–3 | `test_transforms.py` | A |
| C | Gold scores + land area | Minqi Peng | `transform/scores.py`, `areas.py` | 02 §4 | `test_transforms.py`, `test_analysis.py` (areas) | B |
| D | Load to MongoDB + PostgreSQL, read-only users, validators | Haosheng Cao | `load/mongo.py` stubs (incl. `json_schema`, `create_readonly_user`, `geometry` in neighbourhood docs), `load/postgres.py` (`load_complaint_monthly`, `latest_runs`, `create_readonly_role`) | 03 | `test_mongo_docs.py` | C (gold Parquet) |
| E | API (FastAPI) | Pinrui Chen | `api/repository.py` (`MongoRepository`), `api/routes/` (all but `ask.py`) | 04 | `test_api.py` (`test_api_contract.py` must keep passing) | D (or the fake repo in the tests) |
| F | Evidence | Jinglin Zhu | `analysis.py` | 05 | `test_analysis.py` (remove `@skip_until_f`) | C |
| G | LLM agent chat (FR7) | Minqi Peng | `api/routes/ask.py` (`POST /api/ask`) and a new agent module whose tools are the `Repository` methods | 04 (FR7 cell) | `test_agent.py` (scripted model; known-answer questions with `-m llm`) | E's `Repository` |
| H | Web page | Pinrui Chen, Jinglin Zhu | `web/src/App.jsx` and `components/`. Suggested split: Pinrui `Filters`, `RankTable`, `NeighbourhoodMap`, `StatusBadge`, `App.jsx`; Jinglin `ComplaintChart`, `ListingCards`, `ListingDetail`, `AskPanel` | none | none (CI builds it) | E's routes, or `/api/docs` + the fake repo |

Owners follow the job split on proposal slide 11, updated Nov 23: the web page (H) moved
out of E and is shared by Pinrui Chen and Jinglin Zhu, and extract (A) moved from Jinglin
Zhu to Minqi Peng.

**Evidence comes after the presentation.** F was planned for Nov 24–28, before the final
deck; on Dec 1 it moved after the Dec 4 presentation, due with the Dec 14 submission. The
deck doesn't use its charts: the conclusion slide quotes the per-km² finding as text and
cites notebook 05. Each owner makes the
slides for their own package and presents them; Jinglin Zhu also makes the introduction,
business case and conclusion slides, keeps the deck template and does the final pass.
Slide-by-slide owners and dates (owners' slides by Dec 1, final pass Dec 2, rehearsal
Dec 3): README section "Final presentation (Dec 4)". F runs on the gold Parquet that `make pipeline`
writes (C's output, done Nov 27).

The interfaces let packages start in parallel: E can be built against the in-memory fake
repository in `tests/test_api.py`, H against the route list at `/api/docs`, and D against
small hand-made DataFrames, before the real gold data exists.

**Promised in the proposal, now with a home in the code:** the map of the ranked
neighborhoods (slide 6) is `NeighbourhoodMap.jsx` + `GET /api/map/neighbourhoods`
(Pinrui); the credit footer (slide 8) is `CreditsFooter.jsx` (done); read-only database
users are `create_readonly_user` / `create_readonly_role` (Haosheng); query timeouts are
`QUERY_TIMEOUT_MS`, applied in `MongoRepository` (Pinrui) and the read-only PostgreSQL
role (Haosheng).

When everything is implemented, delete the `per-file-ignores` block in `pyproject.toml`
(it allows the unused imports in the notebook setup cells) and this section.
