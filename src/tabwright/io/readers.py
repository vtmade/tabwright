"""Read respondent-level data and metadata. Raw files are opened read-only and never written.

Rule IDs: DATA-RAW-001 (raw data immutable), DATA-MISS-001 (declared missing codes are kept as codes
and recorded, never silently converted to blank on load).
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pyreadstat

from tabwright.io.meta import (
    DatasetMeta,
    Measure,
    MissingRange,
    MRSet,
    StorageType,
    VariableMeta,
)
from tabwright.text import quote


class DataLoadError(ValueError):
    pass


@dataclass(frozen=True)
class Dataset:
    """Raw respondent data plus metadata. ``df`` must be treated as read-only."""

    df: pd.DataFrame
    meta: DatasetMeta


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: str | Path, codebook: str | Path | None = None) -> Dataset:
    """Load .sav, .csv or .xlsx. A codebook (CSV) adds or overrides labels and groups."""
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise DataLoadError(f"Data file not found: {p}")
    suffix = p.suffix.lower()
    if suffix in {".sav", ".zsav"}:
        ds = _load_sav(p)
    elif suffix == ".csv":
        ds = _load_tabular(p, "csv")
    elif suffix in {".xlsx", ".xls"}:
        ds = _load_tabular(p, "xlsx")
    else:
        raise DataLoadError(f"Unsupported data format: {suffix}")
    if codebook is not None:
        ds = apply_codebook(ds, Path(codebook).expanduser().resolve())
    return ds


# ------------------------------------------------------------------------- SPSS


def _measure(m: str | None) -> Measure:
    try:
        return Measure(m or "unknown")
    except ValueError:
        return Measure.UNKNOWN


def _load_sav(p: Path) -> Dataset:
    # user_missing=True: keep declared-missing codes (e.g. 99 = Don't know) as values.
    # The default (False) silently converts them to NaN, which loses "Don't know" rows.
    df, m = pyreadstat.read_sav(str(p), user_missing=True, apply_value_formats=False)
    warnings: list[str] = []
    variables: list[VariableMeta] = []
    for name in df.columns:
        rtype = m.readstat_variable_types.get(name, "double")
        storage = StorageType.STRING if rtype == "string" else StorageType.NUMERIC
        fmt = m.original_variable_types.get(name)
        if fmt and fmt.upper().startswith(("DATE", "ADATE", "EDATE", "SDATE", "DATETIME", "TIME")):
            storage = StorageType.DATETIME
        ranges: list[dict[str, Any]] = m.missing_ranges.get(name, []) or []  # type: ignore[assignment]
        discrete: list[float | str] = []
        spans: list[MissingRange] = []
        for r in ranges:
            lo, hi = r["lo"], r["hi"]
            if lo == hi:
                discrete.append(lo)
            else:
                spans.append(MissingRange(lo=float(lo), hi=float(hi)))
        labels = m.variable_value_labels.get(name, {}) or {}
        variables.append(
            VariableMeta(
                name=name,
                label=m.column_names_to_labels.get(name) or "",
                storage=storage,
                measure=_measure(m.variable_measure.get(name)),
                value_labels={k: str(v) for k, v in labels.items()},
                missing_values=tuple(discrete),
                missing_ranges=tuple(spans),
                source_format=fmt,
            )
        )
    mr_sets = _sav_mr_sets(getattr(m, "mr_sets", {}) or {}, warnings)
    meta = DatasetMeta(
        source_path=str(p),
        source_format="sav",
        sha256=sha256_file(p),
        n_rows=len(df),
        n_cols=df.shape[1],
        file_label=m.file_label or "",
        encoding=m.file_encoding,
        variables=tuple(variables),
        mr_sets=mr_sets,
        warnings=tuple(warnings),
    )
    return Dataset(df=df, meta=meta)


def _sav_mr_sets(raw: dict[str, Any], warnings: list[str]) -> tuple[MRSet, ...]:
    out: list[MRSet] = []
    for name, d in raw.items():
        kind = d.get("type")
        variables = tuple(d.get("variable_list", []))
        if kind in ("D", "E"):  # E = dichotomy with category labels (SPSS)
            counted = d.get("counted_value")
            out.append(
                MRSet(
                    name=name,
                    label=d.get("label") or "",
                    kind="dichotomy",
                    variables=variables,
                    counted_value=_num_or_str(counted),
                    source="sav",
                )
            )
        elif kind == "C":
            out.append(
                MRSet(name=name, label=d.get("label") or "", kind="category", variables=variables)
            )
        else:
            warnings.append(f"Unrecognised MR set type {kind!r} for {name}; ignored")
    return tuple(out)


def _num_or_str(v: Any) -> float | str | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v)


# ------------------------------------------------------------------ CSV / Excel


def _load_tabular(p: Path, fmt: str) -> Dataset:
    if fmt == "csv":
        df = pd.read_csv(p, low_memory=False)
    else:
        df = pd.read_excel(p, sheet_name=0)
    dupes = df.columns[df.columns.duplicated()].tolist()
    if dupes:
        raise DataLoadError(f"Duplicate column names: {dupes}")
    variables = []
    for name in df.columns:
        s = df[name]
        storage = StorageType.NUMERIC if pd.api.types.is_numeric_dtype(s) else StorageType.STRING
        variables.append(VariableMeta(name=str(name), storage=storage))
    meta = DatasetMeta(
        source_path=str(p),
        source_format="csv" if fmt == "csv" else "xlsx",
        sha256=sha256_file(p),
        n_rows=len(df),
        n_cols=df.shape[1],
        variables=tuple(variables),
        warnings=("No embedded metadata: labels and value labels come from the codebook only.",),
    )
    return Dataset(df=df, meta=meta)


# --------------------------------------------------------------------- codebook

CODEBOOK_REQUIRED = {"variable", "label"}


def _parse_codes(text: str) -> dict[float | str, str]:
    """Parse ``1=Male;2=Female`` into {1.0: 'Male', 2.0: 'Female'}."""
    out: dict[float | str, str] = {}
    for raw in (text or "").split(";"):
        part = raw.strip()
        if not part:
            continue
        if "=" not in part:
            raise DataLoadError(f"Bad value code {part!r}: expected code=label")
        code, label = part.split("=", 1)
        key = _num_or_str(code.strip())
        if key is None:
            continue
        out[key] = label.strip()
    return out


CODEBOOK_MEASURE = {
    "single": Measure.NOMINAL,
    "multi": Measure.NOMINAL,
    "scale": Measure.ORDINAL,
    "nps": Measure.ORDINAL,
    "numeric": Measure.SCALE,
}


def apply_codebook(ds: Dataset, path: Path) -> Dataset:
    """Overlay a codebook CSV (extract-crosstabs format) onto dataset metadata.

    Codebook ``conditional_base`` text is NOT executed. If present it is kept as a note and a
    warning asks for it to be restated as a JSON expression in the tabulation spec.
    """
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows or not CODEBOOK_REQUIRED <= set(rows[0]):
        raise DataLoadError(f"Codebook needs columns {sorted(CODEBOOK_REQUIRED)}")
    by_name = {v.name: v for v in ds.meta.variables}
    warnings = list(ds.meta.warnings)
    groups: dict[str, list[str]] = {}
    group_values: dict[str, set[float | str]] = {}
    seen: set[str] = set()
    not_in_data: list[str] = []
    unresolved: list[tuple[str, str]] = []
    for r in rows:
        name = (r.get("variable") or "").strip()
        if not name:
            continue
        seen.add(name)
        if name not in by_name:
            warnings.append(f"Codebook variable {quote(name)} is not in the data")
            not_in_data.append(name)
            grp_missing = (r.get("multi_response_group") or "").strip()
            if grp_missing:
                unresolved.append((grp_missing, name))
            continue
        old = by_name[name]
        codes = _parse_codes(r.get("value_codes", "") or "")
        notes = [old.notes] if old.notes else []
        if (r.get("notes") or "").strip():
            notes.append(r["notes"].strip())
        if (r.get("question_type") or "").strip():
            notes.append(f"codebook_question_type={r['question_type'].strip()}")
        cond = (r.get("conditional_base") or "").strip()
        if cond:
            notes.append(f"codebook_conditional_base_text={cond}")
            warnings.append(
                f"{quote(name)}: codebook base condition {quote(cond)} recorded but not executed; "
                "restate it as a JSON expression in the spec"
            )
        miss = _parse_codes(r.get("missing_codes", "") or "")  # e.g. 99=dont_know;98=refused
        labels = dict(codes or old.value_labels)
        for k, v in miss.items():
            labels.setdefault(k, v.replace("_", " ").capitalize())
        qtype = (r.get("question_type") or "").strip().lower()
        new = old.model_copy(
            update={
                "label": (r.get("label") or "").strip() or old.label,
                "value_labels": labels,
                "missing_values": tuple(sorted({*old.missing_values, *miss}, key=str)),
                "measure": CODEBOOK_MEASURE.get(qtype, old.measure),
                "notes": "; ".join(notes),
            }
        )
        by_name[name] = new
        grp = (r.get("multi_response_group") or "").strip()
        if grp:
            groups.setdefault(grp, []).append(name)
            group_values.setdefault(grp, set()).update(codes)
    not_in_cb = [name for name in by_name if name not in seen]
    for name in not_in_cb:
        warnings.append(f"Data variable {quote(name)} is not in the codebook")
    mr = list(ds.meta.mr_sets)
    existing = {m.name for m in mr}
    for grp, members in groups.items():
        if grp in existing:
            continue
        vals = group_values[grp]
        binary = vals and vals <= {0.0, 1.0}
        mr.append(
            MRSet(
                name=grp,
                label=by_name[members[0]].label,
                kind="dichotomy" if binary or not vals else "category",
                variables=tuple(members),
                counted_value=1.0 if (binary or not vals) else None,
                source="codebook",
            )
        )
    meta = ds.meta.model_copy(
        update={
            "variables": tuple(by_name[v.name] for v in ds.meta.variables),
            "mr_sets": tuple(mr),
            "codebook_path": str(path),
            "codebook_sha256": sha256_file(path),
            "warnings": tuple(warnings),
            "codebook_not_in_data": tuple(not_in_data),
            "data_not_in_codebook": tuple(not_in_cb),
            "mr_unresolved": tuple(unresolved),
        }
    )
    return Dataset(df=ds.df, meta=meta)


def meta_to_json(meta: DatasetMeta) -> str:
    return json.dumps(meta.model_dump(mode="json"), indent=2, ensure_ascii=False)
