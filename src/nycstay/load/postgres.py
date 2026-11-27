"""PostgreSQL: pipeline run log, quality-check results, and monthly complaint counts.

PostgreSQL is deliberately small here (under 100K rows). It answers "what ran, when, on
which data, and did it pass?" while MongoDB serves the app.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from types import TracebackType

import pandas as pd
import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from nycstay.config import COMPLAINT_GROUPS, PROJECT_ROOT, QUERY_TIMEOUT_MS, get_settings
from nycstay.quality import CheckResult, QualityError, assert_passed, to_frame

SCHEMA_FILE = PROJECT_ROOT / "sql" / "001_metadata_schema.sql"
COMPLAINT_MONTHLY_COLUMNS = ("neighbourhood", "borough", "month", "complaint_group", "n_complaints")


def connect(dsn: str | None = None) -> psycopg.Connection:
    """Open a connection (autocommit off; use `with conn:` blocks to commit)."""
    return psycopg.connect(dsn or get_settings().postgres_dsn, row_factory=dict_row)


def apply_schema(conn: psycopg.Connection) -> None:
    """Create tables and views if missing (the SQL file is idempotent)."""
    with conn.cursor() as cur:
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()


class RunLogger:
    """Records one notebook run in etl_run and its checks in dq_check.

    In a script:
        with RunLogger("02_transform_spark", snapshot="2026-09-14") as run:
            run.check(results)
            run.rows_out = 29_918
    In a notebook, where one `with` block cannot span cells:
        run = RunLogger("02_transform_spark", snapshot="2026-09-14").start()
        run.check(results)   # logs, and on failure marks the run failed and raises
        run.finish()
    A run that crashes outside check() stays 'running' with no finished_at, which the
    status endpoint shows as an unfinished run.
    """

    def __init__(self, notebook: str, snapshot: str | date | None = None, dsn: str | None = None):
        self.notebook, self.snapshot, self.dsn = notebook, snapshot, dsn
        self.rows_out: int | None = None
        self.notes: str | None = None
        self.run_id: int | None = None
        self._conn: psycopg.Connection | None = None

    def __enter__(self) -> RunLogger:
        return self.start()

    def start(self) -> RunLogger:
        self._conn = connect(self.dsn)
        apply_schema(self._conn)
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO etl_run (notebook, source_snapshot) VALUES (%s, %s) RETURNING run_id",
                (self.notebook, self.snapshot),
            )
            self.run_id = cur.fetchone()["run_id"]
        self._conn.commit()
        return self

    def log_checks(self, results: Iterable[CheckResult]) -> None:
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO dq_check (run_id, check_name, table_name, passed, observed, expected)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (self.run_id, r.check_name, r.table_name, r.passed, r.observed, r.expected)
                    for r in results
                ],
            )
        self._conn.commit()

    def check(self, results: Iterable[CheckResult]) -> pd.DataFrame:
        """Log the results; if any failed, close the run as failed and raise QualityError.

        Returns the results as a table so a notebook cell can display them.
        """
        results = list(results)
        self.log_checks(results)
        try:
            assert_passed(results)
        except QualityError as exc:
            self.finish(exc)
            raise
        return to_frame(results)

    def finish(self, error: BaseException | None = None) -> None:
        """Close the run as succeeded, or as failed when an error is given."""
        if self._conn is None or self._conn.closed:
            return  # already finished (e.g. by a failed check)
        status = "failed" if error else "succeeded"
        notes = self.notes or (f"{type(error).__name__}: {error}" if error else None)
        with self._conn.cursor() as cur:
            cur.execute(
                "UPDATE etl_run SET finished_at = now(), status = %s, rows_out = %s, notes = %s"
                " WHERE run_id = %s",
                (status, self.rows_out, notes, self.run_id),
            )
        self._conn.commit()
        self._conn.close()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.finish(exc)


def load_complaint_monthly(conn: psycopg.Connection, monthly: pd.DataFrame) -> int:
    """Replace complaint_monthly with the gold rows (TRUNCATE + COPY). Returns rows loaded.

    Columns: neighbourhood, borough, month, complaint_group, n_complaints.
    TRUNCATE and COPY run in one transaction: if a row breaks a constraint (unknown group,
    negative count, duplicate key), nothing is committed and the old rows stay.
    """
    missing = set(COMPLAINT_MONTHLY_COLUMNS) - set(monthly.columns)
    if missing:
        raise ValueError(f"complaint_monthly is missing columns: {sorted(missing)}")
    unknown = set(monthly["complaint_group"]) - set(COMPLAINT_GROUPS)
    if unknown:
        raise ValueError(f"unknown complaint_group values: {sorted(unknown)}")

    rows = monthly[list(COMPLAINT_MONTHLY_COLUMNS)].assign(
        month=pd.to_datetime(monthly["month"]).dt.date,
        n_complaints=monthly["n_complaints"].astype(int),
    )
    columns = sql.SQL(", ").join(map(sql.Identifier, COMPLAINT_MONTHLY_COLUMNS))
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE complaint_monthly")
            with cur.copy(sql.SQL("COPY complaint_monthly ({}) FROM STDIN").format(columns)) as cp:
                for row in rows.itertuples(index=False):
                    cp.write_row((row[0], row[1], row[2], row[3], int(row[4])))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return len(rows)


def latest_runs(conn: psycopg.Connection) -> list[dict]:
    """Latest run per notebook (view latest_run) with n_checks and n_failed from dq_check.

    Feeds /api/pipeline/status.
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT r.run_id, r.notebook, r.source_snapshot, r.status, r.started_at,
                   r.finished_at, r.rows_out, r.notes,
                   COUNT(c.check_id) AS n_checks,
                   COUNT(c.check_id) FILTER (WHERE NOT c.passed) AS n_failed
            FROM latest_run r
            LEFT JOIN dq_check c USING (run_id)
            GROUP BY r.run_id, r.notebook, r.source_snapshot, r.status, r.started_at,
                     r.finished_at, r.rows_out, r.notes
            ORDER BY r.notebook
            """
        )
        return cur.fetchall()


def create_readonly_role(conn: psycopg.Connection, role: str, password: str) -> None:
    """Create (or update) a login role that can only SELECT, with
    statement_timeout = QUERY_TIMEOUT_MS (config.py).

    The API and the agent connect as this role (API_POSTGRES_USER / API_POSTGRES_PASSWORD
    in .env). Idempotent, so notebook 03 can run it on every load. Every transaction of
    the role is read-only as well, so even a missed GRANT can't let it write.
    """
    name, pwd = sql.Identifier(role), sql.Literal(password)
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
        verb = "ALTER" if cur.fetchone() else "CREATE"
        statements = [
            sql.SQL(verb + " ROLE {} LOGIN PASSWORD {}").format(name, pwd),
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(conn.info.dbname), name
            ),
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(name),
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(name),
            # tables created later (e.g. by a new schema file) are readable too
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {}"
            ).format(name),
            sql.SQL("ALTER ROLE {} SET statement_timeout = {}").format(
                name, sql.Literal(QUERY_TIMEOUT_MS)
            ),
            sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(name),
        ]
        for statement in statements:
            cur.execute(statement)
    conn.commit()
