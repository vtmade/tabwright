"""Tabulation engine: turns a validated spec plus data into TableResult objects.

Counts, bases and percentages only. Summary statistics come from tabwright.stats.descriptive and
significance letters from tabwright.stats.sigtest; both are applied by tabwright.pipeline.

Rule IDs implemented here:
  TAB-BASE-002 unweighted / weighted / effective bases per column
  TAB-BASE-001 explicit base definitions (total, asked, answering, valid)
  TAB-BASE-003 system missing never in a base; declared missing out of 'valid' bases
  TAB-BASE-004 excluded codes out of rows, nets and bases
  TAB-MR-001 multi-response tables on respondent base by default; response base optional
  TAB-NET-001 nets over items count each respondent once
  TAB-MR-003 duplicate codes in a category MR set count once per respondent
  DATA-WGT-001 zero / missing weights excluded from weighted results; negative weights block
  DATA-CODE-001 empty labelled categories kept; unlabelled observed codes shown and flagged
  MOD-NPS-001/R15 NPS (Bain cut-offs, passives in base, 0-10 required)
  MOD-FUN-001/R17 funnel conversion ratios and nesting diagnostic
"""

from __future__ import annotations

import string
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from tabwright.expr import evaluate, parse, to_mask
from tabwright.io.meta import Measure, MRSet, VariableMeta
from tabwright.io.readers import Dataset
from tabwright.rules.findings import Finding, Severity
from tabwright.spec.models import (
    BaseDefinition,
    MRSetSpec,
    Net,
    Table,
    TableKind,
    TabSpec,
)
from tabwright.stats.basic import kish_effective_n
from tabwright.tab.results import Cell, ColumnBase, ColumnInfo, Row, RowType, TableResult

TOTAL = "TOTAL"


class TabulationError(ValueError):
    pass


# ----------------------------------------------------------------------- helpers


def norm_code(v: Any) -> float | str:
    """Normalise a code so 1, 1.0 and "1" match a numeric data value of 1.0."""
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    try:
        return float(str(v))
    except ValueError:
        return str(v)


