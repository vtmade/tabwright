"""Findings: the common currency of validation, profiling and QA."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    BLOCKER = "BLOCKER"  # cannot safely execute the affected operation
    ERROR = "ERROR"  # invalid result or critical inconsistency
    WARNING = "WARNING"  # potential methodological or reporting concern
    REVIEW = "REVIEW"  # requires researcher judgment
    INFO = "INFO"

    @property
    def rank(self) -> int:
        return ["INFO", "REVIEW", "WARNING", "ERROR", "BLOCKER"].index(self.value)


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule_id: str
    severity: Severity
    message: str
    target: str = ""  # variable, table or spec path the finding is about
    details: dict[str, Any] = Field(default_factory=dict)
    overridden: bool = False
    override_reason: str = ""


def worst(findings: list[Finding]) -> Severity | None:
    active = [f for f in findings if not f.overridden]
    return max((f.severity for f in active), key=lambda s: s.rank, default=None)


def blocking(findings: list[Finding]) -> list[Finding]:
    """Findings that stop execution: un-overridden BLOCKER or ERROR."""
    return [
        f for f in findings if not f.overridden and f.severity in (Severity.BLOCKER, Severity.ERROR)
    ]
