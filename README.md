# NYC Stay Lens

A web app that ranks NYC's neighborhoods for people renting for 30+ nights. It combines
Inside Airbnb listings (price, availability, reviews) with NYC 311 complaints (noise,
sanitation, heat, rodents). Term project for APAN 5400 at Columbia University, by
Minqi Peng, Jinglin Zhu, Haosheng Cao and Pinrui Chen.

The pipeline runs end to end: notebooks 01 → 03 extract the raw data, transform it with
PySpark and load MongoDB + PostgreSQL; a FastAPI service and a React page serve the
ranking, a map, monthly complaint trends, listings and an LLM agent that answers
questions with the same queries. Notebook 05 checks what the livability measure means.
Start with the [notebooks](notebooks/) or the design in [docs/architecture.md](docs/architecture.md).

## How the pipeline fits together

```
  Inside Airbnb (2 snapshots)     NYC 311 export (16 GB)
             │                             │
             └─────────────┬───────────────┘
                           ▼
  01_extract          data/raw/        files as published, never edited
                           ▼
  02_transform_spark  data/curated/    cleaned Parquet (PySpark)
                           ▼
                      data/gold/       scores + documents (PySpark)
                           ▼
  03_load_databases   MongoDB          main store: neighbourhoods, listings
                      PostgreSQL       run log, quality checks, monthly counts
                           ▼
  04_api_demo         FastAPI (/api/*, docs at /api/docs)  ◄──  web/ page (React, MapLibre)
```

Design rationale and the alternatives we compared are in [docs/architecture.md](docs/architecture.md).

## Repository layout

```
├── notebooks/               the pipeline, run in order
│   ├── 01_extract             sources -> data/raw + checks
│   ├── 02_transform_spark     raw -> curated -> gold (PySpark)
│   ├── 03_load_databases      gold -> MongoDB + PostgreSQL
│   ├── 04_api_demo            calls every API route, as the web page does
│   └── 05_evidence            checks on the gold layer: livability measure, price vs quiet
├── src/nycstay/             tested code the notebooks call
│   ├── config.py              paths, window, connection settings
│   ├── areas.py               land area (km²) of each neighborhood polygon
│   ├── analysis.py            pandas checks behind 05_evidence
│   ├── extract/               Airbnb download, 311 export, SODA API
│   ├── transform/             Spark: cleaning, geo join, scores
│   ├── quality.py             data quality checks (all stages)
│   ├── load/                  MongoDB loader, PostgreSQL run log
│   ├── api/                   FastAPI app: routes/, schemas.py (the contract), repository
│   └── doctor.py              make doctor: checks your machine
├── web/                     the web page: Vite + React + MapLibre (JavaScript)
│   ├── src/api.js             the only file that calls the API
│   └── src/components/        filters, ranking, map, charts, listings, agent panel
├── sql/                     PostgreSQL schema
├── tests/                   pytest (Spark tests need Java)
├── docker/                  api.Dockerfile: the demo app image (page + API)
├── scripts/                 make_submission.sh (notebooks + repo .zip)
├── .github/workflows/       CI: lint, tests, web build on every pull request
├── data/                    not in git; see data/README.md
├── docs/                    architecture.md, setup.md, 311 data dictionary
├── proposal/                proposal deck and write-up
├── CLAUDE.md                project rules for AI coding assistants
├── docker-compose.yml       MongoDB 7.0 + PostgreSQL 16, pinned; demo app (profile "app")
├── Makefile                 setup, up, doctor, test, serve, ...
├── pyproject.toml           dependencies and tool settings
└── uv.lock                  exact package versions for everyone
```

## Setup

Everything runs on your own laptop. Every version is pinned, so everyone gets the same
environment, and `make doctor` checks yours.

**1. Install these apps once.** On Windows, install and run everything inside WSL 2
(Ubuntu). Commands for every OS: [docs/setup.md](docs/setup.md), step 1.

