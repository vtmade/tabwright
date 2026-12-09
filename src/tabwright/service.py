"""The engine's public operations. The CLI and the MCP server are thin wrappers over these
functions, so both return the same JSON for the same inputs (parity tested in
test_service.py).

Every function returns (exit_code, payload): 0 ok, 1 findings block, 2 input error. Payloads hold
aggregates, metadata, findings and file paths; never respondent-level rows (QA-PRIV-001)."""

from __future__ import annotations

import csv
import datetime as dt
import functools
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from tabwright import __version__
from tabwright.approval import approve_dict, content_hash
from tabwright.excel.profile import ProfileError, load_profile
from tabwright.excel.render import render_workbook, table_sheet_names
from tabwright.io.readers import DataLoadError, load
from tabwright.pipeline import RunBlocked, RunOutput, load_data, load_spec, run
from tabwright.profile.core import profile_dataset
from tabwright.qa import check_outputs
from tabwright.rules.engine import RuleEngine, RuleEngineError, load_rule_profile
from tabwright.rules.findings import Finding, Severity, blocking
from tabwright.spec.models import TabSpec

Result = tuple[int, dict[str, Any]]


class OutputLocationError(ValueError):
    pass


def workdir() -> Path | None:
    """The project folder outputs must stay in (QA-PRIV-002), when the plugin sets one."""
    w = os.environ.get("TABWRIGHT_WORKDIR", "")
    if not w or "${" in w:  # unset, or a placeholder the host did not substitute
        return None
    return Path(w).expanduser().resolve()


def output_path(path: str | Path) -> Path:
    p = Path(path).expanduser()
    root = workdir()
    if root is not None:
        p = (root / p).resolve() if not p.is_absolute() else p.resolve()
        if p != root and root not in p.parents:
            raise OutputLocationError(
                f"outputs must be written inside the project folder {root} (QA-PRIV-002)"
            )
    return p


INPUT_ERRORS = (
    OutputLocationError,
    DataLoadError,
    ProfileError,
    RuleEngineError,
    FileNotFoundError,
    ValidationError,
    json.JSONDecodeError,
)
MAX_FINDINGS_IN_REPLY = 60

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
]  # same columns as the extract-crosstabs / flatten-crosstab skills


