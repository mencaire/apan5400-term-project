# NYC Stay Lens

A web app that ranks NYC's neighborhoods for people renting for 30+ nights. It combines
Inside Airbnb listings (price, availability, reviews) with NYC 311 complaints (noise,
sanitation, heat, rodents). APAN 5400 term project, Group: Minqi Peng, Jinglin Zhu,
Haosheng Cao, Pinrui Chen.

> **Status (Nov 27): the data pipeline works end to end.** Packages A–D are merged:
> notebooks 01 → 03 extract, transform with Spark, and load MongoDB + PostgreSQL from the
> real data (`make pipeline`, about a minute once the raw data is in place). Still stubs:
> the API (E), evidence (F), agent (G) and web page (H); see
> [Progress](#progress). The API is FastAPI and the page is a separate React app in `web/`
> ([why](docs/architecture-v2-proposal.md)); work packages, files and tests are in
> [docs/architecture.md §10](docs/architecture.md#10-implementation-map-skeleton-for-the-job-split).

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
├── docs/                    architecture.md, setup.md, course docs
├── proposal/                proposal deck and write-up
├── CLAUDE.md                project rules for AI coding assistants
├── docker-compose.yml       MongoDB 7.0 + PostgreSQL 16, pinned; demo app (profile "app")
├── Makefile                 setup, up, doctor, test, serve, ...
├── pyproject.toml           dependencies and tool settings
└── uv.lock                  exact package versions for everyone
```

## Setup

Everything runs on your own laptop. Every version is pinned, so all four of us get the
same environment, and `make doctor` checks yours.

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
git clone git@github.com:mencaire/apan5400-term-project.git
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
"Python (nycstay)". 04 and 05 still stop at their first `TODO` until packages E, F and G
are in.

**4. Stay in sync.** After every `git pull`, run `make setup`. When the pull changes the
pipeline (`src/nycstay/{config,extract,transform,load}`, notebooks 01–03), also run
`make pipeline`, so your gold data and databases match everyone else's. If `make doctor`
shows a FAIL, fix that line before anything else.

**What keeps us identical:** `.python-version` and `uv.lock` (Python), `web/.nvmrc` and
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
| `fastapi`, `uvicorn[standard]` | the REST API and its server (new Nov 23, replaces Flask) |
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
filtering stay in Python and MongoDB, which is the graded part.

## Get the data

The raw data is not in git. Download both zip files from the team Google Drive folder:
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

- **Use these files; don't download your own.** A new 311 export contains different
  rows, and Inside Airbnb removes old snapshots, so everyone's results would differ.
- **Never edit or rename anything in `data/raw/`.** The notebooks read it as-is.
- **Windows (WSL):** install unzip once (`sudo apt install -y unzip`). Move the zips from
  your Windows Downloads folder into WSL with
  `mv /mnt/c/Users/<windows-user>/Downloads/*.zip ~/apan5400-term-project/data/raw/`.
- **Can't open the Drive link?** Ask Minqi to share the folder with your account.

## How we work

- **Notebooks tell the story, the package does the work.** Each notebook explains a stage
  and shows its results; logic lives in `src/nycstay` so it can be reused and tested.
  Choose the "Python (nycstay)" kernel.
- **Raw data is immutable.** Nothing writes to `data/raw`. Re-running notebooks only
  rewrites `data/curated`, `data/gold`, and the databases, so every run is reproducible.
- **Every run is logged.** Notebooks record their run and quality checks in PostgreSQL
  (`etl_run`, `dq_check`) and stop if a check fails.
- **Git:** your own branch per task, pull request into `main`, one reviewer (see
  [Git workflow](#git-workflow-branch--pull-request--main)). Commit hooks strip notebook
  outputs and run ruff. Never commit `data/` or `.env`.

| Area | Owner | Main files |
| --- | --- | --- |
| Extract | Minqi Peng | `01_extract`, `src/nycstay/extract` |
| Spark ETL + scores | Minqi Peng | `02_transform_spark`, `src/nycstay/transform`, `areas.py` |
| Data stores | Haosheng Cao | `03_load_databases`, `src/nycstay/load`, `sql/`, `docker-compose.yml` |
| API | Pinrui Chen | `04_api_demo`, `src/nycstay/api` |
| Web page | Pinrui Chen, Jinglin Zhu | `web/` |
| Evidence | Jinglin Zhu | `05_evidence`, `analysis.py` |
| LLM agent | Minqi Peng | `src/nycstay/api/routes/ask.py`, agent module |
| Architecture, CI, Docker, submission | Minqi Peng | `docs/`, `docker/`, `.github/`, `scripts/` |

Full work packages: [docs/architecture.md §10](docs/architecture.md#10-implementation-map-skeleton-for-the-job-split).

## Progress

| Package | Owner | Status |
|---|---|---|
| A · extract (notebook 01) | Minqi Peng | ✅ merged Nov 23 ([#5](https://github.com/mencaire/apan5400-term-project/pull/5)) |
| B · Spark cleaning + 311 neighborhood join (02 §1–3) | Minqi Peng | ✅ merged Nov 23 ([#6](https://github.com/mencaire/apan5400-term-project/pull/6)) |
| C · gold tables, scores, land area (02 §4) | Minqi Peng | ✅ merged Nov 23 ([#7](https://github.com/mencaire/apan5400-term-project/pull/7)); 311 window moved to whole months Nov 27 ([#10](https://github.com/mencaire/apan5400-term-project/pull/10)) |
| D · load MongoDB + PostgreSQL (03) | Haosheng Cao | ✅ merged Nov 27 ([#8](https://github.com/mencaire/apan5400-term-project/pull/8)) |
| E · API (`src/nycstay/api`, notebook 04) | Pinrui Chen | ✅ merged Dec 1 ([#12](https://github.com/mencaire/apan5400-term-project/pull/12)) |
| F · evidence (`analysis.py`, notebook 05) | Jinglin Zhu | to do: after Dec 4, before the Dec 14 submission (not needed for the slides) |
| G · LLM agent (`POST /api/ask`, Gemini) | Minqi Peng | ✅ merged Dec 1 ([#13](https://github.com/mencaire/apan5400-term-project/pull/13)), with `AskPanel.jsx` (from H) |
| H · web page (`web/`) | Pinrui Chen, Jinglin Zhu | ✅ merged Dec 1 ([#12](https://github.com/mencaire/apan5400-term-project/pull/12), [#14](https://github.com/mencaire/apan5400-term-project/pull/14)) |

What is in the databases after `make pipeline` (2026-09-14 snapshot, 311 window
2024-09-01 to 2026-08-31): MongoDB `neighbourhoods` 223 documents (each with a map shape
and 24 months × 5 complaint groups) and `listings` 29,918; PostgreSQL `complaint_monthly`
25,460 rows. Both stores have read-only users for the API (`API_MONGO_*`,
`API_POSTGRES_*` in `.env`).

## What each person implements

Every function, route and component you own is marked in the code with a comment like
`# TODO(Your Name, package X)` (or `// TODO(...)` in `web/`) right above it; its docstring
says what it must do. Find yours with `git grep -n "TODO(Your Name"`. The tests are the spec:
when a module is done, delete the `pytestmark = pytest.mark.skip(...)` line at the top of
its test file and make the tests pass. Notebook `# TODO(...)` cells say which functions to
call. Delete each TODO comment when the work under it is done.

### Jinglin Zhu: packages F (evidence), H (web page, with Pinrui)

H is done: `ComplaintChart`, `ListingCards` and `ListingDetail` merged Dec 1
([#14](https://github.com/mencaire/apan5400-term-project/pull/14)); `AskPanel` was done by Minqi with package G. What is left is F, due with
the Dec 14 submission. The Dec 4 deck doesn't need its charts (the conclusion slide quotes
the per-km² finding as text, citing notebook 05), so start after the presentation and leave
time to run notebook 05 before `make submission`. Each `TODO` says what to do.

| File | To implement |
|---|---|
| `src/nycstay/analysis.py` | `livability_table`, `rank_correlation`, `price_vs_livability` |
| `notebooks/05_evidence.ipynb` | every `TODO` cell: load + checks, the two correlations, two scatter plots, affordable-and-quiet count by borough, price vs complaints chart and a short finding |
| Tests | in `tests/test_analysis.py`, remove `@skip_until_f` from the three analysis tests (the `areas` test already runs) |

### Minqi Peng: packages A (extract), B + C (Spark), G (agent), shared architecture

A, B and C are done (extract, `transform/`, `areas.py`, notebooks 01–02, their tests).
Package G (the agent) is written and in review:

| File | What it does |
|---|---|
| `src/nycstay/api/agent.py` | Gemini function-calling loop; its five tools wrap the `Repository` methods (validated arguments, at most `AGENT_MAX_ROWS` rows, `AGENT_MAX_STEPS` model calls) |
| `src/nycstay/api/routes/ask.py` | `POST /api/ask` -> `{answer, tool_calls}`; 503 without `GEMINI_API_KEY`, 502 when Gemini fails |
| `notebooks/04_api_demo.ipynb` | the FR7 cell asks two questions and prints the tool calls |
| `tests/test_agent.py` | scripted-model tests (always run) and 4 known-answer questions against real Gemini: `NYCSTAY_LLM_TESTS=1 .venv/bin/python -m pytest tests/test_agent.py -m llm -q` |

The agent needs `GEMINI_API_KEY` in `.env` (optional `GEMINI_MODEL`, default in `config.py`).

### Haosheng Cao: package D (load to MongoDB + PostgreSQL)

Done (merged Nov 27): `load/mongo.py`, `load/postgres.py`, notebook 03, and
`tests/test_mongo_docs.py` + `tests/test_load_databases.py` (the latter run against the
real databases and skip when `make up` isn't running). Small follow-ups from the review,
none blocking:

- `test_readonly_role_selects_only_with_timeout` should drop its `nycstay_test_ro` role
  when it finishes.
- Add the API's read-only connection strings to `config.Settings`, so notebook 03 and
  the API read `API_*` from one place.
- Optional: `replace_collection` should refuse to swap in an empty collection.

### Pinrui Chen: package E (API), H (web page, with Jinglin)

| File | To implement |
|---|---|
| `src/nycstay/api/repository.py` (`MongoRepository`) | `rank_neighbourhoods`, `neighbourhood`, `search_listings`, `listing`, `compliance`, `map_features`, `ping` (pass `max_time_ms=QUERY_TIMEOUT_MS` on every query). The data is loaded: connect as the read-only user (`API_MONGO_*`; it lives in the `admin` database, so the URI has the same shape as `MONGO_*`). Listing `_id` is a string; the neighbourhood listing count is `n_listings`. |
| `src/nycstay/api/routes/neighbourhoods.py` | `rank_neighbourhoods`, `neighbourhood`, `complaints`, `map_features`, `compliance` |
| `src/nycstay/api/routes/listings.py` | `search_listings`, `listing` |
| `src/nycstay/api/routes/pipeline.py`, `routes/health.py` | `pipeline_status`, `health` |
| `web/src/App.jsx` | load the data into the page state |
| `web/src/components/Filters.jsx`, `RankTable.jsx`, `NeighbourhoodMap.jsx`, `StatusBadge.jsx` | filters and weights, ranking table (FR1), map, pipeline badge (FR8) |
| `notebooks/04_api_demo.ipynb` | every `TODO` cell except FR7 |
| Tests | un-skip `tests/test_api.py` (`tests/test_api_contract.py` already passes and must keep passing) |

The web split between Pinrui and Jinglin is a suggestion; swap components freely, but
keep one owner per file. `web/src/api.js` (all API calls) and `CreditsFooter.jsx` are done.

## Git workflow: branch → pull request → main

Nobody pushes directly to `main`. Every change goes through your own branch and a pull
request (PR) that one teammate reviews.

**Branch names:** `<your-first-name>/<topic>`, one branch per task, for example
`minqi/extract-notebook`

**1. Start a branch from the latest `main`**

```bash
git switch main
git pull
git switch -c minqi/extract-notebook
```

**2. Work and commit** (run `make test` and `make lint` before pushing; for `web/`
changes, also `make web-build`). CI runs the same checks on every pull request.

```bash
git add .
git commit -m "Add 311 header check to notebook 01"
```

If a commit hook changes a file, the commit stops. Run `git add .` and commit again.

**3. Push the branch**

```bash
git push -u origin minqi/extract-notebook   # later pushes: just git push
```

**4. Open the pull request**

- **Website:** open https://github.com/mencaire/apan5400-term-project and click the
  yellow **Compare & pull request** banner (or **Pull requests → New pull request**, with
  base `main` and compare set to your branch). Describe what changed and how you tested
  it, pick one teammate under **Reviewers**, then **Create pull request**.
- **Terminal** (needs the GitHub CLI: `brew install gh`, then `gh auth login`):
  ```bash
  gh pr create --base main --fill --reviewer <teammate-github-username>
  ```

**5. Review and merge**

- **Reviewer:** open the PR's **Files changed** tab, comment on lines, then **Review
  changes → Approve** (or **Request changes**).
- **Author:** to make changes, commit and push to the same branch; the PR updates by
  itself. After approval, click **Squash and merge**, then **Delete branch**.

**6. Clean up and start the next task**

```bash
git switch main
git pull
git branch -D minqi/extract-notebook   # -D is needed after a squash merge
```

**If `main` changed while you were working**, bring those changes into your branch before
asking for review:

```bash
git fetch origin
git merge origin/main   # fix conflicts, then git add . / git commit / git push
```

Conflicts stay rare when each person edits the notebooks and modules they own (table
above).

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

## Final presentation (Dec 4): who makes which slide

The deck has **at most 12 slides** (limit confirmed Dec 1) and must cover everything the course lists:
background and problem, data sources and procurement, design choices and the reasons for
each technology, data quality, licensing, scalability, conclusion and future
recommendations, plus a live demo. Every member presents. **Jinglin Zhu** makes the
introduction, the business case and the conclusion; **everyone else makes and presents
the slides for their own packages.**

| # | Slide | Owner (makes + presents) | Built from | Course requirement |
|---|---|---|---|---|
| 1 | Title and team | Jinglin Zhu | proposal slide 1 | introduction |
| 2 | Background and business case: the 30+ night renter, the placement teams we serve, the decision the app supports | Jinglin Zhu | proposal slides 2-4 | background and problem definition |
| 3 | Data sources and procurement: Inside Airbnb + NYC 311 (links, size, format, how we got them, license) | Minqi Peng (A) | `01_extract` | data source specification and procurement |
| 4 | Architecture and technology choices: data lake diagram; why Spark, MongoDB, PostgreSQL, FastAPI + React | Minqi Peng (architecture) | `docs/architecture.md` | design choices and rationale |
| 5 | ETL with Spark: cleaning, 311 → neighborhood spatial join, scores per km² | Minqi Peng (B, C) | `02_transform_spark` | design choices (big data) |
| 6 | Data stores: MongoDB documents and indexes, PostgreSQL run log and metadata | Haosheng Cao (D) | `03_load_databases` | design choices (data stores) |
| 7 | Data quality, licensing and security: checks per stage, validators, read-only users, PII handling, CC BY 4.0 and NYC Open Data terms | Haosheng Cao (D) | `quality.py`, `dq_check`, `load/` | data quality dimensions, licensing |
| 8 | The app and live demo: ranking, map, complaint trend, listings; the agent answers a question | Pinrui Chen (E, H), with Jinglin Zhu (H) and Minqi Peng (agent) in the demo | `04_api_demo`, `web/` | demo of an API or interface |
| 9 | Scalability and cost: the cloud version of each part, rough monthly cost | Pinrui Chen | `docs/architecture.md` §8, proposal's AWS estimate | scalability |
| 10 | Findings, conclusion and future recommendations | Jinglin Zhu (with the evidence from F) | `05_evidence` | conclusion and future recommendations |

**How we build it**

- Use the course template (`docs/Managing Data Final Project Template.pptx`); Jinglin
  Zhu keeps the master deck. Each owner sends their slides (with speaker notes) to Jinglin.
- The demo has a fallback: a short screen recording of the app, in case the live demo fails.

| When | What |
|---|---|
| Nov 24-28 | the first gold data, so slides use real numbers (gold data and databases: done Nov 27); the evidence notebook (F) moved after Dec 4, the deck quotes its finding as text |
| by Mon Dec 1 | every owner's slides in the master deck |
| Tue Dec 2 | Jinglin's final pass (consistent style, numbers checked against the notebooks) |
| Wed Dec 3 | full rehearsal with the live demo; record the fallback video |
| Thu Dec 4, morning | deck submitted (due that morning for every group), then present |

The final deck goes into the Dec 14 submission too (max 12 slides).

## Final submission (Dec 14)

The lecturer asked for **the notebooks plus a .zip of the full repository** (Nov 23), and
the PowerPoint deck (max 12 slides). Run the notebooks so they show their outputs, commit
everything, then:

```bash
make submission   # writes submission/: the 5 .ipynb files + nyc-stay-lens-<commit>.zip
```

The zip is built with `git archive`, so it holds only committed files (no `data/`, `.env`,
`.venv/` or `node_modules/`).
