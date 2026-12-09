import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint

from tabwright.stats.basic import (
    adjust_pvalues,
    kish_effective_n,
    weighting_design_effect,
    weighting_efficiency,
    wilson_interval,
)
from tabwright.stats.descriptive import weighted_median
from tabwright.tab.sig import _letter


@pytest.mark.rules("STAT-WGT-001")
def test_kish_hand_example() -> None:
    # w = [1, 1, 2, 4]: (Σw)² = 64, Σw² = 22 -> 64/22
    assert kish_effective_n([1, 1, 2, 4]) == pytest.approx(64 / 22, abs=1e-12)
    assert weighting_design_effect([1, 1, 2, 4]) == pytest.approx(4 * 22 / 64, abs=1e-12)
    assert weighting_efficiency([1, 1, 2, 4]) == pytest.approx(64 / 88, abs=1e-12)


@given(st.lists(st.floats(0.01, 100), min_size=1, max_size=200))
def test_kish_bounds_and_scale_invariance(ws: list[float]) -> None:
    n = kish_effective_n(ws)
    assert 1 - 1e-9 <= n <= len(ws) + 1e-9
    assert kish_effective_n([3.7 * w for w in ws]) == pytest.approx(n, rel=1e-9)


def test_equal_weights_no_loss() -> None:
    assert kish_effective_n([2.5] * 40) == pytest.approx(40)
    assert weighting_design_effect([2.5] * 40) == pytest.approx(1.0)


def test_weights_validation() -> None:
    with pytest.raises(ValueError):
        kish_effective_n([1, -1])
    with pytest.raises(ValueError):
        kish_effective_n([1, float("nan")])
    assert kish_effective_n([0, 0]) == 0.0


@pytest.mark.parametrize("count,n", [(0, 10), (3, 10), (10, 10), (412, 1000), (1, 3)])
@pytest.mark.parametrize("conf", [0.90, 0.95, 0.99])
def test_wilson_matches_statsmodels(count: int, n: int, conf: float) -> None:
    lo, hi = wilson_interval(count / n, n, conf)
    elo, ehi = proportion_confint(count, n, alpha=1 - conf, method="wilson")
    assert lo == pytest.approx(elo, abs=1e-12) and hi == pytest.approx(ehi, abs=1e-12)


def test_wilson_zero_base() -> None:
    lo, hi = wilson_interval(0.5, 0)
    assert math.isnan(lo) and math.isnan(hi)


@pytest.mark.parametrize(
    "method,sm", [("bonferroni", "bonferroni"), ("holm", "holm"), ("bh", "fdr_bh")]
)
@given(ps=st.lists(st.floats(0, 1), min_size=1, max_size=30))
def test_adjust_matches_statsmodels(method: str, sm: str, ps: list[float]) -> None:
    ours = adjust_pvalues(ps, method)  # type: ignore[arg-type]
    expected = multipletests(ps, method=sm)[1]
    np.testing.assert_allclose(ours, expected, atol=1e-12)


def test_adjust_ignores_nan() -> None:
    out = adjust_pvalues([0.01, float("nan"), 0.04], "bonferroni")
    assert out[0] == pytest.approx(0.02) and math.isnan(out[1]) and out[2] == pytest.approx(0.08)


# ---------------------------------------------------------------- weighted median, two-level letters


@pytest.mark.rules("STAT-DESC-001")
@pytest.mark.parametrize(
    ("x", "w", "expected"),
    [
        ([1, 2, 3], [1, 1, 1], 2.0),
        ([1, 2, 3, 4], [1, 1, 1, 1], 2.5),  # share exactly 0.5 -> average
        ([1, 2, 3], [1, 1, 4], 3.0),  # weight pulls the median up
        ([1, 2, 3], [0, 0, 1], 3.0),  # zero weights ignored
        ([5, 1], [1, 3], 1.0),  # unsorted input
    ],
)
def test_weighted_median_values(x: list[float], w: list[float], expected: float) -> None:
    assert weighted_median(np.array(x, float), np.array(w, float)) == expected


@given(st.lists(st.integers(-50, 50), min_size=1, max_size=40))
def test_weighted_median_equals_numpy_median_unweighted(xs: list[int]) -> None:
    x = np.array(xs, float)
    assert weighted_median(x, np.ones_like(x)) == pytest.approx(float(np.median(x)))


@pytest.mark.rules("RPT-LET-001")
def test_two_level_letters() -> None:
    levels = [0.90, 0.95]
    assert _letter(0.01, levels, "b") == "B"  # passes 95%: upper case
    assert _letter(0.07, levels, "b") == "b"  # passes 90% only: lower case
    assert _letter(0.20, levels, "b") == ""
    assert _letter(0.01, [0.95], "b") == "B"
    assert _letter(float("nan"), levels, "b") == ""