| App | Version | macOS |
|---|---|---|
| Git + make | any | `xcode-select --install` |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | current | installer, then open it |
| [uv](https://docs.astral.sh/uv/) | 0.13 or newer | `brew install uv` |
| Java | **17** | `brew install openjdk@17`, plus the link command in docs/setup.md |
| [Node.js](https://nodejs.org/) | **22** | `brew install node@22`, plus the PATH line in docs/setup.md |

Don't install Python, MongoDB, PostgreSQL or any package yourself; the next step does it.

**2. Clone and build.**

```bash
git clone https://github.com/mencaire/apan5400-term-project.git
cd apan5400-term-project
make setup      # Python 3.12 + packages, web packages, Jupyter kernel, commit hooks, .env
make up         # MongoDB (port 27018) + PostgreSQL (port 5433) in Docker
make doctor     # every line must say OK (MongoDB says WARN "empty" until notebook 03)
```

**3. Get the data** ([below](#get-the-data)), then build the gold tables and the databases:

```bash
make pipeline   # runs notebooks 01 -> 03 headless (about a minute); needs make up
make doctor     # MongoDB now says OK instead of WARN "empty"
```

To read the notebooks with their outputs, `make lab` and run them in order with the kernel
"Python (nycstay)".

What is in the databases after `make pipeline` (2026-09-14 snapshot, 311 window
2024-09-01 to 2026-08-31): MongoDB `neighbourhoods` 223 documents (each with a map shape
and 24 months × 5 complaint groups) and `listings` 29,918; PostgreSQL `complaint_monthly`
25,460 rows. Both stores have read-only users for the API (`API_MONGO_*`,
`API_POSTGRES_*` in `.env`).

**4. Stay in sync.** After every `git pull`, run `make setup`. When the pull changes the
pipeline (`src/nycstay/{config,extract,transform,load}`, notebooks 01–03), also run
`make pipeline`, so your gold data and databases match the code. If `make doctor`
shows a FAIL, fix that line before anything else.

**What keeps every machine identical:** `.python-version` and `uv.lock` (Python), `web/.nvmrc` and
`web/package-lock.json` (Node and web packages; npm refuses any Node but 22), pinned image
tags in `docker-compose.yml` (databases), and `.env.example` (settings; your `.env` only
adds your own passwords and token). CI rebuilds from these files on every pull request.

**Ports:** PostgreSQL 5433, MongoDB 27018, API + page 8000, page dev server 5173. Change
them in `.env` if one is taken.

<details>
<summary>Packages we use</summary>

**Python packages** (`pyproject.toml`, pinned in `uv.lock`; installed by `make setup` = `uv sync --extra dev`):

| Package | Used for |
|---|---|
| `pyspark` 4.0 | the big data transforms (notebook 02) |
| `pandas`, `pyarrow` | reading gold Parquet, loading, evidence |
| `shapely` | point-in-polygon join of 311 points to neighborhoods, land areas |
| `requests` | downloads and the NYC Open Data API |
| `pymongo`, `psycopg[binary]` | MongoDB and PostgreSQL drivers |
| `fastapi`, `uvicorn[standard]` | the REST API and its server |
| `python-dotenv` | reading `.env` |
| `matplotlib` | charts in notebook 05 |
| dev: `jupyterlab`, `ipykernel`, `nbconvert`, `nbformat`, `nbstripout`, `pytest`, `httpx`, `ruff`, `pre-commit` | notebooks, tests (`httpx` runs FastAPI's test client), lint, commit hooks |

**Web packages** (`web/package.json`, pinned in `web/package-lock.json`; installed by `make setup` = `npm ci`):

| Package | Used for |
|---|---|
| `react`, `react-dom` 19 | the page's components |
| `maplibre-gl`, `react-map-gl` | the neighborhood map (no API key needed) |
| `recharts` | the monthly complaint chart |
| dev: `vite`, `@vitejs/plugin-react` | dev server with live reload, production build |

Add packages only with `uv add <name>` (Python) or `cd web && npm install <name>` (web),
and commit the lock file with it. Never `pip install` or `npm install -g`.

</details>

## Run the web app

| Command | What it does |
|---|---|
| `make serve` | FastAPI on http://localhost:8000: API under `/api`, docs at http://localhost:8000/api/docs, and the built page at `/` |
| `make web-dev` | the page with live reload on http://localhost:5173 (run `make serve` too; `/api` calls are forwarded to it) |
| `make web-build` | builds the page into `web/dist`, which `make serve` then serves at `/` |
| `make app` | the whole demo in Docker (databases + page + API) on http://localhost:8000 |

Working on the page: `make serve` in one terminal, `make web-dev` in another, then edit
files in `web/src/`. Components call the API only through `web/src/api.js`; the response
fields are listed at `/api/docs`. The page only displays data: ranking, scoring and
filtering stay in Python and MongoDB.

## Get the data

The raw data is not in git. Download both zip files from our Google Drive copy:
**[APAN 5400 raw data](https://drive.google.com/drive/folders/1D2O5Dr_J4bjW5INxzdQiNBDm6fd3txh7?usp=sharing)**

| Zip | Size (zipped → unzipped) | Contents |
|---|---|---|
| `inside_airbnb.zip` | 0.3 GB → 0.4 GB | Airbnb snapshots 2026-09-14 and 2025-12-04 |
| `nyc_311.zip` | 2.8 GB → 16.3 GB | 311 export, 2020-present, downloaded 2026-11-06 |

You need about **20 GB of free disk space**. Google Drive may warn that it can't scan
large files for viruses; click **Download anyway**.

Move both zips into `data/raw/` in your clone, then unzip them there:

```bash
cd data/raw
unzip inside_airbnb.zip -x '__MACOSX/*'
unzip nyc_311.zip -x '__MACOSX/*'      # takes a few minutes
cd ../..
make doctor            # "Inside Airbnb raw files" and "NYC 311 export" say OK
```

The `-x` part skips the hidden `__MACOSX` folder that macOS adds to zips. Each zip
already contains its folder, so you end up with:

```
data/raw/
├── inside_airbnb/nyc/2026-09-14/   listings, calendar, reviews, neighbourhoods
├── inside_airbnb/nyc/2025-12-04/   same files, older snapshot
└── nyc_311/2026-11-06/             311_Service_Requests_..._20261106.csv
```

After `make doctor` says OK, you can delete the two `.zip` files to free 3 GB.

- **Use these files to reproduce our numbers.** A new 311 export contains different
  rows, and Inside Airbnb removes old snapshots, so a fresh download gives other results.
  The original sources are listed under [Data and licenses](#data-and-licenses).
- **Never edit or rename anything in `data/raw/`.** The notebooks read it as-is.
- **Windows (WSL):** install unzip once (`sudo apt install -y unzip`). Move the zips from
  your Windows Downloads folder into WSL with
  `mv /mnt/c/Users/<windows-user>/Downloads/*.zip ~/apan5400-term-project/data/raw/`.

## How we work

- **Notebooks tell the story, the package does the work.** Each notebook explains a stage
  and shows its results; logic lives in `src/nycstay` so it can be reused and tested.
  Choose the "Python (nycstay)" kernel.
- **Raw data is immutable.** Nothing writes to `data/raw`. Re-running notebooks only
  rewrites `data/curated`, `data/gold`, and the databases, so every run is reproducible.
- **Every run is logged.** Notebooks record their run and quality checks in PostgreSQL
  (`etl_run`, `dq_check`) and stop if a check fails.
- **Every change is reviewed.** Each change goes on its own branch
  (`<first-name>/<topic>`) and into `main` through a pull request with one reviewer. CI
  (ruff, pytest with Java 17, the web build) runs on every pull request; commit hooks strip
  notebook outputs, run ruff and reject files over 5 MB. `data/` and `.env` are never
  committed.

## Team

| Area | Who | Main files |
| --- | --- | --- |
| Extract | Minqi Peng | `01_extract`, `src/nycstay/extract` |
| Spark ETL + scores | Minqi Peng | `02_transform_spark`, `src/nycstay/transform`, `areas.py` |
| Data stores | Haosheng Cao | `03_load_databases`, `src/nycstay/load`, `sql/`, `docker-compose.yml` |
| API | Pinrui Chen | `04_api_demo`, `src/nycstay/api` (repository, routes) |
| Web page | Pinrui Chen, Jinglin Zhu | `web/` |
| Evidence | Jinglin Zhu | `05_evidence`, `analysis.py` |
| LLM agent | Minqi Peng | `src/nycstay/api/agent.py`, `src/nycstay/api/routes/ask.py`, `web/src/components/AskPanel.jsx` |
| Architecture, CI, Docker, submission | Minqi Peng | `docs/`, `docker/`, `.github/`, `scripts/` |

## Analysis period

**311 complaints: 2024-09-01 to 2026-08-31** (24 whole months, 7,544,129 requests by the
NYC Open Data API count on Nov 27, 2026). The period is the 24 calendar months before the
month of the Inside Airbnb snapshot we build on (**2026-09-14**), so complaints and
listings describe the same moment.

- **Ends just before the snapshot:** complaints after it would describe a later city than
  the listings, prices, and reviews show.
- **Whole months:** every month in the monthly charts is complete. (A window ending on
  the snapshot day would start and end with half months, which look like drops.)
- **Two full years:** each season counts twice (including two heating seasons), so one
  unusual summer or winter doesn't decide a neighborhood's score.
- **One set of rules:** NYC's short-term rental law (Local Law 18) has been enforced
  since September 2023, so the whole period falls under the rules the listings reflect.

The full 2020-present export stays unchanged in `data/raw/nyc_311/`; notebook 02 keeps
only this period. The dates are set once, as `WINDOW_START` and `WINDOW_END` in
`src/nycstay/config.py`; notebook 02 checks that the gold monthly table has exactly 24
months.

## Data and licenses

- [Inside Airbnb](https://insideairbnb.com/get-the-data/) NYC snapshots 2026-09-14
  (primary: prices, scores, listing pages) and 2025-12-04 (comparison only; published
  without prices), CC BY 4.0. Host and reviewer names are dropped; host ids are hashed.
- [NYC 311 Service Requests from 2020 to Present](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9/about_data),
  full export downloaded 2026-11-06, NYC Open Data terms of use. Used for the
  [analysis period](#analysis-period) above.

## Course submission

```bash
make submission   # writes submission/: the 5 .ipynb files + nyc-stay-lens-<commit>.zip
```

Run the notebooks first so they show their outputs (git stores them without outputs).
The zip is built with `git archive`, so it holds only committed files (no `data/`, `.env`,
`.venv/` or `node_modules/`).
