# Data lake (not in git)

Each member keeps a local copy. Notebook 01 checks that the files below exist.

```
data/
├── raw/                          BRONZE - files exactly as downloaded, never edited
│   ├── inside_airbnb/nyc/
│   │   ├── 2026-09-14/           primary snapshot (listings, calendar, reviews, neighbourhoods)
│   │   └── 2025-12-04/           earlier snapshot (no prices; used for change over time)
│   └── nyc_311/
│       └── 2026-11-06/           full 2020-present export from NYC Open Data (~16 GB CSV)
├── curated/                      SILVER - cleaned, typed Parquet (written by notebook 02)
└── gold/                         GOLD - scores, monthly counts, listing documents (notebook 02)
```

## Getting the raw files

**Inside Airbnb:** `nycstay.extract.airbnb.download_snapshot("2026-09-14")` (notebook 01)
downloads into the right folder. Inside Airbnb only keeps recent snapshots online, so get
the 2025-12-04 files from a teammate.

**NYC 311:** on the [dataset page](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9),
choose Export -> CSV and save the file into `raw/nyc_311/<download date>/`. Then set
`NYC311_EXPORT_DATE` in `src/nycstay/config.py`. Spark filters it to the analysis window.

Rule: a new download goes into a new dated folder. Never overwrite or edit raw files.
