"""Shared fixtures. Spark tests are skipped automatically when no Java runtime is installed."""

from __future__ import annotations

import shutil
import subprocess

import pytest


def _java_available() -> bool:
    if shutil.which("java") is None:
        return False
    # macOS ships a /usr/bin/java stub that fails when no JDK is installed.
    return subprocess.run(["java", "-version"], capture_output=True).returncode == 0


@pytest.fixture(scope="session")
def spark():
    if not _java_available():
        pytest.skip("Java 17+ is not installed; skipping Spark tests")
    from nycstay.transform.spark import get_spark

    session = get_spark("nycstay-tests", driver_memory="1g")
    yield session
    session.stop()
