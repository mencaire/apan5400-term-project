# Architecture v2: a full application repo

Status: **accepted Nov 23 and scaffolded** on branch `minqi/v2-architecture` (stubs only;
owners implement them). It builds on [architecture.md](architecture.md), which now
includes these changes. Decisions: FastAPI instead of Flask; a Node-built page in `web/`;
the page is package H, shared by Pinrui Chen and Jinglin Zhu (§6).

## 1. Why now

On Nov 23 the lecturer confirmed the submission format: **the notebooks plus a .zip of the
full repository**. A GitHub link is welcome but not required, and the presentation order
will be random. Since the graders get the whole repo, we no longer have to keep everything
inside Python notebooks. The lecturer also suggested a JavaScript front end. This proposal
says what to add to make the app more solid for the Dec 4 live demo, and what to leave out.

Guiding rule: **the data engineering stays in Python and stays graded in the notebooks.**
JavaScript only draws the page. It never ranks, scores or cleans data. That keeps the
"Implementation (clean, documented Python)" rubric line about our real work.

## 2. What stays the same

- Pipeline `01_extract → 02_transform_spark → 03_load_databases`, the medallion zones,
  Spark as the only big data step, and `RunLogger` gates on every pipeline notebook.
- The `nycstay` package layers (`extract → transform → load → api`), `config.py`,
  `quality.py`, and the rule that `api/` never imports pyspark.
- MongoDB as the main serving store and PostgreSQL for metadata only.
- Work packages A–G and their owners (architecture.md §10). v2 only changes how E is
  built and adds a few small shared pieces.

## 3. Proposed layout

```
apan5400-term-project/
├── notebooks/                 graded; 01–05 unchanged (04 now also opens the API docs)
├── src/nycstay/
│   ├── extract/ transform/ load/ quality.py config.py areas.py analysis.py   unchanged
│   └── api/                   CHANGED: FastAPI instead of Flask
│       ├── main.py            app factory, CORS, serves web/dist as static files
│       ├── deps.py            Repository + Postgres status injected per request
│       ├── schemas.py         Pydantic request/response models = the API contract
│       ├── repository.py      Repository protocol + MongoRepository (maxTimeMS on every query)
│       └── routes/            neighbourhoods.py (+ /map/neighbourhoods), listings.py,
│                              pipeline.py, ask.py, health.py
├── web/                       NEW: the front end (Vite + React, JavaScript)
│   ├── src/api.js             one fetch wrapper; the only file that knows the URLs
│   ├── src/components/        Filters, RankTable, NeighbourhoodMap, ComplaintChart,
│   │                          ListingCards, ListingDetail, StatusBadge, CreditsFooter, AskPanel
│   ├── src/App.jsx
│   ├── vite.config.js         dev proxy /api → http://localhost:8000
│   └── package.json + package-lock.json
│   └── load/                  + json_schema, create_readonly_user (mongo.py),
│                                create_readonly_role (postgres.py), geometry in docs
├── tests/                     test_api.py on FastAPI's TestClient (same fake repo)
│                              + test_api_contract.py (runs now: routes, validation, errors)
├── docker/api.Dockerfile      NEW: builds web/, then runs the API with uvicorn
├── docker-compose.yml         + `app` profile: `docker compose --profile app up`
├── .github/workflows/ci.yml   NEW: ruff + pytest (non-Spark) + `npm run build`
└── scripts/make_submission.sh NEW: builds the .zip the lecturer asked for
```

## 4. The changes and why

