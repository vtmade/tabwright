"""Add summary-statistic rows (mean, median, SD, SE, min, max) to a table result.

Requirements: TAB-DESC-001 / TAB-BASE-003 (stats base separate from % base: declared-missing and
stats-excluded codes never enter a mean), TAB-DESC-001 (stats after categories; own base row).
"""

from __future__ import annotations

import math

import pandas as pd

from tabwright.spec.models import Statistic, Table, TableKind
from tabwright.stats.descriptive import describe
from tabwright.tab.engine import (
    Context,
    RowData,
    _declared_missing,
    _meta,
    _table_filter,
    _values,
    norm_code,
)
from tabwright.tab.results import Cell, Row, RowType, TableResult

ORDER = [Statistic.MEAN, Statistic.MEDIAN, Statistic.SD, Statistic.SE, Statistic.MIN, Statistic.MAX]
ROWTYPE = {
    Statistic.MEAN: RowType.MEAN,
    Statistic.MEDIAN: RowType.MEDIAN,
    Statistic.SD: RowType.SD,
    Statistic.SE: RowType.SE,
    Statistic.MIN: RowType.MIN,
    Statistic.MAX: RowType.MAX,
}
LABEL = {
    Statistic.MEAN: "Mean",
    Statistic.MEDIAN: "Median",
    Statistic.SD: "Standard deviation",
    Statistic.SE: "Standard error",
    Statistic.MIN: "Minimum",
    Statistic.MAX: "Maximum",
}


def add_statistics(ctx: Context, table: Table, result: TableResult) -> TableResult:
    stats_wanted = list(table.statistics)
    if table.kind == TableKind.NUMERIC and not stats_wanted:
        stats_wanted = [Statistic.MEAN, Statistic.MEDIAN, Statistic.SD, Statistic.SE]
    if not stats_wanted or table.kind not in (TableKind.SINGLE, TableKind.NUMERIC):
        return result

    name = table.variable or ""
    raw = ctx.df[name]
    vals = _values(raw)
    numeric = pd.to_numeric(vals, errors="coerce")
    vm = _meta(ctx, name)
    excluded = (
        {norm_code(c) for c in table.stats_exclude_codes}
        if table.stats_exclude_codes is not None
        else None
    )
    # declared-missing codes (DK, refused) never enter a statistic (DATA-MISS-001, TAB-BASE-003);
    # stats_exclude_codes can only add exclusions
    drop = _declared_missing(vm, vals)
    if excluded:
        drop = drop | (vals.isin(list(excluded)) & vals.notna())
    drop = drop | vals.isin([norm_code(c) for c in table.exclude_codes])
    base = _table_filter(ctx, table) & numeric.notna() & ~drop
    bases = {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    ctx.row_data[(table.id, "stat_mean")] = RowData("mean", numeric, bases)

    w = ctx.weights.to_numpy(dtype=float)
    x = numeric.to_numpy(dtype=float)
    desc = {cid: describe(x[m.to_numpy()], w[m.to_numpy()]) for cid, m in bases.items()}

    rows: list[Row] = []
    for st in ORDER:
        if st not in stats_wanted:
            continue
        cells = {
            cid: Cell(
                value=_clean(d[st.value]),
                base_unweighted=int(d["n"]),
                base_weighted=d["weighted_n"],
                base_effective=d["effective_n"],
            )
            for cid, d in desc.items()
        }
        rows.append(
            Row(
                id=f"stat_{st.value}",
                label=LABEL[st],
                row_type=ROWTYPE[st],
                value_type=st.value,
                in_test_family=st == Statistic.MEAN,
                cells=cells,
            )
        )
    first = next(iter(desc.values()), None)
    table_base_n = {cid: b.unweighted for cid, b in result.bases.items()}
    if first is not None and any(int(d["n"]) != table_base_n[cid] for cid, d in desc.items()):
        rows.append(
            Row(
                id="stat_base",
                label="Base for statistics",
                row_type=RowType.MEAN,
                value_type="base",
                in_test_family=False,
                cells={
                    cid: Cell(value=d["n"], base_unweighted=int(d["n"])) for cid, d in desc.items()
                },
            )
        )
    notes = list(result.notes)
    if excluded is None and vm.missing_values:
        notes.append(
            "Statistics exclude declared missing codes "
            + ", ".join(_fmt(v) for v in vm.missing_values)
        )
    elif excluded:
        notes.append(
            "Statistics exclude codes " + ", ".join(_fmt(v) for v in sorted(excluded, key=str))
        )
    rules = sorted(set(result.rules_applied) | {"TAB-DESC-001", "STAT-DESC-001"})
    return result.model_copy(
        update={"rows": result.rows + rows, "notes": notes, "rules_applied": rules}
    )


def _clean(v: float) -> float | None:
    return None if v is None or (isinstance(v, float) and not math.isfinite(v)) else float(v)


def _fmt(v: object) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)
