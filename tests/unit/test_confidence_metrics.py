
import pytest

from amr_platform.analytics.metrics import confidence_tier, wilson_95_ci


@pytest.mark.parametrize(
    "low,high",
    [(float("nan"), 0.5), (0.2, float("inf")), ("0.2", 0.5), (True, 0.5)],
)
def test_confidence_tier_rejects_invalid_bounds(low, high):
    with pytest.raises((TypeError, ValueError)):
        confidence_tier(100, low, high)


def test_confidence_tier_rejects_invalid_threshold():
    with pytest.raises(ValueError):
        confidence_tier(100, 0.2, 0.4, wide_ci_threshold=0.0)


def test_wilson_rejects_boolean_counts():
    with pytest.raises(TypeError):
        wilson_95_ci(True, 10)


def test_wilson_ci_for_middle_proportion():
    low, high = wilson_95_ci(10, 20)
    assert 0.0 <= low < 0.5 < high <= 1.0


def test_wilson_ci_for_zero_successes():
    low, high = wilson_95_ci(0, 20)
    assert low == 0.0
    assert high > 0.0


def test_wilson_ci_for_all_successes():
    low, high = wilson_95_ci(20, 20)
    assert low < 1.0
    assert high == 1.0


@pytest.mark.parametrize("successes,trials", [(0, 0), (-1, 10), (11, 10)])
def test_wilson_rejects_invalid_counts(successes, trials):
    with pytest.raises(ValueError):
        wilson_95_ci(successes, trials)


def test_confidence_tiers():
    assert confidence_tier(20, 0.2, 0.8) == "insufficient"
    assert confidence_tier(40, 0.4, 0.6) == "limited"
    assert confidence_tier(400, 0.25, 0.35) == "adequate"


def test_confidence_tier_rejects_invalid_interval():
    with pytest.raises(ValueError):
        confidence_tier(100, 0.8, 0.2)
