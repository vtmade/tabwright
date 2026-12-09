"""Reporting profiles: YAML presentation settings. They never change a number (RPT-REND-001)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

PROFILE_DIR = Path(__file__).resolve().parents[3] / "rulebook" / "profiles" / "reporting"
TOP_KEYS = {
    "profile",
    "workbook",
    "title_block",
    "banner",
    "rows",
    "nets",
    "summary_statistics",
    "numbers",
    "significance_display",
    "low_base",
    "footnotes",
    "contents_sheet",
    "method_sheet",
    "weighting_profile_sheet",
    "notes_sheet",
    "version_stamp",
    "styles",
}


class ProfileError(ValueError):
    pass


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_profile(name_or_path: str = "default", search: Path | None = None) -> dict[str, Any]:
    """Load a profile by id (from rulebook/profiles/reporting) or path; resolve `extends`."""
    p = Path(name_or_path)
    if not p.suffix:
        p = (search or PROFILE_DIR) / f"{name_or_path}.yaml"
    if not p.is_file():
        raise ProfileError(f"Reporting profile not found: {p}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    unknown = set(data) - TOP_KEYS
    if unknown:
        raise ProfileError(f"Unknown reporting profile section(s): {sorted(unknown)} in {p}")
    parent = (data.get("profile") or {}).get("extends")
    if parent:
        data = _merge(load_profile(parent, p.parent), data)
    return data


def get(profile: dict[str, Any], dotted: str, default: Any = None) -> Any:
    cur: Any = profile
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur
