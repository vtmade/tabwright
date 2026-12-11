"""Deterministic pre-run checks of a spec against the data. Registered by name so rulebook rules
(automation.check) can point at them. Each check returns Findings; it never raises for data issues.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from tabwright.approval import content_hash
from tabwright.expr import ExpressionError, parse, referenced_vars, to_mask
from tabwright.io.meta import Measure, undeclared_non_substantive
from tabwright.io.readers import Dataset
from tabwright.profile.core import _check_ids, _profile_weight
from tabwright.rules.findings import Finding, Severity
from tabwright.spec.models import Table, TableKind, TabSpec
from tabwright.tab.engine import norm_code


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
    wname = c.spec.weighting.variable
    if wname not in c.ds.df.columns:
        return [
            _f("DATA-WGT-001", Severity.BLOCKER, f"Weight variable {wname!r} not in data", wname)
        ]
    idv = c.spec.data.id_variable
    ids = c.ds.df[idv] if idv in c.ds.df.columns else None  # row numbers only without an ID
    _, findings = _profile_weight(c.ds.df, wname, ids)
    try:
        vm = c.ds.meta.var(wname)
    except KeyError:
        vm = None
    w = pd.to_numeric(c.ds.df[wname], errors="coerce").dropna()
    looks_categorical = (
        vm is not None and (bool(vm.value_labels) or vm.measure == Measure.NOMINAL)
    ) or (len(w) > 20 and w.nunique() <= 3 and bool((w == w.round()).all()))
    if looks_categorical:
        findings.append(
            _f(
                "DATA-WGT-001",
                Severity.WARNING,
                f"Weight variable {wname!r} looks categorical (value labels or only "
                f"{w.nunique()} whole-number values); check that it is really the weight",
                wname,
            )
        )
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
    ap = c.spec.spec_approval
    if ap is not None:
        current = content_hash(c.spec)
        if ap.spec_sha256 is None:
            out.append(
                _f(
                    "CTX-APPR-001",
                    Severity.BLOCKER if c.for_run else Severity.INFO,
                    "The approval is not bound to the spec content (no spec_sha256). Record it "
                    "with `tabwright approve SPEC --by NAME` after a person has reviewed it.",
                    "spec_approval",
                )
            )
        elif ap.spec_sha256 != current:
            out.append(
                _f(
                    "CTX-APPR-001",
                    Severity.BLOCKER if c.for_run else Severity.WARNING,
                    "The spec changed after it was approved; it needs a new approval.",
                    "spec_approval",
                    approved=ap.spec_sha256,
                    current=current,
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


# --------------------------------------------------------------------------- codes & text


def _codeframe(c: CheckContext, var: str) -> set[object] | None:
    """Labelled + declared-missing codes of a nominal variable; None if not checkable."""
    try:
        vm = c.ds.meta.var(var)
    except KeyError:
        return None
    if not vm.value_labels or vm.measure in (Measure.ORDINAL, Measure.SCALE):
        return None  # scales may be labelled only at their ends; checked at run time
    return {norm_code(k) for k in vm.value_labels} | {norm_code(k) for k in vm.missing_values}


def _literal_codes(node: object, out: list[tuple[str, object]]) -> None:
    """Collect (variable, code) pairs from eq/ne/in nodes of a raw JSON expression."""
    if isinstance(node, dict):
        op, args = node.get("op"), node.get("args") or []
        if op in ("eq", "ne", "in") and len(args) == 2 and isinstance(args[0], dict):
            var = args[0].get("var")
            lits = args[1] if isinstance(args[1], list) else [args[1]]
            if isinstance(var, str):
                out.extend((var, x) for x in lits if not isinstance(x, dict))
        for a in args:
            _literal_codes(a, out)
        for v in node.values():
            if isinstance(v, list):
                for x in v:
                    _literal_codes(x, out)


def _table_codes(t: Table) -> list[tuple[str, object, str]]:
    if t.kind != TableKind.SINGLE or not t.variable:
        return []
    out: list[tuple[str, object, str]] = [
        (t.variable, x, "row") for r in (t.rows or []) for x in r.codes
    ]
    out += [(t.variable, x, "net") for n in t.nets for x in (n.codes or [])]
    out += [(t.variable, x, "box") for x in [*(t.top_box or []), *(t.bottom_box or [])]]
    return out


@check("codes_in_codeframe", "QST-MAP-002")
def codes_in_codeframe(c: CheckContext) -> list[Finding]:
    """Codes named in filters, rows, nets and boxes must exist in the variable's codeframe."""
    out: list[Finding] = []
    sources: list[tuple[str, object]] = []
    for g in c.spec.banner.groups:
        for col in g.columns:
            sources.append((f"banner.{col.id}", col.filter))
    if c.spec.universe.filter is not None:
        sources.append(("universe", c.spec.universe.filter))
    for t in c.spec.tables:
        if t.base.filter is not None:
            sources.append((f"{t.id}.base", t.base.filter))
    seen: set[tuple[str, str, str]] = set()
    pairs: list[tuple[str, str, object]] = []
    for target, e in sources:
        found: list[tuple[str, object]] = []
        _literal_codes(e, found)
        pairs += [(target, v, x) for v, x in found]
    for t in c.spec.tables:
        pairs += [(f"{t.id}.{kind}", v, x) for v, x, kind in _table_codes(t)]
    for target, var, code in pairs:
        frame = _codeframe(c, var)
        if frame is None or norm_code(code) in frame:
            continue
        key = (target, var, str(code))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            _f(
                "QST-MAP-002",
                Severity.ERROR,
                f"{target}: code {code!r} is not in the codeframe of {var}",
                target,
                variable=var,
                code=str(code),
            )
        )
    return out


