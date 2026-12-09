"""tabwright command line. JSON in, JSON out; exit code 0 ok, 1 findings block, 2 usage/input error.

tabwright inspect DATA [--codebook CB] [--id VAR] [--weight VAR]
tabwright validate-spec SPEC [--draft]
tabwright run SPEC --out DIR [--profile default] [--timestamp ISO]
tabwright schema
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from tabwright import __version__
from tabwright.excel.profile import ProfileError, load_profile
from tabwright.excel.render import render_workbook
from tabwright.io.readers import DataLoadError, load
from tabwright.pipeline import RunBlocked, RunOutput, load_data, load_spec, run
from tabwright.profile.core import profile_dataset
from tabwright.rules.engine import RuleEngine, RuleEngineError, load_rule_profile
from tabwright.rules.findings import blocking
from tabwright.spec.models import TabSpec

FLAT_COLUMNS = [
    "source_sheet",
    "question_id",
    "question_text",
    "row_type",
    "response_option",
    "banner_group",
    "banner_value",
    "value",
    "value_type",
    "base_n",
    "sig_markers",
]  # fmt: skip  -- same columns as the extract-crosstabs / flatten-crosstab skills


def _print(obj: Any) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n")


def cmd_inspect(a: argparse.Namespace) -> int:
    ds = load(a.data, codebook=a.codebook)
    prof = profile_dataset(ds, id_variable=a.id, weight_variables=a.weight or [])
    _print({"metadata": ds.meta.model_dump(mode="json"), "profile": prof.model_dump(mode="json")})
    return 1 if blocking(prof.findings) else 0


def cmd_validate(a: argparse.Namespace) -> int:
    path = Path(a.spec)
    try:
        spec = load_spec(path)
    except ValidationError as e:
        _print({"valid": False, "stage": "schema", "errors": json.loads(e.json())})
        return 1
    ds = load_data(spec, path.parent)
    ev = RuleEngine(profile=load_rule_profile(spec.rule_profile)).evaluate(
        spec, ds, for_run=not a.draft
    )
    findings = ev.findings
    stop = blocking(findings)
    _print(
        {
            "valid": not stop,
            "stage": "rules",
            "findings": [f.model_dump(mode="json") for f in findings],
        }
    )
    return 1 if stop else 0


def cmd_run(a: argparse.Namespace) -> int:
    path = Path(a.spec)
    spec = load_spec(path)
    ds = load_data(spec, path.parent)
    try:
        out = run(spec, ds, run_timestamp=a.timestamp or "")
    except RunBlocked as e:
        _print({"status": "blocked", "findings": [f.model_dump(mode="json") for f in e.findings]})
        return 1
    prof = load_profile(a.profile or spec.reporting_profile)
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)
    (od / "results.json").write_text(out.results_json(), encoding="utf-8")
    (od / "manifest.json").write_text(
        json.dumps(out.manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    (od / "findings.json").write_text(
        json.dumps([f.model_dump(mode="json") for f in out.findings], indent=2), encoding="utf-8"
    )
    write_flat(out, od / "flat.csv")
    xlsx = render_workbook(out, od / f"{spec.project.id}_tables.xlsx", prof)
    _print(
        {
            "status": "ok",
            "run_id": out.manifest["run_id"],
            "tables": len(out.results),
            "tables_not_produced": [r.table_id for r in out.results if r.status != "ok"],
            "findings_by_severity": out.manifest["findings_by_severity"],
            "outputs": {
                "excel": str(xlsx),
                "results": str(od / "results.json"),
                "manifest": str(od / "manifest.json"),
                "findings": str(od / "findings.json"),
                "flat": str(od / "flat.csv"),
            },
        }
    )
    return 0


def write_flat(out: RunOutput, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FLAT_COLUMNS)
        w.writeheader()
        for r in out.results:
            for row in r.rows:
                for c in r.columns:
                    cell = row.cells.get(c.id)
                    if cell is None:
                        continue
                    w.writerow(
                        {
                            "source_sheet": r.table_id,
                            "question_id": r.table_id,
                            "question_text": r.question_text or r.title,
                            "row_type": row.row_type.value,
                            "response_option": row.label,
                            "banner_group": c.group_label or "Total",
                            "banner_value": c.label,
                            "value": "" if cell.value is None else repr(cell.value),
                            "value_type": row.value_type,
                            "base_n": cell.base_unweighted
                            if cell.base_unweighted is not None
                            else "",
                            "sig_markers": cell.sig_letters,
                        }
                    )


def cmd_schema(_: argparse.Namespace) -> int:
    _print(TabSpec.model_json_schema())
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tabwright", description="Deterministic survey tabulation")
    p.add_argument("--version", action="version", version=f"tabwright {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect", help="profile a data file (metadata + diagnostics)")
    i.add_argument("data")
    i.add_argument("--codebook")
    i.add_argument("--id")
    i.add_argument("--weight", action="append")
    i.set_defaults(fn=cmd_inspect)
    v = sub.add_parser("validate-spec", help="schema + rule checks against the data")
    v.add_argument("spec")
    v.add_argument("--draft", action="store_true", help="do not require spec approval")
    v.set_defaults(fn=cmd_validate)
    r = sub.add_parser("run", help="run an approved spec and write outputs")
    r.add_argument("spec")
    r.add_argument("--out", required=True)
    r.add_argument("--profile")
    r.add_argument("--timestamp", help="ISO time recorded in the manifest and workbook")
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("schema", help="print the tabulation spec JSON Schema")
    s.set_defaults(fn=cmd_schema)
    a = p.parse_args(argv)
    try:
        return int(a.fn(a))
    except (DataLoadError, ProfileError, RuleEngineError, FileNotFoundError, ValidationError) as e:
        _print({"status": "error", "error": str(e)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