def write_json(path: str | Path, obj: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _findings(fs: list[Finding]) -> dict[str, Any]:
    order = list(Severity)
    ranked = sorted(fs, key=lambda f: order.index(f.severity))
    counts: dict[str, int] = {}
    for f in fs:
        counts[f.severity.value] = counts.get(f.severity.value, 0) + 1
    return {
        "findings_by_severity": counts,
        "findings": [f.model_dump(mode="json") for f in ranked[:MAX_FINDINGS_IN_REPLY]],
        "findings_truncated": max(0, len(fs) - MAX_FINDINGS_IN_REPLY),
    }


def guarded[**P](fn: Callable[P, Result]) -> Callable[P, Result]:
    """Turn input errors into a status payload with exit code 2."""

    @functools.wraps(fn)
    def wrapper(*a: P.args, **k: P.kwargs) -> Result:
        try:
            return fn(*a, **k)
        except INPUT_ERRORS as e:
            return 2, {"status": "error", "error": str(e)[:2000]}

    return wrapper


@guarded
def inspect_data(
    data: str,
    codebook: str | None = None,
    id_variable: str | None = None,
    weights: list[str] | None = None,
    out: str | None = None,
) -> Result:
    """Profile a data file. With `out`, the full profile is written there and a summary returned."""
    ds = load(data, codebook=codebook)
    prof = profile_dataset(ds, id_variable=id_variable, weight_variables=weights or [])
    full = {"metadata": ds.meta.model_dump(mode="json"), "profile": prof.model_dump(mode="json")}
    code = 1 if blocking(prof.findings) else 0
    if out is None:
        return code, full
    out = str(output_path(out))
    write_json(out, full)
    variables = [
        {
            "name": v.name,
            "label": v.label[:120],
            "measure": v.measure.value,
            "n_labels": len(v.value_labels),
            "missing_codes": [str(x) for x in v.missing_values][:6],
        }
        for v in ds.meta.variables
    ]
    return code, {
        "status": "blocked" if code else "ok",
        "profile_file": str(Path(out).resolve()),
        "data_sha256": ds.meta.sha256,
        "n_rows": ds.meta.n_rows,
        "n_variables": ds.meta.n_cols,
        "mr_sets": [m.name for m in ds.meta.mr_sets],
        "variables": variables[:400],
        "variables_truncated": max(0, len(variables) - 400),
        "pii_suspect_columns": [p.name for p in prof.variables if p.pii_suspect],
        **_findings(list(prof.findings)),
    }


@guarded
def validate_spec(spec_path: str, draft: bool = False) -> Result:
    """Schema + rule-engine checks of a spec against its data. `draft` skips the approval check."""
    path = Path(spec_path)
    try:
        spec = load_spec(path)
    except ValidationError as e:
        errs = [
            {"loc": ".".join(str(x) for x in er["loc"]), "msg": er["msg"][:300]}
            for er in e.errors()[:50]
        ]
        return 1, {"status": "invalid", "stage": "schema", "errors": errs}
    ds = load_data(spec, path.parent)
    ev = RuleEngine(profile=load_rule_profile(spec.rule_profile)).evaluate(
        spec, ds, for_run=not draft
    )
    stop = blocking(ev.findings)
    return (1 if stop else 0), {
        "status": "invalid" if stop else "valid",
        "stage": "rules",
        "spec_sha256": content_hash(spec),
        "approved": spec.spec_approval is not None
        and spec.spec_approval.spec_sha256 == content_hash(spec),
        **_findings(ev.findings),
    }


@guarded
def approve_spec(
    spec_path: str,
    approved_by: str,
    date: str | None = None,
    drafted_by: Literal["human", "llm", "llm_reviewed_by_human"] = "llm_reviewed_by_human",
    reference: str = "",
) -> Result:
    """Record a person's approval in the spec file, bound to its content and to the data file.

    Call only after the named person has reviewed the spec and said they approve it."""
    path = Path(spec_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    spec = TabSpec.model_validate({k: v for k, v in raw.items() if k != "spec_approval"})
    ds = load_data(spec, path.parent)
    raw.setdefault("data", {})["sha256"] = ds.meta.sha256
    day = date or dt.date.today().isoformat()
    raw = approve_dict(raw, approved_by, day, drafted_by=drafted_by, reference=reference)
    path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0, {
        "status": "approved",
        "spec": str(path.resolve()),
        "approved_by": approved_by,
        "date": day,
        "spec_sha256": raw["spec_approval"]["spec_sha256"],
        "data_sha256": ds.meta.sha256,
    }


@guarded
def run_spec(
    spec_path: str, out_dir: str, profile: str | None = None, timestamp: str | None = None
) -> Result:
    """Run an approved spec and write the workbook, results, manifest, findings and flat CSV."""
    path = Path(spec_path)
    spec = load_spec(path)
    ds = load_data(spec, path.parent)
    try:
        out = run(spec, ds, run_timestamp=timestamp or "")
    except RunBlocked as e:
        return 1, {"status": "blocked", **_findings(e.findings)}
    prof = load_profile(profile or spec.reporting_profile)
    od = output_path(out_dir)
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
    write_json(od / "workbook.json", {"file": xlsx.name, "sheets": table_sheet_names(out, prof)})
    summary = _findings(out.findings)
    summary.pop("findings")
    return 0, {
        "status": "ok",
        "run_id": out.manifest["run_id"],
        "tables": len(out.results),
        "tables_not_produced": [r.table_id for r in out.results if r.status != "ok"],
        **summary,
        "outputs": {
            "excel": str(xlsx.resolve()),
            "results": str((od / "results.json").resolve()),
            "manifest": str((od / "manifest.json").resolve()),
            "findings": str((od / "findings.json").resolve()),
            "flat": str((od / "flat.csv").resolve()),
        },
    }


@guarded
def qa_outputs(out_dir: str) -> Result:
    """Re-check a finished run: workbook numbers vs results, no formulas, raw data unchanged."""
    rep = check_outputs(out_dir)
    return (0 if rep["status"] == "pass" else 1), rep


def spec_schema() -> Result:
    return 0, TabSpec.model_json_schema()


def version() -> Result:
    return 0, {"tabwright": __version__}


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
