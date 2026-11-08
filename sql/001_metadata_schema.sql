-- PostgreSQL = metadata and reporting store (small by design; MongoDB serves the app).
-- Docker runs this file once, when the postgres volume is first created.
-- Notebook 03 also applies it, so it must stay idempotent (IF NOT EXISTS everywhere).

-- One row per notebook run: what ran, on which snapshot, and how it ended.
CREATE TABLE IF NOT EXISTS etl_run (
    run_id           BIGSERIAL PRIMARY KEY,
    notebook         TEXT        NOT NULL,              -- e.g. '02_transform_spark'
    source_snapshot  DATE,                              -- Airbnb snapshot the run used
    started_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at      TIMESTAMPTZ,
    status           TEXT        NOT NULL DEFAULT 'running'
                     CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_out         BIGINT,
    notes            TEXT
);

-- One row per data quality check, linked to the run that produced it.
CREATE TABLE IF NOT EXISTS dq_check (
    check_id    BIGSERIAL PRIMARY KEY,
    run_id      BIGINT      NOT NULL REFERENCES etl_run (run_id) ON DELETE CASCADE,
    check_name  TEXT        NOT NULL,                   -- e.g. 'row_count', 'no_duplicate_key'
    table_name  TEXT        NOT NULL,                   -- dataset the check ran on
    passed      BOOLEAN     NOT NULL,
    observed    TEXT,
    expected    TEXT,
    checked_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS dq_check_run_idx ON dq_check (run_id);

-- Monthly 311 complaint counts per neighbourhood, for SQL reporting.
-- ~230 neighbourhoods x 24 months x 5 groups = ~28K rows.
CREATE TABLE IF NOT EXISTS complaint_monthly (
    neighbourhood    TEXT    NOT NULL,
    borough          TEXT    NOT NULL,
    month            DATE    NOT NULL,                  -- first day of the month
    complaint_group  TEXT    NOT NULL
                     CHECK (complaint_group IN ('noise', 'sanitation', 'heat_hot_water',
                                                'rodents_pests', 'other')),
    n_complaints     INTEGER NOT NULL CHECK (n_complaints >= 0),
    PRIMARY KEY (neighbourhood, month, complaint_group)
);

-- Latest run per notebook, used by GET /api/pipeline/status.
CREATE OR REPLACE VIEW latest_run AS
SELECT DISTINCT ON (notebook) *
FROM etl_run
ORDER BY notebook, started_at DESC;
