# APAN 5400 Term Project — Context

Summary of the planning session on Nov 2–4, 2026. Course: APAN 5400 Fundamentals of Data Engineering (Columbia SPS, Canvas course 250333). Team of 4: Minqi Peng, Jinlin Zhu, Haosheng Cao, Pinrui Chen.

## Deadlines (ET)
| Item | Due | Points | Notes |
|---|---|---|---|
| Proposal | Thu Nov 12, 11:59 PM | 100 | Slide deck (.pptx or PDF), aim for 7 slides. One member submits. |
| Presentation + demo | **Thu Dec 4** class | — | Confirmed by lecturer Amreeta Choudhury (Nov 5). Random presenting order, so the slides and demo are due Dec 4 for every group. Every member presents. |
| Final deliverables | Mon Dec 14, 11:59 PM | 400 | Jupyter notebooks (.ipynb) + PowerPoint (max 10 slides) |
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
- **Inside Airbnb NYC** — https://insideairbnb.com/get-the-data/ — listings.csv.gz, calendar.csv.gz, reviews.csv.gz, neighbourhoods.csv/.geojson. Quarterly updates (latest NYC snapshot Sep 14, 2026). License **CC BY 4.0**. One snapshot may be under 1 GB on its own.
- **NYC 311 Service Requests (2020–present)** — https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9 — ~23M rows, updated daily, Socrata API (dataset id `erm2-nwe9`), includes complaint type, borough, zip, latitude/longitude. Pushes the combined data well over 1 GB.
- Idea: help travelers choose a neighborhood/listing using price, reviews, and complaint data (noise, sanitation); could also be framed as a pricing tool for hosts.

### Architecture
| Role | Technology |
|---|---|
| Transform (big data) | Spark / PySpark — clean 311 + calendar data, map complaints to Airbnb neighborhoods |
| NoSQL store (**main serving store**) | MongoDB: `neighbourhoods` (230 docs with Spark-computed score parts, monthly complaint series, registration share) and `listings` (~30K docs with amenities + 5 recent reviews). Serves every app page. |
| SQL store (**minor**, metadata/reporting) | PostgreSQL: `etl_run` (run log), `dq_check` (quality results), `complaint_monthly` (~28K rows for SQL reporting); serves `/api/pipeline/status`. Rebalanced Nov 5 per lecturer advice. |
| API + web UI | Flask — API routes plus an HTML page that calls them |
| Stretch goal | Agentic AI (LangChain or LLM API) that answers questions by querying the databases |

Python is the implementation language and is not counted as one of the 3 technologies.

**Agent plan:** start with predefined tool functions (e.g. `cheapest_quiet_listings(...)`) that reuse the Flask route logic; text-to-SQL only as an extra. Safeguards: read-only DB user, LIMIT and timeouts, show the executed query in the UI, test set of questions with known answers, note privacy/cost of cloud LLMs. Build the core pipeline first; the agent goes on top.

### Notebooks
1. `01_extract.ipynb` — download data, check size and quality
2. `02_transform_spark.ipynb` — clean and aggregate with PySpark
3. `03_load_databases.ipynb` — create Postgres tables / MongoDB collections and load (rerunnable)
4. `04_api_demo.ipynb` — Flask API and web page (run with `app.run(port=5000, use_reloader=False)`)

~~Non-Python pieces go inside notebooks~~. **Changed Nov 7:** notebooks call the `nycstay` package in `src/` (hybrid design, see docs/architecture.md). 04 uses Flask's test client; the live page runs with `make serve`.

### Code repo (built Nov 7, 2026)
- Layout follows cookiecutter-data-science + PySpark boilerplate patterns: `notebooks/01-04`, `src/nycstay/{config, extract, transform, quality, load, api, doctor}`, `sql/001_metadata_schema.sql`, `tests/`, `docker-compose.yml`, `Makefile`, `pyproject.toml` + `uv.lock`. Rationale and references: `docs/architecture.md`. Teammate setup: `docs/setup.md`.
- Data lake: `data/raw` (immutable, dated folders) → `data/curated` (Parquet) → `data/gold` (Parquet, the hand-off to notebook 03). All paths live in `config.py`.
- Raw data moved to `data/raw/inside_airbnb/nyc/{2026-09-14,2025-12-04}/` and `data/raw/nyc_311/2026-11-06/` (full 2020-present export, 16.3 GB, 44 columns). Data dictionary + API endpoint note moved to `docs/references/`.
- Analysis window in `config.py`: **2024-09-15 to 2026-09-14** (SODA count Nov 7: 7,551,287 rows). The proposal doc uses this window since Nov 8.
- Environment: Python 3.12 via uv (`make setup` = `uv sync`), MongoDB 7.0.14 + PostgreSQL 16.4 in Docker on host ports **27018 / 5433** (a Homebrew PostgreSQL already uses 5432 on this Mac), `make doctor` checks a machine. Windows teammates use WSL 2. Java 17 (Homebrew OpenJDK 17.0.21) installed Nov 7. `get_spark()` pins Spark's Python workers to the .venv interpreter (Homebrew Python 3.14 on PATH caused PYTHON_VERSION_MISMATCH).
- Verified Nov 7: 32 tests pass (3 Spark tests skip without Java), ruff clean, notebook 01 ran end to end (run logged in PostgreSQL), notebooks 03 + 04 ran on synthetic gold data in throwaway databases. Nov 7 env check: all 35 tests pass incl. Spark; real listings clean to 29,918 rows (19,210 priced); a 20K-row 311 sample cleans to 19,648 rows, 98.6% matched to a neighbourhood. The 311 export is sorted newest first. Full notebook 02 not yet run.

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
| neighbourhoods.csv / .geojson | 230 neighbourhoods | — | small |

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
| neighbourhoods.csv / .geojson | same as Dec 2025 | — | small |