def _letters(n: int) -> list[str]:
    alphabet = string.ascii_uppercase
    out = []
    for i in range(n):
        out.append(alphabet[i] if i < 26 else alphabet[i // 26 - 1] + alphabet[i % 26])
    return out


def _blank(s: pd.Series) -> pd.Series:
    b = s.isna()
    if not pd.api.types.is_numeric_dtype(s):
        b = b | (s.astype("string").str.strip() == "").fillna(False).astype(bool)
    return b.astype(bool)


def _values(s: pd.Series) -> pd.Series:
    """Series of normalised codes (float or str); blanks become NaN."""
    blank = _blank(s)
    if pd.api.types.is_numeric_dtype(s):
        out = s.astype(float)
    else:
        out = s.map(lambda x: np.nan if pd.isna(x) else norm_code(x))
    return out.mask(blank)


@dataclass(frozen=True)
class RowData:
    """Respondent-level inputs behind a row, kept so tests run on respondents, not cells."""

    kind: str  # "proportion" | "mean" | "nps"
    values: pd.Series  # bool selection (proportion) or numeric values (mean, nps)
    bases: dict[str, pd.Series]  # column id -> bool mask of the respondents in that cell's base


@dataclass
class Context:
    df: pd.DataFrame  # working frame: raw columns plus derived variables (raw df untouched)
    weights: pd.Series  # float, >= 0; ones when unweighted
    weighted: bool
    universe: pd.Series  # bool
    columns: list[ColumnInfo]
    column_masks: dict[str, pd.Series]
    var_meta: dict[str, VariableMeta]
    mr_sets: dict[str, MRSet]
    findings: list[Finding] = field(default_factory=list)
    transform_log: list[dict[str, Any]] = field(default_factory=list)
    current_table: str = ""
    row_data: dict[tuple[str, str], RowData] = field(default_factory=dict)


# ----------------------------------------------------------------------- context


def prepare(ds: Dataset, spec: TabSpec) -> Context:
    findings: list[Finding] = []
    log: list[dict[str, Any]] = []
    work = ds.df.copy(deep=True)  # DATA-RAW-001: never mutate the loaded frame
    var_meta = {v.name: v for v in ds.meta.variables}

    for d in spec.derived:
        if d.name in work.columns:
            raise TabulationError(f"Derived variable {d.name!r} would overwrite an existing column")
        node = parse(d.expr, list(work.columns))
        series = evaluate(node, work)
        if str(series.dtype) == "boolean":
            series = series.astype("Float64")
        work[d.name] = series.astype(float) if pd.api.types.is_numeric_dtype(series) else series
        labels = {norm_code(k): v for k, v in d.value_labels.items()}
        var_meta[d.name] = VariableMeta(name=d.name, label=d.label, value_labels=labels)
        log.append(
            {
                "op": "derive",
                "name": d.name,
                "expr": d.expr,
                "n_rows": len(work),
                "n_blank": int(series.isna().sum()),
                "distribution": {
                    str(k): int(c) for k, c in series.value_counts(dropna=False).head(30).items()
                },
            }
        )

    # weights
    if spec.weighting.variable:
        wname = spec.weighting.variable
        if wname not in work.columns:
            raise TabulationError(f"Weight variable {wname!r} not in data")
        w = pd.to_numeric(work[wname], errors="coerce")
        if (w < 0).any():
            raise TabulationError(f"Weight variable {wname!r} has negative values (DATA-WGT-001)")
        bad = w.isna() | (w <= 0)
        if bool(bad.any()):
            findings.append(
                Finding(
                    rule_id="DATA-WGT-001",
                    severity=Severity.WARNING,
                    target=wname,
                    message=(
                        f"{int(bad.sum())} respondent(s) with a zero or missing weight are "
                        "excluded from every base, weighted and unweighted"
                    ),
                    details={"zero": int((w == 0).sum()), "missing": int(w.isna().sum())},
                )
            )
            log.append({"op": "exclude_invalid_weight", "name": wname, "excluded": int(bad.sum())})
        weights = w.fillna(0.0).astype(float)
        weight_ok = ~bad
        weighted = True
    else:
        weights = pd.Series(1.0, index=work.index)
        weight_ok = pd.Series(True, index=work.index)
        weighted = False

    # universe
    if spec.universe.filter is not None:
        m = to_mask(parse(spec.universe.filter, list(work.columns)), work)
        universe = m.mask
        log.append(
            {
                "op": "universe",
                "label": spec.universe.label,
                "kept": m.n_true,
                "excluded": m.n_false,
                "excluded_unknown": m.n_unknown,
            }
        )
        if m.n_unknown:
            findings.append(
                Finding(
                    rule_id="DATA-EXPR-002",
                    severity=Severity.REVIEW,
                    target="universe",
                    message=(
                        f"{m.n_unknown} respondent(s) excluded from the universe because the "
                        "filter could not be evaluated (missing values)"
                    ),
                )
            )
    else:
        universe = pd.Series(True, index=work.index)
    universe = universe & weight_ok

    # banner
    columns: list[ColumnInfo] = []
    masks: dict[str, pd.Series] = {}
    if spec.banner.include_total:
        columns.append(
            ColumnInfo(id=TOTAL, label=spec.banner.total_label, group_id=TOTAL, group_label="")
        )
        masks[TOTAL] = universe
    letters = iter(_letters(sum(len(g.columns) for g in spec.banner.groups)))
    for g in spec.banner.groups:
        for c in g.columns:
            m = to_mask(parse(c.filter, list(work.columns)), work)
            masks[c.id] = m.mask & universe
            columns.append(
                ColumnInfo(
                    id=c.id, label=c.label, group_id=g.id, group_label=g.label, letter=next(letters)
                )
            )
            if m.n_unknown:
                findings.append(
                    Finding(
                        rule_id="DATA-EXPR-002",
                        severity=Severity.INFO,
                        target=f"banner.{c.id}",
                        message=f"{m.n_unknown} respondent(s) unclassifiable for column {c.label}",
                    )
                )

    mr: dict[str, MRSet] = {m.name: m for m in ds.meta.mr_sets}
    for ms in spec.mr_sets:
        mr[ms.name] = _mr_from_spec(ms)

    return Context(
        df=work,
        weights=weights,
        weighted=weighted,
        universe=universe,
        columns=columns,
        column_masks=masks,
        var_meta=var_meta,
        mr_sets=mr,
        findings=findings,
        transform_log=log,
    )


def _mr_from_spec(ms: MRSetSpec) -> MRSet:
    return MRSet(
        name=ms.name,
        label=ms.label,
        kind=ms.kind,
        variables=tuple(ms.variables),
        counted_value=None if ms.counted_value is None else norm_code(ms.counted_value),
        source="spec",
    )


# ----------------------------------------------------------------------- cells


def column_base(ctx: Context, mask: pd.Series) -> ColumnBase:
    w = ctx.weights[mask]
    pos = w[w > 0].to_numpy()
    return ColumnBase(
        unweighted=int(mask.sum()),
        weighted=float(w.sum()),
        effective=kish_effective_n(pos) if pos.size else 0.0,
    )


def pct_cell(ctx: Context, sel: pd.Series, base: pd.Series) -> Cell:
    """Percentage of the (weighted) base with the selection. sel must be a subset of base."""
    sel = sel & base
    bw = float(ctx.weights[base].sum())
    cw = float(ctx.weights[sel].sum())
    return Cell(
        value=None if bw == 0 else 100.0 * cw / bw,
        count_unweighted=int(sel.sum()),
        count_weighted=cw,
        base_unweighted=int(base.sum()),
        base_weighted=bw,
    )


def _fmt_code(c: object) -> str:
    return str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)


def in_codeframe(vm: VariableMeta, vals: pd.Series) -> pd.Series:
    """True where a non-blank value belongs to the variable's codeframe (DATA-CODE-001).

    Codeframe = labelled codes + declared-missing codes. For ordinal/scale variables labelled only
    at some points (e.g. 0 and 10 of a 0-10 scale) integers between the lowest and highest
    labelled substantive codes also belong. Variables with no labels have no codeframe to check.
    """
    if not vm.value_labels:
        return vals.notna()
    labelled = [norm_code(k) for k in vm.value_labels]
    ok = vals.isin(labelled) | _declared_missing(vm, vals)
    if vm.measure in (Measure.ORDINAL, Measure.SCALE):
        nums = [c for c in labelled if isinstance(c, float) and not vm.is_declared_missing(c)]
        if nums:
            v = pd.to_numeric(vals, errors="coerce")
            ok = ok | ((v >= min(nums)) & (v <= max(nums)) & (v == v.round()))
    return ok & vals.notna()


def _row(
    ctx: Context,
    rid: str,
    label: str,
    rtype: RowType,
    sel: pd.Series,
    bases: dict[str, pd.Series],
    codes: Sequence[Any] = (),
    indent: int = 0,
    in_family: bool = True,
) -> Row:
    ctx.row_data[(ctx.current_table, rid)] = RowData("proportion", sel, bases)
    return Row(
        id=rid,
        label=label,
        row_type=rtype,
        value_type="percent",
        codes=list(codes),
        indent=indent,
        in_test_family=in_family,
        cells={cid: pct_cell(ctx, sel, b) for cid, b in bases.items()},
    )


# ----------------------------------------------------------------------- tables


def tabulate(ctx: Context, table: Table) -> TableResult:
    ctx.current_table = table.id
    if table.kind == TableKind.SINGLE:
        return _single(ctx, table)
    if table.kind == TableKind.MULTI:
        return _multi(ctx, table)
    if table.kind == TableKind.NPS:
        return _nps(ctx, table)
    if table.kind == TableKind.FUNNEL:
        return _funnel(ctx, table)
    if table.kind == TableKind.NUMERIC:
        return _numeric_shell(ctx, table)
    if table.kind == TableKind.GRID:
        return _grid_shell(ctx, table)
    raise TabulationError(f"Unsupported table kind {table.kind}")  # pragma: no cover


def _table_filter(ctx: Context, table: Table) -> pd.Series:
    if table.base.filter is None:
        return ctx.universe
    m = to_mask(parse(table.base.filter, list(ctx.df.columns)), ctx.df)
    if m.n_unknown:
        ctx.findings.append(
            Finding(
                rule_id="DATA-EXPR-002",
                severity=Severity.REVIEW,
                target=table.id,
                message=(
                    f"{table.id}: {m.n_unknown} respondent(s) left out of the base because the "
                    "base filter could not be evaluated (missing values)"
                ),
            )
        )
    return ctx.universe & m.mask


def _var(ctx: Context, name: str | None, table: Table) -> pd.Series:
    if name is None or name not in ctx.df.columns:
        raise TabulationError(f"{table.id}: variable {name!r} not in data")
    return _values(ctx.df[name])


def _meta(ctx: Context, name: str) -> VariableMeta:
    return ctx.var_meta.get(name) or VariableMeta(name=name)


def _declared_missing(vm: VariableMeta, vals: pd.Series) -> pd.Series:
    return vals.map(lambda x: (not pd.isna(x)) and vm.is_declared_missing(x)).astype(bool)


def _result(
    ctx: Context,
    table: Table,
    base: pd.Series,
    rows: list[Row],
    notes: list[str],
    findings: list[Finding],
    rules: Iterable[str],
    bases_by_col: dict[str, pd.Series] | None = None,
) -> TableResult:
    bases_by_col = bases_by_col or {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    return TableResult(
        table_id=table.id,
        title=table.title,
        question_text=table.question_text,
        kind=table.kind.value,
        base_definition=table.base.definition.value,
        base_label=table.base.label,
        weighted=ctx.weighted,
        columns=ctx.columns,
        bases={cid: column_base(ctx, m) for cid, m in bases_by_col.items()},
        rows=rows,
        notes=notes + table.notes,
        findings=findings,
        rules_applied=sorted(set(rules)),
    )


def _single(ctx: Context, table: Table) -> TableResult:
    vals = _var(ctx, table.variable, table)
    vm = _meta(ctx, table.variable or "")
    findings: list[Finding] = []
    notes: list[str] = []
    excluded = {norm_code(c) for c in table.exclude_codes}
    blank = vals.isna()
    declared = _declared_missing(vm, vals)
    is_excluded = vals.isin(list(excluded)) & ~blank
    off_frame = ~blank & ~in_codeframe(vm, vals) & ~is_excluded

    eligible = _table_filter(ctx, table) & ~is_excluded
    d = table.base.definition
    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED):
        base = eligible
    elif d == BaseDefinition.ANSWERING:
        base = eligible & ~blank & ~off_frame
    else:  # VALID
        base = eligible & ~blank & ~declared & ~off_frame
    n_off = int((eligible & off_frame).sum())
    if n_off:
        bad_codes = sorted(set(vals[eligible & off_frame].dropna().unique()), key=str)
        where = (
            "shown as an 'Out of codeframe' row"
            if d
            in (
                BaseDefinition.TOTAL,
                BaseDefinition.ASKED,
            )
            else "excluded from the base"
        )
        findings.append(
            Finding(
                rule_id="DATA-CODE-001",
                severity=Severity.WARNING,
                target=table.id,
                message=(
                    f"{table.id}: {n_off} respondent(s) have code(s) {bad_codes[:10]} outside the "
                    f"codeframe of {table.variable}; {where}"
                ),
                details={"count": n_off, "codes": [str(c) for c in bad_codes[:50]]},
            )
        )
        notes.append(f"{n_off} respondent(s) with codes outside the codeframe {where}.")
    if excluded:
        notes.append(f"Codes {sorted(excluded, key=str)} excluded from table and base")

    bases = {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    rows: list[Row] = []

    if table.rows is not None:
        items = [(r.label, [norm_code(c) for c in r.codes]) for r in table.rows]
    else:
        items = [(str(v), [norm_code(k)]) for k, v in vm.value_labels.items()]
        if d == BaseDefinition.VALID:
            items = [(lbl, cs) for lbl, cs in items if not vm.is_declared_missing(cs[0])]
        items = [(lbl, cs) for lbl, cs in items if cs[0] not in excluded]
        items.sort(key=lambda it: (isinstance(it[1][0], str), it[1][0]))
        observed = set(vals[base & ~off_frame].dropna().unique())
        labelled = {cs[0] for _, cs in items} | {norm_code(k) for k in vm.value_labels}
        if d == BaseDefinition.VALID:
            observed = {v for v in observed if not vm.is_declared_missing(v)}
        interior = sorted(observed - labelled, key=str)  # unlabelled points inside a scale
        for code in interior:
            items.append((_fmt_code(code), [code]))
        items.sort(key=lambda it: (isinstance(it[1][0], str), it[1][0]))
        if not items:
            raise TabulationError(
                f"{table.id}: no value labels for {table.variable}; give explicit rows"
            )

    covered: set[float | str] = set()
    response_rows: list[Row] = []
    for i, (label, codes) in enumerate(items):
        sel = vals.isin(codes)
        covered.update(codes)
        dk = all(vm.is_declared_missing(c) for c in codes)  # DK/refused: shown, not tested
        r = _row(ctx, f"r{i + 1}", label, RowType.RESPONSE, sel, bases, codes, in_family=not dk)
        response_rows.append(r.model_copy(update={"testable": not dk}) if dk else r)

    if table.rows is not None:
        observed = set(vals[base & ~off_frame].dropna().unique())
        drop = set(excluded)
        if d == BaseDefinition.VALID:
            drop |= {v for v in observed if vm.is_declared_missing(v)}
        uncovered = sorted(observed - covered - drop, key=str)
        if uncovered:
            findings.append(
                Finding(
                    rule_id="DATA-CODE-001",
                    severity=Severity.ERROR,
                    target=table.id,
                    message=(
                        f"{table.id}: respondents in the base have codes {uncovered[:10]} that no "
                        "row shows; add rows or exclude the codes"
                    ),
                )
            )

    net_rows = [_net_row(ctx, table, n, i, vals, bases) for i, n in enumerate(table.nets)]
    rows = _place_nets(response_rows, net_rows, table.nets)

    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED) and bool((base & blank).any()):
        rows.append(
            _row(
                ctx,
                "no_answer",
                "Not answered",
                RowType.NOT_ANSWERED,
                blank,
                bases,
                in_family=False,
            )
        )
    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED) and n_off:
        rows.append(
            _row(
                ctx,
                "off_frame",
                "Out of codeframe",
                RowType.NOT_ANSWERED,
                off_frame,
                bases,
                in_family=False,
            )
        )
    for b in (table.top_box, table.bottom_box):
        if b:
            codes = [norm_code(c) for c in b]
            label = ("Top box" if b is table.top_box else "Bottom box") + f" ({_codes_txt(codes)})"
            rows.append(
                _row(
                    ctx,
                    "top_box" if b is table.top_box else "bottom_box",
                    label,
                    RowType.NET,
                    vals.isin(codes),
                    bases,
                    codes,
                    in_family=False,
                )
            )
    rules = ["TAB-BASE-002", "TAB-BASE-001", "TAB-BASE-003", "TAB-BASE-004", "TAB-CAT-001"]
    return _result(ctx, table, base, rows, notes, findings, rules, bases)


