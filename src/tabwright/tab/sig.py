"""Assign significance letters to a table result.

Pairwise tests between columns of the same banner group, on respondent-level data kept by the
engine (RowData). Correction family default: each row within each banner group (STAT-MC-001, K8).
Letters: the lower column's letter goes in the higher column's cell (RPT-LET-001); with two
confidence levels uppercase marks the stricter level (K11).
"""

from __future__ import annotations

import itertools
import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from tabwright.spec.models import Significance
from tabwright.stats.basic import adjust_pvalues
from tabwright.stats.sigtest import (
    Eligibility,
    TestResult,
    mean_test,
    nps_test,
    part_whole_test,
    proportion_test,
)
from tabwright.tab.engine import TOTAL, Context, RowData
from tabwright.tab.results import Cell, Row, RowType, TableResult

TESTABLE_VALUE_TYPES = {"percent", "mean", "score"}


@dataclass
class _CellSig:
    letters: list[str] = field(default_factory=list)
    p: dict[str, float] = field(default_factory=dict)
    q: dict[str, float] = field(default_factory=dict)
    tested: bool = False
    reasons: set[str] = field(default_factory=set)


@dataclass
class _Pair:
    row_id: str
    group: str
    a: str
    b: str
    result: TestResult
    in_family: bool
    p_adj: float = float("nan")


def apply_significance(
    ctx: Context,
    sig: Significance,
    result: TableResult,
    circular: Callable[[Row, str, str], str | None] | None = None,
) -> TableResult:
    """circular(row, col_a, col_b) -> reason when a column is defined by the row's own variable;
    such pairs are recorded as not tested (code 'circular')."""
    if not sig.enabled:
        return result
    elig = Eligibility(min_base=sig.min_base, min_effective_base=float(sig.min_base))
    w = ctx.weights.to_numpy(dtype=float)
    groups: dict[str, list[str]] = defaultdict(list)
    for c in result.columns:
        if c.group_id != TOTAL:
            groups[c.group_id].append(c.id)
    letters = {c.id: c.letter for c in result.columns}

    pairs: list[_Pair] = []
    vs_total: dict[tuple[str, str], TestResult] = {}
    for row in result.rows:
        rd = ctx.row_data.get((result.table_id, row.id))
        if rd is None or row.value_type not in TESTABLE_VALUE_TYPES:
            continue
        if row.row_type == RowType.NOT_ANSWERED or not row.testable:
            continue
        if row.value_type == "mean" and row.id != "stat_mean":
            continue
        for gid, cols in groups.items():
            for a, b in itertools.combinations(cols, 2):
                why = circular(row, a, b) if circular else None
                res = (
                    TestResult(status="not_tested", method="none", reason=why, code="circular")
                    if why
                    else _test(rd, w, a, b, sig, elig)
                )
                pairs.append(_Pair(row.id, gid, a, b, res, row.in_test_family))
        if sig.compare_with_total and rd.kind == "proportion" and TOTAL in rd.bases:
            y = rd.values.to_numpy(dtype=bool)
            tot = rd.bases[TOTAL].to_numpy()
            for member_ids in groups.values():
                for cid in member_ids:
                    vs_total[(row.id, cid)] = part_whole_test(
                        y, w, rd.bases[cid].to_numpy(), tot, eligibility=elig
                    )

    _adjust(pairs, sig)
    return _decorate(result, pairs, vs_total, letters, sig)


def _test(
    rd: RowData, w: np.ndarray, a: str, b: str, sig: Significance, elig: Eligibility
) -> TestResult:
    ma, mb = rd.bases[a].to_numpy(), rd.bases[b].to_numpy()
    if rd.kind == "proportion":
        return proportion_test(
            rd.values.to_numpy(dtype=bool),
            w,
            ma,
            mb,
            variance="pooled" if sig.proportion_test == "z_pooled" else "unpooled",
            overlap=sig.overlap,
            yates=sig.continuity_correction,
            eligibility=elig,
        )
    x = rd.values.to_numpy(dtype=float, na_value=np.nan)
    if rd.kind == "mean":
        return mean_test(x, w, ma, mb, method=sig.mean_test, eligibility=elig)
    return nps_test(x, w, ma, mb, eligibility=elig)


def _adjust(pairs: list[_Pair], sig: Significance) -> None:
    fam: dict[tuple[str, ...], list[_Pair]] = defaultdict(list)
    for p in pairs:
        if p.result.status != "tested":
            continue
        if sig.family == "row" or not (p.in_family or sig.include_nets_in_family):
            key: tuple[str, ...] = ("row", p.row_id, p.group)
        else:
            key = ("table", p.group)
        fam[key].append(p)
    for members in fam.values():
        adj = adjust_pvalues([m.result.pvalue for m in members], sig.adjust)
        for m, q in zip(members, adj, strict=True):
            m.p_adj = float(q)


