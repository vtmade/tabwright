"""Test helper: validate a spec dict and bind its approval to its content, as `tabwright approve`
would after a person reviewed it. Specs without an approval block stay unapproved."""

from __future__ import annotations

from typing import Any

from tabwright.approval import approve
from tabwright.spec.models import TabSpec


def bind_approval(d: dict[str, Any]) -> TabSpec:
    spec = TabSpec.model_validate(d)
    ap = spec.spec_approval
    if ap is None or ap.spec_sha256 is not None:
        return spec
    return approve(spec, ap.approved_by, ap.date, ap.drafted_by)
