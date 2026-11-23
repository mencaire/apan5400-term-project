"""PostgreSQL: pipeline run log, quality-check results, and monthly complaint counts.

PostgreSQL is deliberately small here (under 100K rows). It answers "what ran, when, on
which data, and did it pass?" while MongoDB serves the app.

Skeleton: connect, apply_schema and RunLogger are kept (every notebook needs them);
load_complaint_monthly and latest_runs are interfaces only.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from types import TracebackType

import pandas as pd
import psycopg
from psycopg.rows import dict_row

from nycstay.config import PROJECT_ROOT, get_settings
from nycstay.quality import CheckResult, QualityError, assert_passed, to_frame

SCHEMA_FILE = PROJECT_ROOT / "sql" / "001_metadata_schema.sql"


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


# TODO(Haosheng Cao, package D): implement load_complaint_monthly; see the docstring.
def load_complaint_monthly(conn: psycopg.Connection, monthly: pd.DataFrame) -> int:
    """Replace complaint_monthly with the gold rows (TRUNCATE + COPY). Returns rows loaded.

    Columns: neighbourhood, borough, month, complaint_group, n_complaints.
    Skeleton: implement after the job split.
    """
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement latest_runs; see the docstring.
def latest_runs(conn: psycopg.Connection) -> list[dict]:
    """Latest run per notebook (view latest_run) with n_checks and n_failed from dq_check.

    Feeds /api/pipeline/status. Skeleton: implement after the job split.
    """
    raise NotImplementedError


# TODO(Haosheng Cao, package D): implement create_readonly_role; see the docstring.
def create_readonly_role(conn: psycopg.Connection, role: str, password: str) -> None:
    """Create (or update) a login role that can only SELECT, with
    statement_timeout = QUERY_TIMEOUT_MS (config.py).

    The API and the agent connect as this role (API_POSTGRES_USER / API_POSTGRES_PASSWORD
    in .env). Idempotent, so notebook 03 can run it on every load.
    Skeleton: implement after the job split (package D).
    """
    raise NotImplementedError
