"""tabwright command line. JSON out; exit code 0 ok, 1 findings block, 2 input error.

tabwright inspect DATA [--codebook CB] [--id VAR] [--weight VAR] [--out PROFILE.json]
tabwright validate-spec SPEC [--draft]
tabwright approve SPEC --by NAME [--date YYYY-MM-DD] [--drafted-by ...] [--reference TEXT]
tabwright run SPEC --out DIR [--profile default] [--timestamp ISO]
tabwright qa OUT_DIR
tabwright schema [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from tabwright import __version__, netguard, service
from tabwright.service import FLAT_COLUMNS, write_flat

__all__ = ["FLAT_COLUMNS", "main", "write_flat"]


def _print(obj: Any) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n")


def main(argv: list[str] | None = None) -> int:
    netguard.install_if_requested()
    p = argparse.ArgumentParser(prog="tabwright", description="Deterministic survey tabulation")
    p.add_argument("--version", action="version", version=f"tabwright {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("inspect", help="profile a data file (metadata + diagnostics)")
    i.add_argument("data")
    i.add_argument("--codebook")
    i.add_argument("--id")
    i.add_argument("--weight", action="append")
    i.add_argument("--out", help="write the full profile here and print a summary")

    v = sub.add_parser("validate-spec", help="schema + rule checks against the data")
    v.add_argument("spec")
    v.add_argument("--draft", action="store_true", help="do not require spec approval")

    ap = sub.add_parser("approve", help="record a person's approval of the spec (binds its hash)")
    ap.add_argument("spec")
    ap.add_argument("--by", required=True, help="name of the person who approved it")
    ap.add_argument("--date")
    ap.add_argument(
        "--drafted-by",
        default="llm_reviewed_by_human",
        choices=["human", "llm", "llm_reviewed_by_human"],
    )
    ap.add_argument("--reference", default="")

    r = sub.add_parser("run", help="run an approved spec and write outputs")
    r.add_argument("spec")
    r.add_argument("--out", required=True)
    r.add_argument("--profile")
    r.add_argument("--timestamp", help="ISO time recorded in the manifest and workbook")

    q = sub.add_parser("qa", help="check a finished run's outputs")
    q.add_argument("out_dir")

    sc = sub.add_parser("schema", help="print (or write) the tabulation spec JSON Schema")
    sc.add_argument("--out", help="write the schema to this file and print its path")

    a = p.parse_args(argv)
    if a.cmd == "inspect":
        code, payload = service.inspect_data(a.data, a.codebook, a.id, a.weight, a.out)
    elif a.cmd == "validate-spec":
        code, payload = service.validate_spec(a.spec, a.draft)
    elif a.cmd == "approve":
        code, payload = service.approve_spec(a.spec, a.by, a.date, a.drafted_by, a.reference)
    elif a.cmd == "run":
        code, payload = service.run_spec(a.spec, a.out, a.profile, a.timestamp)
    elif a.cmd == "qa":
        code, payload = service.qa_outputs(a.out_dir)
    else:
        code, payload = service.spec_schema()
        if a.out:
            try:
                target = service.output_path(a.out)
            except service.OutputLocationError as e:
                _print({"status": "error", "error": str(e)})
                return 2
            service.write_json(target, payload)
            payload = {"status": "ok", "schema": str(target)}
    _print(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
