"""Version parsing and the pinned versions that make doctor checks."""

from nycstay.doctor import parse_version, pinned_node_major, pinned_python


def test_parse_version_from_tool_output():
    assert parse_version("v22.23.5") == (22, 23, 5)
    assert parse_version('openjdk version "17.0.21.0.3" 2026-10-24') == (17, 0, 21)
    assert parse_version("uv 0.13.7 (Homebrew 2026-11-03 aarch64-apple-darwin)") == (0, 13, 7)
    assert parse_version("no version here") == ()


def test_pinned_versions_match_ci_and_docker():
    from nycstay.config import PROJECT_ROOT

    assert pinned_python() == (3, 12)
    assert pinned_node_major() == 22
    assert "node:22" in (PROJECT_ROOT / "docker" / "api.Dockerfile").read_text()
    assert "python:3.12" in (PROJECT_ROOT / "docker" / "api.Dockerfile").read_text()
