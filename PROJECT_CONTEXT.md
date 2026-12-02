# APAN 5400 Term Project — Context

Summary of the planning session on Nov 2–4, 2026. Course: APAN 5400 Fundamentals of Data Engineering (Columbia SPS, Canvas course 250333). Team of 4: Minqi Peng, Jinglin Zhu, Haosheng Cao, Pinrui Chen.

## Deadlines (ET)
| Item | Due | Points | Notes |
|---|---|---|---|
| Proposal | Thu Nov 12, 11:59 PM | 100 | Slide deck (.pptx or PDF), aim for 7 slides. One member submits. |
| Presentation + demo | **Thu Dec 4** class | — | Confirmed by lecturer Amreeta Choudhury (Nov 5). Random presenting order (group numbers don't set it; reconfirmed Nov 23), so the slides are due the morning of Dec 4 for every group. Every member presents. |
| Final deliverables | Mon Dec 14, 11:59 PM | 400 | Jupyter notebooks (.ipynb) + a .zip of the full repository + PowerPoint (max 12 slides, confirmed Dec 1). The .zip was confirmed by the lecturer on Nov 23 (GitHub link welcome, not required). Architecture v2 proposal: docs/architecture-v2-proposal.md |
| Peer feedback | Mon Dec 14, 11:59 PM | 200 | Individual 100–150 word narrative of each member's contributions, include Group # |

Related: Spark class Nov 6, Quiz 4 (Spark) Nov 13; agentic AI class Nov 13, Assignment 4 (Agentic AI System) due Nov 30. Late penalty 3%/day. AI use must be acknowledged and cited (APA).

## Requirements
- Business idea around a Big Data set **≥ 1 GB**, with procurement details. "Not a SQL or analysis project" — think like a real product, with a comprehensive data lake diagram.
- **At least 3 course technologies**; template expects an API, one SQL DB, one NoSQL DB, and a big data tool such as Spark.
- Data store designs and an ETL process detailing all transformations from source to end user.
- Clean, commented Python in notebooks, consistent with the design.
- Live demo of a **web-based UI**.
- Slides cover: background/problem, data sources and procurement, design choices and rationale (pros/cons of SQL, NoSQL, big data tools), data lake diagram, data quality, licensing, security/laws, scalability and rough costs, conclusion and future work.

**Proposal slides (7):** title + members · problem and business idea · data sources (link, size, format, license, access) · proposed architecture diagram · technology choices and rationale · planned ETL steps and demo scope · team roles and timeline (each member's planned contributions is a required section).

**Final rubric (80 pts each):** Viability (use case + ≥1 GB data) · Design (≥3 technologies, data stores, ETL) · Implementation (clean, documented Python) · Delivery (web demo, data quality, licensing, scalability, time management) · Team Work (individual).

## Decisions so far
### Dataset — Option 1: NYC neighborhood stay advisor
- **Inside Airbnb NYC** — https://insideairbnb.com/get-the-data/ — listings.csv.gz, calendar.csv.gz, reviews.csv.gz, neighborhoods.csv/.geojson. Quarterly updates (latest NYC snapshot Sep 14, 2026). License **CC BY 4.0**. One snapshot may be under 1 GB on its own.
- **NYC 311 Service Requests (2020–present)** — https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9 — ~23M rows, updated daily, Socrata API (dataset id `erm2-nwe9`), includes complaint type, borough, zip, latitude/longitude. Pushes the combined data well over 1 GB.
- Idea: help travelers choose a neighborhood/listing using price, reviews, and complaint data (noise, sanitation); could also be framed as a pricing tool for hosts.

### Architecture
| Role | Technology |
|---|---|
| Transform (big data) | Spark / PySpark — clean 311 + calendar data, map complaints to Airbnb neighborhoods |
| NoSQL store (**main serving store**) | MongoDB: `neighbourhoods` (223 docs, one per neighborhood with listings, with Spark-computed score parts, monthly complaint series, registration share) and `listings` (~30K docs with amenities + 5 recent reviews). Serves every app page. |
| SQL store (**minor**, metadata/reporting) | PostgreSQL: `etl_run` (run log), `dq_check` (quality results), `complaint_monthly` (~26K rows for SQL reporting); serves `/api/pipeline/status`. Rebalanced Nov 5 per lecturer advice. |
| API + web UI | ~~Flask — API routes plus an HTML page that calls them~~. **Changed Nov 23:** FastAPI (docs at `/api/docs`) plus a separate React page in `web/` built with Node (Vite), with a MapLibre map |
| LLM agent chat (FR7) | Agentic AI (LangChain or LLM API) that answers questions by querying the databases. A stretch goal until Nov 9; now committed (Minqi Peng) |

Python is the implementation language and is not counted as one of the 3 technologies.

**Agent plan:** start with predefined tool functions (e.g. `cheapest_quiet_listings(...)`) that reuse the API's Repository methods; text-to-SQL only as an extra. Safeguards: read-only DB user, LIMIT and timeouts, show the executed query in the UI, test set of questions with known answers, note privacy/cost of cloud LLMs. Build the core pipeline first; the agent goes on top.

### Notebooks
1. `01_extract.ipynb` — download data, check size and quality
2. `02_transform_spark.ipynb` — clean and aggregate with PySpark
3. `03_load_databases.ipynb` — create Postgres tables / MongoDB collections and load (rerunnable)
4. `04_api_demo.ipynb` — calls every API route through FastAPI's test client (the live page runs with `make serve` on port 8000)
5. `05_evidence.ipynb` — exploratory checks on the gold layer (pandas only, `nycstay.analysis`): is the livability measure meaningful, and how do price and complaints relate. Added Nov 9.

~~Non-Python pieces go inside notebooks~~. **Changed Nov 7:** notebooks call the `nycstay` package in `src/` (hybrid design, see docs/architecture.md). 04 uses FastAPI's test client since Nov 23 (Flask's before); the live page runs with `make serve`.

### Code repo (built Nov 7, 2026)
- Layout follows cookiecutter-data-science + PySpark boilerplate patterns: `notebooks/01-04`, `src/nycstay/{config, extract, transform, quality, load, api, doctor}`, `sql/001_metadata_schema.sql`, `tests/`, `docker-compose.yml`, `Makefile`, `pyproject.toml` + `uv.lock`. Rationale and references: `docs/architecture.md`. Teammate setup: `docs/setup.md`.
- Data lake: `data/raw` (immutable, dated folders) → `data/curated` (Parquet) → `data/gold` (Parquet, the hand-off to notebook 03). All paths live in `config.py`.
- Raw data moved to `data/raw/inside_airbnb/nyc/{2026-09-14,2025-12-04}/` and `data/raw/nyc_311/2026-11-06/` (full 2020-present export, 16.3 GB, 44 columns). Data dictionary + API endpoint note moved to `docs/references/`.
- Analysis window in `config.py`: ~~2024-09-15 to 2026-09-14~~ (SODA count Nov 7: 7,551,287 rows; the proposal doc uses it since Nov 8). **Changed Nov 27 to 2024-09-01 to 2026-08-31** (24 whole months; SODA count Nov 27: 7,544,129 rows), because the old window put half months at both ends of every monthly series (found reviewing package D). Slides and the proposal should quote the new window.
- Environment: Python 3.12 via uv (`make setup` = `uv sync`), MongoDB 7.0.14 + PostgreSQL 16.4 in Docker on host ports **27018 / 5433** (a Homebrew PostgreSQL already uses 5432 on this Mac), `make doctor` checks a machine. Windows teammates use WSL 2. Java 17 (Homebrew OpenJDK 17.0.21) installed Nov 7. `get_spark()` pins Spark's Python workers to the .venv interpreter (Homebrew Python 3.14 on PATH caused PYTHON_VERSION_MISMATCH).
- Verified Nov 7: 32 tests pass (3 Spark tests skip without Java), ruff clean, notebook 01 ran end to end (run logged in PostgreSQL), notebooks 03 + 04 ran on synthetic gold data in throwaway databases. Nov 7 env check: all 35 tests pass incl. Spark; real listings clean to 29,918 rows (19,210 priced); a 20K-row 311 sample cleans to 19,648 rows, 98.6% matched to a neighborhood. The 311 export is sorted newest first.
- **First full run, Nov 9:** notebook 02 ran on the real data in 39 s, all checks passed: 29,918 listings (64.2% priced), 7,421,139 cleaned 311 complaints (1.4% with no neighborhood), 223 neighborhoods in gold, 167 of them scored (5+ priced listings in some room type, `MIN_PRICED_LISTINGS` in `config.py`).
- **Livability metric, Nov 9:** notebook 05 showed that complaints per 100 listings mostly tracks how few Airbnbs an area has (rank correlation with listing count −0.70; Midtown and Hell's Kitchen came out among the quietest). Complaints per km² of land does not (+0.63, i.e. busier areas are louder). The proposal and the code now use **per km²**: `transform/scores.py` scores `complaints_per_km2` (areas from `nycstay/areas.py`), MongoDB stores `area_km2` + `complaints_per_km2`, and the web page shows complaints/km². Re-ran 02 → 03 → 05 → 04 on Nov 9 (etl_run 5–7); quietest gold neighborhoods are now Edgemere, Sea Gate, Bergen Beach.
- **Livability counts all five complaint groups** (noise, sanitation, heat/hot water, rodents/pests, other). Decided Nov 9 to keep "other"; the slides, doc and evidence numbers are built on it.
- **Skeleton, Nov 9:** the implementation was stripped to interfaces so the four of us can split the work first. Kept: config, quality checks, RunLogger, `get_spark`, `get_db`, schema, Docker, doctor. Stubbed: extract, transform, areas, analysis, loaders, API, web page; notebook steps are TODOs; tests for stubs are skipped and serve as the spec. Work packages A–F in docs/architecture.md §10. The full working version (all 40 tests passing, run numbers above) is kept on the local branch `minqi/full-implementation` (commit 15e9abe, not pushed).
- **Job split, Nov 9** (slide 11 and the doc's Team roles section): Minqi Peng (already did the idea and repo architecture) owns 02 Spark and the LLM agent chat; Haosheng Cao owns 03 load, the read-only DB user, query timeouts and the rebuild from raw; Pinrui Chen owns 04 API + web UI (map, credit footer, live demo); Jinglin Zhu (already drafted the proposal slides) owns 01 extract, 05 evidence, the deck template and final pass, rehearsal and the user test. Extract moved from Minqi to Jinglin on Nov 9. Each owner makes and presents the slides for their own part (Nov 9). Evidence (Nov 24–28) comes before the final deck (Nov 28–Dec 3) so the slides use its charts; the proposal's evidence figures come from the Nov 9 prototype run, since the skeleton can't rebuild them before Spark is done. The agent is no longer a stretch goal: the doc, its architecture diagram and the repo docs say so since Nov 9.
- Evidence numbers (entire homes, 146 areas with 5+ priced listings): median of area medians $164/night; quietest quarter ≤ 7,111 complaints/km²; price vs per km² ρ = +0.42; 25 areas are at or below the median price and in the quietest quarter (13 Queens, 5 Staten Island, 5 Bronx, 2 Brooklyn); 23 quiet areas at ≤ $150. Review scores barely differ across complaint quartiles (4.73–4.78).

- **v2 architecture, Nov 23** (after the Nov 20 meeting with the lecturer and TA, and her Nov 23 email: submit the notebooks plus a .zip of the full repo; GitHub optional; presentation order random). The lecturer recommended a GitHub repo for the page design (name forgotten; it builds the page with Node.js) and suggested JavaScript. Decided: Flask → **FastAPI** (routes in `api/routes/`, Pydantic contract in `api/schemas.py`, docs at `/api/docs`); new **`web/`** (Vite + React + MapLibre, JavaScript, no TypeScript); new `GET /api/map/neighbourhoods` with `geometry` in neighbourhood docs (2dsphere); MongoDB `$jsonSchema` validators; read-only DB users and `QUERY_TIMEOUT_MS`; `/api/health`; demo Docker image (`docker/api.Dockerfile`, without pyspark, 1.5 GB) via `make app`; GitHub Actions CI; `make submission` (`git archive` zip + notebooks). Reference repos and reasoning: `docs/architecture-v2-proposal.md`, `docs/architecture.md` §9. Every stub now has an owner tag `TODO(Name, package X)`.
- **Job split update, Nov 23:** the web page is a new package **H, shared by Pinrui Chen and Jinglin Zhu** (suggested: Pinrui `App.jsx`, `Filters`, `RankTable`, `NeighbourhoodMap`, `StatusBadge`; Jinglin `ComplaintChart`, `ListingCards`, `ListingDetail`, `AskPanel`). Pinrui keeps the API (E). Haosheng's D adds validators, read-only users and `geometry`. Minqi did the v2 scaffolding and keeps B, C, G. **Extract (A, notebook 01) moved from Jinglin to Minqi** (Nov 23), so Jinglin has F (evidence), H (web page, with Pinrui), and the deck template and final pass. Per-person file lists: README "What each person implements".

- **Slide deck split, Nov 23** (final deck, planned for max 10 slides; the limit was confirmed as 12 on Dec 1): Jinglin Zhu makes the introduction (title), the background and business case, and the findings, conclusion and future recommendations; everyone else makes and presents the slides for their own packages. Plan: 1 title (Jinglin) · 2 background and business case (Jinglin) · 3 data sources and procurement (Minqi, A) · 4 architecture and technology choices (Minqi) · 5 Spark ETL (Minqi, B-C) · 6 data stores (Haosheng, D) · 7 data quality, licensing, security (Haosheng, D) · 8 app and live demo (Pinrui, with Jinglin for the page and Minqi for the agent) · 9 scalability and cost (Pinrui) · 10 findings, conclusion, future work (Jinglin). Owners' slides in Jinglin's master deck by Dec 1, final pass Dec 2, rehearsal and fallback demo video Dec 3, deck due the morning of Dec 4. Details: README "Final presentation (Dec 4)".
- **Dec 1:** the final slide limit is **12** (confirmed). Evidence (F, notebook 05) moved after the Dec 4 presentation, due with the Dec 14 submission: Jinglin's draft deck quotes the per-km² finding as text and has no chart from 05. Packages E, G and H are merged (#12, #13, #14).

### Repo and team workflow
- Repo lives **outside iCloud** (e.g. `~/Projects/apan5400-term-project`); iCloud can corrupt `.git` and offload files.
- Private GitHub repo, teammates as collaborators, feature branches + pull requests into `main` with one reviewer (no forks).
- One owner per notebook; `nbstripout` to clear outputs; shared code in a `.py` module.
- `.gitignore`: `data/`, `.env`. Commit a download script and `.env.example`.
- Docker Compose for `postgres`, `mongo`, pinned versions. Each member rebuilds databases locally with notebook 03; one person can share `data/gold/` so app-only teammates skip Spark and the 16 GB file.

### Data profile — Inside Airbnb NYC, Dec 2025 snapshot (in `data/Inside Airbnb/`)
Scraped Dec 4–11, 2025 (= 2025 Q4, a free snapshot). ~860 MB uncompressed in total.
| File | Rows | Cols | Uncompressed |
|---|---|---|---|
| listings.csv.gz | 36,261 | 85 | ~75 MB |
| calendar.csv.gz | 13,235,283 (Dec 2025–Dec 2026) | 7 | ~475 MB |
| reviews.csv.gz | 991,640 (2009–Dec 2025) | 6 | ~307 MB |
| neighborhoods.csv / .geojson | 230 neighborhoods | — | small |

`listings.csv` and `reviews.csv` (uncompressed) are summary subsets of the `.gz` files.

**Findings:**
- **No price data:** `price` is 100% empty in listings, the summary listings and all 13.2M calendar rows; `estimated_revenue_l365d` is also empty. Price-based features ("under $150/night") are not possible with this snapshot.
- **85.5% of listings require a 30+ night minimum** and 86.1% have no `license` (registered ones look like `OSE-STRREG-…`), consistent with NYC's short-term rental registration law. NYC Airbnb is now mostly monthly stays, which weakens a short-stay traveler-advisor idea.
- Usable: availability (`available` in calendar, `availability_*`), `estimated_occupancy_l365d`, review scores (31.3% empty), room type, location, amenities (JSON list → MongoDB), host fields, review text.
- PII: `host_name`, `reviewer_name`, review `comments` — drop or hash in ETL; mention on governance slide.

### Data profile — Inside Airbnb NYC, Sep 2026 snapshot (in `data/Inside Airbnb/14Sept/`)
Profiled Nov 5, 2026. Scraped Sep 14–15, 2026 (latest NYC snapshot, free). ~770 MB uncompressed in total.
| File | Rows | Cols | Uncompressed |
|---|---|---|---|
| listings.csv.gz | 29,918 | 90 | ~78 MB |
| calendar.csv.gz | 10,920,077 (Sep 2026–Sep 2027) | 5 | ~379 MB |
| reviews.csv.gz | 999,099 (May 2009–Sep 2026) | 6 | ~312 MB |
| neighborhoods.csv / .geojson | same as Dec 2025 | — | small |

**Findings (compared with Dec 2025):**
- **Price is back in listings:** 19,406 of 29,918 listings (64.9%) have `price`. Median ~$182/night, range $17.70–$31,537.82, so outliers need capping or filtering. `estimated_revenue_l365d` is 35.1% empty, so it's mostly filled in.
- **The calendar has no price column at all.** Its columns are `listing_id, date, available, minimum_nights, maximum_nights`, so there are no per-date prices. Price features have to use the listing-level `price` (one value per listing per snapshot).
- 80.7% of listings require a 30+ night minimum and 82.9% have no `license`. That's slightly lower than Dec 2025, but the market is still mostly monthly stays.
- Review scores are 27.1% empty.
- **Implication:** build on the Sep 2026 snapshot (as the primary one, or alongside Dec 2025). Price-based features ("under $X/night", price vs. complaints by neighborhood) are now possible at the listing level. The paid archived request is probably no longer needed just to get prices.

### NYC 311 download plan (superseded Nov 6–7: full bulk export downloaded; Spark filters it; `extract/nyc311.py` keeps the API path for checks/refreshes)
- **Endpoint (SODA2, no login needed):** `https://data.cityofnewyork.us/resource/erm2-nwe9.csv` — same dataset as `.../erm2-nwe9.json`; only the extension sets the format. Use `.csv` for bulk download (smaller, Spark-friendly), `.json` for quick checks like row counts. SODA3 (`/api/v3/views/...`) requires authentication — not needed.
- **Don't use the "Download file" button for everything:** all 23,008,706 rows × 45 columns ≈ 20 GB (measured ~900 bytes/row from a 5,000-row sample).
- **Scope (superseded; the window is now 2024-09-01 to 2026-08-31):** 2024-01-01 to 2025-12-31 to match the Airbnb period = **7,111,812 rows** (≈ 6.5 GB with all columns; much smaller with the 12 selected columns).
- **API field names** differ from the page's display names (e.g. "Problem (formerly Complaint Type)" → `complaint_type`). Selected: `unique_key, created_date, closed_date, agency, complaint_type, descriptor, status, incident_zip, borough, community_board, latitude, longitude`.
- **Paging:** default limit is 1,000 rows per request, so page with `$limit` / `$offset` and `$order=unique_key` (stable order, no duplicates or gaps). Pass SoQL as `params`, not typed into the URL. Lower the page size to 100,000 if requests time out.
- **App token (optional):** without one, requests may be throttled. Create a free token in the NYC Open Data developer portal, store it in `.env` as `SOCRATA_APP_TOKEN`, and send it as the `X-App-Token` header.

Extract code for `01_extract.ipynb` (untested at full scale):
```python
import os, requests, time
from pathlib import Path

URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
COLS = (
    "unique_key,created_date,closed_date,agency,complaint_type,descriptor,"
    "status,incident_zip,borough,community_board,latitude,longitude"
)
WHERE = "created_date between '2024-01-01T00:00:00' and '2025-12-31T23:59:59'"
PAGE = 500_000
headers = (
    {"X-App-Token": os.environ["SOCRATA_APP_TOKEN"]} if os.environ.get("SOCRATA_APP_TOKEN") else {}
)

out_dir = Path("data/raw/nyc_311/2024-2025")
out_dir.mkdir(parents=True, exist_ok=True)

offset = 0
while True:
    params = {
        "$select": COLS,
        "$where": WHERE,
        "$order": "unique_key",
        "$limit": PAGE,
        "$offset": offset,
    }
    r = requests.get(URL, params=params, headers=headers, timeout=300)
    r.raise_for_status()
    lines = r.text.count("\n") - 1  # minus the header row
    if lines <= 0:
        break
    (out_dir / f"part_{offset // PAGE:03d}.csv").write_text(r.text)
    print(f"saved rows {offset:,}–{offset + lines:,}")
    offset += PAGE
    time.sleep(1)  # be polite to the API
```

## Open items
- ~~Check whether the Sep 2026 snapshot includes `price`~~. Done Nov 5: yes, at the listing level (65% filled), but not in the calendar. See the Sep 2026 data profile. Whether older archived snapshots include it is still unknown, and that only matters for a multi-snapshot price trend.
- Reframe the use case around what the data supports (e.g. neighborhood insights for 30+ night renters, or short-term rental compliance and neighborhood impact with 311 data).
- ~~Inside Airbnb archived data request~~. **Decided Nov 5: not needed.** The free Sep 2026 snapshot has listing prices.
- Store snapshots in dated folders without spaces, e.g. `data/raw/inside_airbnb/nyc/2025-12-04/` — every snapshot uses the same file names.
- ~~Presentation date and setup files~~. Answered by the lecturer on Nov 5: present **Dec 4** (slides + demo due then); final code due Dec 14. Any setup is fine (docker-compose OK), but notebooks are highly recommended. **"As this is a Big Data application, PostgreSQL should not be the main focus"**, so lead with Spark, the data lake and MongoDB, and keep Postgres as a small serving layer. **Done Nov 5** in the proposal doc: MongoDB is the main store, PostgreSQL holds metadata, and Spark computes all scores. The AWS estimate is now ≈ $32–40 a month for the cloud demo and ≈ $160–280 for production (10 cities, daily), checked Nov 8 with the AWS Pricing Calculator. Final slide limit: **12**, confirmed Dec 1.
- ~~Proposal rubric~~. Found Nov 5: Use Case & Data 30 · Technical Viability & Relevance 40 (≥3 course technologies with solid rationale) · Scalability 30 (future scalability, cloud computing resources and their costs). Submit as .ppt/.pptx or PDF.
- ~~Assign the 4 roles~~. Done Nov 9 (job split), updated Nov 23 (web page package H: Pinrui Chen + Jinglin Zhu; extract A: Minqi Peng). See the README section "What each person implements".
- ~~Run the 311 extract and decide the join~~. Done Nov 7: full export downloaded; spatial join of lat/long to `neighbourhoods.geojson` in Spark (Shapely STRtree via `mapInPandas`).
- ~~Decide whether to update the proposal doc to the Sep 2024–Sep 2026 window~~. Done Nov 8: the doc uses 2024-09-15 to 2026-09-14 (7,551,287 requests) and describes the 16.3 GB bulk export, with the SODA API only for row-count checks and refreshes.
- ~~Install Java 17 and run notebook 02 on the real data~~. Done Nov 9 (see Code repo). Still to tune quality thresholds against the real numbers (e.g. 311 null-neighbourhood rate ≤ 10%; actual 1.4%).
- ~~Switch `scores.py` livability from per 100 listings to per km²~~. Done Nov 9.
- ~~A full 311 CSV export may have been started~~. It finished: it's the 16.3 GB file in `data/raw/nyc_311/2026-11-06/`.

## Proposal draft
- Written as a Claude Doc on Nov 5: https://claude.ai/artifact/V6phfBQ8Un2f3crHGoroko. Working title "NYC Stay Lens" (30+ night renters). Restructured Nov 5 into the 7 parts of docs/Project tips.docx: Executive summary, Introduction, General description, Specific requirements, Database engine (Postgres vs MySQL, MongoDB vs Cassandra), Data lake components (architecture, 3 lake configs, ETL, recovery/continuity), Data governance. These are followed by Scalability + AWS cost (≈ $32–40 demo / ≈ $160–280 production per month), Team roles + timeline, and Risks. All open questions are resolved.
- Nov 9 rubric pass: the doc now opens with a decision request and the client: housing placement teams that find furnished NYC housing for people staying 1–6 months (corporate housing / relocation firms placing interns and new hires, e.g. SIRVA, Weichert; university offices housing visiting scholars; staffing agencies placing travel nurses; broadened from intern housing programs alone so the users are many organizations), adds an "Evidence from our data" section, problem-tied success criteria, and a "Risks and assumptions" table (assumption · how it fails · early signal · fallback).
- Slides: `proposal/NYC_Stay_Lens_Proposal.pptx` (11 slides, Nov 9): title · summary + ask · problem & organization · evidence (two charts from notebook 05) · data sources · architecture · design choices · governance · scalability · success criteria + risks · team. Slides, doc, notebooks and docs use US "neighborhood" in prose; `neighbourhood` stays only in code, field, file and collection names (Inside Airbnb's spelling).
- The doc is the source of truth. `proposal/APAN 5400 Term Project Proposal.docx` and `.pdf` are exports of it (PDF on letter paper), last re-exported Nov 9. Edit the doc, then export again; don't edit the files by hand.
