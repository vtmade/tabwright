"""Dataset profiling: a factual inventory the LLM reads instead of the raw rows.

Rule IDs: DATA-ID-001 (respondent ID unique and complete), DATA-CODE-001 (values outside the
codeframe), DATA-WGT-001 (weight validity), DATA-WGT-002 (weight diagnostics), DATA-TYPE-001.
"""

from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from tabwright.io.meta import (
    DatasetMeta,
    Measure,
    StorageType,
    VariableMeta,
    undeclared_non_substantive,
)
from tabwright.io.readers import Dataset
from tabwright.rules.findings import Finding, Severity
from tabwright.stats.basic import kish_effective_n
from tabwright.tab.engine import in_codeframe

MAX_LISTED = 20


class VariableProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    label: str
    storage: str
    measure: str
    n_valid: int  # non-blank, including declared-missing codes
    n_blank: int  # system missing / empty
    n_declared_missing: int
    n_distinct: int
    has_value_labels: bool
    undeclared_codes: list[float | str] = Field(default_factory=list)  # values with no label
    unused_labels: list[float | str] = Field(default_factory=list)  # labels never observed
    pii_suspect: str = ""  # reason, if values are withheld from the model (QA-PRIV-001)
    min: float | None = None
    max: float | None = None
    mean: float | None = None
    top_values: list[tuple[float | str, int]] = Field(default_factory=list)


class WeightProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    n: int
    n_zero: int
    n_missing: int
    n_negative: int
    sum: float
    mean: float
    min: float
    max: float
    ratio_max_min: float | None
    effective_n: float
    design_effect: float
    efficiency: float


class DataProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_sha256: str
    n_rows: int
    n_cols: int
    id_variable: str | None
    variables: list[VariableProfile]
    weights: list[WeightProfile] = Field(default_factory=list)
    mr_sets: list[dict[str, object]] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def _scalar(v: object) -> float | str:
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return float(v)
    return str(v)


def _blank(s: pd.Series) -> pd.Series:
    b = s.isna()
    if not pd.api.types.is_numeric_dtype(s):
        b = b | (s.astype("string").str.strip() == "").fillna(False).astype(bool)
    return b


def profile_dataset(
    ds: Dataset,
    id_variable: str | None = None,
    weight_variables: list[str] | None = None,
) -> DataProfile:
    df, meta = ds.df, ds.meta
    findings: list[Finding] = []
    ids = (
        df[id_variable]
        if id_variable is not None and id_variable in df.columns
        else pd.Series(range(1, len(df) + 1), index=df.index)  # row numbers when no ID
    )
    profiles: list[VariableProfile] = []

    for vm in meta.variables:
        s = df[vm.name]
        blank = _blank(s)
        vals = s[~blank]
        declared = vals.map(lambda x, vm=vm: vm.is_declared_missing(_scalar(x))).astype(bool)
        counts = vals.map(_scalar).value_counts()
        undeclared: list[float | str] = []
        unused: list[float | str] = []
        if vm.value_labels:
            labelled = set(vm.value_labels)
            observed = set(counts.index)
            undeclared = sorted(observed - labelled - set(vm.missing_values), key=str)
            unused = sorted(labelled - observed, key=str)
            findings.extend(_codeframe_findings(vm, s, ids))
            if vm.measure == Measure.ORDINAL:
                findings.extend(_scale_dk_findings(vm, s))
        elif vm.storage == StorageType.NUMERIC:
            findings.extend(_sentinel_findings(vm, s, ids))
        pii = _pii_reason(vm, vals, counts)
        num = pd.to_numeric(vals[~declared], errors="coerce") if len(vals) else vals
        is_num = vm.storage == StorageType.NUMERIC and len(num.dropna()) > 0
        profiles.append(
            VariableProfile(
                name=vm.name,
                label=vm.label,
                storage=vm.storage.value,
                measure=vm.measure.value,
                n_valid=int((~blank).sum()),
                n_blank=int(blank.sum()),
                n_declared_missing=int(declared.sum()),
                n_distinct=int(counts.size),
                has_value_labels=bool(vm.value_labels),
                undeclared_codes=undeclared[:MAX_LISTED],
                unused_labels=unused[:MAX_LISTED],
                pii_suspect=pii,
                min=float(num.min()) if is_num and not pii else None,
                max=float(num.max()) if is_num and not pii else None,
                mean=float(num.mean()) if is_num and not pii else None,
                top_values=[] if pii else [(k, int(c)) for k, c in counts.head(10).items()],
            )
        )
        if int((~blank).sum()) == 0:
            findings.append(
                Finding(
                    rule_id="DATA-TYPE-001",
                    severity=Severity.INFO,
                    target=vm.name,
                    message=f"{vm.name} is empty for every respondent",
                )
            )

    if id_variable is not None:
        findings.extend(_check_ids(df, id_variable))
    findings.extend(_packed_mr_findings(ds))
    findings.extend(_mr_findings(ds, ids))
    findings.extend(_codebook_findings(meta))

    weights = []
    for wname in weight_variables or []:
        wp, wf = _profile_weight(df, wname, ids)
        findings.extend(wf)
        if wp is not None:
            weights.append(wp)

    mr = [
        {"name": m.name, "kind": m.kind, "variables": list(m.variables), "source": m.source}
        for m in meta.mr_sets
    ]
    return DataProfile(
        source_sha256=meta.sha256,
        n_rows=meta.n_rows,
        n_cols=meta.n_cols,
        id_variable=id_variable,
        variables=profiles,
        weights=weights,
        mr_sets=mr,
        findings=findings,
    )