**Findings (compared with Dec 2025):**
- **Price is back in listings:** 19,406 of 29,918 listings (64.9%) have `price`. Median ~$182/night, range $17.70–$31,537.82, so outliers need capping or filtering. `estimated_revenue_l365d` is 35.1% empty, so it's mostly filled in.
- **The calendar has no price column at all.** Its columns are `listing_id, date, available, minimum_nights, maximum_nights`, so there are no per-date prices. Price features have to use the listing-level `price` (one value per listing per snapshot).
- 80.7% of listings require a 30+ night minimum and 82.9% have no `license`. That's slightly lower than Dec 2025, but the market is still mostly monthly stays.
- Review scores are 27.1% empty.
- **Implication:** build on the Sep 2026 snapshot (as the primary one, or alongside Dec 2025). Price-based features ("under $X/night", price vs. complaints by neighbourhood) are now possible at the listing level. The paid archived request is probably no longer needed just to get prices.

### NYC 311 download plan (superseded Nov 6–7: full bulk export downloaded; Spark filters it; `extract/nyc311.py` keeps the API path for checks/refreshes)
- **Endpoint (SODA2, no login needed):** `https://data.cityofnewyork.us/resource/erm2-nwe9.csv` — same dataset as `.../erm2-nwe9.json`; only the extension sets the format. Use `.csv` for bulk download (smaller, Spark-friendly), `.json` for quick checks like row counts. SODA3 (`/api/v3/views/...`) requires authentication — not needed.
- **Don't use the "Download file" button for everything:** all 23,008,706 rows × 45 columns ≈ 20 GB (measured ~900 bytes/row from a 5,000-row sample).
- **Scope (superseded; the window is now 2024-09-15 to 2026-09-14):** 2024-01-01 to 2025-12-31 to match the Airbnb period = **7,111,812 rows** (≈ 6.5 GB with all columns; much smaller with the 12 selected columns).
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
- ~~Presentation date and setup files~~. Answered by the lecturer on Nov 5: present **Dec 4** (slides + demo due then); final code due Dec 14. Any setup is fine (docker-compose OK), but notebooks are highly recommended. **"As this is a Big Data application, PostgreSQL should not be the main focus"**, so lead with Spark, the data lake and MongoDB, and keep Postgres as a small serving layer. **Done Nov 5** in the proposal doc: MongoDB is the main store, PostgreSQL holds metadata, and Spark computes all scores. The AWS estimate is now ~$35–105 for a demo and ~$320–570 for production per month (unverified). Still unconfirmed: final slide limit (10 vs 12).
- ~~Proposal rubric~~. Found Nov 5: Use Case & Data 30 · Technical Viability & Relevance 40 (≥3 course technologies with solid rationale) · Scalability 30 (future scalability, cloud computing resources and their costs). Submit as .ppt/.pptx or PDF.
- Assign the 4 roles (e.g. ETL/Spark, data stores, Flask/demo, architecture/governance + agent). Names are in the proposal doc; mapping members to roles still TBD.
- ~~Run the 311 extract and decide the join~~. Done Nov 7: full export downloaded; spatial join of lat/long to `neighbourhoods.geojson` in Spark (Shapely STRtree via `mapInPandas`).
- ~~Decide whether to update the proposal doc to the Sep 2024–Sep 2026 window~~. Done Nov 8: the doc uses 2024-09-15 to 2026-09-14 (7,551,287 requests) and describes the 16.3 GB bulk export, with the SODA API only for row-count checks and refreshes.
- Install Java 17 and run notebook 02 on the real data; then tune quality thresholds (e.g. 311 null-neighbourhood rate ≤ 10%).
- ~~A full 311 CSV export may have been started~~. It finished: it's the 16.3 GB file in `data/raw/nyc_311/2026-11-06/`.

## Proposal draft
- Written as a Claude Doc on Nov 5: https://claude.ai/artifact/V6phfBQ8Un2f3crHGoroko. Working title "NYC Stay Lens" (30+ night renters). Restructured Nov 5 into the 7 parts of docs/Project tips.docx: Executive summary, Introduction, General description, Specific requirements, Database engine (Postgres vs MySQL, MongoDB vs Cassandra), Data lake components (architecture, 3 lake configs, ETL, recovery/continuity), Data governance. These are followed by Scalability + AWS cost (~$35–105 demo / ~$320–570 production per month, unverified), Team roles + timeline, and Risks. All open questions are resolved.
- The doc is the source of truth. `proposal/APAN 5400 Term Project Proposal.docx` and `.pdf` are exports of it (PDF on letter paper), last re-exported Nov 8. Edit the doc, then export again; don't edit the files by hand.
