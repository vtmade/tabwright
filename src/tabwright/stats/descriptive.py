"""Weighted descriptive statistics.

Mean, SD, SE follow STAT-DESC-001 (Kish effective base). Median: the weighted 50th percentile; the
smallest value whose cumulative weight share reaches 0.5, averaging with the next value when the
share is exactly 0.5. Unweighted this is the ordinary median.
"""

from __future__ import annotations

import math

import numpy as np
import numpy.typing as npt

from tabwright.stats.sigtest import weighted_moments

FloatArray = npt.NDArray[np.float64]


def weighted_median(x: FloatArray, w: FloatArray) -> float:
    x = np.asarray(x, float)
    w = np.asarray(w, float)
    keep = w > 0
    x, w = x[keep], w[keep]
    if x.size == 0:
        return math.nan
    order = np.argsort(x, kind="stable")
    x, w = x[order], w[order]
    share = np.cumsum(w) / w.sum()
    k = int(np.searchsorted(share, 0.5 - 1e-12))
    if abs(share[k] - 0.5) <= 1e-12 and k + 1 < x.size:
        return float((x[k] + x[k + 1]) / 2)
    return float(x[k])


def describe(x: FloatArray, w: FloatArray) -> dict[str, float]:
    m = weighted_moments(x, w)
    pos = np.asarray(x, float)[np.asarray(w, float) > 0]
    return {
        "n": float(m.n),
        "weighted_n": m.W,
        "effective_n": m.e,
        "mean": m.mean,
        "sd": math.sqrt(m.var) if math.isfinite(m.var) else math.nan,
        "se": m.se,
        "median": weighted_median(x, w),
        "min": float(pos.min()) if pos.size else math.nan,
        "max": float(pos.max()) if pos.size else math.nan,
    }
