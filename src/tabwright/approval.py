"""Spec approval bound to content (CTX-APPR-001).

The approval record carries the SHA-256 of the spec *without* its approval block. Any later change
to filters, bases, weights, exclusions, nets or anything else changes that hash, and the run is
refused until a person approves the new version."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from tabwright.spec.models import SpecApproval, TabSpec


def content_hash(spec: TabSpec) -> str:
    body = spec.model_dump(mode="json", exclude={"spec_approval"})
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def approve(
    spec: TabSpec,
    approved_by: str,
    date: str,
    drafted_by: Literal["human", "llm", "llm_reviewed_by_human"] = "llm_reviewed_by_human",
    reference: str = "",
) -> TabSpec:
    """Return a copy of the spec with an approval bound to its current content."""
    rec = SpecApproval(
        approved_by=approved_by,
        date=date,
        drafted_by=drafted_by,
        reference=reference,
        spec_sha256=content_hash(spec),
    )
    return spec.model_copy(update={"spec_approval": rec})


def approve_dict(d: dict[str, Any], approved_by: str, date: str, **kw: Any) -> dict[str, Any]:
    """Same as approve() for a spec held as a JSON dict; returns the dict to write back."""
    spec = TabSpec.model_validate({k: v for k, v in d.items() if k != "spec_approval"})
    out = approve(spec, approved_by, date, **kw)
    d = dict(d)
    d["spec_approval"] = out.spec_approval.model_dump(mode="json")  # type: ignore[union-attr]
    return d
