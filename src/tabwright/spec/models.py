"""The tabulation specification: the only thing the LLM hands to Python.

It is declarative JSON. Filters and derived variables are expression trees (tabwright.expr),
never code. Every model forbids unknown keys so a typo fails validation instead of being ignored.

Rule IDs: SPEC-001 (schema-valid spec required), TAB-BASE-001 (explicit base definition per table),
STAT-PROP-002/R12 (test defaults), STAT-MC-001 (correction is a spec setting), DATA-EXPR-001.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from tabwright.expr import ExpressionError, parse

SPEC_VERSION: Literal["0.1"] = "0.1"

Code = float | int | str
Expr = dict[str, Any]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _check_expr(v: Expr | None) -> Expr | None:
    if v is None:
        return v
    try:
        parse(v)
    except ExpressionError as e:
        raise ValueError(f"invalid expression: {e}") from e
    return v


# ---------------------------------------------------------------- project & data


class Project(_Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    title: str
    client: str = ""
    wave: str = ""
    methodology: str = "general"  # e.g. usage_attitude, brand_health, csat_nps, concept_test
    # CTX-SAMP-001: no default. "unknown" is allowed but triggers disclosures and REVIEW findings.
    sample_design: Literal["probability", "non_probability", "mixed", "census", "unknown"]
    fieldwork_dates: str = ""
    sample_source: str = ""
    quotas: str = ""  # quota parameters, if any (CTX-SAMP-006)
    notes: str = ""


class DataRef(_Strict):
    path: str
    codebook: str | None = None
    sha256: str | None = Field(default=None, description="If set, the data must match this hash")
    id_variable: str

    @field_validator("path", "codebook")
    @classmethod
    def _local(cls, v: str | None) -> str | None:
        """Local files only: the engine makes no network connections (QA-SEC-001)."""
        if v is not None and re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", v):
            raise ValueError(f"data must be a local file path, not a URL: {v[:80]!r}")
        return v


class Weighting(_Strict):
    variable: str | None = None
    description: str = ""
    report_unweighted: bool = True
    targets: str = ""  # what the weights match, e.g. "age x gender x region" (CTX-SAMP-006)
    targets_source: str = ""  # where the targets come from, e.g. "2025 national census"

    @model_validator(mode="after")
    def _desc(self) -> Weighting:
        if self.variable and not self.description.strip():
            raise ValueError("weighting.description is required when a weight variable is set")
        return self


class Universe(_Strict):
    label: str = "All respondents"
    filter: Expr | None = None

    _v = field_validator("filter")(classmethod(lambda cls, v: _check_expr(v)))


# ---------------------------------------------------------------- derived & MR sets


class DerivedVariable(_Strict):
    name: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_.]{0,63}$")
    label: str
    expr: Expr
    value_labels: dict[str, str] = Field(default_factory=dict)  # JSON keys are strings
    rationale: str = ""

    _v = field_validator("expr")(classmethod(lambda cls, v: _check_expr(v)))


class MRSetSpec(_Strict):
    name: str
    label: str
    kind: Literal["dichotomy", "category"]
    variables: list[str] = Field(min_length=1)
    counted_value: Code | None = 1
    item_labels: dict[str, str] = Field(default_factory=dict)  # variable -> label (dichotomy)

    @model_validator(mode="after")
    def _counted(self) -> MRSetSpec:
        if self.kind == "dichotomy" and self.counted_value is None:
            raise ValueError("dichotomy MR sets need counted_value")
        return self


# ---------------------------------------------------------------- banner


class BannerColumn(_Strict):
    id: str
    label: str
    filter: Expr

    _v = field_validator("filter")(classmethod(lambda cls, v: _check_expr(v)))


class BannerGroup(_Strict):
    id: str
    label: str
    columns: list[BannerColumn] = Field(min_length=1)
    overlapping: bool | None = Field(
        default=None,
        description="Columns may share respondents. None = detect from data.",
    )


class Banner(_Strict):
    id: str = "main"
    include_total: bool = True
    total_label: str = "Total"
    groups: list[BannerGroup] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique(self) -> Banner:
        ids = [c.id for g in self.groups for c in g.columns]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes or "TOTAL" in ids:
            raise ValueError(f"banner column ids must be unique and not 'TOTAL': {dupes}")
        return self


# ---------------------------------------------------------------- tables


class BaseDefinition(StrEnum):
    TOTAL = "total"  # everyone in the universe
    ASKED = "asked"  # everyone eligible / routed to the question (needs a filter)
    ANSWERING = "answering"  # asked and gave any response (incl. DK unless excluded)
    VALID = "valid"  # answering, excluding declared-missing / excluded codes


class TableBase(_Strict):
    definition: BaseDefinition
    label: str
    filter: Expr | None = None  # routing/eligibility filter on top of the universe

    _v = field_validator("filter")(classmethod(lambda cls, v: _check_expr(v)))

    @model_validator(mode="after")
    def _asked_needs_filter(self) -> TableBase:
        if self.definition == BaseDefinition.ASKED and self.filter is None:
            raise ValueError("base 'asked' needs a filter describing who was asked")
        if self.definition == BaseDefinition.TOTAL and self.filter is not None:
            raise ValueError(
                "base 'total' means everyone in the universe and takes no filter; "
                "use 'asked' (or 'answering'/'valid') with the filter"
            )
        return self


class RowItem(_Strict):
    """A response category: one or more codes shown as one row."""

    label: str
    codes: list[Code] = Field(min_length=1)


class Net(_Strict):
    label: str
    codes: list[Code] = Field(default_factory=list)  # single-response / category MR
    items: list[str] = Field(default_factory=list)  # dichotomy MR: variable names
    kind: Literal["net", "subnet"] = "net"
    position: Literal["before", "after", "top", "bottom"] = "before"

    @model_validator(mode="after")
    def _one(self) -> Net:
        if bool(self.codes) == bool(self.items):
            raise ValueError("a net needs exactly one of codes or items")
        return self


class Statistic(StrEnum):
    MEAN = "mean"
    MEDIAN = "median"
    SD = "sd"
    SE = "se"
    MIN = "min"
    MAX = "max"


class TableKind(StrEnum):
    SINGLE = "single"  # single-response categorical
    MULTI = "multi"  # multiple-response set
    NUMERIC = "numeric"  # numeric open: summary statistics (+ optional bands)
    GRID = "grid"  # several single-response variables with a common scale, summarised
    NPS = "nps"  # 0-10 recommend scale
    FUNNEL = "funnel"  # ordered stages with conversion ratios


class FunnelStage(_Strict):
    label: str
    filter: Expr

    _v = field_validator("filter")(classmethod(lambda cls, v: _check_expr(v)))


class Table(_Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,40}$")
    title: str
    question_text: str = ""
    kind: TableKind
    variable: str | None = None  # SINGLE, NUMERIC, NPS
    mr_set: str | None = None  # MULTI
    variables: list[str] = Field(default_factory=list)  # GRID
    stages: list[FunnelStage] = Field(default_factory=list)  # FUNNEL
    funnel_stage_base: Literal["total", "previous_stage"] | None = None  # MOD-FUN-001, no default
    funnel_nested: bool | None = None  # MOD-FUN-001/R17: declared, then checked against data
    base: TableBase
    rows: list[RowItem] | None = None  # None = all labelled codes in codeframe order
    nets: list[Net] = Field(default_factory=list)
    exclude_codes: list[Code] = Field(
        default_factory=list, description="Codes removed from the table and its base"
    )
    stats_exclude_codes: list[Code] | None = Field(
        default=None, description="Codes left out of mean/SD/SE; None = declared missing codes"
    )
    statistics: list[Statistic] = Field(default_factory=list)
    top_box: list[Code] = Field(default_factory=list)
    bottom_box: list[Code] = Field(default_factory=list)
    percent_base: Literal["respondents", "responses"] = "respondents"
    hide_empty_rows: bool | None = None  # None = reporting profile default
    significance: bool = True
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _shape(self) -> Table:
        need = {
            TableKind.SINGLE: self.variable,
            TableKind.NUMERIC: self.variable,
            TableKind.NPS: self.variable,
            TableKind.MULTI: self.mr_set,
            TableKind.GRID: self.variables or None,
            TableKind.FUNNEL: self.stages or None,
        }[self.kind]
        if not need:
            raise ValueError(
                f"table {self.id}: kind '{self.kind}' is missing its input variable(s)"
            )
        if self.kind == TableKind.FUNNEL and (
            self.funnel_stage_base is None or self.funnel_nested is None
        ):
            raise ValueError(
                f"table {self.id}: funnel tables must declare funnel_stage_base and funnel_nested"
            )
        if self.percent_base == "responses" and self.kind != TableKind.MULTI:
            raise ValueError(f"table {self.id}: response-based % only applies to multi tables")
        return self


# ---------------------------------------------------------------- significance & approvals


class Significance(_Strict):
    enabled: bool = True
    levels: list[float] = Field(default=[0.95], min_length=1, max_length=2)
    proportion_test: Literal["z_pooled", "z_unpooled"] = "z_pooled"  # STAT C1
    mean_test: Literal["welch", "pooled"] = "welch"
    adjust: Literal["none", "bonferroni", "holm", "bh"] = "bh"  # STAT C9
    family: Literal["row", "table"] = "row"
    include_nets_in_family: bool = False
    min_base: int = Field(
        default=30, ge=2, description="No test if unweighted OR effective base is below (STAT C11)"
    )
    low_base_flag: int = Field(
        default=50, ge=0, description="Flag cells below this unweighted base"
    )
    overlap: Literal["dependent", "exclude", "independent"] = "dependent"  # STAT C5
    continuity_correction: bool = False  # STAT C2
    compare_within_groups: bool = True
    compare_with_total: bool = False
    use_effective_base: bool = True  # must stay True: tests never use the weighted count

    @field_validator("use_effective_base")
    @classmethod
    def _eff(cls, v: bool) -> bool:
        if not v:
            raise ValueError(
                "tests always use the Kish effective base; the weighted count is not an option "
                "(STAT-WGT-002)"
            )
        return v

    @field_validator("levels")
    @classmethod
    def _levels(cls, v: list[float]) -> list[float]:
        if any(not 0.5 < x < 1 for x in v):
            raise ValueError("confidence levels must be between 0.5 and 1, e.g. 0.95")
        return sorted(v)


class Approval(_Strict):
    """A researcher-approved override of a non-mandatory rule. Recorded in the audit trail."""

    rule_id: str
    target: str = ""
    reason: str = Field(min_length=10)
    approved_by: str
    date: str


class SpecApproval(_Strict):
    """CTX-APPR-001: a named human approves the spec before it runs (ESOMAR 2025 Art 7(e), 9(b))."""

    approved_by: str = Field(min_length=2)
    date: str
    drafted_by: Literal["human", "llm", "llm_reviewed_by_human"] = "llm_reviewed_by_human"
    reference: str = ""  # where the approval was given, e.g. "chat turn 2026-12-09 14:02"
    spec_sha256: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        description="SHA-256 of the spec without this block; written by `tabwright approve`",
    )


class Routing(_Strict):
    """Who was asked a question, as declared from the questionnaire (QST-ROUTE-001)."""

    variables: list[str] = Field(min_length=1)
    asked_if: Expr
    source: str = ""  # questionnaire reference, e.g. "Q1: Ask if S1=1"


class TabSpec(_Strict):
    spec_version: Literal["0.1"] = SPEC_VERSION
    project: Project
    data: DataRef
    weighting: Weighting = Weighting()
    universe: Universe = Universe()
    derived: list[DerivedVariable] = Field(default_factory=list)
    mr_sets: list[MRSetSpec] = Field(default_factory=list)
    routing: list[Routing] = Field(default_factory=list)
    banner: Banner = Banner()
    tables: list[Table] = Field(min_length=1)
    significance: Significance = Significance()
    reporting_profile: str = "default"
    rule_profile: str = (
        "default"  # methodology/agency/client rule profile (rulebook/profiles/methodology)
    )
    approvals: list[Approval] = Field(default_factory=list)
    spec_approval: SpecApproval | None = Field(
        default=None, description="Required before 'run'; checked by the rule engine, not here"
    )
    assumptions: list[str] = Field(
        default_factory=list, description="Material assumptions made while planning"
    )

    @model_validator(mode="after")
    def _ids(self) -> TabSpec:
        tids = [t.id for t in self.tables]
        dupes = sorted({i for i in tids if tids.count(i) > 1})
        if dupes:
            raise ValueError(f"duplicate table ids: {dupes}")
        dnames = [d.name for d in self.derived]
        if len(set(dnames)) != len(dnames):
            raise ValueError("duplicate derived variable names")
        mr = {m.name for m in self.mr_sets}
        for t in self.tables:
            if t.kind == TableKind.MULTI and t.mr_set not in mr:
                # may still be an MR set from the .sav; checked against data at validation time
                pass
        return self