PII_NAME = re.compile(
    r"(e-?mail|phone|mobile|\btel\b|first.?name|last.?name|surname|full.?name|^name$|address|"
    r"street|post.?code|zip|ip.?addr|^ip$|\bdob\b|birth|passport|\bssn\b|national.?id|"
    r"verbatim|open.?end|comment|other.?specify)",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.IGNORECASE)


def _pii_reason(vm: VariableMeta, vals: pd.Series, counts: pd.Series) -> str:
    """Why this column's values are kept from the model, or "" (QA-PRIV-001)."""
    if PII_NAME.search(vm.name) or PII_NAME.search(vm.label or ""):
        return "name or label suggests personal data or free text"
    if vm.storage == StorageType.STRING and len(vals):
        sample = vals.astype(str).head(500)
        if float(sample.str.contains(EMAIL).mean()) > 0.1:
            return "values look like e-mail addresses"
        if not vm.value_labels and counts.size > max(20, 0.5 * len(vals)):
            return "free text (most values unique)"
    return ""


def _ids(ids: pd.Series, mask: pd.Series) -> list[float | str]:
    return [_scalar(x) for x in ids[mask].head(MAX_LISTED)]


DK_LIKE = 90.0  # codes >= 90 on a short labelled scale look like undeclared DK/refused codes


def _codeframe_findings(vm: VariableMeta, s: pd.Series, ids: pd.Series) -> list[Finding]:
    """Values outside the codeframe, with respondent IDs (DATA-CODE-001, QST-SCALE-001,
    QST-MR-005)."""
    off = s.notna() & ~in_codeframe(vm, s)
    if vm.storage != StorageType.NUMERIC or not bool(off.any()):
        return []
    bad = sorted({_scalar(x) for x in s[off].unique()}, key=str)
    if len(bad) > 50:  # many distinct unlabelled values: a numeric with a few labels, not a code
        return []
    details = {"values": bad[:MAX_LISTED], "count": int(off.sum()), "ids": _ids(ids, off)}
    labelled = {_scalar(k) for k in vm.value_labels}
    if labelled <= {0.0, 1.0}:  # dichotomy-style member
        rule, sev, what = "QST-MR-005", Severity.WARNING, "unexpected dichotomy value(s)"
    elif vm.measure == Measure.ORDINAL and any(isinstance(v, float) and v >= DK_LIKE for v in bad):
        rule, sev, what = (
            "QST-SCALE-001",
            Severity.BLOCKER,
            "undeclared non-substantive code(s) on a scale; declare them missing before any "
            "mean or box score",
        )
    else:
        rule, sev, what = "DATA-CODE-001", Severity.WARNING, "value(s) outside the codeframe"
    return [
        Finding(
            rule_id=rule,
            severity=sev,
            target=vm.name,
            message=f"{vm.name}: {int(off.sum())} respondent(s) with {what} {bad[:5]}",
            details=details,
        )
    ]


def _scale_dk_findings(vm: VariableMeta, s: pd.Series) -> list[Finding]:
    bad = undeclared_non_substantive(vm)
    used = s.map(_scalar).isin(bad) & s.notna()
    if not bad or not bool(used.any()):
        return []
    return [
        Finding(
            rule_id="QST-SCALE-001",
            severity=Severity.BLOCKER,
            target=vm.name,
            message=(
                f"{vm.name}: code(s) {bad} look like 'Don't know'/'Refused' on a scale but are not "
                f"declared missing ({int(used.sum())} respondents); means and box scores on "
                f"{vm.name} are blocked until they are"
            ),
            details={"codes": [str(x) for x in bad], "count": int(used.sum())},
        )
    ]


