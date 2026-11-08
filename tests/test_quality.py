import pytest

from nycstay import quality


def test_row_count_between():
    assert quality.row_count_between("t", 7_500_000, 7_000_000, 8_000_000).passed
    assert not quality.row_count_between("t", 10, 100, 200).passed


def test_no_duplicates_reports_count():
    result = quality.no_duplicates("t", "id", total=10, distinct=8)
    assert not result.passed
    assert result.observed == "2 duplicates"


def test_null_rate_handles_empty_table():
    assert not quality.max_null_rate("t", "price", nulls=0, total=0, max_rate=0.5).passed


def test_assert_passed_lists_failures():
    results = [
        quality.row_count_between("good", 5, 1, 10),
        quality.row_count_between("bad", 50, 1, 10),
    ]
    with pytest.raises(quality.QualityError, match="bad.row_count"):
        quality.assert_passed(results)
