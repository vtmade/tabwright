"""Basic survey statistics with settled formulas.

References (see research/statistical_methods_review.md for source IDs):
- Kish (1965) effective sample size n_eff = (Σw)² / Σw², design effect due to weighting
  deff_w = n Σw² / (Σw)² = 1 + CV²(w).
- Wilson (1927) score interval for a proportion.
- Bonferroni; Holm (1979) step-down; Benjamini & Hochberg (1995) step-up FDR.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

import numpy as np
import numpy.typing as npt
from scipy import stats

FloatArray = npt.NDArray[np.float64]


def _w(weights: Sequence[float] | FloatArray) -> FloatArray:
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1:
        raise ValueError("weights must be one-dimensional")
    if np.any(~np.isfinite(w)):
        raise ValueError("weights contain missing or non-finite values")
    if np.any(w < 0):
        raise ValueError("weights contain negative values")
    return w


def kish_effective_n(weights: Sequence[float] | FloatArray) -> float:
    """Kish effective sample size (Σw)²/Σw². Equals n when all weights are equal. 0 if Σw = 0."""
    w = _w(weights)
    s2 = float(np.sum(w * w))
    return 0.0 if s2 == 0 else float(np.sum(w)) ** 2 / s2


def weighting_design_effect(weights: Sequence[float] | FloatArray) -> float:
    """Kish design effect due to unequal weighting: n Σw²/(Σw)² = n / n_eff = 1 + CV²(w)."""
    w = _w(weights)
    n = int(np.count_nonzero(w))
    neff = kish_effective_n(w[w > 0])
    return math.nan if neff == 0 else n / neff


def weighting_efficiency(weights: Sequence[float] | FloatArray) -> float:
    """n_eff / n for respondents with positive weight, as a share (1.0 = no loss)."""
    d = weighting_design_effect(weights)
    return math.nan if not math.isfinite(d) else 1.0 / d


def wilson_interval(p: float, n: float, confidence: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a proportion p from (effective) base n.

    n may be non-integer (an effective base). Returns (nan, nan) when n <= 0.
    """
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0, 1]")
    if n <= 0:
        return (math.nan, math.nan)
    z = float(stats.norm.ppf(0.5 + confidence / 2))
    z2 = z * z
    denom = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


AdjustMethod = Literal["none", "bonferroni", "holm", "bh"]


def adjust_pvalues(pvalues: Sequence[float], method: AdjustMethod) -> FloatArray:
    """Adjust a family of p-values for multiple comparisons. NaN p-values are left as NaN and
    do not count towards the family size."""
    p = np.asarray(pvalues, dtype=float)
    out = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    q = p[ok]
    m = q.size
    if m == 0:
        return out
    if method == "none":
        adj = q.copy()
    elif method == "bonferroni":
        adj = np.minimum(q * m, 1.0)
    elif method == "holm":
        order = np.argsort(q, kind="stable")
        holm_scaled: FloatArray = q[order] * (m - np.arange(m, dtype=float))
        ranked = np.minimum(np.maximum.accumulate(holm_scaled), 1.0)
        adj = np.empty_like(q)
        adj[order] = ranked
    elif method == "bh":
        order = np.argsort(q, kind="stable")
        bh_scaled: FloatArray = q[order] * m / (np.arange(m, dtype=float) + 1)
        ranked = np.minimum(np.minimum.accumulate(bh_scaled[::-1])[::-1], 1.0)
        adj = np.empty_like(q)
        adj[order] = ranked
    else:  # pragma: no cover - Literal guards this
        raise ValueError(f"Unknown adjustment method {method}")
    out[ok] = adj
    return out
