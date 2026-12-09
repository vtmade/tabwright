"""Dataset metadata model: what the engine knows about each variable.

The raw file is the source of truth for values; this model carries labels, value labels,
declared missing codes and multiple-response sets, from the .sav dictionary or a codebook.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Measure(StrEnum):
    NOMINAL = "nominal"
    ORDINAL = "ordinal"
    SCALE = "scale"
    UNKNOWN = "unknown"


class StorageType(StrEnum):
    NUMERIC = "numeric"
    STRING = "string"
    DATETIME = "datetime"


class MissingRange(BaseModel):
    model_config = ConfigDict(frozen=True)
    lo: float
    hi: float


class VariableMeta(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    label: str = ""
    storage: StorageType = StorageType.NUMERIC
    measure: Measure = Measure.UNKNOWN
    value_labels: dict[float | str, str] = Field(default_factory=dict)
    missing_values: tuple[float | str, ...] = ()  # declared user-missing discrete codes
    missing_ranges: tuple[MissingRange, ...] = ()
    source_format: str | None = None  # e.g. SPSS "F8.2"
    notes: str = ""

    def is_declared_missing(self, value: float | str) -> bool:
        if value in self.missing_values:
            return True
        if isinstance(value, (int, float)):
            return any(r.lo <= value <= r.hi for r in self.missing_ranges)
        return False


class MRSet(BaseModel):
    """A multiple-response set (SPSS MRSETS or codebook group)."""

    model_config = ConfigDict(frozen=True)

    name: str
    label: str = ""
    kind: Literal["dichotomy", "category"]
    variables: tuple[str, ...]
    counted_value: float | str | None = None  # dichotomy sets only
    source: Literal["sav", "codebook", "spec"] = "sav"


class DatasetMeta(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_path: str
    source_format: Literal["sav", "csv", "xlsx"]
    sha256: str
    n_rows: int
    n_cols: int
    file_label: str = ""
    encoding: str | None = None
    variables: tuple[VariableMeta, ...]
    mr_sets: tuple[MRSet, ...] = ()
    codebook_path: str | None = None
    codebook_sha256: str | None = None
    warnings: tuple[str, ...] = ()

    def var(self, name: str) -> VariableMeta:
        for v in self.variables:
            if v.name == name:
                return v
        raise KeyError(name)

    @property
    def names(self) -> list[str]:
        return [v.name for v in self.variables]
