"""Engine interface: CLI and MCP give identical payloads; approval -> run -> QA; privacy and
network guards. The MCP test talks to a real `tabwright-mcp` subprocess over stdio."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from tabwright import cli, mcp_server, netguard, service

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo_brand"
TS = "2026-12-09T12:00:00"


@pytest.fixture
def demo(tmp_path: Path) -> Path:
    shutil.copy(DEMO / "demo_brand.sav", tmp_path / "demo_brand.sav")
    spec = json.loads((DEMO / "spec.json").read_text())
    spec["data"]["path"] = "demo_brand.sav"
    spec.pop("spec_approval", None)
    spec["data"].pop("sha256", None)
    (tmp_path / "spec.json").write_text(json.dumps(spec, indent=2))
    return tmp_path


def cli_json(*argv: str) -> tuple[int, dict[str, Any]]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(list(argv))
    return code, json.loads(buf.getvalue())


def mcp_calls(calls: list[tuple[str, dict[str, Any]]], workdir: Path) -> list[dict[str, Any]]:
    exe = Path(sys.executable).with_name("tabwright-mcp")
    params = StdioServerParameters(
        command=str(exe), args=[], env={**os.environ, "TABWRIGHT_WORKDIR": str(workdir)}
    )

    async def go() -> list[dict[str, Any]]:
        out = []
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            assert {"workspace", "inspect_data", "validate_spec", "approve_spec", "run_tables",
                    "qa_outputs", "spec_schema"} <= names  # fmt: skip
            for name, args in calls:
                res = await s.call_tool(name, args)
                assert not res.is_error, res
                out.append(res.structured_content or json.loads(res.content[0].text))
        return out

    return asyncio.run(go())


def test_approve_run_qa_end_to_end(demo: Path) -> None:
    spec = str(demo / "spec.json")
    code, v = cli_json("validate-spec", spec)
    assert code == 1 and v["status"] == "invalid" and not v["approved"]
    code, blocked = cli_json("run", spec, "--out", str(demo / "out"))
    assert code == 1 and blocked["status"] == "blocked"
    code, a = cli_json("approve", spec, "--by", "Demo Researcher", "--date", "2026-12-09",
                       "--reference", "test")  # fmt: skip
    assert code == 0 and a["status"] == "approved"
    assert json.loads(Path(spec).read_text())["data"]["sha256"] == a["data_sha256"]
    code, r = cli_json("run", spec, "--out", str(demo / "out"), "--timestamp", TS)
    assert code == 0 and r["status"] == "ok" and r["tables"] == 6
    code, q = cli_json("qa", str(demo / "out"))
    assert code == 0 and q["status"] == "pass" and q["numbers_checked"] > 500, q
    assert q["raw_data"] == "unchanged"


@pytest.mark.rules("RPT-REND-001", "QA-ENG-001")
def test_qa_catches_a_tampered_number(demo: Path) -> None:
    spec = str(demo / "spec.json")
    service.approve_spec(spec, "Demo Researcher", "2026-12-09")
    service.run_spec(spec, str(demo / "out"), timestamp=TS)
    xlsx = next((demo / "out").glob("*.xlsx"))
    wb = openpyxl.load_workbook(xlsx)
    ws = wb["T1"]
    cell = next(c for row in ws.iter_rows() for c in row
                if isinstance(c.value, float) and 0 < c.value < 1)  # fmt: skip
    cell.value = cell.value + 0.01
    wb.save(xlsx)
    code, q = service.qa_outputs(str(demo / "out"))
    assert code == 1 and any(p["rule_id"] == "RPT-REND-001" for p in q["problems"])


@pytest.mark.rules("DATA-RAW-001")
def test_qa_catches_changed_raw_data(demo: Path) -> None:
    spec = str(demo / "spec.json")
    service.approve_spec(spec, "Demo Researcher", "2026-12-09")
    service.run_spec(spec, str(demo / "out"), timestamp=TS)
    with (demo / "demo_brand.sav").open("ab") as fh:
        fh.write(b"\0")
    code, q = service.qa_outputs(str(demo / "out"))
    assert code == 1 and q["raw_data"] == "CHANGED"


def test_approval_pins_the_data_file(demo: Path) -> None:
    spec = str(demo / "spec.json")
    service.approve_spec(spec, "Demo Researcher", "2026-12-09")
    with (demo / "demo_brand.sav").open("ab") as fh:
        fh.write(b"\0")
    code, r = service.run_spec(spec, str(demo / "out"))
    assert code in (1, 2) and r["status"] in ("blocked", "error")


@pytest.mark.rules("QA-SEC-001")
def test_cli_and_mcp_return_identical_payloads(demo: Path) -> None:
    spec = str(demo / "spec.json")
    service.approve_spec(spec, "Demo Researcher", "2026-12-09")
    _, c_inspect = cli_json(
        "inspect", str(demo / "demo_brand.sav"), "--out", str(demo / "profile.json")
    )
    _, c_valid = cli_json("validate-spec", spec)
    _, c_qa_missing = cli_json("qa", str(demo / "nothing"))
    m_inspect, m_valid, m_qa_missing = mcp_calls(
        [
            ("inspect_data", {"data": "demo_brand.sav", "profile_out": "profile.json"}),
            ("validate_spec", {"spec": "spec.json"}),
            ("qa_outputs", {"out_dir": "nothing"}),
        ],
        demo,
    )
    assert m_inspect == c_inspect
    assert m_valid == c_valid
    assert m_qa_missing == c_qa_missing and m_qa_missing["status"] == "error"


@pytest.mark.rules("QA-SEC-001")
def test_mcp_server_opens_no_listening_socket(demo: Path) -> None:
    exe = Path(sys.executable).with_name("tabwright-mcp")
    proc = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)  # fmt: skip
    try:
        lsof = shutil.which("lsof")
        if lsof is None:
            pytest.skip("lsof not available")
        res = subprocess.run([lsof, "-a", "-p", str(proc.pid), "-i", "-sTCP:LISTEN"],
                             capture_output=True, text=True, check=False)  # fmt: skip
        assert res.stdout.strip() == "", res.stdout
    finally:
        proc.kill()
        proc.wait()


@pytest.mark.rules("QA-SEC-001")
def test_network_is_blocked() -> None:
    netguard.install()
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    with pytest.raises(netguard.NetworkBlocked):
        s.connect(("203.0.113.1", 80))  # TEST-NET-3, never routable
    s.close()


@pytest.mark.rules("QA-PRIV-001")
def test_profile_withholds_personal_data(tmp_path: Path) -> None:
    df = pd.DataFrame({
        "rid": range(1, 41),
        "email": [f"person{i}@example.com" for i in range(40)],
        "comment": [f"free text answer number {i}" for i in range(40)],
        "q1": [1, 2] * 20,
    })  # fmt: skip
    df.to_csv(tmp_path / "d.csv", index=False)
    (tmp_path / "cb.csv").write_text(
        "variable,label,question_type,value_codes\nrid,ID,numeric,\nemail,Email,open,\n"
        "comment,Any comments?,open,\nq1,Q1,single,1=Yes;2=No\n"
    )
    _, p = service.inspect_data(str(tmp_path / "d.csv"), str(tmp_path / "cb.csv"), "rid",
                                   None, str(tmp_path / "profile.json"))  # fmt: skip
    assert set(p["pii_suspect_columns"]) == {"email", "comment"}
    text = (tmp_path / "profile.json").read_text() + json.dumps(p)
    assert "@example.com" not in text and "free text answer" not in text


def test_map_path_translates_sandbox_paths(tmp_path: Path) -> None:
    """A path from a sandbox that mounts the workspace elsewhere resolves inside the workspace."""
    root = tmp_path / "brand study"
    (root / "tabwright").mkdir(parents=True)
    (root / "demo.sav").write_bytes(b"x")
    assert mcp_server.map_path("demo.sav", root) == root / "demo.sav"
    assert mcp_server.map_path("/sessions/abc/mnt/brand study/demo.sav", root) == root / "demo.sav"
    assert (
        mcp_server.map_path("/sessions/abc/mnt/brand study/tabwright/out", root)
        == root / "tabwright/out"
    )
    assert mcp_server.map_path("/mnt/user-data/demo.sav", root) == root / "demo.sav"
    assert mcp_server.map_path(str(root / "demo.sav"), root) == root / "demo.sav"
    # an unknown sandbox path lands inside the workspace by file name, never outside it
    assert mcp_server.map_path("/nowhere/else/x.sav", root) == root / "x.sav"


def test_workspace_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    proj = tmp_path / "study"
    proj.mkdir()
    (proj / "data.sav").write_bytes(b"x")
    (proj / "notes.bin").write_bytes(b"x")
    monkeypatch.delenv("TABWRIGHT_WORKDIR", raising=False)
    monkeypatch.chdir(tmp_path)
    assert mcp_server.workspace()["confirmed"] is False  # nobody said which folder
    out = mcp_server.workspace(str(proj))
    assert out["confirmed"] is True and out["files"] == ["data.sav"]
    assert Path(out["workspace"]) == proj.resolve()
    assert mcp_server._p("tabwright/spec.json") == str(proj.resolve() / "tabwright/spec.json")
    assert mcp_server.workspace(str(Path.home()))["status"] == "error"
    assert mcp_server.workspace("/")["status"] == "error"
    monkeypatch.setenv("TABWRIGHT_WORKDIR", "${CLAUDE_PROJECT_DIR}")  # host did not substitute
    assert mcp_server.workspace()["confirmed"] is False
