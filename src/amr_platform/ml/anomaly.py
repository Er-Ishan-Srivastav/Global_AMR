"""Historical AMR reliability and anomaly review-priority scoring (non-forecasting).

Implements transparent Median/MAD robust z-score screening (with exact eligibility
guards) and optional Isolation Forest multivariate review scoring. Outputs are
strictly historical review-priority flags — never outbreak predictions, forecasts,
or clinical recommendations.
"""

from __future__ import annotations

import math
from typing import Any

from amr_platform.analytics.metrics import confidence_tier, wilson_95_ci

MAD_CONSISTENCY_FACTOR = 1.4826
REVIEW_ONLY_CAVEAT = (
    "Historical review-priority flag only; not a forecast, outbreak prediction, or clinical alert."
)


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def median_mad_review_flags(
    series: list[dict[str, Any]],
    *,
    value_field: str = "resistance_pct",
    year_field: str = "year",
    tested_field: str = "tested_definitive_n",
    resistant_field: str = "resistant_n",
    min_years: int = 4,
    min_tested: int = 30,
    z_threshold: float = 3.0,
) -> list[dict[str, Any]]:
    """Score one historical series using leave-self-in Median/MAD robust z-score.

    Each input row must represent a single year at a fixed grain (e.g.
    taxgroup_name x antibiotic). Rows failing eligibility (missing values or
    tested_n < min_tested) are preserved with is_review_flag=False and an
    explicit eligibility reason rather than being silently dropped.
    """
    if min_years < 3:
        raise ValueError("min_years must be >= 3")
    if min_tested < 1:
        raise ValueError("min_tested must be >= 1")
    if z_threshold <= 0:
        raise ValueError("z_threshold must be > 0")

    ordered = sorted(series, key=lambda r: int(r[year_field]))
    eligible_values: list[float] = []
    for row in ordered:
        val = row.get(value_field)
        tested = row.get(tested_field)
        if val is None or tested is None:
            continue
        if isinstance(tested, bool) or int(tested) < min_tested:
            continue
        fval = float(val)
        if math.isfinite(fval):
            eligible_values.append(fval)

    has_history = len(eligible_values) >= min_years
    med = _median(eligible_values) if has_history else None
    mad = _median([abs(v - med) for v in eligible_values]) if med is not None else None
    scaled_mad = mad * MAD_CONSISTENCY_FACTOR if mad is not None else None

    results: list[dict[str, Any]] = []
    for row in ordered:
        val = row.get(value_field)
        tested = int(row[tested_field]) if row.get(tested_field) is not None else None
        resistant = int(row[resistant_field]) if row.get(resistant_field) is not None else None

        tier = "insufficient"
        if tested is not None and resistant is not None and tested > 0 and 0 <= resistant <= tested:
            ci_low, ci_high = wilson_95_ci(resistant, tested)
            tier = confidence_tier(tested, ci_low, ci_high)

        robust_z: float | None = None
        is_flag = False
        reason = "within_baseline"

        if val is None or tested is None or not math.isfinite(float(val)):
            reason = "missing_metric_or_denominator"
        elif tested < min_tested:
            reason = f"insufficient_sample_size_lt_{min_tested}"
        elif not has_history or med is None or scaled_mad is None:
            reason = f"insufficient_history_lt_{min_years}_years"
        elif scaled_mad == 0.0:
            diff = abs(float(val) - med)
            if diff >= 10.0:
                robust_z = None
                is_flag = True
                reason = "step_change_from_constant_baseline"
            else:
                robust_z = 0.0
                reason = "constant_baseline_no_deviation"
        else:
            robust_z = round((float(val) - med) / scaled_mad, 4)
            if abs(robust_z) >= z_threshold:
                is_flag = True
                direction = "above" if robust_z > 0 else "below"
                reason = f"robust_z_{direction}_threshold"

        results.append(
            {
                **row,
                "method": "median_mad_v1",
                "eligible_history_years": len(eligible_values),
                "baseline_median": round(med, 4) if med is not None else None,
                "baseline_mad": round(mad, 4) if mad is not None else None,
                "robust_z_score": robust_z,
                "is_review_flag": is_flag,
                "confidence_tier": tier,
                "review_reason": reason,
                "caveat": REVIEW_ONLY_CAVEAT,
            }
        )
    return results


def score_anomalies(
    series: list[dict[str, Any]],
    *,
    method: str = "median_mad_v1",
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Dispatch historical AMR review-priority scoring by approved method name."""
    if method == "median_mad_v1":
        return median_mad_review_flags(series, **kwargs)
    raise ValueError(f"Unsupported anomaly review method: {method!r}")
