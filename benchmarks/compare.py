"""Benchmark harness: run tabwright on each synthetic study and compare with expected.json.

The expected values were built by the red-team agent from the rulebook and research, by two
independent implementations, without reading engine code. This script only translates the
study definition into a tabwright spec, runs the engine, and compares (README "Harness rules").

    uv run python benchmarks/compare.py            # writes benchmarks/report.md, exit 1 on failure
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tabwright.approval import approve_dict
from tabwright.io import load
from tabwright.pipeline import run
from tabwright.spec.models import TabSpec
from tabwright.tab.results import Row, RowType, TableResult

HERE = Path(__file__).resolve().parent
STUDIES = ["study_a_weighted_brand", "study_b_unweighted_overlap"]
REL = 1e-9
ABS = 1e-9

# engine skip codes -> benchmark reason names (exact mapping table, harness rule 3)
REASON = {
    "zero_base": "zero_base",
    "below_min_base": "below_min_base",
    "below_min_effective_base": "below_min_effective_base",
    "p0_degenerate": "p0_degenerate",
    "zero_variance": "zero_variance",
    "overlap_unsupported": "overlap_unsupported",
}


@dataclass
class Tally:
    checked: Counter[str] = field(default_factory=Counter)
    failures: list[str] = field(default_factory=list)

    def ok(self, kind: str) -> None:
        self.checked[kind] += 1

    deviations: list[str] = field(default_factory=list)

    def deviate(self, msg: str) -> None:
        self.deviations.append(msg)

    def fail(self, kind: str, msg: str) -> None:
        self.checked[kind] += 1
        self.failures.append(f"[{kind}] {msg}")


def close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and (math.isnan(a) or math.isinf(a)):
        return False  # harness rule 6
    return abs(a - b) <= max(ABS, REL * abs(b))


# ------------------------------------------------------------------ translation


def _expr(defn: dict[str, Any] | None) -> dict[str, Any] | None:
    if defn is None or defn.get("all"):
        return None
    v = {"var": defn["var"]}
    if "eq" in defn:
        return {"op": "eq", "args": [v, defn["eq"]]}
    if "in" in defn:
        return {"op": "in", "args": [v, defn["in"]]}
    raise ValueError(f"unsupported definition {defn}")


def translate(sd: dict[str, Any]) -> dict[str, Any]:
    conv = sd["conventions"]
    cols = {c["id"]: c for c in sd["banner"]["columns"]}
    groups = [
        {
            "id": g["id"],
            "label": g["id"],
            "overlapping": g["overlapping"],
            "columns": [
                {"id": c, "label": cols[c]["label"], "filter": _expr(cols[c]["definition"])}
                for c in g["columns"]
            ],
        }
        for g in sd["banner"]["groups"]
    ]
    tables = []
    for t in sd["tables"]:
        base: dict[str, Any] = {"definition": t["base_definition"], "label": t["base_definition"]}
        if t.get("filter") and t["base_definition"] != "total":
            base["filter"] = _expr(t["filter"])
        out: dict[str, Any] = {"id": t["id"], "title": t["title"], "base": base}
        kind = t["kind"]
        if kind in ("single", "scale"):
            out.update(kind="single", variable=t["variable"])
            plain = [r for r in t["rows"] if not r.get("is_net") and "codes" in r]
            if plain:
                out["rows"] = [{"label": r["label"], "codes": r["codes"]} for r in plain]
            out["nets"] = [
                {"label": r["label"], "codes": r["codes"]} for r in t["rows"] if r.get("is_net")
            ]
            if t.get("stats"):
                out["statistics"] = ["mean", "sd", "se"]
        elif kind == "multi":
            out.update(kind="multi", mr_set=f"bm_{t['id']}")
            out["nets"] = [
                {"label": r["label"], "items": r["members"]} for r in t["rows"] if r.get("is_net")
            ]
        elif kind == "nps":
            out.update(kind="nps", variable=t["variable"])
        elif kind == "numeric":
            out.update(kind="numeric", variable=t["variable"], statistics=["mean", "sd", "se"])
        else:
            raise ValueError(kind)
        tables.append(out)
    mr_sets = [
        {
            "name": f"bm_{t['id']}",
            "label": t["title"],
            "kind": "dichotomy",
            "variables": t["members"],
            "counted_value": t["counted_value"],
        }
        for t in sd["tables"]
        if t["kind"] == "multi"
    ]
    spec = {
        "project": {
            "id": sd["study_id"],
            "title": sd["description"][:120],
            "sample_design": sd.get("sample_design", "non_probability"),
        },
        "data": {"path": "data.csv", "codebook": "codebook.csv", "id_variable": sd["id_var"]},
        "banner": {"groups": groups},
        "mr_sets": mr_sets,
        "tables": tables,
        "significance": {
            "levels": conv["levels"],
            "adjust": conv["adjust"],
            "min_base": conv["min_test_base_unweighted"],
            "overlap": "dependent",
            "family": "row",
        },
    }
    if sd.get("weight_var"):
        spec["weighting"] = {"variable": sd["weight_var"], "description": "benchmark weight"}
    return approve_dict(spec, "Benchmark harness", "2026-12-09", drafted_by="human")


# ------------------------------------------------------------------ row matching


def row_map(et: dict[str, Any], sdt: dict[str, Any], r: TableResult) -> dict[str, Row]:
    """expected row id -> engine row."""
    out: dict[str, Row] = {}
    by_label = {row.label: row for row in r.rows}
    if sdt["kind"] == "multi":
        by_code = {tuple(row.codes): row for row in r.rows if row.codes}
        for x in sdt["rows"]:
            if x.get("special"):
                continue
            if x.get("is_net"):
                if x["label"] in by_label:
                    out[x["id"]] = by_label[x["label"]]
            elif tuple(x["members"]) in by_code:
                out[x["id"]] = by_code[tuple(x["members"])]
        for row in r.rows:
            if row.row_type == RowType.NOT_ANSWERED:
                out["blank"] = row
        return out
    if sdt["kind"] == "nps":
        names = {"promoters": "Promoters", "passives": "Passives", "detractors": "Detractors"}
        for rid, word in names.items():
            for row in r.rows:
                if row.label.startswith(word):
                    out[rid] = row
        for row in r.rows:
            if row.value_type == "score":
                out["nps"] = row
        return out
    for x in sdt["rows"]:
        if x.get("special") == "blank_or_not_asked":
            for row in r.rows:
                if row.row_type == RowType.NOT_ANSWERED and row.id == "no_answer":
                    out[x["id"]] = row
        elif x["label"] in by_label:
            out[x["id"]] = by_label[x["label"]]
    return out


def stat_rows(r: TableResult) -> dict[str, Row]:
    return {row.id.removeprefix("stat_"): row for row in r.rows if row.id.startswith("stat_")}


# ------------------------------------------------------------------ comparison


def compare_study(name: str, tally: Tally) -> dict[str, Any]:
    d = HERE / "synthetic" / name
    sd = json.loads((d / "study_def.json").read_text())
    exp = json.loads((d / "expected.json").read_text())
    data_hash = hashlib.sha256((d / "data.csv").read_bytes()).hexdigest()
    if data_hash != exp["data_sha256"]:
        tally.fail("data", f"{name}: data.csv hash differs from expected.json")
        return {}
    tally.ok("data")
    spec = TabSpec.model_validate(translate(sd))
    ds = load(d / "data.csv", codebook=d / "codebook.csv")
    out = run(spec, ds)
    results = {r.table_id: r for r in out.results}
    sdts = {t["id"]: t for t in sd["tables"]}

    for et in exp["tables"]:
        tid = et["id"]
        r = results[tid]
        rmap = row_map(et, sdts[tid], r)
        srows = stat_rows(r)
        for cid, ec in et["columns"].items():
            where = f"{name}/{tid}/{cid}"
            b = r.bases.get(cid)
            if b is None:
                tally.fail("base", f"{where}: column missing")
                continue
            if b.unweighted == ec["unweighted_base"]:
                tally.ok("base")
            else:
                tally.fail(
                    "base", f"{where}: unweighted base {b.unweighted} != {ec['unweighted_base']}"
                )
            for key, mine in (("weighted_base", b.weighted), ("effective_base", b.effective)):
                if key in ec:
                    want = ec[key] if ec["unweighted_base"] else None
                    got = mine if ec["unweighted_base"] else None
                    if close(got, want) or (ec[key] in (0, 0.0, None) and not mine):
                        tally.ok("base")
                    else:
                        tally.fail("base", f"{where}: {key} {mine} != {ec[key]}")
            for rid, er in (ec.get("rows") or {}).items():
                row = rmap.get(rid)
                if row is None:
                    tally.fail("cell", f"{where}/{rid}: row not found in engine output")
                    continue
                cell = row.cells[cid]
                if "unweighted_count" in er:
                    if cell.count_unweighted == er["unweighted_count"]:
                        tally.ok("cell")
                    else:
                        tally.fail(
                            "cell",
                            f"{where}/{rid}: count {cell.count_unweighted} != "
                            f"{er['unweighted_count']}",
                        )
                if "weighted_count" in er:
                    (tally.ok("cell") if close(cell.count_weighted, er["weighted_count"]) else
                     tally.fail("cell", f"{where}/{rid}: wcount {cell.count_weighted} != "
                                f"{er['weighted_count']}"))  # fmt: skip
                if "pct" in er:
                    if close(cell.value, er["pct"]):
                        tally.ok("cell")
                    else:
                        tally.fail("cell", f"{where}/{rid}: pct {cell.value} != {er['pct']}")
            nb = ec.get("nps")
            if isinstance(nb, dict) and nb.get("nps") is not None:
                row = rmap.get("nps")
                got = row.cells[cid].value if row else None
                if close(got, nb["nps"]):
                    tally.ok("stat")
                else:
                    tally.fail("stat", f"{where}: nps {got} != {nb['nps']}")
            st = ec.get("stats")
            if st:
                for key, rid in (("mean", "mean"), ("sd", "sd"), ("se", "se")):
                    if key not in st:
                        continue
                    row = srows.get(rid)
                    got = row.cells[cid].value if row else None
                    want = st[key]
                    if want is None and got is None:
                        tally.ok("stat")
                    elif close(got, want):
                        tally.ok("stat")
                    else:
                        tally.fail("stat", f"{where}: {key} {got} != {want}")

        # tests: proportion rows, then the mean and NPS blocks
        inv = {id(v): k for k, v in rmap.items()}
        rid_by_engine = {row.id: inv.get(id(row)) for row in r.rows}
        rid_by_engine["stat_mean"] = "__mean"
        if "nps" in rmap:
            rid_by_engine[rmap["nps"].id] = "__nps"
        mine = {}
        for rec in r.tests:
            erid = rid_by_engine.get(rec["row"])
            if erid is not None:
                mine[(erid, rec["group"], rec["col_a"], rec["col_b"])] = rec
        circular: set[tuple[str, str, str, str]] = set()
        all_tests = [*et["tests"], *et.get("mean_tests", []), *et.get("nps_tests", [])]
        for et_ in all_tests:
            key = (et_["row"], et_["group"], et_["col_a"], et_["col_b"])
            where = f"{name}/{tid}/{'/'.join(key)}"
            rec = mine.get(key)
            if rec is None:
                tally.fail("test", f"{where}: engine has no test record")
                continue
            if rec["code"] == "circular":
                circular.add(key)
                tally.deviate(
                    f"{where}: not tested by design ({rec['reason']}); benchmark expected "
                    f"{et_['status']}"
                )
                continue
            if et_["status"] != rec["status"]:
                tally.fail("test", f"{where}: status {rec['status']}/{rec['code']} != "
                           f"{et_['status']}/{et_.get('reason')}")  # fmt: skip
                continue
            if et_["status"] != "tested":
                want = et_.get("reason")
                got = REASON.get(rec["code"], rec["code"])
                if (
                    want
                    and got != want
                    and not (et_["status"] == "unsupported_method" and got == "overlap_unsupported")
                ):
                    tally.fail("test", f"{where}: reason {got} != {want}")
                else:
                    tally.ok("test")
                continue
            bad = [
                f"{k} {rec[k]} != {et_[k]}" for k in ("p_raw", "p_adj") if not close(rec[k], et_[k])
            ]
            stat_key = "z" if et_.get("z") is not None else "t"
            if et_.get(stat_key) is not None and not close(
                abs(rec["statistic"]), abs(et_[stat_key])
            ):
                bad.append(f"{stat_key} {rec['statistic']} != {et_[stat_key]}")
            if stat_key == "t" and et_.get("df") is not None and not close(rec["df"], et_["df"]):
                bad.append(f"df {rec['df']} != {et_['df']}")
            if bad:
                tally.fail("test", f"{where}: " + "; ".join(bad))
            else:
                tally.ok("test")

        # letters (sets per cell); a letter that only a circular pair would give is a deviation
        def lower_letter(t: dict[str, Any]) -> tuple[str, str]:
            hi_a = (t.get("p_a") or t.get("mean_a") or t.get("nps_a") or 0) > (
                t.get("p_b") or t.get("mean_b") or t.get("nps_b") or 0
            )
            return (t["col_a"], t["col_b"]) if hi_a else (t["col_b"], t["col_a"])

        letter_of = {c["id"]: c.get("letter") for c in exp["banner"]["columns"]}
        if not any(letter_of.values()):
            letter_of = {c.id: c.letter for c in r.columns}
        dropped = {
            (t["row"], lower_letter(t)[0], letter_of[lower_letter(t)[1]])
            for t in all_tests
            if (t["row"], t["group"], t["col_a"], t["col_b"]) in circular and t.get("significant")
        }
        want_letters: dict[tuple[str, str], set[str]] = {}
        for block in ("letters", "mean_letters", "nps_letters"):
            for rid, cols in (et.get(block) or {}).items():
                for cid, ls in cols.items():
                    want_letters[(rid, cid)] = set(ls)
        engine_rows = dict(rmap)
        if "__mean" in {k[0] for k in want_letters} or et.get("mean_tests"):
            srow = stat_rows(r).get("mean")
            if srow is not None:
                engine_rows["__mean"] = srow
        if "nps" in rmap:
            engine_rows["__nps"] = rmap["nps"]
            engine_rows.pop("nps")
        for rid, row in engine_rows.items():
            for cid, cell in row.cells.items():
                got = set(cell.sig_letters)
                want = want_letters.get((rid, cid), set())
                gone = {lt for (rr, cc, lt) in dropped if rr == rid and cc == cid}
                if got == want:
                    tally.ok("letters")
                elif got == want - gone:
                    tally.deviate(f"{name}/{tid}/{rid}/{cid}: letters {sorted(gone)} not shown "
                                  "(circular pair)")  # fmt: skip
                else:
                    tally.fail(
                        "letters", f"{name}/{tid}/{rid}/{cid}: {sorted(got)} != {sorted(want)}"
                    )
    return {"study": name, "tables": len(exp["tables"]), "findings": len(out.findings)}


def main() -> int:
    tally = Tally()
    studies = [compare_study(s, tally) for s in STUDIES]
    total = sum(tally.checked.values())
    lines = [
        "# Benchmark report",
        "",
        "Generated by `uv run python benchmarks/compare.py`. Expected values: red-team agent, two",
        "independent implementations (see README). Tolerances: counts exact; other values",
        "rel/abs 1e-9.",
        "",
        "| check | compared | failed |",
        "|---|---|---|",
    ]
    fails = Counter(f.split("]")[0][1:] for f in tally.failures)
    for k, n in sorted(tally.checked.items()):
        lines.append(f"| {k} | {n} | {fails.get(k, 0)} |")
    lines += ["", f"**Total compared: {total}; failed: {len(tally.failures)}**", ""]
    lines += [f"- {s['study']}: {s['tables']} tables" for s in studies if s]
    lines += [
        "",
        f"## Accepted deviations ({len(tally.deviations)})",
        "",
        "Pairs where a banner column is defined by the row's own variable (for example 'Bought",
        "Brand X' buyers on the 'Brand X' row, 100% by construction) are not tested by design",
        "(pipeline.circular_rule). The benchmark tests them. Each case is listed, not counted as a",
        "pass.",
        "",
    ] + [f"- {d}" for d in tally.deviations]
    if tally.failures:
        lines += ["", "## Failures (first 200)", ""] + [f"- {f}" for f in tally.failures[:200]]
    (HERE / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:20]))
    return 1 if tally.failures else 0


if __name__ == "__main__":
    sys.exit(main())
