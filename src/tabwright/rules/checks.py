"""Deterministic pre-run checks of a spec against the data. Registered by name so rulebook rules
(automation.check) can point at them. Each check returns Findings; it never raises for data issues.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from tabwright.expr import ExpressionError, parse, referenced_vars, to_mask
from tabwright.io.readers import Dataset
from tabwright.profile.core import _check_ids, _profile_weight
from tabwright.rules.findings import Finding, Severity
from tabwright.spec.models import TableKind, TabSpec


@dataclass(frozen=True)
class CheckContext:
    spec: TabSpec
    ds: Dataset
    for_run: bool = True  # False when only validating a draft


CheckFn = Callable[[CheckContext], list[Finding]]
REGISTRY: dict[str, tuple[str, CheckFn]] = {}


def check(name: str, rule_id: str) -> Callable[[CheckFn], CheckFn]:
    def deco(fn: CheckFn) -> CheckFn:
        if name in REGISTRY:
            raise ValueError(f"duplicate check {name}")
        REGISTRY[name] = (rule_id, fn)
        return fn

    return deco


def _all_columns(c: CheckContext) -> set[str]:
    return set(c.ds.df.columns) | {d.name for d in c.spec.derived}


def _f(rule: str, sev: Severity, msg: str, target: str = "", **details: object) -> Finding:
    return Finding(rule_id=rule, severity=sev, message=msg, target=target, details=dict(details))


@check("questionnaire_data_mapping", "QST-MAP-001")
def spec_variables_exist(c: CheckContext) -> list[Finding]:
    """Every variable named anywhere in the spec exists in the data or is derived earlier."""
    out: list[Finding] = []
    cols = set(c.ds.df.columns)
    exprs: list[tuple[str, object]] = []
    for d in c.spec.derived:  # derived vars may use earlier derived vars only
        try:
            used = referenced_vars(parse(d.expr))
        except ExpressionError as e:
            out.append(_f("DATA-EXPR-001", Severity.BLOCKER, str(e), f"derived.{d.name}"))
            continue
        missing = used - cols
        if missing:
            out.append(
                _f(
                    "QST-MAP-001",
                    Severity.BLOCKER,
                    f"Derived variable {d.name} uses unknown variable(s) {sorted(missing)}",
                    f"derived.{d.name}",
                )
            )
        cols.add(d.name)
    if c.spec.universe.filter is not None:
        exprs.append(("universe", c.spec.universe.filter))
    for g in c.spec.banner.groups:
        for col in g.columns:
            exprs.append((f"banner.{col.id}", col.filter))
    for t in c.spec.tables:
        if t.base.filter is not None:
            exprs.append((f"{t.id}.base", t.base.filter))
        for i, s in enumerate(t.stages):
            exprs.append((f"{t.id}.stage{i + 1}", s.filter))
        named = [v for v in [t.variable, *t.variables] if v]
        for v in named:
            if v not in cols:
                out.append(
                    _f("QST-MAP-001", Severity.BLOCKER, f"Table {t.id}: unknown variable {v}", t.id)
                )
    for target, expr in exprs:
        try:
            missing = referenced_vars(parse(expr)) - cols
        except ExpressionError as err:
            out.append(_f("DATA-EXPR-001", Severity.BLOCKER, str(err), target))
            continue
        if missing:
            out.append(
                _f(
                    "QST-MAP-001",
                    Severity.BLOCKER,
                    f"{target}: unknown variable(s) {sorted(missing)}",
                    target,
                )
            )
    for ms in c.spec.mr_sets:
        miss = [v for v in ms.variables if v not in cols]
        if miss:
            out.append(
                _f("QST-MAP-001", Severity.BLOCKER, f"MR set {ms.name}: unknown {miss}", ms.name)
            )
    return out


@check("respondent_id_unique", "DATA-ID-001")
def id_variable_valid(c: CheckContext) -> list[Finding]:
    return _check_ids(c.ds.df, c.spec.data.id_variable)


@check("weight_validity", "DATA-WGT-001")
def weight_variable_valid(c: CheckContext) -> list[Finding]:
    if not c.spec.weighting.variable:
        return []
    _, findings = _profile_weight(c.ds.df, c.spec.weighting.variable)
    return findings


@check("mr_set_members_resolve", "QST-MR-001")
def mr_sets_resolvable(c: CheckContext) -> list[Finding]:
    """MR tables need a known set with at least two members (QST-MR-001)."""
    out: list[Finding] = []
    sets = {m.name: list(m.variables) for m in c.ds.meta.mr_sets}
    sets.update({m.name: m.variables for m in c.spec.mr_sets})
    for t in c.spec.tables:
        if t.kind != TableKind.MULTI:
            continue
        members = sets.get(t.mr_set or "")
        if members is None:
            out.append(
                _f(
                    "QST-MR-001",
                    Severity.BLOCKER,
                    f"{t.id}: MR set {t.mr_set!r} not defined",
                    t.id,
                )
            )
        elif len(members) < 2:
            out.append(
                _f(
                    "QST-MR-001",
                    Severity.ERROR,
                    f"{t.id}: MR set {t.mr_set} has < 2 members",
                    t.id,
                )
            )
    return out


@check("spec_approval_recorded", "CTX-APPR-001")
def spec_approval_recorded(c: CheckContext) -> list[Finding]:
    """A named human approved the spec, against this exact data file when a hash is given."""
    out: list[Finding] = []
    if c.for_run and c.spec.spec_approval is None:
        out.append(
            _f(
                "CTX-APPR-001",
                Severity.BLOCKER,
                "The spec has no named human approver (spec_approval). A person must review and "
                "approve it before the run.",
                "spec_approval",
            )
        )
    want = c.spec.data.sha256
    if want and want != c.ds.meta.sha256:
        out.append(
            _f(
                "CTX-APPR-001",
                Severity.BLOCKER,
                "Data file differs from the one the spec was approved against (SHA-256 mismatch)",
                "data",
                expected=want,
                actual=c.ds.meta.sha256,
            )
        )
    return out


@check("spec_sample_design_declared", "CTX-SAMP-001")
def spec_sample_design_declared(c: CheckContext) -> list[Finding]:
    if c.spec.project.sample_design == "unknown":
        return [
            _f(
                "CTX-SAMP-001",
                Severity.REVIEW,
                "Sample design is 'unknown': significance tests will carry a strong caveat",
                "project.sample_design",
            )
        ]
    return []


@check("census_tests_off", "CTX-SAMP-004")
def census_tests_off(c: CheckContext) -> list[Finding]:
    if c.spec.project.sample_design == "census" and c.spec.significance.enabled:
        return [
            _f(
                "CTX-SAMP-004",
                Severity.WARNING,
                "Census: sampling-error tests are not meaningful; significance switched off",
                "significance",
            )
        ]
    return []


@check("nonprob_test_disclosure_present", "CTX-SAMP-003")
def nonprob_test_disclosure_present(c: CheckContext) -> list[Finding]:
    if c.spec.project.sample_design == "non_probability" and c.spec.significance.enabled:
        return [
            _f(
                "CTX-SAMP-003",
                Severity.INFO,
                "Non-probability sample: tests assume simple random sampling; disclosure added; "
                "no margin of error is reported",
                "significance",
            )
        ]
    return []


@check("overlap_routing", "BAN-OVL-001")
def banner_overlap_declared(c: CheckContext) -> list[Finding]:
    """Warn when a group declared non-overlapping actually shares respondents."""
    out: list[Finding] = []
    for g in c.spec.banner.groups:
        if g.overlapping is not False:
            continue
        try:
            masks = [to_mask(parse(col.filter), c.ds.df).mask for col in g.columns]
        except (ExpressionError, KeyError):
            continue  # reported by spec_variables_exist
        counts = pd.concat([m.astype(int) for m in masks], axis=1).sum(axis=1)
        shared = int((counts > 1).sum())
        if shared:
            out.append(
                _f(
                    "BAN-OVL-001",
                    Severity.WARNING,
                    f"Banner group {g.id} was declared non-overlapping but {shared} respondent(s) "
                    "are in more than one column; overlap-adjusted tests will be used",
                    f"banner.{g.id}",
                    shared=shared,
                )
            )
    return out


def run_checks(spec: TabSpec, ds: Dataset, for_run: bool = True) -> list[Finding]:
    ctx = CheckContext(spec=spec, ds=ds, for_run=for_run)
    out: list[Finding] = []
    for _name, (_rule, fn) in REGISTRY.items():
        out.extend(fn(ctx))
    return out
