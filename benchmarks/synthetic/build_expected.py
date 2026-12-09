"""Build expected.json for a synthetic study from data.csv + codebook.csv + study_def.json.

Usage (from repo root):
    .venv/bin/python benchmarks/synthetic/build_expected.py benchmarks/synthetic/study_a_weighted_brand

Every number is computed twice (reference.Vectorised and reference.Looped). The script
aborts without writing if any number differs by more than 1e-9 relative, or any
status/reason/letter differs. It also warns about values sitting close to a decision
boundary (adjusted p near 0.05, bases near 30) so a harness tolerance cannot flip a letter.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reference as R  # noqa: E402

REL = 1e-9


def cmp(a, b, path="$"):
    errs = []
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            errs.append(f"{path}: keys differ {sorted(set(a) ^ set(b))}")
        for k in set(a) & set(b):
            errs += cmp(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            errs.append(f"{path}: len {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            errs += cmp(x, y, f"{path}[{i}]")
    elif isinstance(a, bool) or isinstance(b, bool):
        if bool(a) != bool(b):
            errs.append(f"{path}: {a!r} != {b!r}")
    elif a is None or b is None or isinstance(a, str) or isinstance(b, str):
        if a != b:
            errs.append(f"{path}: {a!r} != {b!r}")
    else:
        a, b = float(a), float(b)
        if not math.isclose(a, b, rel_tol=REL, abs_tol=1e-300) and not (abs(a) < 1e-12 and abs(b) < 1e-12):
            errs.append(f"{path}: {a!r} != {b!r}")
    return errs


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(study_dir):
    sd = Path(study_dir)
    study = json.loads((sd / "study_def.json").read_text())
    cb = R.load_codebook(sd / "codebook.csv")
    ctx = R.Ctx(str(sd / "data.csv"), cb, study)
    assert R.selftest()
    V, L = R.Vectorised(ctx), R.Looped(ctx)
    letter_of = R.assign_letters(study)

    out = {
        "schema_version": "tabwright-benchmark-expected/1",
        "study_id": study["study_id"],
        "description": study["description"],
        "data_sha256": sha256(sd / "data.csv"),
        "codebook_sha256": sha256(sd / "codebook.csv"),
        "conventions": study["conventions"],
        "weight_var": study.get("weight_var"),
        "universe": {},
        "banner": {
            "columns": [dict(c, letter=letter_of.get(c["id"])) for c in study["banner"]["columns"]],
            "groups": study["banner"]["groups"],
        },
        "profiling_expectations": study.get("profiling_expectations", []),
        "tables": [],
    }
    # universe two ways
    uv = {"rows_in_file": int(V.n), "respondents_in_universe": int(V.U.sum()), "weighted_total": float(V.w.sum())}
    ul = {"rows_in_file": len(L.rows), "respondents_in_universe": len(L.resp), "weighted_total": sum(w for w, _ in L.resp)}
    errs = cmp(uv, ul, "$.universe")
    out["universe"] = uv | {"excluded_nonpositive_or_missing_weight": int(V.n - V.U.sum())}

    near = []
    for t in study["tables"]:
        rv = V.compute_table(t)
        rl = L.compute_table(t)
        errs += cmp(rv, rl, f"$.{t['id']}")
        tab = {k: v for k, v in t.items()}
        tab.update(rv)
        tab["letters"] = R.letters_from_tests(rv["tests"], letter_of)
        tl = R.letters_from_tests(rl["tests"], letter_of)
        if tab["letters"] != tl:
            errs.append(f"{t['id']} letters differ")
        if "mean_tests" in rv:
            tab["mean_letters"] = R.letters_from_tests(rv["mean_tests"], letter_of, "mean_a", "mean_b")
        if "nps_tests" in rv:
            tab["nps_letters"] = R.letters_from_tests(rv["nps_tests"], letter_of, "nps_a", "nps_b")
        for key in ("tests", "mean_tests", "nps_tests"):
            for r in rv.get(key, []):
                if r.get("p_adj") is not None and abs(r["p_adj"] - 0.05) < 2e-3:
                    near.append(f"{t['id']} {r['row']} {r['col_a']}-{r['col_b']} p_adj={r['p_adj']:.5f}")
                for side in ("a", "b"):
                    n_, e_ = r.get(f"n_{side}"), r.get(f"e_{side}")
                    if e_ is not None and abs(e_ - 30) < 0.05:
                        near.append(f"{t['id']} {r['row']} e_{side}={e_}")
        out["tables"].append(tab)

    if errs:
        print("MISMATCH between vectorised and looped implementations:")
        print("\n".join(errs[:50]))
        sys.exit(1)
    if near:
        print("WARNING values near a decision boundary:\n  " + "\n  ".join(near))
    out["verification"] = {
        "method": "every number computed by two independent implementations (numpy masks vs csv+loops; "
                  "scipy norm.sf vs math.erfc; stats.t.sf vs special.stdtr; vectorised vs step-up-loop BH); "
                  "agreement rel 1e-9; formulas self-tested against research/statistical_methods_review.md E3, E4b, E4c, E6, E8, E10",
        "near_boundary": near,
    }
    (sd / "expected.json").write_text(json.dumps(out, indent=1, allow_nan=False) + "\n")
    n_tests = sum(len(t.get(k, [])) for t in out["tables"] for k in ("tests", "mean_tests", "nps_tests"))
    n_sig = sum(1 for t in out["tables"] for k in ("tests", "mean_tests", "nps_tests") for r in t.get(k, []) if r["significant"])
    by_reason = {}
    for t in out["tables"]:
        for k in ("tests", "mean_tests", "nps_tests"):
            for r in t.get(k, []):
                by_reason[r["reason"] or "tested"] = by_reason.get(r["reason"] or "tested", 0) + 1
    print(f"OK {study['study_id']}: {len(out['tables'])} tables, {n_tests} pair records, {n_sig} significant; {by_reason}")


if __name__ == "__main__":
    main(sys.argv[1])