def _codes_txt(codes: Sequence[Any]) -> str:
    return ",".join(
        str(int(c)) if isinstance(c, float) and c.is_integer() else str(c) for c in codes
    )


def _net_row(
    ctx: Context, table: Table, net: Net, i: int, vals: pd.Series, bases: dict[str, pd.Series]
) -> Row:
    if net.items:
        raise TabulationError(f"{table.id}: item nets apply only to multi tables")
    codes = [norm_code(c) for c in net.codes]
    return _row(
        ctx,
        f"net{i + 1}",
        net.label,
        RowType.NET if net.kind == "net" else RowType.SUBNET,
        vals.isin(codes),
        bases,
        codes,
        indent=0 if net.kind == "net" else 1,
        in_family=False,
    )


def _place_nets(responses: list[Row], nets: list[Row], specs: list[Net]) -> list[Row]:
    """Place each net before its first member response row (default), at top or bottom."""
    top = [r for r, s in zip(nets, specs, strict=True) if s.position == "top"]
    bottom = [r for r, s in zip(nets, specs, strict=True) if s.position == "bottom"]
    anchored = [
        (r, s) for r, s in zip(nets, specs, strict=True) if s.position in ("before", "after")
    ]
    out: list[Row] = list(top)
    member_ids = {id(m) for r, _ in anchored for m in _members(r, responses)}
    for resp in responses:
        before = [
            r for r, s in anchored if s.position == "before" and _first_member(r, responses) is resp
        ]
        after = [
            r for r, s in anchored if s.position == "after" and _last_member(r, responses) is resp
        ]
        out.extend(before)
        out.append(resp.model_copy(update={"indent": 1}) if id(resp) in member_ids else resp)
        out.extend(after)
    placed = {id(r) for r in out}
    out.extend(r for r, _ in anchored if id(r) not in placed)
    out.extend(bottom)
    return out


