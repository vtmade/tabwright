"""Where the rulebook lives: the repo's rulebook/ in development, or the copy packaged into the
wheel (tabwright/_rulebook, written by scripts/build_plugin_runtime.py) in a release install."""

from __future__ import annotations

import hashlib
from pathlib import Path

_PKG = Path(__file__).resolve().parent


def rulebook_dir() -> Path:
    packaged = _PKG / "_rulebook"
    if (packaged / "rules").is_dir():
        return packaged
    repo = _PKG.parents[1] / "rulebook"
    if (repo / "rules").is_dir():
        return repo
    raise FileNotFoundError(
        "tabwright rulebook not found (neither packaged nor in a repo checkout)"
    )


def rulebook_sha256() -> str:
    """Hash of every rule and profile file, so a run records exactly which rulebook it used."""
    root = rulebook_dir()
    h = hashlib.sha256()
    for f in sorted([*root.glob("rules/**/*.yaml"), *root.glob("profiles/**/*.yaml")]):
        h.update(f.relative_to(root).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()
