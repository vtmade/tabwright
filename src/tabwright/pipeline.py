"""End-to-end run: spec + data -> validated TableResults + audit manifest. No LLM involved."""

from __future__ import annotations

import hashlib
import json
import platform
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any

from tabwright import __version__
from tabwright.approval import content_hash
from tabwright.expr import parse, referenced_vars
from tabwright.io.readers import Dataset, load
from tabwright.paths import rulebook_sha256
from tabwright.rules.engine import RuleEngine, load_rule_profile
from tabwright.rules.findings import Finding, Severity, blocking
from tabwright.spec.models import Table, TableKind, TabSpec
from tabwright.tab.engine import Context, TabulationError, prepare, tabulate
from tabwright.tab.results import Row, TableResult
from tabwright.tab.sig import apply_significance
from tabwright.tab.statsrows import add_statistics

PACKAGES = ["pandas", "numpy", "scipy", "pyreadstat", "pydantic", "xlsxwriter"]


class RunBlocked(RuntimeError):
    def __init__(self, findings: list[Finding]):
        self.findings = findings
        msgs = "; ".join(f"[{f.rule_id}] {f.message}" for f in findings[:5])
        super().__init__(f"Run blocked by {len(findings)} finding(s): {msgs}")


@dataclass
class RunOutput:
    spec: TabSpec
    results: list[TableResult]
    findings: list[Finding]
    manifest: dict[str, Any]
    transform_log: list[dict[str, Any]] = field(default_factory=list)

    def results_json(self) -> str:
        """Deterministic JSON of all results (no timestamps), for diffing and QA."""
        payload = [r.model_dump(mode="json") for r in self.results]
        return json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=1, allow_nan=False)


def spec_hash(spec: TabSpec) -> str:
    raw = json.dumps(spec.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def load_spec(path: str | Path) -> TabSpec:
    return TabSpec.model_validate_json(Path(path).read_text(encoding="utf-8"))


def load_data(spec: TabSpec, base_dir: Path) -> Dataset:
    data = Path(spec.data.path)
    if not data.is_absolute():
        data = base_dir / data
    cb = None
    if spec.data.codebook:
        cb = Path(spec.data.codebook)
        if not cb.is_absolute():
            cb = base_dir / cb
    return load(data, codebook=cb)


def run(
    spec: TabSpec,
    ds: Dataset,
    *,
    require_approval: bool = True,
    run_timestamp: str = "",
) -> RunOutput:
    engine = RuleEngine(profile=load_rule_profile(spec.rule_profile))
    ev = engine.evaluate(spec, ds, for_run=require_approval)
    findings = list(ev.findings)
    findings.extend(
        Finding(rule_id="DATA-INSP-001", severity=Severity.WARNING, message=w, target="data")
        for w in ds.meta.warnings
    )
    stop = blocking(findings)
    if stop:
        raise RunBlocked(stop)

    sig = spec.significance
    if spec.project.sample_design == "census" and sig.enabled:
        sig = sig.model_copy(update={"enabled": False})

    ctx = prepare(ds, spec)
    results: list[TableResult] = []
    for table in spec.tables:
        try:
            r = tabulate(ctx, table)
        except TabulationError as e:
            f = Finding(
                rule_id="QST-MAP-001", severity=Severity.ERROR, message=str(e), target=table.id
            )
            findings.append(f)
            results.append(_blocked(table, str(e), f))
            continue
        r = add_statistics(ctx, table, r)
        if table.significance:
            r = apply_significance(ctx, sig, r, circular=circular_rule(spec, table, ctx))
        if spec.project.sample_design == "non_probability" and sig.enabled and table.significance:
            r = r.model_copy(
                update={
                    "notes": [
                        *r.notes,
                        "Sample is non-probability: tests assume simple random sampling and are "
                        "indicative only.",
                    ]
                }
            )
        findings.extend(r.findings)
        results.append(r)
    findings = ctx.findings + findings

    manifest = {
        "tabwright_version": __version__,
        "spec_version": spec.spec_version,
        "spec_sha256": spec_hash(spec),  # whole file, approval block included
        "spec_content_sha256": content_hash(spec),  # what the approval is bound to
        "data_path": ds.meta.source_path,
        "data_sha256": ds.meta.sha256,
        "codebook_sha256": ds.meta.codebook_sha256,
        "run_id": hashlib.sha256((spec_hash(spec) + ds.meta.sha256).encode()).hexdigest()[:12],
        "run_timestamp": run_timestamp,
        "python": platform.python_version(),
        "packages": {p: _ver(p) for p in PACKAGES},
        "significance": sig.model_dump(mode="json"),
        "sample_design": spec.project.sample_design,
        "approval": spec.spec_approval.model_dump(mode="json") if spec.spec_approval else None,
        "rulebook_sha256": rulebook_sha256(),
        "rule_profile": ev.profile,
        "checks_run": ev.checks_run,
        "rules_disabled": ev.rules_disabled,
        "overrides_applied": ev.overrides_applied,
        "overrides_refused": ev.overrides_refused,
        "assumptions": spec.assumptions,
        "n_tables": len(results),
        "findings_by_severity": _count(findings),
    }
    return RunOutput(
        spec=spec,
        results=results,
        findings=findings,
        manifest=manifest,
        transform_log=ctx.transform_log,
    )


def table_variables(table: Table, ctx: Context) -> set[str]:
    out = {v for v in [table.variable, *table.variables] if v}
    if table.mr_set:
        ms = ctx.mr_sets.get(table.mr_set)
        if ms is not None:
            out |= set(ms.variables)
    for st in table.stages:
        out |= referenced_vars(parse(st.filter))
    return out


def circular_rule(
    spec: TabSpec, table: Table, ctx: Context
) -> Callable[[Row, str, str], str | None]:
    """A pair is circular when either column is defined by a variable the row itself measures
    (e.g. 'Brand X buyers' on the 'bought Brand X' row is 100% by construction). Such pairs are
    not tested; other pairs in the same group still are (TAB/STAT practice; AUDIT tautology).
    """
    col_vars = {
        col.id: referenced_vars(parse(col.filter)) for g in spec.banner.groups for col in g.columns
    }
    tvars = table_variables(table, ctx)

    def row_vars(row: Row) -> set[str]:
        if table.kind == TableKind.MULTI:
            return {c for c in row.codes if isinstance(c, str)} or tvars
        return tvars

    def check(row: Row, a: str, b: str) -> str | None:
        rv = row_vars(row)
        shared = sorted((col_vars.get(a, set()) | col_vars.get(b, set())) & rv)
        if shared:
            return f"column defined by the row's own variable(s) {', '.join(shared)}"
        return None

    return check


def _blocked(table: Any, msg: str, f: Finding) -> TableResult:
    return TableResult(
        table_id=table.id,
        title=table.title,
        question_text=table.question_text,
        kind=table.kind.value,
        base_definition=table.base.definition.value,
        base_label=table.base.label,
        weighted=False,
        columns=[],
        bases={},
        rows=[],
        notes=[msg],
        findings=[f],
        status="blocked",
    )


def _ver(p: str) -> str:
    try:
        return metadata.version(p)
    except metadata.PackageNotFoundError:
        return "missing"


def _count(fs: list[Finding]) -> dict[str, int]:
    out: dict[str, int] = {}
    for f in fs:
        out[f.severity.value] = out.get(f.severity.value, 0) + 1
    return out
