"""Zip the plugin folder for upload to Claude Cowork or claude.ai (Add > Upload plugin).

    uv run python scripts/build_plugin_zip.py      ->  dist/tabwright-plugin.zip

The archive holds the plugin's contents directly (.claude-plugin/ at the top). Entries are written
in sorted order with a fixed timestamp, so the same plugin gives the same bytes."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
SKIP = {".DS_Store", "__pycache__"}
MAX_FILES, MAX_BYTES = 5000, 200 * 1024 * 1024  # upload limits


def build(out: Path | None = None) -> Path:
    out = out or ROOT / "dist" / "tabwright-plugin.zip"
    files = sorted(f for f in PLUGIN.rglob("*") if f.is_file() and not SKIP.intersection(f.parts))
    if (PLUGIN / "bin").exists():
        raise SystemExit("plugin/bin exists: Cowork refuses a plugin with a top-level bin/")
    if len(files) > MAX_FILES or sum(f.stat().st_size for f in files) > MAX_BYTES:
        raise SystemExit("plugin exceeds the upload limits (5,000 files, 200 MB)")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            info = zipfile.ZipInfo(f.relative_to(PLUGIN).as_posix(), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if f.stat().st_mode & 0o111 else 0o644) << 16
            z.writestr(info, f.read_bytes())
    return out


if __name__ == "__main__":
    path = build()
    print(f"{path} ({path.stat().st_size / 1024:.0f} KB)")