SENTINELS = {-1.0, -9.0, -99.0, -999.0, 99.0, 999.0, 9999.0, 99999.0}


def _sentinel_findings(vm: VariableMeta, s: pd.Series, ids: pd.Series) -> list[Finding]:
    """Numeric values that look like undeclared missing codes (DATA-MISS-003). Never recoded."""
    v = pd.to_numeric(s, errors="coerce")
    v = v[~v.map(lambda x: vm.is_declared_missing(x) if pd.notna(x) else True).astype(bool)]
    if len(v) < 10:
        return []
    hits = v.isin(list(SENTINELS))
    rest = v[~hits]
    if not bool(hits.any()) or rest.empty:
        return []
    hi = float(rest.quantile(0.99))
    lo = float(rest.min())
    flag = hits & ((v > 5 * max(hi, 1.0)) | ((v < 0) & (lo >= 0)))
    if not bool(flag.any()):
        return []
    mask = flag.reindex(s.index, fill_value=False)
    vals = sorted({_scalar(x) for x in v[flag].unique()}, key=str)
    return [
        Finding(
            rule_id="DATA-MISS-003",
            severity=Severity.REVIEW,
            target=vm.name,
            message=(
                f"{vm.name}: {int(flag.sum())} value(s) {vals} look like undeclared missing codes "
                "(sentinels); they are NOT recoded: declare them missing or confirm they are real"
            ),
            details={"values": vals, "count": int(flag.sum()), "ids": _ids(ids, mask)},
        )
    ]


def _mr_findings(ds: Dataset, ids: pd.Series) -> list[Finding]:
    out: list[Finding] = []
    for ms in ds.meta.mr_sets:
        if ms.kind != "category":
            continue
        cols = [c for c in ms.variables if c in ds.df.columns]
        sub = ds.df[cols]
        dup = sub.apply(lambda r: r.dropna().duplicated().any(), axis=1).astype(bool)
        if bool(dup.any()):
            out.append(
                Finding(
                    rule_id="TAB-MR-003",
                    severity=Severity.WARNING,
                    target=ms.name,
                    message=(
                        f"{ms.name}: {int(dup.sum())} respondent(s) give the same code in more "
                        "than one slot; each code counts once per respondent"
                    ),
                    details={"count": int(dup.sum()), "ids": _ids(ids, dup)},
                )
            )
    for grp, member in ds.meta.mr_unresolved:
        out.append(
            Finding(
                rule_id="QST-MR-001",
                severity=Severity.ERROR,
                target=grp,
                message=(
                    f"MR set {grp}: member {member} has no data column; tables on {grp} refused"
                ),
                details={"member": member},
            )
        )
    return out


PACKED = re.compile(r"^\s*\d+(\s*[;,|]\s*\d+)+\s*$")


def _packed_mr_findings(ds: Dataset) -> list[Finding]:
    """Packed multi-response columns ("1;3;5") are detected; v0.1 does not expand them
    (QST-MR-004): tabulating them as single codes would be wrong."""
    out: list[Finding] = []
    for vm in ds.meta.variables:
        if vm.storage != StorageType.STRING:
            continue
        s = ds.df[vm.name].dropna().astype(str)
        s = s[s.str.strip() != ""]
        if len(s) and float(s.str.match(PACKED).mean()) >= 0.2:
            out.append(
                Finding(
                    rule_id="QST-MR-004",
                    severity=Severity.ERROR,
                    target=vm.name,
                    message=(
                        f"{vm.name} looks like a packed multi-response column (e.g. '1;3'). "
                        "tabwright v0.1 does not expand packed columns: split it into one 0/1 "
                        "column per option before tabulating."
                    ),
                )
            )
    return out


def _codebook_findings(meta: DatasetMeta) -> list[Finding]:
    out = [
        Finding(
            rule_id="QST-MAP-001",
            severity=Severity.ERROR,
            target=v,
            message=f"Codebook variable {v} has no column in the data; any table on it is refused",
        )
        for v in meta.codebook_not_in_data
    ]
    out += [
        Finding(
            rule_id="QST-MAP-001",
            severity=Severity.WARNING,
            target=v,
            message=f"Data column {v} is not in the codebook; it has no labels and is not tabled",
        )
        for v in meta.data_not_in_codebook
    ]
    return out