def _members(net: Row, responses: list[Row]) -> list[Row]:
    codes = set(net.codes)
    return [r for r in responses if codes & set(r.codes)]


def _first_member(net: Row, responses: list[Row]) -> Row | None:
    m = _members(net, responses)
    return m[0] if m else None


def _last_member(net: Row, responses: list[Row]) -> Row | None:
    m = _members(net, responses)
    return m[-1] if m else None


# ----------------------------------------------------------------------- multi


def _multi(ctx: Context, table: Table) -> TableResult:
    ms = ctx.mr_sets.get(table.mr_set or "")
    if ms is None:
        raise TabulationError(f"{table.id}: MR set {table.mr_set!r} not defined")
    missing = [v for v in ms.variables if v not in ctx.df.columns]
    if missing:
        raise TabulationError(f"{table.id}: MR set variables not in data: {missing}")
    block = pd.DataFrame({v: _values(ctx.df[v]) for v in ms.variables}, index=ctx.df.index)
    answered_any = block.notna().any(axis=1)
    excluded = {norm_code(c) for c in table.exclude_codes}

    eligible = _table_filter(ctx, table)
    d = table.base.definition
    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED):
        base = eligible
    else:
        base = eligible & answered_any
    notes: list[str] = []
    findings: list[Finding] = []

    items: list[tuple[str, str, pd.Series, list[Any]]] = []  # id, label, selected mask, codes
    if ms.kind == "dichotomy":
        cv = norm_code(ms.counted_value) if ms.counted_value is not None else 1.0
        for v in ms.variables:
            vm = _meta(ctx, v)
            lbl = vm.label or v
            items.append((v, lbl, (block[v] == cv).fillna(False).astype(bool), [v]))
    else:
        codes_seen: dict[float | str, str] = {}
        for v in ms.variables:
            for k, lab in _meta(ctx, v).value_labels.items():
                codes_seen.setdefault(norm_code(k), lab)
        observed = set(pd.unique(block.to_numpy().ravel()))
        observed = {norm_code(x) for x in observed if not pd.isna(x)}
        for code in sorted(observed - set(codes_seen), key=str):
            codes_seen[code] = f"[code {code}: no label]"
            findings.append(
                Finding(
                    rule_id="DATA-CODE-001",
                    severity=Severity.WARNING,
                    target=table.id,
                    message=f"{table.id}: MR code {code} has no label; shown as a row",
                )
            )
        for code, lab in sorted(codes_seen.items(), key=lambda kv: (isinstance(kv[0], str), kv[0])):
            if code in excluded:
                continue
            sel = block.eq(code).any(axis=1)  # TAB-MR-003: once per respondent
            items.append((f"c{_codes_txt([code])}", lab, sel, [code]))

    if table.rows is not None and ms.kind == "category":
        keep = {norm_code(c) for r in table.rows for c in r.codes}
        items = [it for it in items if it[3][0] in keep]

    bases = {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    resp_rows: list[Row] = []
    for iid, lbl, sel, codes in items:
        if table.percent_base == "responses":
            resp_rows.append(_response_based_row(ctx, iid, lbl, sel, items, bases, codes))
        else:
            resp_rows.append(_row(ctx, iid, lbl, RowType.RESPONSE, sel, bases, codes))

    net_rows: list[Row] = []
    for i, n in enumerate(table.nets):
        if n.items:
            unknown = [x for x in n.items if x not in ms.variables]
            if unknown:
                raise TabulationError(f"{table.id}: net items not in MR set: {unknown}")
            sel = pd.concat([it[2] for it in items if it[0] in n.items], axis=1).any(axis=1)
            net_codes: list[Any] = list(n.items)
        else:
            cs = [norm_code(c) for c in n.codes]
            sel = block.isin(cs).any(axis=1)
            net_codes = cs
        net_rows.append(
            _row(
                ctx,
                f"net{i + 1}",
                n.label,
                RowType.NET if n.kind == "net" else RowType.SUBNET,
                sel,
                bases,
                net_codes,
                indent=0 if n.kind == "net" else 1,
                in_family=False,
            )
        )
    rows = _place_nets(resp_rows, net_rows, table.nets)
    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED) and bool((base & ~answered_any).any()):
        rows.append(
            _row(
                ctx,
                "no_answer",
                "Not answered",
                RowType.NOT_ANSWERED,
                ~answered_any,
                bases,
                in_family=False,
            )
        )
    if table.percent_base == "responses":
        notes.append("Percentages are of all responses (mentions), not of respondents")
    else:
        notes.append("Multiple answers allowed: percentages may add to more than 100%")
    rules = ["TAB-BASE-002", "TAB-BASE-001", "TAB-MR-001", "TAB-NET-001", "TAB-MR-003"]
    return _result(ctx, table, base, rows, notes, findings, rules, bases)