@check("nps_codes_valid", "MOD-NPS-002")
def nps_codes_valid(c: CheckContext) -> list[Finding]:
    out: list[Finding] = []
    for t in c.spec.tables:
        if t.kind != TableKind.NPS or not t.variable:
            continue
        try:
            vm = c.ds.meta.var(t.variable)
        except KeyError:
            continue
        subst = {norm_code(k) for k in vm.value_labels if not vm.is_declared_missing(norm_code(k))}
        nums = {x for x in subst if isinstance(x, float)}
        problem = ""
        if subst and (nums != subst or not nums <= {float(i) for i in range(11)}):
            problem = f"labelled codes {sorted(subst, key=str)[:12]} are not within 0-10"
        elif subst and (0.0 not in nums or 10.0 not in nums):
            problem = f"labelled codes run {min(nums):g}-{max(nums):g}, not 0-10"
        if problem:
            out.append(
                _f(
                    "MOD-NPS-002",
                    Severity.BLOCKER,
                    f"{t.id}: NPS needs a 0-10 scale; {t.variable} {problem}. Recode it first.",
                    t.id,
                )
            )
        if t.base.definition.value != "valid":
            out.append(
                _f(
                    "MOD-NPS-002",
                    Severity.INFO,
                    f"{t.id}: NPS is always computed on valid 0-10 answers; declared-missing codes "
                    "are left out whatever the table base says",
                    t.id,
                )
            )
    return out


def _spec_texts(spec: TabSpec) -> list[tuple[str, str]]:
    p = spec.project
    out = [("project.title", p.title), ("project.notes", p.notes),
           ("project.sample_source", p.sample_source), ("weighting.description",
           spec.weighting.description)]  # fmt: skip
    out += [(f"assumptions[{i}]", a) for i, a in enumerate(spec.assumptions)]
    for t in spec.tables:
        out += [(f"{t.id}.title", t.title), (f"{t.id}.question_text", t.question_text or "")]
        out += [(f"{t.id}.notes[{i}]", n) for i, n in enumerate(t.notes)]
    return [(k, v) for k, v in out if v]


