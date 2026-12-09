"""Significance tests vs worked examples E2-E8 in research/statistical_methods_review.md."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tabwright.stats.sigtest import (
    Eligibility,
    mean_test,
    nps_components,
    nps_test,
    part_whole_test,
    proportion_test,
    weighted_moments,
)

LOW = Eligibility(min_base=2, min_effective_base=2)


def block(n: int, yes: int, w: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    y = np.zeros(n, bool)
    y[:yes] = True
    return y, np.full(n, w)


def cols(*parts: tuple[np.ndarray, np.ndarray, bool, bool]):
    y = np.concatenate([p[0] for p in parts])
    w = np.concatenate([p[1] for p in parts])
    a = np.concatenate([np.full(p[0].size, p[2]) for p in parts])
    b = np.concatenate([np.full(p[0].size, p[3]) for p in parts])
    return y, w, a, b


@pytest.mark.rules("STAT-PROP-001", "STAT-PROP-002")
def test_e2_unweighted() -> None:
    y, w, a, b = cols((*block(300, 120), True, False), (*block(300, 90), False, True))
    assert proportion_test(y, w, a, b).statistic == pytest.approx(2.567763, abs=1e-6)
    assert proportion_test(y, w, a, b).pvalue == pytest.approx(0.010236, abs=1e-6)
    assert proportion_test(y, w, a, b, variance="unpooled").statistic == pytest.approx(
        2.581989, abs=1e-6
    )
    r = proportion_test(y, w, a, b, yates=True)
    assert r.statistic == pytest.approx(2.482171, abs=1e-6)
    assert r.pvalue == pytest.approx(0.013058, abs=1e-6)


@pytest.mark.rules("STAT-WGT-002")
def test_e3_weighted_effective_base() -> None:
    a1, a2 = block(100, 50, 0.6), block(100, 40, 1.4)
    b1, b2 = block(75, 30, 0.8), block(75, 20, 1.2)
    y, w, a, b = cols(
        (*a1, True, False), (*a2, True, False), (*b1, False, True), (*b2, False, True)
    )
    r = proportion_test(y, w, a, b)
    assert r.inputs["e_a"] == pytest.approx(172.413793, abs=1e-6)
    assert r.inputs["e_b"] == pytest.approx(144.230769, abs=1e-6)
    assert r.inputs["p0"] == pytest.approx(0.382857, abs=1e-6)
    assert r.statistic == pytest.approx(2.005443, abs=1e-6)
    assert r.pvalue == pytest.approx(0.044916, abs=1e-6)
    assert proportion_test(y, w, a, b, variance="unpooled").statistic == pytest.approx(
        2.032070, abs=1e-6
    )
    # STAT-R24: weight scale must not matter (the weighted-count mistake gives z = 66.25)
    assert proportion_test(y, w * 1000, a, b).statistic == pytest.approx(r.statistic, abs=1e-9)


def e4b():
    return cols(
        (*block(150, 60), True, False),
        (*block(130, 39), False, True),
        (*block(70, 35), True, True),
        (*block(50, 0), False, False),
    )


@pytest.mark.rules("STAT-OVL-001", "STAT-OVL-002")
def test_e4b_overlap_modes() -> None:
    y, w, a, b = e4b()
    dep = proportion_test(y, w, a, b)
    assert dep.statistic == pytest.approx(1.580275, abs=1e-6)
    assert dep.pvalue == pytest.approx(0.114044, abs=1e-6)
    assert proportion_test(y, w, a, b, overlap="independent").statistic == pytest.approx(
        1.290289, abs=1e-6
    )
    assert proportion_test(y, w, a, b, overlap="exclude").statistic == pytest.approx(
        1.745579, abs=1e-6
    )


@pytest.mark.rules("STAT-OVL-001")
def test_e4c_weighted_overlap() -> None:
    y, w, a, b = e4b()
    w = w.copy()
    w[:150] = np.where(np.arange(150) % 2 == 0, 1.2, 1.5)
    w[150:280] = 0.8
    r = proportion_test(y, w, a, b)
    assert r.inputs["W_a"] == pytest.approx(272.5) and r.inputs["S_ab"] == pytest.approx(70.0)
    assert r.inputs["p_a"] == pytest.approx(0.425688, abs=1e-6)
    assert r.statistic == pytest.approx(1.117859, abs=1e-6)


@pytest.mark.rules("STAT-PART-001")
def test_e5_part_whole() -> None:
    y, w, sub, _ = cols((*block(120, 54), True, False), (*block(380, 133), False, True))
    total = np.ones(500, bool)
    pw = part_whole_test(y, w, sub, total, eligibility=LOW)
    assert pw.statistic == pytest.approx(1.973670, abs=1e-6)
    # The general S-form pools p0 over both columns, double-counting the subgroup when A ⊂ T,
    # so it gives a different z (1.959 here). Subgroup-vs-total must use the complement path.
    sform = proportion_test(y, w, sub, total, eligibility=LOW)
    assert sform.statistic != pytest.approx(pw.statistic, abs=1e-3)

    y, w, sub, _ = cols(
        (*block(60, 30, 0.7), True, False),
        (*block(60, 24, 1.5), True, False),
        (*block(190, 70, 0.9), False, True),
        (*block(190, 63, 1.1), False, True),
    )
    pw = part_whole_test(y, w, sub, np.ones(y.size, bool))
    assert pw.statistic == pytest.approx(1.575958, abs=1e-6)


def _exact(mean: float, sd: float, n: int, seed: int) -> np.ndarray:
    x = np.random.default_rng(seed).normal(size=n)
    return (x - x.mean()) / x.std(ddof=1) * sd + mean


@pytest.mark.rules("STAT-MEAN-001")
def test_e6_welch() -> None:
    x = np.concatenate([_exact(7.2, 1.5, 50, 1), _exact(6.6, 2.0, 60, 2)])
    a = np.arange(110) < 50
    r = mean_test(x, np.ones(110), a, ~a)
    assert r.statistic == pytest.approx(1.795517, abs=1e-6)
    assert r.df == pytest.approx(106.890636, abs=1e-6)
    assert r.pvalue == pytest.approx(0.075397, abs=1e-6)
    p = mean_test(x, np.ones(110), a, ~a, method="pooled")
    assert p.statistic == pytest.approx(1.749978, abs=1e-6)
    assert p.pvalue == pytest.approx(0.082962, abs=1e-6)


@pytest.mark.rules("STAT-DESC-001")
def test_e6_weighted_moments() -> None:
    m = weighted_moments(
        np.array([5, 7, 8, 9, 6, 10, 4, 7.0]), np.array([0.5, 1.5, 1, 1, 2, 0.5, 1, 0.5])
    )
    assert (m.mean, m.e) == (pytest.approx(6.8125), pytest.approx(6.4))
    assert m.var == pytest.approx(3.291667, abs=1e-6)
    assert m.se == pytest.approx(0.717163, abs=1e-6)


@pytest.mark.rules("STAT-OVL-003")
def test_overlapping_mean_test_unsupported() -> None:
    x = np.arange(100, dtype=float)
    a = np.arange(100) < 60
    b = np.arange(100) >= 40
    assert mean_test(x, np.ones(100), a, b).status == "unsupported_method"


@pytest.mark.rules("MOD-NPS-003")
def test_e8_nps() -> None:
    s1 = np.array([10] * 50 + [7] * 30 + [3] * 20, float)
    s2 = np.array([9] * 40 + [8] * 35 + [0] * 25, float)
    nps, var, _, _ = nps_components(s1, np.ones(100))
    assert nps == pytest.approx(30.0) and np.sqrt(var) == pytest.approx(7.810250, abs=1e-6)
    s = np.concatenate([s1, s2])
    a = np.arange(200) < 100
    r = nps_test(s, np.ones(200), a, ~a)
    assert r.statistic == pytest.approx(1.348400, abs=1e-6)
    assert r.pvalue == pytest.approx(0.177530, abs=1e-6)


@pytest.mark.rules("STAT-ELIG-001")
def test_eligibility() -> None:
    y, w, a, b = cols((*block(29, 10), True, False), (*block(300, 90), False, True))
    assert proportion_test(y, w, a, b).status == "not_tested"
    y, w, a, b = cols((*block(100, 0), True, False), (*block(100, 0), False, True))
    r = proportion_test(y, w, a, b)
    assert r.status == "not_tested" and "0%" in r.reason
    # effective base below 30 although 40 respondents: one huge weight
    w2 = np.ones(140)
    w2[0] = 40
    y, _, a, b = cols((*block(40, 10), True, False), (*block(100, 30), False, True))
    r = proportion_test(y, w2, a, b)
    assert r.status == "not_tested" and "effective" in r.reason


groups = st.lists(
    st.tuples(st.booleans(), st.floats(0.2, 5), st.sampled_from([0, 1, 2])),
    min_size=70,
    max_size=150,
)


@settings(max_examples=60, deadline=None)
@given(groups, st.floats(0.01, 1000))
def test_disjoint_dependent_equals_independent_and_scale_free(data, c) -> None:  # type: ignore[no-untyped-def]
    y = np.array([d[0] for d in data])
    w = np.array([d[1] for d in data])
    g = np.array([d[2] for d in data])
    a, b = g == 1, g == 2
    ok = Eligibility(min_base=1, min_effective_base=1.01)
    r1 = proportion_test(y, w, a, b, eligibility=ok)
    r2 = proportion_test(y, w, a, b, overlap="independent", eligibility=ok)
    r3 = proportion_test(y, w * c, a, b, eligibility=ok)
    assert r1.status == r2.status == r3.status
    if r1.status == "tested":
        assert r1.statistic == pytest.approx(r2.statistic, abs=1e-12)
        assert r1.statistic == pytest.approx(r3.statistic, rel=1e-9)
