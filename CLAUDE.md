# NYC Stay Lens: notes for Claude

APAN 5400 group project (4 people). Ranks NYC neighborhoods for 30+ night renters using
Inside Airbnb listings and NYC 311 complaints. Present Dec 4, 2026 (slides + live demo);
final code due Dec 14. The graded deliverable is the notebooks in `notebooks/` plus a .zip
of the full repo (lecturer, Nov 23). Proposed v2 app layout: `docs/architecture-v2-proposal.md`.

## Commands

- `make setup`: `.venv` from `uv.lock`, `web/node_modules` (`npm ci`), Jupyter kernel
  "Python (nycstay)", commit hooks, `.env` from `.env.example`
- `make up` / `make down`: MongoDB + PostgreSQL in Docker
- `make doctor`: checks Python, Java, Node, Docker, both databases, raw data
- `make test`: pytest; tests marked `spark` skip when Java is missing
- `make lint`: ruff on `src`, `tests`, `notebooks` (line length 100)
- `make pipeline`: run notebooks 01–03 headless (needs `make up`)
- `make serve`: FastAPI at http://localhost:8000 (API under `/api`, docs at `/api/docs`,
  built page at `/`); `make web-dev`: page with live reload on :5173; `make web-build`
- `make app`: demo app in Docker (profile `app`); `make submission`: notebooks + repo .zip
- Web build check: `cd web && npm run build`
- Run a single test: `.venv/bin/python -m pytest tests/test_api.py -q`

## Status: all packages merged except F

Packages A–E, G and H are merged (Dec 1). Package F (evidence: `analysis.py`, notebook 05,
the three `@skip_until_f` tests) is still a stub, owned by Jinglin Zhu and due with the
Dec 14 submission; don't implement it unless the user asks for package F. Its TODOs carry
the owner tag `# TODO(Jinglin Zhu, package F)`; keep those tags when editing. Once F is
merged: delete the `per-file-ignores` block in `pyproject.toml` (notebook 05's setup cell
imports what its TODO cells will call) and `docs/architecture.md` §10. Owners: README
section "What each person implements".

## Architecture

Pipeline: `01_extract` → `data/raw` → `02_transform_spark` → `data/curated` →
`data/gold` (Parquet) → `03_load_databases` → MongoDB + PostgreSQL → FastAPI
(`api/`, also run by `04_api_demo`) → the React page in `web/` (Vite, MapLibre map). Notebooks explain and call the `nycstay` package in `src/nycstay/`; they hold no
real logic. Layers: `extract` → `transform` (the only Spark code) → `load` → `api`, plus
shared `config.py` (all paths, window, settings), `quality.py` (checks) and `areas.py`
(km² per neighborhood). `05_evidence` + `analysis.py` (pandas) check the gold layer;
livability is 311 complaints per km², not per listing (see that notebook).
The page only displays data: ranking, scoring and filtering stay in Python/MongoDB
(the graded part). `web/src/api.js` is the only file that calls the API; the contract
is `api/schemas.py`, published at `/api/docs`. Full rationale: `docs/architecture.md`
(v2 changes: `docs/architecture-v2-proposal.md`).

## Rules

- Put logic in `src/nycstay/` with a test in `tests/`; notebooks only call it.
- Never write to or modify `data/raw/` (immutable). Never commit `data/` or `.env`.
- Paths, dates, and thresholds live in `config.py`; don't hard-code them elsewhere.
- `api/` must not import pyspark (the web app runs without Java; the Docker image
  `docker/api.Dockerfile` leaves pyspark out, so an import would crash the demo).
- MongoDB is the main serving store. PostgreSQL holds only metadata (`etl_run`,
  `dq_check`) and `complaint_monthly`; the professor said it must not be the focus.
- Every pipeline notebook (01, 02, 03, 05) logs its run with `RunLogger` and gates on
  `run.check([...])`. 04 is a read-only demo and logs nothing.
- Add packages with `uv add`, never `pip install`. Commit `pyproject.toml` + `uv.lock`.
  Web packages: `cd web && npm install <name>`; commit `package.json` + `package-lock.json`.
- Schema changes go in a new idempotent `sql/00N_*.sql` file.
- Git: branch `<first-name>/<topic>`, pull request into `main`. Don't commit or push
  unless asked.

## Gotchas

- Docker ports are 5433 (PostgreSQL) and 27018 (MongoDB), set in `.env`. The API is on
  8000 (`API_PORT`), the page dev server on 5173 (it forwards `/api` to 8000).
- Notebooks are stored without outputs (nbstripout); `make submission` copies them from
  the working copy, so run them first.
- Pinned tool versions: Python 3.12 (`.python-version`), Node 22 (`web/.nvmrc`; npm has
  `engine-strict`, so other Node versions fail `npm ci`), Java 17, uv >= 0.13. `make doctor`
  checks all of them.
- Spark needs Java 17. `get_spark()` pins Spark's Python workers to the `.venv`
  interpreter; don't remove that (a system Python 3.14 caused version-mismatch errors).
- 311 analysis period: 2024-09-01 to 2026-08-31 (24 whole months before the primary
  Airbnb snapshot's month; changed Nov 27 from 2024-09-15..2026-09-14 to drop half months).
  The raw export is 2020-present, sorted newest first, with display-name headers mapped
  in `extract/nyc311.KEEP_COLUMNS`.
- Airbnb snapshot 2026-09-14 is primary. 2025-12-04 has no prices at all; use it only
  for comparison.
- The agent (`api/agent.py`, `POST /api/ask`) uses Gemini via `google-genai`;
  `GEMINI_API_KEY` in `.env` turns it on (503 without). Its tools only wrap `Repository`
  methods. Tests marked `llm` call Gemini and run only with `NYCSTAY_LLM_TESTS=1`.
- Commit hooks (nbstripout, ruff, 5 MB file limit) can modify files and stop a commit:
  `git add .` and commit again.

## More context

`README.md` (overview, git workflow), `docs/setup.md` (team setup),
`docs/architecture.md` (design), `PROJECT_CONTEXT.md` (decisions log, data profiles,
deadlines). Read `PROJECT_CONTEXT.md` only when you need the history.
