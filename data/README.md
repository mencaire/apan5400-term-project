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

**Team members:** download `inside_airbnb.zip` and `nyc_311.zip` from the
[team Drive folder](https://drive.google.com/drive/folders/1D2O5Dr_J4bjW5INxzdQiNBDm6fd3txh7?usp=sharing),
put them in `data/raw/`, and unzip them there. See [Get the data](../README.md#get-the-data).

**Where the files originally came from** (only for a new, deliberate refresh):
- Inside Airbnb: `nycstay.extract.airbnb.download_snapshot("<date>")` downloads a snapshot
  into the right folder. Only recent snapshots stay online.
- NYC 311: on the [dataset page](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9/about_data),
  Export → CSV, saved into `raw/nyc_311/<download date>/`, then set `NYC311_EXPORT_DATE`
  in `src/nycstay/config.py`. Spark filters it to the analysis window.

Rule: a new download goes into a new dated folder, agreed with the team. Never overwrite
or edit raw files.
