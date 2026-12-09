"""Build the plugin's release runtime: plugin/runtime/{pyproject.toml, uv.lock, wheels/*.whl}.

1. copy rulebook/{rules,profiles,schema} into src/tabwright/_rulebook (packaged with the wheel)
2. build the tabwright wheel
3. write a runtime project that depends on that wheel (with the mcp extra) and lock it
4. check: wheel version == plugin.json version == tabwright.__version__

Run: uv run python scripts/build_plugin_runtime.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
RUNTIME = PLUGIN / "runtime"
PKG_RULEBOOK = ROOT / "src" / "tabwright" / "_rulebook"


def version() -> str:
    text = (ROOT / "src" / "tabwright" / "__init__.py").read_text()
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not m:
        sys.exit("no __version__")
    return m.group(1)


def main() -> None:
    v = version()
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    proj = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)
    if manifest.get("version") != v or not proj or proj.group(1) != v:
        sys.exit(f"version mismatch: __init__ {v}, plugin.json {manifest.get('version')}, "
                 f"pyproject {proj.group(1) if proj else None}")  # fmt: skip

    if PKG_RULEBOOK.exists():
        shutil.rmtree(PKG_RULEBOOK)
    for part in ("rules", "profiles", "schema"):
        shutil.copytree(ROOT / "rulebook" / part, PKG_RULEBOOK / part)

    if RUNTIME.exists():
        shutil.rmtree(RUNTIME)
    wheels = RUNTIME / "wheels"
    wheels.mkdir(parents=True)
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(wheels), str(ROOT)], check=True)  # noqa: S603,S607 - fixed args, dev tool
    whl = sorted(wheels.glob(f"tabwright-{v}-*.whl"))
    if len(whl) != 1:
        sys.exit(f"expected one wheel for {v}, got {[w.name for w in whl]}")
    shutil.rmtree(PKG_RULEBOOK)
    (wheels / ".gitignore").unlink(missing_ok=True)  # uv build writes "*"; the wheel must ship

    (RUNTIME / "pyproject.toml").write_text(
        f"""[project]
name = "tabwright-runtime"
version = "{v}"
description = "Pinned runtime for the tabwright Claude plugin (generated; do not edit)"
requires-python = ">=3.12,<3.13"
dependencies = ["tabwright[mcp]=={v}"]

[tool.uv]
package = false

[tool.uv.sources]
tabwright = {{ path = "wheels/{whl[0].name}" }}
"""
    )
    subprocess.run(["uv", "lock", "--project", str(RUNTIME)], check=True)  # noqa: S603,S607 - fixed args, dev tool
    print(f"runtime built: {RUNTIME} (tabwright {v}, {whl[0].name})")


if __name__ == "__main__":
    main()