REPRESENTATIVE = re.compile(r"\b(nationally\s+)?representative\b|\bnat\s?rep\b", re.IGNORECASE)
MOE = re.compile(
    r"margin\s+of\s+(sampling\s+)?error|\bMoE\b|(±|\+/-)\s*\d+(\.\d+)?\s*(%|points|pts)",
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(no|not|never|without|cannot)\b|n't\b", re.I)


def claims_moe(text: str) -> bool:
    """True when the text states a margin of error. A denial in the same clause ('no margin of
    error is reported', 'a MoE can't be given') is allowed; any clause giving a figure counts."""
    for m in MOE.finditer(text):
        if m.group(0).lstrip().startswith(("±", "+/-")):
            return True
        before = re.split(r"[.;:]", text[: m.start()])[-1]
        after = re.split(r"[.;:]", text[m.end() :])[0]
        if re.search(r"\d", after) or not (NEGATION.search(before) or NEGATION.search(after)):
            return True
    return False


@check("representative_label_requires_parameters", "CTX-SAMP-006")
def representative_label_requires_parameters(c: CheckContext) -> list[Finding]:
    w, p = c.spec.weighting, c.spec.project
    has_params = bool(p.quotas.strip()) or bool(w.targets.strip() and w.targets_source.strip())
    if has_params:
        return []
    return [
        _f(
            "CTX-SAMP-006",
            Severity.ERROR,
            f"{where}: 'representative' needs disclosed quota parameters (project.quotas) or "
            "weighting targets and their source (weighting.targets, weighting.targets_source)",
            where,
        )
        for where, text in _spec_texts(c.spec)
        if REPRESENTATIVE.search(text)
    ]


@check("no_moe_wording_nonprob", "CTX-SAMP-002")
def no_moe_wording_nonprob(c: CheckContext) -> list[Finding]:
    if c.spec.project.sample_design == "probability":
        return []
    return [
        _f(
            "CTX-SAMP-002",
            Severity.ERROR,
            f"{where}: margin-of-error wording is not allowed for a "
            f"{c.spec.project.sample_design.replace('_', '-')} sample (AAPOR)",
            where,
        )
        for where, text in _spec_texts(c.spec)
        if claims_moe(text)
    ]


@check("overlap_mode_disclosed", "STAT-OVL-002")
def overlap_mode_disclosed(c: CheckContext) -> list[Finding]:
    mode = c.spec.significance.overlap
    if mode == "dependent" or not c.spec.significance.enabled:
        return []
    msg = {
        "independent": "overlapping columns are tested as if independent; tests are conservative "
        "or anti-conservative depending on the overlap. Disclosed in the footnotes.",
        "exclude": "respondents in both columns are dropped from each pairwise test. Disclosed "
        "in the footnotes.",
    }[mode]
    return [_f("STAT-OVL-002", Severity.WARNING, f"Overlap mode '{mode}': {msg}", "significance")]


# --------------------------------------------------------------------------- routing & scales


def _rid(c: CheckContext, mask: pd.Series) -> list[object]:
    idv = c.spec.data.id_variable
    ids = c.ds.df[idv] if idv in c.ds.df.columns else pd.Series(c.ds.df.index + 1, c.ds.df.index)
    return [x.item() if hasattr(x, "item") else x for x in ids[mask].head(50)]


def _answered(s: pd.Series) -> pd.Series:
    return s.notna() & ~(s.astype(str).str.strip() == "")


@check("routing_consistency", "QST-ROUTE-001")
def routing_consistency(c: CheckContext) -> list[Finding]:
    """Declared routing vs data, and table filters that mostly select non-answerers."""
    out: list[Finding] = []
    for r in c.spec.routing:
        try:
            asked = to_mask(parse(r.asked_if), c.ds.df).mask
        except (ExpressionError, KeyError) as e:
            out.append(
                _f("QST-ROUTE-001", Severity.ERROR, f"routing {r.variables}: {e}", "routing")
            )
            continue
        for v in r.variables:
            if v not in c.ds.df.columns:
                continue  # reported by questionnaire_data_mapping
            ans = _answered(c.ds.df[v])
            outside = ans & ~asked
            missing = asked & ~ans
            if bool(outside.any()):
                out.append(
                    _f(
                        "QST-ROUTE-001",
                        Severity.ERROR,
                        f"{v}: {int(outside.sum())} respondent(s) answered although not routed to "
                        "it; not blanked: fix the data or the routing",
                        v,
                        count=int(outside.sum()),
                        ids=_rid(c, outside),
                    )
                )
            if bool(missing.any()):
                out.append(
                    _f(
                        "QST-ROUTE-001",
                        Severity.WARNING,
                        f"{v}: {int(missing.sum())} respondent(s) routed to it gave no answer",
                        v,
                        count=int(missing.sum()),
                        ids=_rid(c, missing),
                    )
                )
    for t in c.spec.tables:
        if t.base.filter is None or t.kind not in (TableKind.SINGLE, TableKind.NUMERIC,
                                                   TableKind.NPS) or not t.variable:  # fmt: skip
            continue
        if t.variable not in c.ds.df.columns:
            continue
        try:
            f = to_mask(parse(t.base.filter), c.ds.df).mask
        except (ExpressionError, KeyError):
            continue
        n = int(f.sum())
        if n == 0:
            continue
        share = float((_answered(c.ds.df[t.variable]) & f).sum()) / n
        if share < 0.5:
            out.append(
                _f(
                    "QST-ROUTE-001",
                    Severity.WARNING,
                    f"{t.id}: only {share:.0%} of the {n} respondents selected by the base filter "
                    f"answered {t.variable}; the filter may be the opposite of its routing",
                    t.id,
                    share=share,
                )
            )
    return out


@check("scale_declarations_complete", "QST-SCALE-001")
def scale_declarations_complete(c: CheckContext) -> list[Finding]:
    """Means and box scores need every non-substantive scale code declared or excluded."""
    out: list[Finding] = []
    for t in c.spec.tables:
        scored = bool(t.statistics or t.top_box or t.bottom_box) or t.kind == TableKind.NUMERIC
        if not scored or not t.variable:
            continue
        try:
            vm = c.ds.meta.var(t.variable)
        except KeyError:
            continue
        if vm.measure not in (Measure.ORDINAL, Measure.SCALE):
            continue
        excluded = {norm_code(x) for x in [*t.exclude_codes, *(t.stats_exclude_codes or [])]}
        bad = [x for x in undeclared_non_substantive(vm) if x not in excluded]
        if bad:
            out.append(
                _f(
                    "QST-SCALE-001",
                    Severity.BLOCKER,
                    f"{t.id}: {t.variable} has code(s) {bad} labelled like 'Don't know' that are "
                    "not declared missing; a mean or box score would include them. Declare them "
                    "missing in the codebook or list them in stats_exclude_codes.",
                    t.id,
                    codes=[str(x) for x in bad],
                )
            )
    return out


# --------------------------------------------------------------------------- structure checks


def _label_map(c: CheckContext, var: str) -> dict[object, str] | None:
    try:
        vm = c.ds.meta.var(var)
    except KeyError:
        return None
    return {norm_code(k): str(v).strip().lower() for k, v in vm.value_labels.items()}


@check("grid_codeframe_consistent", "QST-GRID-001")
def grid_codeframe_consistent(c: CheckContext) -> list[Finding]:
    """Grid items must share one codeframe (same codes, same labels, same direction)."""
    out: list[Finding] = []
    for t in c.spec.tables:
        if t.kind != TableKind.GRID or len(t.variables) < 2:
            continue
        maps = {v: _label_map(c, v) for v in t.variables}
        known = {v: m for v, m in maps.items() if m is not None}
        if not known:
            continue
        ref_var, ref = next(iter(known.items()))
        differ = [v for v, m in known.items() if m != ref]
        if differ:
            out.append(
                _f(
                    "QST-GRID-001",
                    Severity.ERROR,
                    f"{t.id}: grid items {differ} do not share the codeframe of {ref_var}; "
                    "a common top box would mean different things per row",
                    t.id,
                    items=differ,
                )
            )
    return out


@check("mr_category_homogeneity", "QST-MR-002")
def mr_category_homogeneity(c: CheckContext) -> list[Finding]:
    """Slots of a category-layout MR set must share one label map."""
    out: list[Finding] = []
    sets: list[tuple[str, list[str]]] = [
        (m.name, list(m.variables)) for m in c.spec.mr_sets if m.kind == "category"
    ]
    sets += [(m.name, list(m.variables)) for m in c.ds.meta.mr_sets if m.kind == "category"]
    seen: set[str] = set()
    for name, members in sets:
        if name in seen:
            continue
        seen.add(name)
        maps = {v: m for v in members if (m := _label_map(c, v))}
        if len({tuple(sorted(m.items(), key=str)) for m in maps.values()}) > 1:
            out.append(
                _f(
                    "QST-MR-002",
                    Severity.ERROR,
                    f"MR set {name}: slots carry different value labels; codes would be merged "
                    "across different meanings",
                    name,
                )
            )
    return out


@check("codebook_present", "DATA-CB-001")
def codebook_present(c: CheckContext) -> list[Finding]:
    m = c.ds.meta
    if m.source_format in ("csv", "xlsx") and m.codebook_path is None:
        return [
            _f(
                "DATA-CB-001",
                Severity.BLOCKER,
                "CSV and Excel data carry no labels or missing-value codes: give a codebook "
                "(data.codebook) before tabulating",
                "data.codebook",
            )
        ]
    return []


def _shared(a: pd.Series, b: pd.Series) -> float:
    small = min(int(a.sum()), int(b.sum()))
    return 0.0 if small == 0 else int((a & b).sum()) / small


def _independent_overlaps(c: CheckContext) -> list[tuple[str, str, str, float]]:
    """(group, col a, col b, share) for column pairs that share respondents while the spec asks
    for overlap 'independent'."""
    sig = c.spec.significance
    if not sig.enabled or sig.overlap != "independent":
        return []
    out = []
    for g in c.spec.banner.groups:
        try:
            masks = [(col.id, to_mask(parse(col.filter), c.ds.df).mask) for col in g.columns]
        except (ExpressionError, KeyError):
            continue
        for i, (ia, ma) in enumerate(masks):
            for ib, mb in masks[i + 1 :]:
                share = _shared(ma, mb)
                if share > 0:
                    out.append((g.id, ia, ib, share))
    return out


def _overlap_finding(rule: str, g: str, a: str, b: str, share: float) -> Finding:
    return _f(
        rule,
        Severity.BLOCKER,
        f"banner {g}: columns {a} and {b} share {share:.0%} of their respondents; overlap "
        "'independent' would test paired data as independent samples. Use overlap 'dependent'.",
        f"banner.{g}",
        share=share,
    )


@check("paired_test_not_independent", "STAT-PAIR-001")
def paired_test_not_independent(c: CheckContext) -> list[Finding]:
    """Columns holding mostly the same respondents are paired data, never independent."""
    if c.spec.project.methodology == "concept_test":
        return []  # concept_dependent_tests applies the stricter rule
    return [_overlap_finding("STAT-PAIR-001", *x) for x in _independent_overlaps(c) if x[3] >= 0.5]


@check("concept_dependent_tests", "MOD-CON-003")
def concept_dependent_tests(c: CheckContext) -> list[Finding]:
    """Concept tests: any within-respondent comparison is dependent."""
    if c.spec.project.methodology != "concept_test":
        return []
    return [_overlap_finding("MOD-CON-003", *x) for x in _independent_overlaps(c)]


def run_checks(spec: TabSpec, ds: Dataset, for_run: bool = True) -> list[Finding]:
    ctx = CheckContext(spec=spec, ds=ds, for_run=for_run)
    out: list[Finding] = []
    for _name, (_rule, fn) in REGISTRY.items():
        out.extend(fn(ctx))
    return out
