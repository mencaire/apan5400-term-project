"""Data quality checks shared by every pipeline stage.

Each check returns a CheckResult instead of raising, so a notebook can run all checks,
show them as a table, log them to PostgreSQL (dq_check), and then decide to stop.
The rule functions are plain Python (easy to test); the spark_* helpers feed them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:  # Spark is imported lazily so the API can use this module without it
    from pyspark.sql import DataFrame


@dataclass(frozen=True)
class CheckResult:
    check_name: str
    table_name: str
    passed: bool
    observed: str
    expected: str


class QualityError(RuntimeError):
    """Raised by assert_passed() when at least one check failed."""


# --- Rules (pure Python) ----------------------------------------------------------------
def row_count_between(table: str, count: int, low: int, high: int) -> CheckResult:
    return CheckResult("row_count", table, low <= count <= high, f"{count:,}", f"{low:,}-{high:,}")


def no_duplicates(table: str, key: str, total: int, distinct: int) -> CheckResult:
    return CheckResult(
        f"no_duplicate_{key}", table, total == distinct, f"{total - distinct:,} duplicates", "0"
    )


def max_null_rate(table: str, column: str, nulls: int, total: int, max_rate: float) -> CheckResult:
    rate = nulls / total if total else 1.0
    return CheckResult(
        f"null_rate_{column}", table, rate <= max_rate, f"{rate:.1%}", f"<= {max_rate:.0%}"
    )


def min_share(table: str, name: str, part: int, total: int, min_rate: float) -> CheckResult:
    rate = part / total if total else 0.0
    return CheckResult(name, table, rate >= min_rate, f"{rate:.1%}", f">= {min_rate:.0%}")


# --- Spark helpers ----------------------------------------------------------------------
def spark_no_duplicates(df: DataFrame, table: str, key: str) -> CheckResult:
    from pyspark.sql import functions as F

    counts = df.agg(F.count("*").alias("total"), F.countDistinct(key).alias("distinct")).first()
    return no_duplicates(table, key, counts["total"], counts["distinct"])


def spark_null_rates(df: DataFrame, table: str, max_rates: dict[str, float]) -> list[CheckResult]:
    """Null-rate checks for several columns in one Spark pass."""
    from pyspark.sql import functions as F

    aggs = [F.count("*").alias("__total")] + [
        F.sum(F.col(c).isNull().cast("int")).alias(c) for c in max_rates
    ]
    row = df.agg(*aggs).first()
    return [max_null_rate(table, c, row[c], row["__total"], rate) for c, rate in max_rates.items()]


# --- Reporting --------------------------------------------------------------------------
def to_frame(results: Iterable[CheckResult]) -> pd.DataFrame:
    """Results as a table for display in a notebook."""
    return pd.DataFrame([asdict(r) for r in results])


def assert_passed(results: Iterable[CheckResult]) -> None:
    """Stop the pipeline if any check failed (call after logging the results)."""
    failed = [r for r in results if not r.passed]
    if failed:
        lines = "\n".join(
            f"  {r.table_name}.{r.check_name}: {r.observed} (expected {r.expected})" for r in failed
        )
        raise QualityError(f"{len(failed)} quality check(s) failed:\n{lines}")