def _decorate(
    result: TableResult,
    pairs: list[_Pair],
    vs_total: dict[tuple[str, str], TestResult],
    letters: dict[str, str],
    sig: Significance,
) -> TableResult:
    levels = sorted(sig.levels)  # e.g. [0.95] or [0.90, 0.95]
    by_row: dict[str, list[_Pair]] = defaultdict(list)
    for p in pairs:
        by_row[p.row_id].append(p)
    new_rows: list[Row] = []
    for row in result.rows:
        rp = by_row.get(row.id)
        if not rp:
            new_rows.append(row)
            continue
        cells = dict(row.cells)
        info: dict[str, _CellSig] = defaultdict(_CellSig)
        for pair in rp:
            for me, other in ((pair.a, pair.b), (pair.b, pair.a)):
                d = info[me]
                if pair.result.status == "tested":
                    d.tested = True
                    d.p[other] = pair.result.pvalue
                    d.q[other] = pair.p_adj
                else:
                    d.reasons.add(pair.result.reason or pair.result.status)
            r = pair.result
            if r.status != "tested" or r.estimate_a == r.estimate_b:
                continue
            hi, lo = (pair.a, pair.b) if r.estimate_a > r.estimate_b else (pair.b, pair.a)
            letter = _letter(pair.p_adj, levels, letters[lo])
            if letter:
                info[hi].letters.append(letter)
        for cid, d in info.items():
            total = vs_total.get((row.id, cid))
            pv = dict(d.p)
            if total is not None and total.status == "tested":
                pv[TOTAL] = total.pvalue
            cells[cid] = cells[cid].model_copy(
                update={
                    "sig_letters": "".join(sorted(d.letters, key=_letter_key)),
                    "tested": d.tested,
                    "not_tested_reason": "" if d.tested else "; ".join(sorted(d.reasons)),
                    "pvalues": pv,
                    "pvalues_adjusted": dict(d.q),
                }
            )
        new_rows.append(row.model_copy(update={"cells": cells}))

    notes = [*result.notes, _method_note(sig)]
    return result.model_copy(
        update={
            "rows": [_flag_low(r, sig.low_base_flag) for r in new_rows],
            "notes": notes,
            "tests": [_record(p) for p in pairs],
            "rules_applied": sorted(
                set(result.rules_applied)
                | {
                    "STAT-WGT-002",
                    "STAT-PROP-001",
                    "STAT-OVL-001",
                    "STAT-MC-001",
                    "STAT-ELIG-001",
                    "RPT-LET-001",
                }
            ),
        }
    )


def _letter(q: float, levels: list[float], letter: str) -> str:
    if not np.isfinite(q):
        return ""
    passed = [lv for lv in levels if q < 1 - lv]
    if not passed:
        return ""
    if len(levels) == 1:
        return letter.upper()
    return letter.upper() if max(passed) == levels[-1] else letter.lower()


def _letter_key(s: str) -> tuple[int, str]:
    return (len(s), s.upper())


def _num(v: object) -> float | int | None:
    if isinstance(v, bool) or v is None:
        return None if v is None else int(v)
    if isinstance(v, int | float):
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else v
    return None


def _record(p: _Pair) -> dict[str, object]:
    """One pairwise comparison, kept in the result for audit and benchmark comparison."""
    r = p.result
    return {
        "row": p.row_id,
        "group": p.group,
        "col_a": p.a,
        "col_b": p.b,
        "status": r.status,
        "code": r.code,
        "reason": r.reason,
        "method": r.method,
        "statistic": _num(r.statistic),
        "df": _num(r.df),
        "p_raw": _num(r.pvalue),
        "p_adj": _num(p.p_adj),
        "estimate_a": _num(r.estimate_a),
        "estimate_b": _num(r.estimate_b),
        "inputs": {k: _num(v) for k, v in r.inputs.items()},
    }


def _flag_low(row: Row, threshold: int) -> Row:
    if threshold <= 0:
        return row
    cells: dict[str, Cell] = {}
    for cid, c in row.cells.items():
        low = c.base_unweighted is not None and c.base_unweighted < threshold
        cells[cid] = c.model_copy(update={"low_base": low})
    return row.model_copy(update={"cells": cells})


def _method_note(sig: Significance) -> str:
    lv = " and ".join(f"{round(100 * x)}%" for x in sorted(sig.levels))
    prop = "pooled" if sig.proportion_test == "z_pooled" else "unpooled"
    adj = {
        "none": "no adjustment for multiple comparisons",
        "bonferroni": "Bonferroni adjustment",
        "holm": "Holm adjustment",
        "bh": "Benjamini-Hochberg (false discovery rate) adjustment",
    }[sig.adjust]
    fam = "within each row of each banner group" if sig.family == "row" else "within each table"
    ov = {
        "dependent": "overlap-adjusted where columns share respondents",
        "exclude": "shared respondents excluded from both columns",
        "independent": "columns treated as independent even where they overlap (not recommended)",
    }[sig.overlap]
    return (
        f"Significance: two-sided column tests at {lv} confidence; proportions {prop} z-test, "
        f"means {'Welch' if sig.mean_test == 'welch' else 'pooled'} t-test, on Kish effective "
        f"bases; {ov}; {adj} {fam}. Not tested where the unweighted or effective base is below "
        f"{sig.min_base}. A letter marks a column significantly higher than the lettered column."
    )