def _check_ids(df: pd.DataFrame, id_var: str) -> list[Finding]:
    if id_var not in df.columns:
        return [
            Finding(
                rule_id="DATA-ID-001",
                severity=Severity.BLOCKER,
                target=id_var,
                message=f"Respondent ID variable {id_var!r} is not in the data",
            )
        ]
    out: list[Finding] = []
    s = df[id_var]
    blank = _blank(s)
    if blank.any():
        out.append(
            Finding(
                rule_id="DATA-ID-001",
                severity=Severity.ERROR,
                target=id_var,
                message=f"{int(blank.sum())} respondent(s) have no ID",
                details={
                    "count": int(blank.sum()),
                    "rows": [int(i) + 1 for i in s.index[blank][:MAX_LISTED]],
                },
            )
        )
    dup = s[~blank][s[~blank].duplicated(keep=False)]  # ids listed are the duplicated values
    if len(dup):
        ids = sorted({_scalar(v) for v in dup}, key=str)
        out.append(
            Finding(
                rule_id="DATA-ID-001",
                severity=Severity.ERROR,
                target=id_var,
                message=f"{len(ids)} respondent ID(s) appear more than once ({len(dup)} rows)",
                details={"ids": ids[:MAX_LISTED]},
            )
        )
    return out


def _profile_weight(
    df: pd.DataFrame, name: str, ids: pd.Series | None = None
) -> tuple[WeightProfile | None, list[Finding]]:
    if name not in df.columns:
        return None, [
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.BLOCKER,
                target=name,
                message=f"Weight variable {name!r} is not in the data",
            )
        ]
    w = pd.to_numeric(df[name], errors="coerce")
    findings: list[Finding] = []
    rid = ids if ids is not None else pd.Series(range(1, len(df) + 1), index=df.index)
    n_missing = int(w.isna().sum())
    n_neg = int((w < 0).sum())
    n_zero = int((w == 0).sum())
    if n_missing:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.ERROR,
                target=name,
                message=(
                    f"{n_missing} respondent(s) have a missing or non-numeric weight; the run is "
                    "refused (weights are never imputed)"
                ),
                details={"count": n_missing, "ids": _ids(rid, w.isna())},
            )
        )
    if n_neg:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.BLOCKER,
                target=name,
                message=f"{n_neg} respondent(s) have a negative weight; the run is refused",
                details={"count": n_neg, "ids": _ids(rid, w < 0)},
            )
        )
    if n_zero:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.WARNING,
                target=name,
                message=(
                    f"{n_zero} respondent(s) have weight 0: excluded from every base, weighted "
                    "and unweighted"
                ),
                details={"count": n_zero, "ids": _ids(rid, w == 0)},
            )
        )
    valid = w[(w.notna()) & (w >= 0)].to_numpy(dtype=float)
    pos = valid[valid > 0]
    if pos.size == 0:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.BLOCKER,
                target=name,
                message="No respondent has a positive weight",
            )
        )
        return None, findings
    neff = kish_effective_n(pos)
    deff = pos.size / neff
    wp = WeightProfile(
        name=name,
        n=len(w),
        n_zero=n_zero,
        n_missing=n_missing,
        n_negative=n_neg,
        sum=float(valid.sum()),
        mean=float(pos.mean()),
        min=float(pos.min()),
        max=float(pos.max()),
        ratio_max_min=float(pos.max() / pos.min()),
        effective_n=neff,
        design_effect=deff,
        efficiency=1 / deff,
    )
    med = float(np.median(pos))
    extreme = (w > 5 * med) | ((w > 0) & (w < med / 5))
    if bool(extreme.any()):
        findings.append(
            Finding(
                rule_id="DATA-WGT-002",
                severity=Severity.INFO,
                target=name,
                message=(
                    f"{int(extreme.sum())} weight(s) more than 5x or less than 1/5 of the median "
                    f"({med:.3g}); kept as supplied, not trimmed"
                ),
                details={
                    "count": int(extreme.sum()),
                    "ids": _ids(rid, extreme),
                    "values": [float(x) for x in w[extreme].head(MAX_LISTED)],
                },
            )
        )
    if math.isfinite(deff) and deff > 2.0:
        findings.append(
            Finding(
                rule_id="DATA-WGT-002",
                severity=Severity.WARNING,
                target=name,
                message=(
                    f"Weighting design effect {deff:.2f} (efficiency {100 / deff:.0f}%): "
                    "effective base is less than half the sample"
                ),
                details={"design_effect": deff, "effective_n": neff},
            )
        )
    return wp, findings
