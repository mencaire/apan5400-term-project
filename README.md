# NYC Stay Lens

A web app that ranks NYC's neighborhoods for people renting for 30+ nights. It combines
Inside Airbnb listings (price, availability, reviews) with NYC 311 complaints (noise,
sanitation, heat, rodents). APAN 5400 term project, Group: Minqi Peng, Jinglin Zhu,
Haosheng Cao, Pinrui Chen.

> **Status (Nov 9): skeleton.** The architecture, interfaces and setup are in place; the
> pipeline, loaders, API and web page are stubs to be built after the job split. See
> [docs/architecture.md §10](docs/architecture.md#10-implementation-map-skeleton-for-the-job-split)
> for the work packages, files, notebooks and tests.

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
  04_api_demo         Flask API + web page (make serve)
```

Design rationale and the alternatives we compared are in [docs/architecture.md](docs/architecture.md).

## Repository layout

```
├── notebooks/               the pipeline, run in order
│   ├── 01_extract             sources -> data/raw + checks
│   ├── 02_transform_spark     raw -> curated -> gold (PySpark)
│   ├── 03_load_databases      gold -> MongoDB + PostgreSQL
│   ├── 04_api_demo            Flask API + web page demo
│   └── 05_evidence            checks on the gold layer: livability measure, price vs quiet
├── src/nycstay/             tested code the notebooks call
│   ├── config.py              paths, window, connection settings
│   ├── areas.py               land area (km²) of each neighborhood polygon
│   ├── analysis.py            pandas checks behind 05_evidence
│   ├── extract/               Airbnb download, 311 export, SODA API
│   ├── transform/             Spark: cleaning, geo join, scores
│   ├── quality.py             data quality checks (all stages)
│   ├── load/                  MongoDB loader, PostgreSQL run log
│   ├── api/                   Flask app, repository, HTML page
│   └── doctor.py              make doctor: checks your machine
├── sql/                     PostgreSQL schema
├── tests/                   pytest (Spark tests need Java)
├── data/                    not in git; see data/README.md
├── docs/                    architecture.md, setup.md, course docs
├── proposal/                proposal deck and write-up
├── CLAUDE.md                project rules for AI coding assistants
├── docker-compose.yml       MongoDB 7.0 + PostgreSQL 16, pinned
├── Makefile                 setup, up, doctor, test, serve, ...
├── pyproject.toml           dependencies and tool settings
└── uv.lock                  exact package versions for everyone
```

## Setup

**Install once:** Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/),
[uv](https://docs.astral.sh/uv/), and Java 17 (for Spark). You do not install Python,
MongoDB, or PostgreSQL yourself: uv installs Python 3.12 and Docker runs both databases.
On Windows, do everything inside WSL 2. Exact install commands for each OS are in
**[docs/setup.md](docs/setup.md)**.

```bash
git clone git@github.com:mencaire/apan5400-term-project.git
cd apan5400-term-project
make setup      # Python env from uv.lock, Jupyter kernel, commit hooks, .env
make up         # MongoDB (port 27018) + PostgreSQL (port 5433) in Docker
make doctor     # every line should say OK
```

Then [get the data](#get-the-data) (below), run `make lab`, and run the notebooks
01 → 04 in order (choose the kernel "Python (nycstay)"); 05 is optional analysis.
`make serve` starts the web app at http://localhost:5000. While the code is a skeleton,
the notebooks stop at their first `TODO` and the page shows only its layout.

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
| Extract + Spark ETL | TBD | `01_extract`, `02_transform_spark`, `src/nycstay/extract`, `transform` |
| Data stores | TBD | `03_load_databases`, `src/nycstay/load`, `sql/`, `docker-compose.yml` |
| API + web UI | TBD | `04_api_demo`, `src/nycstay/api` |
| Architecture, governance, slides | TBD | `docs/`, `quality.py`, README |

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

**2. Work and commit** (run `make test` and `make lint` before pushing)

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

**311 complaints: 2024-09-15 to 2026-09-14** (24 months, 7,551,287 requests by the NYC
Open Data API count). The period ends on the date of the Inside Airbnb snapshot we
build on (**2026-09-14**), so complaints and listings describe the same moment.

- **Ends on the snapshot date:** complaints after it would describe a later city than
  the listings, prices, and reviews show.
- **Two full years:** each season counts twice (including two heating seasons), so one
  unusual summer or winter doesn't decide a neighborhood's score.
- **One set of rules:** NYC's short-term rental law (Local Law 18) has been enforced
  since September 2023, so the whole period falls under the rules the listings reflect.

The full 2020-present export stays unchanged in `data/raw/nyc_311/`; notebook 02 keeps
only this period. The dates are set once, as `WINDOW_START` and `WINDOW_END` in
`src/nycstay/config.py`. In monthly charts, September 2024 and September 2026 are half
months.

## Data and licenses

- [Inside Airbnb](https://insideairbnb.com/get-the-data/) NYC snapshots 2026-09-14
  (primary: prices, scores, listing pages) and 2025-12-04 (comparison only; published
  without prices), CC BY 4.0. Host and reviewer names are dropped; host ids are hashed.
- [NYC 311 Service Requests from 2020 to Present](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9/about_data),
  full export downloaded 2026-11-06, NYC Open Data terms of use. Used for the
  [analysis period](#analysis-period) above.
