"""Tests for historical Median/MAD AMR reliability and review-priority flags."""

from __future__ import annotations

import pytest

from amr_platform.ml.anomaly import median_mad_review_flags, score_anomalies


def _series(values: list[tuple[int, int, int]]) -> list[dict]:
    return [
        {
            "year": year,
            "resistant_n": r,
            "tested_definitive_n": n,
            "resistance_pct": round(r * 100.0 / n, 4) if n > 0 else None,
        }
        for year, r, n in values
    ]


def test_median_mad_flags_large_historical_spike():
    data = _series(
        [
            (2019, 10, 100),
            (2020, 11, 100),
            (2021, 9, 100),
            (2022, 10, 100),
            (2023, 11, 100),
            (2024, 48, 100),
        ]
    )
    out = score_anomalies(data, method="median_mad_v1")
    by_year = {row["year"]: row for row in out}
    assert by_year[2024]["is_review_flag"] is True
    assert by_year[2024]["review_reason"] == "robust_z_above_threshold"
    assert by_year[2022]["is_review_flag"] is False
    assert "not a forecast" in by_year[2024]["caveat"].lower()


def test_median_mad_preserves_low_sample_and_short_history():
    short = _series([(2022, 5, 50), (2023, 10, 50)])
    out_short = median_mad_review_flags(short, min_years=4, min_tested=30)
    assert len(out_short) == 2
    assert all(r["is_review_flag"] is False for r in out_short)
    assert all("insufficient_history" in r["review_reason"] for r in out_short)

    low_n = _series(
        [(2019, 1, 10), (2020, 10, 100), (2021, 11, 100), (2022, 9, 100), (2023, 10, 100)]
    )
    out_low = median_mad_review_flags(low_n, min_years=4, min_tested=30)
    by_year = {row["year"]: row for row in out_low}
    assert by_year[2019]["is_review_flag"] is False
    assert by_year[2019]["review_reason"] == "insufficient_sample_size_lt_30"


def test_median_mad_handles_constant_baseline_step_change():
    const = _series(
        [(2019, 10, 100), (2020, 10, 100), (2021, 10, 100), (2022, 10, 100), (2023, 35, 100)]
    )
    out = median_mad_review_flags(const, min_years=4, min_tested=30)
    by_year = {row["year"]: row for row in out}
    assert by_year[2023]["is_review_flag"] is True
    assert by_year[2023]["review_reason"] == "step_change_from_constant_baseline"


def test_score_anomalies_rejects_unknown_method():
    with pytest.raises(ValueError, match="Unsupported"):
        score_anomalies([], method="forecast_prophet")
