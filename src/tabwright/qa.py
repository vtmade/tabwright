"""Post-run quality assurance on the files a run wrote. Independent of the renderer: it reads the
workbook back with openpyxl and checks it against results.json and the manifest.

Checks
- RPT-REND-001  every number in a table sheet is a value from that table's results
- RPT-XLS-002   no formula cells anywhere in the workbook
- DATA-RAW-001  the raw data file still has the hash recorded at run time
- findings      BLOCKER/ERROR must be zero; REVIEW items are listed for the researcher
"""

from __future__ import annotations

import bisect
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import openpyxl

from tabwright.rules.findings import Severity

REL_TOL = 1e-9


def _numbers(obj: Any, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, int | float):
        if math.isfinite(obj):
            out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _numbers(v, out)


def _allowed(table: dict[str, Any]) -> list[float]:
    vals: list[float] = []
    _numbers(table, vals)
    pct = [v / 100 for v in vals]  # percentages are written as fractions with a % format
    return sorted(set(vals + pct))


def _matches(x: float, allowed: list[float]) -> bool:
    i = bisect.bisect_left(allowed, x)
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(allowed) and math.isclose(x, allowed[j], rel_tol=REL_TOL, abs_tol=1e-12):
            return True
    return False


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_outputs(out_dir: str | Path) -> dict[str, Any]:
    od = Path(out_dir)
    results = json.loads((od / "results.json").read_text(encoding="utf-8"))
    manifest = json.loads((od / "manifest.json").read_text(encoding="utf-8"))
    findings = json.loads((od / "findings.json").read_text(encoding="utf-8"))
    wmap_path = od / "workbook.json"
    wmap = json.loads(wmap_path.read_text(encoding="utf-8")) if wmap_path.is_file() else {}
    sheet_of: dict[str, str] = wmap.get("sheets", {})
    xlsx = sorted(od.glob("*.xlsx"))
    problems: list[dict[str, Any]] = []
    if len(xlsx) != 1:
        problems.append(
            {"rule_id": "RPT-REND-001", "message": f"expected 1 workbook, found {len(xlsx)}"}
        )
        return {"status": "fail", "problems": problems}
    wb = openpyxl.load_workbook(xlsx[0])
    by_sheet = {sheet_of.get(t["table_id"], t["table_id"]): t for t in results}
    n_checked = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.data_type == "f":
                    problems.append(
                        {
                            "rule_id": "RPT-XLS-002",
                            "message": f"formula in {ws.title}!{c.coordinate}",
                        }
                    )
        table = by_sheet.get(ws.title)
        if table is None:
            continue
        allowed = _allowed(table)
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, bool) or not isinstance(v, int | float):
                    continue
                n_checked += 1
                if not _matches(float(v), allowed):
                    problems.append(
                        {
                            "rule_id": "RPT-REND-001",
                            "message": f"{ws.title}!{c.coordinate} = {v} is not a value in the "
                            "table's results",
                        }
                    )
    for sheet, t in by_sheet.items():
        if sheet not in wb.sheetnames:
            problems.append(
                {"rule_id": "RPT-REND-001", "message": f"table {t['table_id']} has no sheet"}
            )
    if n_checked == 0 and results:
        problems.append({"rule_id": "RPT-REND-001", "message": "no table numbers found to check"})
    raw = Path(manifest.get("data_path", ""))
    raw_status = "not found"
    if raw.is_file():
        same = _sha256(raw) == manifest.get("data_sha256")
        raw_status = "unchanged" if same else "CHANGED"
        if not same:
            problems.append(
                {"rule_id": "DATA-RAW-001", "message": "raw data file changed since the run"}
            )
    sev = [f.get("severity") for f in findings]
    blocking = [f for f in findings if f.get("severity") in (Severity.BLOCKER, Severity.ERROR)]
    for f in blocking:
        problems.append(
            {"rule_id": f["rule_id"], "message": f"open {f['severity']}: {f['message']}"}
        )
    review = [
        {"rule_id": f["rule_id"], "target": f.get("target", ""), "message": f["message"]}
        for f in findings
        if f.get("severity") == Severity.REVIEW
    ]
    report = {
        "status": "pass" if not problems else "fail",
        "workbook": str(xlsx[0]),
        "numbers_checked": n_checked,
        "raw_data": raw_status,
        "findings_by_severity": {s: sev.count(s) for s in sorted(set(sev))},
        "review_items": review[:50],
        "problems": problems[:100],
        "n_problems": len(problems),
    }
    (od / "qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
