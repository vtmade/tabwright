"""Structured table results. Excel, flat exports and QA read only these objects."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from tabwright.rules.findings import Finding


class RowType(StrEnum):
    RESPONSE = "response"
    NET = "net"
    SUBNET = "subnet"
    NOT_ANSWERED = "not_answered"
    MEAN = "mean"
    MEDIAN = "median"
    SD = "sd"
    SE = "se"
    MIN = "min"
    MAX = "max"
    NPS = "nps"
    STAGE = "stage"
    CONVERSION = "conversion"
    GRID_ITEM = "grid_item"


class ColumnInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    label: str
    group_id: str  # "TOTAL" for the total column
    group_label: str
    letter: str = ""  # significance letter; "" for Total


class ColumnBase(BaseModel):
    model_config = ConfigDict(frozen=True)

    unweighted: int
    weighted: float
    effective: float


class Cell(BaseModel):
    model_config = ConfigDict(frozen=True)

    value: float | None  # percentage (0-100), statistic, or None when not computable
    count_unweighted: int | None = None
    count_weighted: float | None = None
    base_unweighted: int | None = None  # cell-specific base (e.g. mean excludes DK)
    base_weighted: float | None = None
    base_effective: float | None = None
    sig_letters: str = ""  # letters of columns this cell is significantly higher than
    tested: bool = False
    not_tested_reason: str = ""
    low_base: bool = False
    pvalues: dict[str, float] = Field(default_factory=dict)  # vs column id -> raw p
    pvalues_adjusted: dict[str, float] = Field(default_factory=dict)


class Row(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    label: str
    row_type: RowType
    value_type: str  # "percent" | "mean" | "score" | "ratio" | ...
    codes: list[Any] = Field(default_factory=list)
    indent: int = 0
    in_test_family: bool = True
    testable: bool = True  # False for DK/refused rows and 'Not answered': shown, never tested
    cells: dict[str, Cell]  # column id -> cell


class TableResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    table_id: str
    title: str
    question_text: str
    kind: str
    base_definition: str
    base_label: str
    weighted: bool
    columns: list[ColumnInfo]
    bases: dict[str, ColumnBase]
    rows: list[Row]
    notes: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    rules_applied: list[str] = Field(default_factory=list)
    tests: list[dict[str, Any]] = Field(default_factory=list)  # one record per pairwise test
    status: str = "ok"  # ok | unsupported_method | blocked