def _response_based_row(
    ctx: Context,
    iid: str,
    lbl: str,
    sel: pd.Series,
    items: list[tuple[str, str, pd.Series, list[Any]]],
    bases: dict[str, pd.Series],
    codes: list[Any],
) -> Row:
    mentions = pd.concat([it[2].astype(float) for it in items], axis=1).sum(axis=1)
    cells = {}
    for cid, b in bases.items():
        w = ctx.weights[b]
        total_mentions = float((mentions[b] * w).sum())
        cw = float(w[sel[b]].sum())
        cells[cid] = Cell(
            value=None if total_mentions == 0 else 100.0 * cw / total_mentions,
            count_unweighted=int((sel & b).sum()),
            count_weighted=cw,
            base_unweighted=int(mentions[b].sum()),
            base_weighted=total_mentions,
        )
    return Row(
        id=iid,
        label=lbl,
        row_type=RowType.RESPONSE,
        value_type="percent_of_responses",
        codes=codes,
        in_test_family=False,
        cells=cells,
    )


# ----------------------------------------------------------------------- NPS


def _nps(ctx: Context, table: Table) -> TableResult:
    vals = _var(ctx, table.variable, table)
    vm = _meta(ctx, table.variable or "")
    declared = _declared_missing(vm, vals)
    excluded = vals.isin([norm_code(c) for c in table.exclude_codes])
    score = vals.where(~declared & ~excluded)
    on_scale = score.isin([float(i) for i in range(11)])
    off_scale = score.notna() & ~on_scale
    findings: list[Finding] = []
    if bool(off_scale.any()):
        bad = sorted(set(score[off_scale].unique()), key=str)
        raise TabulationError(
            f"{table.id}: NPS needs a 0-10 scale; found values {bad[:10]} (MOD-NPS-002)"
        )
    base = _table_filter(ctx, table) & on_scale
    bases = {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    prom = score >= 9
    pas = (score >= 7) & (score <= 8)
    det = score <= 6
    rows = [
        _row(ctx, "promoters", "Promoters (9-10)", RowType.RESPONSE, prom, bases, [9, 10]),
        _row(ctx, "passives", "Passives (7-8)", RowType.RESPONSE, pas, bases, [7, 8]),
        _row(ctx, "detractors", "Detractors (0-6)", RowType.RESPONSE, det, bases, list(range(7))),
    ]
    ctx.row_data[(table.id, "nps")] = RowData("nps", score, bases)
    cells = {}
    for cid in bases:
        p, dd = rows[0].cells[cid].value, rows[2].cells[cid].value
        cells[cid] = Cell(
            value=None if p is None or dd is None else p - dd,
            base_unweighted=rows[0].cells[cid].base_unweighted,
            base_weighted=rows[0].cells[cid].base_weighted,
        )
    rows.append(
        Row(
            id="nps",
            label="Net Promoter Score",
            row_type=RowType.NPS,
            value_type="score",
            cells=cells,
        )
    )
    notes = ["NPS = % promoters (9-10) minus % detractors (0-6); passives stay in the base"]
    return _result(
        ctx,
        table,
        base,
        rows,
        notes,
        findings,
        ["MOD-NPS-001", "MOD-NPS-002", "TAB-BASE-002"],
        bases,
    )


# ----------------------------------------------------------------------- funnel


def _funnel(ctx: Context, table: Table) -> TableResult:
    base = _table_filter(ctx, table)
    bases = {c.id: base & ctx.column_masks[c.id] for c in ctx.columns}
    stage_masks = [
        to_mask(parse(s.filter, list(ctx.df.columns)), ctx.df).mask for s in table.stages
    ]
    rows: list[Row] = []
    findings: list[Finding] = []
    notes: list[str] = []
    # leak diagnostic on the raw stage answers, before any nesting (MOD-FUN-002)
    leaks = [
        int((base & stage_masks[i] & ~stage_masks[i - 1]).sum()) for i in range(1, len(stage_masks))
    ]
    if table.funnel_nested:  # a respondent counts at a stage only if at every earlier stage
        for i in range(1, len(stage_masks)):
            stage_masks[i] = stage_masks[i] & stage_masks[i - 1]
    for i, (st, m) in enumerate(zip(table.stages, stage_masks, strict=True)):
        if table.funnel_stage_base == "previous_stage" and i > 0:
            stage_bases = {cid: b & stage_masks[i - 1] for cid, b in bases.items()}
        else:
            stage_bases = bases
        rows.append(_row(ctx, f"stage{i + 1}", st.label, RowType.STAGE, m, stage_bases))
    for i in range(1, len(stage_masks)):
        prev, cur = stage_masks[i - 1], stage_masks[i]
        cells = {}
        for cid, b in bases.items():
            wp = float(ctx.weights[b & prev].sum())
            wc = float(ctx.weights[b & cur & prev].sum())
            cells[cid] = Cell(
                value=None if wp == 0 else 100.0 * wc / wp,
                count_unweighted=int((b & cur & prev).sum()),
                count_weighted=wc,
                base_unweighted=int((b & prev).sum()),
                base_weighted=wp,
            )
        rows.append(
            Row(
                id=f"conv{i}",
                label=f"Conversion: {table.stages[i - 1].label} → {table.stages[i].label}",
                row_type=RowType.CONVERSION,
                value_type="ratio_percent",
                in_test_family=False,
                cells=cells,
            )
        )
        leak = leaks[i - 1]
        if leak:
            done = (
                "; they are counted only at earlier stages (nested funnel)"
                if table.funnel_nested
                else ""
            )
            msg = (
                f"{table.id}: {leak} respondent(s) are at stage '{table.stages[i].label}' "
                f"but not '{table.stages[i - 1].label}'{done}"
            )
            findings.append(
                Finding(
                    rule_id="MOD-FUN-002",
                    severity=Severity.INFO,
                    target=table.id,
                    message=msg,
                    details={"stage": i + 1, "count": leak, "nested": table.funnel_nested},
                )
            )
            notes.append(msg.split(": ", 1)[1].capitalize() + ".")
    notes.append(
        "Stage percentages are of "
        + (
            "the previous stage"
            if table.funnel_stage_base == "previous_stage"
            else "the table base"
        )
        + "; conversion = respondents at both stages / respondents at the earlier stage"
    )
    return _result(ctx, table, base, rows, notes, findings, ["MOD-FUN-001", "MOD-FUN-002"], bases)


# ----------------------------------------------------------------------- numeric & grid shells


def _numeric_shell(ctx: Context, table: Table) -> TableResult:
    """Numeric tables carry no percentage rows; statistics rows are added by the stats layer."""
    vals = _var(ctx, table.variable, table)
    vm = _meta(ctx, table.variable or "")
    excluded = [norm_code(c) for c in table.exclude_codes]
    eligible = _table_filter(ctx, table) & ~(vals.isin(excluded) & vals.notna())
    d = table.base.definition
    if d in (BaseDefinition.TOTAL, BaseDefinition.ASKED):
        base = eligible
    elif d == BaseDefinition.ANSWERING:
        base = eligible & vals.notna()
    else:  # VALID: declared-missing codes (e.g. -1 Refused) leave the base
        base = eligible & vals.notna() & ~_declared_missing(vm, vals)
    return _result(ctx, table, base, [], [], [], ["TAB-BASE-002", "TAB-DESC-001"])


def _grid_shell(ctx: Context, table: Table) -> TableResult:
    """Grid summary: one row per item showing top-box % (if top_box is set)."""
    if not table.top_box:
        return _result(
            ctx, table, ctx.universe & _table_filter(ctx, table), [], [], [], ["TAB-BASE-002"]
        )
    codes = [norm_code(c) for c in table.top_box]
    eligible = _table_filter(ctx, table)
    rows = []
    for v in table.variables:
        vals = _var(ctx, v, table)
        vm = _meta(ctx, v)
        declared = _declared_missing(vm, vals)
        item_base = eligible & vals.notna() & ~declared
        b = {c.id: item_base & ctx.column_masks[c.id] for c in ctx.columns}
        rows.append(_row(ctx, v, vm.label or v, RowType.GRID_ITEM, vals.isin(codes), b, codes))
    notes = [f"Each row: % giving codes {_codes_txt(codes)} among those answering that item"]
    return _result(ctx, table, eligible, rows, notes, [], ["TAB-BASE-002", "TAB-BASE-003"])
