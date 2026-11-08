"""One place to create the Spark session, so every notebook uses the same settings."""

from __future__ import annotations

import os
import sys

from pyspark.sql import SparkSession

from nycstay.config import get_settings


def get_spark(app_name: str = "nycstay", driver_memory: str | None = None) -> SparkSession:
    """Local Spark session sized for a laptop (all cores, memory from SPARK_DRIVER_MEMORY).

    ANSI mode is turned off on purpose: public CSVs contain values like "N/A" in numeric
    columns, and we want those to become null (then counted by quality checks) instead of
    stopping the whole job.
    """
    # Python workers must run the same interpreter as this process (the project .venv).
    # Otherwise Spark starts whatever `python3` is first on PATH (e.g. Homebrew 3.14) and
    # fails with PYTHON_VERSION_MISMATCH.
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    memory = driver_memory or get_settings().spark_driver_memory
    return (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.driver.memory", memory)
        .config("spark.sql.session.timeZone", "America/New_York")  # 311 times are local
        .config("spark.sql.ansi.enabled", "false")
        .config("spark.sql.shuffle.partitions", "64")  # default 200 is too many locally
        .getOrCreate()
    )
