from __future__ import annotations

import pytest

from amr_platform.transforms.gold import _missing_pct, _validate_year


def test_missing_pct_counts_null_and_blank_values() -> None:
    rows = [
        {"country_code": "IND"},
        {"country_code": None},
        {"country_code": ""},
        {"country_code": "GBR"},
    ]
    assert _missing_pct(rows, "country_code") == 50.0


def test_missing_pct_returns_none_for_empty_source() -> None:
    assert _missing_pct([], "country_code") is None


def test_missing_pct_returns_zero_when_complete() -> None:
    rows = [{"collection_year": 2024}, {"collection_year": 2023}]
    assert _missing_pct(rows, "collection_year") == 0.0


def test_validate_year_accepts_historic_year() -> None:
    assert _validate_year(2024) == 2024


@pytest.mark.parametrize("year", [1899, 9999])
def test_validate_year_rejects_implausible_years(year: int) -> None:
    with pytest.raises(ValueError, match="between 1900"):
        _validate_year(year)
