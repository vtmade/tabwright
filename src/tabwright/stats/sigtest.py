"""Column significance tests, respondent level.

Formulas: research/statistical_methods_review.md (sections 2-5); defaults: research/
conflicting_practices.md K1-K12. Every result stores its inputs so any letter can be audited and
recomputed by an independent oracle (STAT-AUD-001).

Rules implemented:
  STAT-WGT-002 Kish effective base per test base, never the weighted count
  STAT-PROP-001 pooled two-sided z, no continuity correction by default
  STAT-PROP-002 unpooled and Yates options
  STAT-OVL-001/002 overlap-adjusted S-form; 'exclude' and 'independent' modes
  STAT-PART-001 subgroup vs total = subgroup vs complement
  STAT-MEAN-001, STAT-DESC-001 Welch t on weighted means with Kish e
  STAT-OVL-003 mean tests between overlapping columns -> unsupported_method
  MOD-NPS-003 NPS difference test
  STAT-ELIG-001 eligibility (min unweighted and effective base, p0 in {0,1})
  STAT-WGT-003 scale invariance in the weights
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Literal

import numpy as np
import numpy.typing as npt
from scipy import stats

BoolArray = npt.NDArray[np.bool_]
FloatArray = npt.NDArray[np.float64]

Status = Literal["tested", "not_tested", "unsupported_method"]


@dataclass(frozen=True)
class TestResult:
    status: Status
    method: str
    statistic: float = math.nan
    pvalue: float = math.nan
    df: float | None = None
    estimate_a: float = math.nan
    estimate_b: float = math.nan
    reason: str = ""
    inputs: dict[str, float] = field(default_factory=dict)
    # stable code for why a pair was not tested: zero_base, below_min_base,
    # below_min_effective_base, p0_degenerate, zero_variance, overlap_unsupported
    code: str = ""

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class Eligibility:
    min_base: int = 30  # unweighted
    min_effective_base: float = 30.0


def _two_sided(z: float) -> float:
    return float(2.0 * stats.norm.sf(abs(z)))


def _sums(w: FloatArray, m: BoolArray) -> tuple[float, float, int]:
    ww = w[m]
    return float(ww.sum()), float((ww * ww).sum()), int(m.sum())


ZERO_BRACKET = 1e-12  # identical/near-identical columns: treat the difference variance as zero


def _not_tested(method: str, code: str, reason: str, **inputs: float) -> TestResult:
    return TestResult(status="not_tested", method=method, reason=reason, inputs=inputs, code=code)


def _ineligible(
    method: str, na: int, nb: int, ea: float, eb: float, elig: Eligibility, **inputs: float
) -> TestResult | None:
    """Eligibility in a fixed order: zero base, unweighted minimum, effective minimum."""
    if na == 0 or nb == 0:
        return _not_tested(method, "zero_base", "zero base", **inputs)
    if min(na, nb) < elig.min_base:
        return _not_tested(
            method, "below_min_base", f"unweighted base below {elig.min_base}", **inputs
        )
    if min(ea, eb) < elig.min_effective_base:
        return _not_tested(
            method,
            "below_min_effective_base",
            f"effective base below {elig.min_effective_base:g}",
            **inputs,
        )
    return None


# --------------------------------------------------------------------------- proportions


def proportion_test(
    y: BoolArray,
    w: FloatArray,
    in_a: BoolArray,
    in_b: BoolArray,
    *,
    variance: Literal["pooled", "unpooled"] = "pooled",
    overlap: Literal["dependent", "exclude", "independent"] = "dependent",
    yates: bool = False,
    eligibility: Eligibility = Eligibility(),
) -> TestResult:
    """Compare the (weighted) proportion with y in column A vs column B.

    All arrays cover the same respondents: those in the row variable's base. Respondents may be
    in both columns (overlap). Weights must be >= 0; zero-weight respondents carry no information.
    """
    y = np.asarray(y, dtype=bool)
    w = np.asarray(w, dtype=float)
    a = np.asarray(in_a, dtype=bool) & (w > 0)
    b = np.asarray(in_b, dtype=bool) & (w > 0)
    both = a & b
    method = f"z_{variance}_{overlap}" + ("_yates" if yates else "")

    if overlap == "exclude":
        a, b = a & ~both, b & ~both
        both = np.zeros_like(a)

    wa, sa, na = _sums(w, a)
    wb, sb, nb = _sums(w, b)
    _, sab, nab = _sums(w, both)
    if overlap == "independent":
        sab = 0.0
    if wa == 0 or wb == 0:
        return _not_tested(method, "zero_base", "zero base", n_a=na, n_b=nb)
    ea, eb = wa * wa / sa, wb * wb / sb
    pa = float((w * y)[a].sum()) / wa
    pb = float((w * y)[b].sum()) / wb
    inputs = {
        "n_a": na, "n_b": nb, "n_ab": nab, "W_a": wa, "W_b": wb, "S_a": sa, "S_b": sb,
        "S_ab": sab, "e_a": ea, "e_b": eb, "p_a": pa, "p_b": pb,
    }  # fmt: skip
    bad = _ineligible(method, na, nb, ea, eb, eligibility, **inputs)
    if bad is not None:
        return bad
    p0 = (wa * pa + wb * pb) / (wa + wb)
    inputs["p0"] = p0
    if p0 <= 0.0 or p0 >= 1.0:
        return _not_tested(
            method, "p0_degenerate", "proportion is 0% or 100% in both columns", **inputs
        )

    k = sa / wa**2 + sb / wb**2 - 2.0 * sab / (wa * wb)  # = 1/e_a + 1/e_b with no overlap
    if k <= ZERO_BRACKET:
        return _not_tested(
            method, "zero_variance", "columns (almost) identical: zero variance", **inputs
        )
    if variance == "pooled":
        var = p0 * (1 - p0) * k
    elif sab == 0.0:
        var = pa * (1 - pa) / ea + pb * (1 - pb) / eb
    else:
        var = _linearised_var_diff(y.astype(float), w, a, b, pa, pb)
    inputs["var_diff"] = var
    if var <= 0:
        return _not_tested(method, "zero_variance", "zero variance of the difference", **inputs)
    diff = pa - pb
    if yates:
        diff = math.copysign(max(abs(diff) - 0.5 * (1 / ea + 1 / eb), 0.0), diff)
    z = diff / math.sqrt(var)
    return TestResult(
        status="tested",
        method=method,
        statistic=z,
        pvalue=_two_sided(z),
        estimate_a=pa,
        estimate_b=pb,
        inputs=inputs,
    )


def _linearised_var_diff(
    x: FloatArray, w: FloatArray, a: BoolArray, b: BoolArray, ma: float, mb: float
) -> float:
    """With-replacement linearisation variance of (mean_A - mean_B) over respondents in A or B."""
    u = a | b
    wa, wb = float(w[a].sum()), float(w[b].sum())
    d = w * (a * (x - ma) / wa - b * (x - mb) / wb)
    d = d[u]
    n = d.size
    if n < 2:
        return math.nan
    return float(n / (n - 1) * np.sum((d - d.mean()) ** 2))


def part_whole_test(
    y: BoolArray,
    w: FloatArray,
    in_sub: BoolArray,
    in_total: BoolArray,
    *,
    eligibility: Eligibility = Eligibility(),
) -> TestResult:
    """Subgroup vs total, computed as subgroup vs its complement within the total (STAT-PART-001).

    p0 is the total's proportion, which equals the W-weighted pooled p of subgroup and complement.
    """
    sub = np.asarray(in_sub, bool) & np.asarray(in_total, bool)
    comp = np.asarray(in_total, bool) & ~sub
    r = proportion_test(
        y, w, sub, comp, variance="pooled", overlap="independent", eligibility=eligibility
    )
    return TestResult(
        status=r.status,
        method="part_whole_vs_complement",
        statistic=r.statistic,
        pvalue=r.pvalue,
        estimate_a=r.estimate_a,
        estimate_b=r.estimate_b,
        reason=r.reason,
        inputs=r.inputs,
    )


# --------------------------------------------------------------------------- means


@dataclass(frozen=True)
class WeightedMoments:
    n: int
    W: float
    e: float
    mean: float
    var: float  # s_w^2 with e/(e-1) correction
    se: float


def weighted_moments(x: FloatArray, w: FloatArray) -> WeightedMoments:
    """STAT-DESC-001: m = Σwx/W, s² = [Σw(x-m)²/W]·e/(e-1), SE² = s²/e.

    Unweighted data give the usual s and s/√n.
    """
    x = np.asarray(x, float)
    w = np.asarray(w, float)
    keep = w > 0
    x, w = x[keep], w[keep]
    n = int(x.size)
    W = float(w.sum())
    if n == 0 or W == 0:
        return WeightedMoments(n, W, 0.0, math.nan, math.nan, math.nan)
    e = W * W / float((w * w).sum())
    m = float((w * x).sum() / W)
    if e <= 1:
        return WeightedMoments(n, W, e, m, math.nan, math.nan)
    var = float((w * (x - m) ** 2).sum() / W) * e / (e - 1)
    return WeightedMoments(n, W, e, m, var, math.sqrt(var / e))


def mean_test(
    x: FloatArray,
    w: FloatArray,
    in_a: BoolArray,
    in_b: BoolArray,
    *,
    method: Literal["welch", "pooled"] = "welch",
    eligibility: Eligibility = Eligibility(),
) -> TestResult:
    """Two-sided Welch (default) or pooled t on weighted means with Kish effective bases."""
    a = np.asarray(in_a, bool) & (np.asarray(w) > 0)
    b = np.asarray(in_b, bool) & (np.asarray(w) > 0)
    name = f"t_{method}"
    if bool((a & b).any()):
        return TestResult(
            status="unsupported_method",
            method=name,
            reason=(
                "columns share respondents; overlap-adjusted mean test not implemented "
                "(STAT-OVL-003)"
            ),
            code="overlap_unsupported",
        )
    ma, mb = weighted_moments(x[a], w[a]), weighted_moments(x[b], w[b])
    inputs = {
        "n_a": ma.n, "n_b": mb.n, "e_a": ma.e, "e_b": mb.e, "mean_a": ma.mean,
        "mean_b": mb.mean, "var_a": ma.var, "var_b": mb.var,
    }  # fmt: skip
    bad = _ineligible(name, ma.n, mb.n, ma.e, mb.e, eligibility, **inputs)
    if bad is not None:
        return bad
    va, vb = ma.var / ma.e, mb.var / mb.e
    if method == "welch":
        se2 = va + vb
        if se2 <= 0:
            return _not_tested(name, "zero_variance", "zero variance in both columns", **inputs)
        df = se2**2 / (va**2 / (ma.e - 1) + vb**2 / (mb.e - 1))
    else:
        sp2 = ((ma.e - 1) * ma.var + (mb.e - 1) * mb.var) / (ma.e + mb.e - 2)
        se2 = sp2 * (1 / ma.e + 1 / mb.e)
        if se2 <= 0:
            return _not_tested(name, "zero_variance", "zero variance in both columns", **inputs)
        df = ma.e + mb.e - 2
    t = (ma.mean - mb.mean) / math.sqrt(se2)
    return TestResult(
        status="tested",
        method=name,
        statistic=t,
        pvalue=float(2 * stats.t.sf(abs(t), df)),
        df=df,
        estimate_a=ma.mean,
        estimate_b=mb.mean,
        inputs=inputs,
    )


# --------------------------------------------------------------------------- NPS


def nps_components(score: FloatArray, w: FloatArray) -> tuple[float, float, float, float]:
    """Return (NPS in points, variance of NPS in points², W, e) for 0-10 scores (MOD-NPS-003)."""
    keep = np.asarray(w) > 0
    s, ww = np.asarray(score, float)[keep], np.asarray(w, float)[keep]
    W = float(ww.sum())
    if W == 0:
        return math.nan, math.nan, 0.0, 0.0
    e = W * W / float((ww * ww).sum())
    pp = float(ww[s >= 9].sum()) / W
    pd_ = float(ww[s <= 6].sum()) / W
    var = 1e4 * (pp + pd_ - (pp - pd_) ** 2) / e
    return 100 * (pp - pd_), var, W, e


def nps_test(
    score: FloatArray,
    w: FloatArray,
    in_a: BoolArray,
    in_b: BoolArray,
    *,
    eligibility: Eligibility = Eligibility(),
) -> TestResult:
    a = np.asarray(in_a, bool) & (np.asarray(w) > 0)
    b = np.asarray(in_b, bool) & (np.asarray(w) > 0)
    if bool((a & b).any()):
        return TestResult(
            status="unsupported_method",
            method="nps_z",
            reason="columns share respondents; overlap-adjusted NPS test not implemented",
            code="overlap_unsupported",
        )
    na, va, _, ea = nps_components(score[a], w[a])
    nb, vb, _, eb = nps_components(score[b], w[b])
    inputs = {"nps_a": na, "nps_b": nb, "var_a": va, "var_b": vb, "e_a": ea, "e_b": eb,
              "n_a": int(a.sum()), "n_b": int(b.sum())}  # fmt: skip
    bad = _ineligible("nps_z", int(a.sum()), int(b.sum()), ea, eb, eligibility, **inputs)
    if bad is not None:
        return bad
    if va + vb <= 0:
        return _not_tested("nps_z", "zero_variance", "zero variance", **inputs)
    z = (na - nb) / math.sqrt(va + vb)
    return TestResult(
        status="tested",
        method="nps_z",
        statistic=z,
        pvalue=_two_sided(z),
        estimate_a=na,
        estimate_b=nb,
        inputs=inputs,
    )
