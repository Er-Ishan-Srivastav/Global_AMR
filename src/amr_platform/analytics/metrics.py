
"""Statistically grounded descriptive AMR metrics."""
from __future__ import annotations

import math
from numbers import Real

Z_95 = 1.959963984540054


def wilson_95_ci(successes: int, trials: int) -> tuple[float, float]:
    """Return the two-sided 95% Wilson score interval for a binomial proportion."""
    if isinstance(successes, bool) or not isinstance(successes, int):
        raise TypeError("successes must be an integer")
    if isinstance(trials, bool) or not isinstance(trials, int):
        raise TypeError("trials must be an integer")
    if trials <= 0:
        raise ValueError("trials must be > 0")
    if successes < 0 or successes > trials:
        raise ValueError("successes must be within [0, trials]")

    p = successes / trials
    z2 = Z_95**2
    denominator = 1.0 + z2 / trials
    center = (p + z2 / (2.0 * trials)) / denominator
    half_width = (
        Z_95
        * math.sqrt((p * (1.0 - p) + z2 / (4.0 * trials)) / trials)
        / denominator
    )

    return (
        max(0.0, round(center - half_width, 6)),
        min(1.0, round(center + half_width, 6)),
    )


def confidence_tier(
    tested_n: int,
    ci_low: float,
    ci_high: float,
    wide_ci_threshold: float = 0.20,
) -> str:
    """Apply an internal sample-size and CI-width confidence heuristic."""
    if isinstance(tested_n, bool) or not isinstance(tested_n, int):
        raise TypeError("tested_n must be an integer")
    if tested_n < 0:
        raise ValueError("tested_n must be >= 0")

    values = {
        "ci_low": ci_low,
        "ci_high": ci_high,
        "wide_ci_threshold": wide_ci_threshold,
    }

    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be numeric")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")

    if not (0.0 <= ci_low <= ci_high <= 1.0):
        raise ValueError("CI bounds must satisfy 0 <= ci_low <= ci_high <= 1")
    if not (0.0 < wide_ci_threshold <= 1.0):
        raise ValueError("wide_ci_threshold must be within (0, 1]")

    if tested_n < 30:
        return "insufficient"
    if tested_n < 60 or (ci_high - ci_low) > wide_ci_threshold:
        return "limited"
    return "adequate"
