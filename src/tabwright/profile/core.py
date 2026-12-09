"""Dataset profiling: a factual inventory the LLM reads instead of the raw rows.

Rule IDs: DATA-ID-001 (respondent ID unique and complete), DATA-CODE-001 (values outside the
codeframe), DATA-WGT-001 (weight validity), DATA-WGT-002 (weight diagnostics), DATA-TYPE-001.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from tabwright.io.meta import StorageType
from tabwright.io.readers import Dataset
from tabwright.rules.findings import Finding, Severity
from tabwright.stats.basic import kish_effective_n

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
            undeclared = sorted(observed - labelled, key=str)
            unused = sorted(labelled - observed, key=str)
            if undeclared and vm.storage == StorageType.NUMERIC and len(undeclared) <= 50:
                # Only a codeframe concern for categorical variables (few distinct values).
                findings.append(
                    Finding(
                        rule_id="DATA-CODE-001",
                        severity=Severity.WARNING,
                        target=vm.name,
                        message=(
                            f"{vm.name}: {len(undeclared)} value(s) have no value label "
                            f"(e.g. {undeclared[:5]}); check the codeframe"
                        ),
                        details={"values": undeclared[:MAX_LISTED]},
                    )
                )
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
                min=float(num.min()) if is_num else None,
                max=float(num.max()) if is_num else None,
                mean=float(num.mean()) if is_num else None,
                top_values=[(k, int(c)) for k, c in counts.head(10).items()],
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

    weights = []
    for wname in weight_variables or []:
        wp, wf = _profile_weight(df, wname)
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
            )
        )
    dup = s[~blank][s[~blank].duplicated(keep=False)]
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


def _profile_weight(df: pd.DataFrame, name: str) -> tuple[WeightProfile | None, list[Finding]]:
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
    n_missing = int(w.isna().sum())
    n_neg = int((w < 0).sum())
    n_zero = int((w == 0).sum())
    if n_missing:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.ERROR,
                target=name,
                message=f"{n_missing} respondent(s) have a missing or non-numeric weight",
            )
        )
    if n_neg:
        findings.append(
            Finding(
                rule_id="DATA-WGT-001",
                severity=Severity.BLOCKER,
                target=name,
                message=f"{n_neg} respondent(s) have a negative weight",
            )
        )
    if n_zero:
        findings.append(
            Finding(
                rule_id="DATA-WGT-002",
                severity=Severity.REVIEW,
                target=name,
                message=(
                    f"{n_zero} respondent(s) have weight 0: they count in unweighted bases "
                    "but not weighted ones"
                ),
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
