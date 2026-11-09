# NYC Stay Lens: notes for Claude

APAN 5400 group project (4 people). Ranks NYC neighborhoods for 30+ night renters using
Inside Airbnb listings and NYC 311 complaints. Present Dec 4, 2026 (slides + live demo);
final code due Dec 14. The graded deliverable is the notebooks in `notebooks/`.

## Commands

- `make setup`: `.venv` from `uv.lock`, Jupyter kernel "Python (nycstay)", commit hooks,
  `.env` from `.env.example`
- `make up` / `make down`: MongoDB + PostgreSQL in Docker
- `make doctor`: checks Python, Java, Docker, both databases, raw data
- `make test`: pytest; tests marked `spark` skip when Java is missing
- `make lint`: ruff on `src`, `tests`, `notebooks` (line length 100)
- `make pipeline`: run notebooks 01–03 headless (needs `make up`)
- `make serve`: Flask app at http://localhost:5000
- Run a single test: `.venv/bin/python -m pytest tests/test_api.py -q`

## Status: skeleton

The code is interfaces only until the team splits the work (decided Nov 9). Stubbed
functions raise `NotImplementedError`, API routes return 501, notebook step cells are
`# TODO`s, and tests for stubbed modules are skipped with a `pytestmark` line. Don't fill
in a stub unless the user asks for that package. Work packages: `docs/architecture.md` §10.

## Architecture

Pipeline: `01_extract` → `data/raw` → `02_transform_spark` → `data/curated` →
`data/gold` (Parquet) → `03_load_databases` → MongoDB + PostgreSQL → `04_api_demo` /
Flask. Notebooks explain and call the `nycstay` package in `src/nycstay/`; they hold no
real logic. Layers: `extract` → `transform` (the only Spark code) → `load` → `api`, plus
shared `config.py` (all paths, window, settings), `quality.py` (checks) and `areas.py`
(km² per neighborhood). `05_evidence` + `analysis.py` (pandas) check the gold layer;
livability is 311 complaints per km², not per listing (see that notebook).
Full rationale: `docs/architecture.md`.

## Rules

- Put logic in `src/nycstay/` with a test in `tests/`; notebooks only call it.
- Never write to or modify `data/raw/` (immutable). Never commit `data/` or `.env`.
- Paths, dates, and thresholds live in `config.py`; don't hard-code them elsewhere.
- `api/` must not import pyspark (the web app runs without Java).
- MongoDB is the main serving store. PostgreSQL holds only metadata (`etl_run`,
  `dq_check`) and `complaint_monthly`; the professor said it must not be the focus.
- Every pipeline notebook (01, 02, 03, 05) logs its run with `RunLogger` and gates on
  `run.check([...])`. 04 is a read-only demo and logs nothing.
- Add packages with `uv add`, never `pip install`. Commit `pyproject.toml` + `uv.lock`.
- Schema changes go in a new idempotent `sql/00N_*.sql` file.
- Git: branch `<first-name>/<topic>`, pull request into `main`. Don't commit or push
  unless asked.

## Gotchas

- Docker ports are 5433 (PostgreSQL) and 27018 (MongoDB), set in `.env`.
- Spark needs Java 17. `get_spark()` pins Spark's Python workers to the `.venv`
  interpreter; don't remove that (a system Python 3.14 caused version-mismatch errors).
- 311 analysis period: 2024-09-15 to 2026-09-14 (ends on the primary Airbnb snapshot).
  The raw export is 2020-present, sorted newest first, with display-name headers mapped
  in `extract/nyc311.KEEP_COLUMNS`.
- Airbnb snapshot 2026-09-14 is primary. 2025-12-04 has no prices at all; use it only
  for comparison.
- Commit hooks (nbstripout, ruff, 5 MB file limit) can modify files and stop a commit:
  `git add .` and commit again.

## More context

`README.md` (overview, git workflow), `docs/setup.md` (team setup),
`docs/architecture.md` (design), `PROJECT_CONTEXT.md` (decisions log, data profiles,
deadlines). Read `PROJECT_CONTEXT.md` only when you need the history.
