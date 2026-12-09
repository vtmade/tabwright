"""Excel tab book from TableResults + a reporting profile.

The renderer performs no arithmetic on survey values: it only places numbers that the engine
computed and formats them (RPT-REND-001). Text is written with write_string so labels starting with
'=' can never become formulas (PLUG security, RPT-XLS-001). Created date comes from the run manifest so
reruns give identical files (RPT-DET-001).
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any

import xlsxwriter
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from tabwright.excel.profile import get
from tabwright.pipeline import RunOutput
from tabwright.rules.findings import Severity
from tabwright.tab.engine import TOTAL
from tabwright.tab.results import Row, RowType, TableResult

PCT_ROWS = {"percent", "percent_of_responses", "ratio_percent"}
STAT_DECIMAL_ROWS = {"mean", "median", "sd", "se", "min", "max"}
SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


class _Fmt:
    def __init__(self, wb: xlsxwriter.Workbook, prof: dict[str, Any]):
        font = {
            "font_name": get(prof, "workbook.font_name", "Arial"),
            "font_size": get(prof, "workbook.font_size", 9),
        }
        dec = int(get(prof, "summary_statistics.decimals", 2))
        pdec = int(get(prof, "numbers.percent_decimals", 0))
        pct = get(prof, "numbers.percent_number_format", '0%;-0%;"-"')
        if pdec and pct == '0%;-0%;"-"':
            z = "0." + "0" * pdec
            pct = f'{z}%;-{z}%;"-"'
        letter_color = get(prof, "significance_display.letter_font_color", "#1F4E79")
        self.text = wb.add_format(font)
        self.wrap = wb.add_format({**font, "text_wrap": True, "valign": "top"})
        self.bold = wb.add_format({**font, "bold": True})
        self.title = wb.add_format({**font, "bold": True, "font_size": font["font_size"] + 3})
        self.head = wb.add_format(
            {
                **font,
                "bold": True,
                "align": "center",
                "valign": "vcenter",
                "text_wrap": True,
                "border": 1,
                "bg_color": "#F2F2F2",
            }
        )
        self.letter_head = wb.add_format({**font, "align": "center", "italic": True, "border": 1})
        self.base = wb.add_format(
            {**font, "num_format": get(prof, "rows.base_number_format", "#,##0"), "align": "center"}
        )
        self.base_lbl = wb.add_format({**font, "bold": True})
        self.count = wb.add_format(
            {
                **font,
                "num_format": get(prof, "numbers.count_number_format", '#,##0;-#,##0;"-"'),
                "align": "center",
            }
        )
        self.pct = wb.add_format({**font, "num_format": pct, "align": "center"})
        self.pct_bold = wb.add_format({**font, "num_format": pct, "align": "center", "bold": True})
        self.stat = wb.add_format(
            {**font, "num_format": "0." + "0" * dec if dec else "0", "align": "center"}
        )
        self.score = wb.add_format(
            {**font, "num_format": "+0.0;-0.0;0.0", "align": "center", "bold": True}
        )
        self.sig = wb.add_format(
            {**font, "bold": True, "font_color": letter_color, "align": "center"}
        )
        self.marker = wb.add_format({**font, "align": "center", "font_color": "#C00000"})
        self.net_lbl = wb.add_format({**font, "bold": True})
        self.foot = wb.add_format(
            {
                **font,
                "italic": True,
                "font_size": get(prof, "footnotes.footnote_font_size", 8),
                "text_wrap": False,
            }
        )
        self.link = wb.add_format({**font, "font_color": "blue", "underline": 1})
        self.indent = [wb.add_format({**font, "indent": i}) for i in range(4)]


def sheet_name(n: int, pattern: str = "T{table_number}") -> str:
    name = SHEET_BAD.sub("_", pattern.format(table_number=n))[:31]
    return name or f"T{n}"


def table_sheet_names(out: RunOutput, prof: dict[str, Any]) -> dict[str, str]:
    """Table id -> sheet name, in table order."""
    pattern = get(prof, "workbook.sheet_name_pattern", "T{table_number}")
    return {r.table_id: sheet_name(i + 1, pattern) for i, r in enumerate(out.results)}


def _drafting(sp: Any) -> str:
    who = sp.spec_approval.drafted_by if sp.spec_approval else "llm"
    return {
        "human": "The tabulation specification was written by a person. ",
        "llm": "An AI assistant drafted the tabulation specification. ",
        "llm_reviewed_by_human": "An AI assistant drafted the tabulation specification and a "
        "person reviewed it. ",
    }[who]


def render_workbook(out: RunOutput, path: str | Path, prof: dict[str, Any]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = xlsxwriter.Workbook(str(path), {"strings_to_formulas": False, "strings_to_urls": False})
    created = _created(out.manifest.get("run_timestamp", ""))
    wb.set_properties(
        {
            "title": out.spec.project.title,
            "author": "tabwright",
            "created": created,
            "comments": f"run {out.manifest['run_id']}",
        }
    )
    f = _Fmt(wb, prof)
    names = list(table_sheet_names(out, prof).values())
    contents = wb.add_worksheet(
        get(prof, "contents_sheet.name", "Contents")
        if isinstance(get(prof, "contents_sheet"), dict)
        else "Contents"
    )
    method = wb.add_worksheet("Method")
    for i, r in enumerate(out.results):
        _table_sheet(wb.add_worksheet(names[i]), i + 1, r, out, prof, f, contents.name)
    _contents(contents, out, names, f)
    _method(method, out, prof, f)
    _notes(wb.add_worksheet("Notes"), out, f)
    wb.close()
    return path


def _created(ts: str) -> dt.datetime:
    try:
        return dt.datetime.fromisoformat(ts) if ts else dt.datetime(2000, 1, 1)
    except ValueError:
        return dt.datetime(2000, 1, 1)


def _s(ws: Worksheet, r: int, c: int, text: object, fmt: Format | None = None) -> None:
    ws.write_string(r, c, "" if text is None else str(text), fmt)


def _stamp(out: RunOutput) -> str:
    m = out.manifest
    return f"tabwright {m['tabwright_version']} | run {m['run_id']} | spec {m['spec_sha256'][:10]} | data {m['data_sha256'][:10]}"


# ----------------------------------------------------------------------- contents


def _contents(ws: Worksheet, out: RunOutput, names: list[str], f: _Fmt) -> None:
    p = out.spec.project
    _s(ws, 0, 0, f"{p.title} - Data tables", f.title)
    _s(
        ws,
        1,
        0,
        " | ".join(
            x
            for x in [
                f"Client: {p.client}" if p.client else "",
                f"Fieldwork: {p.fieldwork_dates}" if p.fieldwork_dates else "",
                f"Sample design: {p.sample_design.replace('_', '-')}",
            ]
            if x
        ),
        f.text,
    )
    w = out.spec.weighting
    _s(
        ws,
        2,
        0,
        f"Weighted by: {w.variable} ({w.description})" if w.variable else "Data are unweighted",
        f.text,
    )
    _s(ws, 3, 0, _stamp(out), f.foot)
    heads = ["Table", "Q id", "Title", "Base", "Unweighted base", "Weighted base", "Status"]
    for c, h in enumerate(heads):
        _s(ws, 5, c, h, f.head)
    for i, r in enumerate(out.results):
        row = 6 + i
        ws.write_url(row, 0, f"internal:'{names[i]}'!A1", f.link, string=str(i + 1))
        _s(ws, row, 1, r.table_id, f.text)
        _s(ws, row, 2, r.title, f.text)
        _s(ws, row, 3, r.base_label, f.text)
        tb = r.bases.get(TOTAL)
        if tb is not None:
            ws.write_number(row, 4, tb.unweighted, f.base)
            if r.weighted:
                ws.write_number(row, 5, tb.weighted, f.base)
        _s(ws, row, 6, r.status, f.text)
    ws.set_column(0, 1, 8)
    ws.set_column(2, 3, 42)
    ws.set_column(4, 6, 14)


# ----------------------------------------------------------------------- method


def _method(ws: Worksheet, out: RunOutput, prof: dict[str, Any], f: _Fmt) -> None:
    sp, m = out.spec, out.manifest
    p = sp.project
    design = p.sample_design
    if design == "probability":
        precision = "Probability sample. Significance tests use Kish effective bases; complex-design variance is not applied."
    elif design == "census":
        precision = "Census: no sampling error; significance tests are not applied."
    elif design == "non_probability":
        precision = (
            "Non-probability sample: a margin of sampling error is not reported. Significance tests assume "
            "simple random sampling and are indicative only (AAPOR)."
        )
    else:
        precision = "Sample design not stated: significance results should be treated with caution."
    sig = m["significance"]
    fields = [
        ("Project", p.title),
        ("Client / sponsor", p.client or "[not provided]"),
        ("Fieldwork dates", p.fieldwork_dates or "[not provided]"),
        ("Sample source", p.sample_source or "[not provided]"),
        ("Sample design", design.replace("_", "-")),
        (
            "Weighting",
            f"{sp.weighting.variable}: {sp.weighting.description}"
            if sp.weighting.variable
            else "Data are unweighted",
        ),
        ("Precision", precision),
        (
            "Statistical tests",
            "Off"
            if not sig["enabled"] or design == "census"
            else f"Column {('pooled' if sig['proportion_test'] == 'z_pooled' else 'unpooled')} z-tests for proportions and "
            f"{sig['mean_test']} t-tests for means at {', '.join(str(round(x * 100)) + '%' for x in sig['levels'])} "
            f"confidence on Kish effective bases; overlap handling: {sig['overlap']}; multiple-comparison adjustment: "
            f"{sig['adjust']} per {sig['family']} within banner group; minimum base {sig['min_base']}.",
        ),
        (
            "Data processing",
            f"{len(out.transform_log)} recorded transformation(s); see Notes. Raw data file not modified.",
        ),
        (
            "AI use",
            _drafting(sp)
            + "Every figure was computed by deterministic Python (tabwright), not by the AI. "
            + (
                f"Specification approved by {sp.spec_approval.approved_by} on {sp.spec_approval.date}."
                if sp.spec_approval
                else "Specification not approved."
            ),
        ),
        ("Assumptions", "; ".join(sp.assumptions) or "None recorded"),
        ("Version", _stamp(out)),
        ("Data SHA-256", m["data_sha256"]),
        ("Spec SHA-256", m["spec_sha256"]),
    ]
    _s(ws, 0, 0, "Method and disclosure", f.title)
    for i, (k, v) in enumerate(fields):
        _s(ws, 2 + i, 0, k, f.bold)
        _s(ws, 2 + i, 1, v, f.wrap)
    ws.set_column(0, 0, 22)
    ws.set_column(1, 1, 110)


# ----------------------------------------------------------------------- notes


def _notes(ws: Worksheet, out: RunOutput, f: _Fmt) -> None:
    _s(ws, 0, 0, "Run notes: validation findings and transformations", f.title)
    for c, h in enumerate(["Severity", "Rule", "Target", "Message"]):
        _s(ws, 2, c, h, f.head)
    order = sorted(out.findings, key=lambda x: (-Severity(x.severity).rank, x.rule_id, x.target))
    for i, fd in enumerate(order):
        for c, v in enumerate(
            [
                fd.severity.value,
                fd.rule_id,
                fd.target,
                fd.message + (f" [overridden: {fd.override_reason}]" if fd.overridden else ""),
            ]
        ):
            _s(ws, 3 + i, c, v, f.text)
    r = 4 + len(order)
    _s(ws, r, 0, "Transformations", f.bold)
    for j, t in enumerate(out.transform_log):
        _s(ws, r + 1 + j, 0, t.get("op", ""), f.text)
        _s(ws, r + 1 + j, 1, t.get("name", t.get("label", "")), f.text)
        _s(
            ws,
            r + 1 + j,
            3,
            ", ".join(
                f"{k}={v}" for k, v in t.items() if k not in ("op", "name", "expr", "distribution")
            ),
            f.text,
        )
    ws.set_column(0, 2, 16)
    ws.set_column(3, 3, 110)


# ----------------------------------------------------------------------- table


def _table_sheet(
    ws: Worksheet,
    number: int,
    r: TableResult,
    out: RunOutput,
    prof: dict[str, Any],
    f: _Fmt,
    contents: str,
) -> None:
    row = 0
    _s(ws, row, 0, f"Table {number}   {r.table_id}   {r.title}", f.title)
    if get(prof, "title_block.show_back_link", True):
        ws.write_url(
            row,
            6,
            f"internal:'{contents}'!A1",
            f.link,
            string=get(prof, "title_block.back_link_text", "Back to contents"),
        )
    row += 1
    if r.question_text:
        _s(ws, row, 0, r.question_text, f.text)
        row += 1
    _s(ws, row, 0, f"Base: {r.base_label}", f.text)
    row += 1
    w = out.spec.weighting
    _s(
        ws,
        row,
        0,
        f"Weighted by: {w.variable}" if (w.variable and r.weighted) else "Unweighted",
        f.text,
    )
    row += 2
    if r.status != "ok":
        _s(ws, row, 0, f"Table not produced ({r.status}): " + "; ".join(r.notes), f.bold)
        return

    cols = r.columns
    # banner: group row, label row, letter row
    c0 = 1
    i = 0
    while i < len(cols):
        g = cols[i].group_id
        j = i
        while j + 1 < len(cols) and cols[j + 1].group_id == g:
            j += 1
        label = "" if g == TOTAL else cols[i].group_label
        if j > i:
            ws.merge_range(row, c0 + i, row, c0 + j, label, f.head)
        else:
            _s(ws, row, c0 + i, label, f.head)
        i = j + 1
    for k, c in enumerate(cols):
        _s(ws, row + 1, c0 + k, c.label, f.head)
        _s(ws, row + 2, c0 + k, c.letter if c.group_id != TOTAL else "", f.letter_head)
    _s(ws, row, 0, "", f.head)
    _s(ws, row + 1, 0, "", f.head)
    _s(ws, row + 2, 0, "", f.letter_head)
    header_rows = (row, row + 2)
    row += 3

    # bases
    warn = int(get(prof, "low_base.warning_threshold", 100))
    minimum = int(get(prof, "low_base.minimum_threshold", 30))
    _s(ws, row, 0, "Unweighted base", f.base_lbl)
    for k, c in enumerate(cols):
        ws.write_number(row, c0 + k, r.bases[c.id].unweighted, f.base)
    row += 1
    if r.weighted:
        _s(ws, row, 0, "Weighted base", f.base_lbl)
        for k, c in enumerate(cols):
            ws.write_number(row, c0 + k, r.bases[c.id].weighted, f.base)
        row += 1
        if get(prof, "rows.show_effective_base", False):
            _s(ws, row, 0, "Effective base", f.base_lbl)
            for k, c in enumerate(cols):
                ws.write_number(row, c0 + k, r.bases[c.id].effective, f.base)
            row += 1
    markers = []
    for c in cols:
        n = r.bases[c.id].unweighted
        markers.append(
            get(prof, "low_base.minimum_marker", "**")
            if n < minimum
            else get(prof, "low_base.warning_marker", "*")
            if n < warn
            else ""
        )
    any_low = any(markers)
    if any_low:
        for k, mk in enumerate(markers):
            if mk:
                _s(ws, row, c0 + k, mk, f.marker)
        _s(ws, row, 0, "Low base", f.foot)
        row += 1
    row += 1

    counts = "count" in (get(prof, "rows.cell_contents", ["count", "column_percent"]) or [])
    any_letters = False
    for rw in r.rows:
        row, had = _write_row(ws, row, rw, cols, r.weighted, prof, f, counts)
        any_letters = any_letters or had

    # footer
    row += 1
    foot = [f"Base: {r.base_label} ({r.base_definition} base)."]
    foot += [n for n in r.notes]
    single = r.kind == "single"
    if single and _rounding_note_needed(r):
        foot.append("Percentages may not add to 100% because of rounding.")
    if any_low:
        foot.append(
            f"{get(prof, 'low_base.warning_marker', '*')} unweighted base below {warn}: treat with caution. "
            f"{get(prof, 'low_base.minimum_marker', '**')} below {minimum}: very small base."
        )
    for fd in r.findings:
        if Severity(fd.severity).rank >= Severity.WARNING.rank:
            foot.append(f"CHECK ({fd.severity.value}, {fd.rule_id}): {fd.message}")
    suppressed = sorted(
        {
            c.not_tested_reason
            for rw in r.rows
            for c in rw.cells.values()
            if c.not_tested_reason.startswith("column defined")
        }
    )
    foot += [f"Not tested: {s}." for s in suppressed]
    if any_letters or any(c.letter for c in cols):
        groups: list[tuple[str, list[str]]] = []
        for c in cols:
            if c.group_id == TOTAL:
                continue
            if groups and groups[-1][0] == c.group_id:
                groups[-1][1].append(c.letter)
            else:
                groups.append((c.group_id, [c.letter]))
        foot.append("Columns tested: " + ", ".join("/".join(ls) for _, ls in groups) + ".")
    foot.append('"-" = zero.  ' + _stamp(out))
    for line in foot:
        _s(ws, row, 0, line, f.foot)
        row += 1

    ws.set_column(0, 0, 44)
    ws.set_column(c0, c0 + len(cols) - 1, 11)
    if get(prof, "workbook.freeze_panes", True):
        ws.freeze_panes(header_rows[1] + 1, 1)
    ws.set_zoom(int(get(prof, "workbook.zoom", 90)))
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    ws.repeat_rows(header_rows[0], header_rows[1])


def _label(rw: Row, prof: dict[str, Any]) -> str:
    if rw.row_type in (RowType.NET, RowType.SUBNET) and not rw.id.startswith(
        ("top_box", "bottom_box")
    ):
        return f"{get(prof, 'nets.label_prefix', 'NET: ')}{rw.label}"
    return rw.label


OWN_BASE_ROWS = (RowType.CONVERSION, RowType.GRID_ITEM)


def _write_row(
    ws: Worksheet,
    row: int,
    rw: Row,
    cols: list[Any],
    weighted: bool,
    prof: dict[str, Any],
    f: _Fmt,
    counts: bool,
) -> tuple[int, bool]:
    is_net = rw.row_type in (RowType.NET, RowType.SUBNET)
    lbl_fmt = f.net_lbl if is_net else f.indent[min(rw.indent, 3)]
    c0 = 1
    has_letters = False
    if rw.value_type in PCT_ROWS:
        if counts and rw.value_type == "percent":
            _s(ws, row, 0, _label(rw, prof), lbl_fmt)
            for k, c in enumerate(cols):
                cell = rw.cells[c.id]
                v = cell.count_weighted if weighted else cell.count_unweighted
                if v is not None:
                    ws.write_number(row, c0 + k, v, f.count)
            row += 1
            _s(ws, row, 0, "", f.text)
        else:
            _s(ws, row, 0, _label(rw, prof), lbl_fmt)
        for k, c in enumerate(cols):
            v = rw.cells[c.id].value
            if v is not None:
                ws.write_number(row, c0 + k, v / 100.0, f.pct_bold if is_net else f.pct)
        row += 1
    elif rw.value_type == "score":
        _s(ws, row, 0, rw.label, f.bold)
        for k, c in enumerate(cols):
            v = rw.cells[c.id].value
            if v is not None:
                ws.write_number(row, c0 + k, v, f.score)
        row += 1
    else:
        _s(ws, row, 0, rw.label, f.bold if rw.value_type == "mean" else f.text)
        fmt = f.base if rw.value_type == "base" else f.stat
        for k, c in enumerate(cols):
            v = rw.cells[c.id].value
            if v is not None:
                ws.write_number(row, c0 + k, v, fmt)
        row += 1
    # rows with their own base (funnel conversions, grid items): show a low base in the workbook,
    # not only in results.json (MOD-FUN-003)
    if rw.row_type in OWN_BASE_ROWS and any(rw.cells[c.id].low_base for c in cols):
        _s(ws, row, 0, "Low base for this row", f.foot)
        for k, c in enumerate(cols):
            cell = rw.cells[c.id]
            if cell.low_base:
                _s(ws, row, c0 + k, f"* n={cell.base_unweighted}", f.marker)
        row += 1
    letters = [rw.cells[c.id].sig_letters for c in cols]
    if any(letters):
        has_letters = True
        for k, lt in enumerate(letters):
            if lt:
                _s(ws, row, c0 + k, lt, f.sig)
        row += 1
    return row, has_letters


def _rounding_note_needed(r: TableResult) -> bool:
    for c in r.columns:
        vals: list[float] = [
            v
            for rw in r.rows
            if rw.row_type in (RowType.RESPONSE, RowType.NOT_ANSWERED)
            and rw.value_type == "percent"
            and (v := rw.cells[c.id].value) is not None
        ]
        if vals and sum(int(_round_half_away(v)) for v in vals) != 100:
            return True
    return False


def _round_half_away(x: float) -> float:
    return float(int(x + 0.5)) if x >= 0 else -float(int(-x + 0.5))