| # | Change | Why | Borrowed from |
|---|---|---|---|
| 1 | **Flask → FastAPI** for `api/` | Automatic OpenAPI docs at `/api/docs`, a clickable API for the "demo of an API" requirement. Pydantic validates query params (no hand-written 400s). Every route is still a 501 stub, so switching now costs almost nothing. | [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) (`backend/app/api/{deps.py, routes/}`, `models.py`) |
| 2 | **`web/` with Vite + React** | Lecturer's suggestion. Components can be split among people without merge conflicts in one HTML file. Vite builds to static files, so the demo runs as one server. | same template's `frontend/` (we skip TypeScript, TanStack Router and the UI kit to keep it learnable in a week) |
| 3 | **MapLibre GL map** of ranked neighborhoods (choropleth from `neighbourhoods.geojson`) | The map is promised on proposal slide 6. MapLibre is open source and needs no API key; CARTO/OSM tiles carry the credit we already promised. | [maplibre/maplibre-gl-js](https://github.com/maplibre/maplibre-gl-js), [visgl/react-map-gl](https://github.com/visgl/react-map-gl) |
| 4 | **Pydantic schemas = the contract** between the API owner and the front-end work | Front end can be built against `/docs` and the fake repo before MongoDB is loaded. | full-stack-fastapi-template |
| 5 | **MongoDB `$jsonSchema` validators** on `neighbourhoods` and `listings`, applied to the staging collection before the rename | A bad document is rejected at load time, not in the demo. A data quality dimension for the slides (validity), enforced by the store. | [hybrid-elt-bigdata-pipeline](https://github.com/RyadAbdullahAlshwish/hybrid-elt-bigdata-pipeline) |
| 6 | **Read-only DB users and `maxTimeMS` / statement timeouts** | Already promised on slide 8 (Haosheng). Now has a home: `load/mongo.create_readonly_user`, `load/postgres.create_readonly_role`, `QUERY_TIMEOUT_MS` in `config.py`, used by `repository.py`. Done in Python (not a .sql/.js file) so passwords come from `.env`. | — |
| 7 | **`/api/health`** (pings both stores) | Docker healthcheck and a 5-second pre-demo check. | full-stack-fastapi-template (`utils/health-check`) |
| 8 | **App container** (`docker/api.Dockerfile`, compose `app` profile) | The demo laptop runs `make app` and nothing else. Spark stays outside Docker (Java, 16 GB input); the image leaves pyspark out (1.5 GB instead of 6 GB). | full-stack-fastapi-template `compose.yml` |
| 9 | **GitHub Actions CI**: ruff, pytest, `npm ci && npm run build` on every pull request | Four people merging in the last week: a broken `main` is the biggest demo risk. | full-stack-fastapi-template `.github/workflows` |
| 10 | **`scripts/make_submission.sh`** using `git archive` | Produces exactly the tracked files, so `data/`, `.env`, `node_modules/` and `.venv/` can't leak into the .zip. | — |
| 11 | **Demo fallback**: a small gold snapshot (a few MB) on the team drive plus `make demo-load` | If the full rebuild fails on Dec 3, notebook 03 loads the snapshot and the demo still works. | architecture.md §2 (gold is already the hand-off point) |

## 5. Deliberately left out

| Not adding | Reason |
|---|---|
| TypeScript, generated API client, TanStack Router, Tailwind/shadcn | Learning cost is larger than the benefit for 11 days; `api.js` + `/docs` covers the contract. |
| Next.js / server-side rendering | One page, no SEO need; a static Vite build is simpler to serve and to zip. |
| Airflow, Dagster, Kafka, dbt | Same reasons as architecture.md §9: notebooks run by hand are the course format. Mention as future work. |
| Auth, user accounts, Traefik proxy | The app is read-only public data; nothing to protect beyond the read-only DB users. |
| Moving ranking into JavaScript | Ranking stays a MongoDB aggregation driven by Python (graded work). |

## 6. Effect on work packages (decided Nov 23)

| Package | Change |
|---|---|
| D (Haosheng Cao) | + `json_schema` validators on staging collections; + read-only users; + `geometry` in neighbourhood docs |
| E (Pinrui Chen) | FastAPI routes and `MongoRepository` (the page moved to H) |
| H (new: Pinrui Chen + Jinglin Zhu) | the page in `web/` |
| G (Minqi Peng) | `POST /api/ask` is `routes/ask.py`; `AskPanel.jsx` is in H |
| Shared (Minqi Peng, done) | FastAPI skeleton with 501 routes, `web/` skeleton, Dockerfile, CI, submission script, docs |
| A, B, C, F | none |

## 7. Timeline (today is Nov 23)

| When | What |
|---|---|
| Nov 23–24 | Team agrees on this proposal (or trims it). Scaffolding PR: FastAPI stubs, `web/` shell, CI, submission script. |
| Nov 24–30 | Owners implement against the new skeleton. E builds the page on the fake repo first. |
| Dec 1–2 | Full rebuild from raw, load, demo rehearsal on the app container. |
| Dec 3 | Freeze `main`; make the demo snapshot. |
| Dec 4 | Slides due in the morning; present and demo. |
| Dec 5–14 | Docker polish, extra tests, final notebooks; `scripts/make_submission.sh` → upload notebooks + .zip. |

**Must have for Dec 4:** 1, 2, 3, 4, 7, 11. **Can wait until Dec 14:** 5, 6, 8, 9, 10
(6 is promised in the proposal, so it must land by Dec 14).

## 8. Answers to the open questions (Nov 23)

1. The lecturer's repo: the name is forgotten, but it builds the page with Node.js, which
   is what `web/` does (Vite on Node 22).
2. FastAPI: yes. Repo docs are updated; the submitted proposal slides still say Flask, so
   the final deck should say FastAPI.
3. Jinglin Zhu works on `web/` with Pinrui Chen (package H).
