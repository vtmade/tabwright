"""Third-route cross-checks of expected.json against library routines (run after build_expected.py).

    .venv/bin/python benchmarks/synthetic/crosscheck.py

Checks
  1. Unweighted disjoint pairs: z^2 == scipy chi2_contingency(correction=False) and same p.  (study B)
  2. Unweighted Welch: scipy.stats.ttest_ind(equal_var=False) on raw arrays.                 (study B)
  3. Weighted mean/SD: statsmodels DescrStatsW mean and var(ddof=0)*e/(e-1).                   (study A)
  4. Every proportion z: respondent-level contribution vector a_i = w_i(1[A]/W_A - 1[B]/W_B),
     Var = p0(1-p0) * sum a_i^2 (no S/W shortcut).                                           (A and B)
  5. Every BH family: statsmodels multipletests(method='fdr_bh').                              (A and B)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.weightstats import DescrStatsW

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reference as R  # noqa: E402

fails = 0
checks = 0


def ok(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL", msg)


for sd in ["study_a_weighted_brand", "study_b_unweighted_overlap"]:
    d = HERE / sd
    E = json.loads((d / "expected.json").read_text())
    study = json.loads((d / "study_def.json").read_text())
    cb = R.load_codebook(d / "codebook.csv")
    V = R.Vectorised(R.Ctx(str(d / "data.csv"), cb, study))
    df = pd.read_csv(d / "data.csv")
    colmask = {c["id"]: V.column_mask(c) for c in study["banner"]["columns"]}
    for t in E["tables"]:
        base, rows, sbase, x, _ = V.table_masks(t)
        # 4. contribution-vector variance
        for r in t["tests"]:
            if r["status"] != "tested":
                continue
            A, B = base & colmask[r["col_a"]], base & colmask[r["col_b"]]
            a = V.w * (A / V.w[A].sum() - B / V.w[B].sum())
            y = rows[r["row"]]
            pa, pb = V.w[A & y].sum() / V.w[A].sum(), V.w[B & y].sum() / V.w[B].sum()
            p0 = (V.w[A & y].sum() + V.w[B & y].sum()) / (V.w[A].sum() + V.w[B].sum())
            z = (pa - pb) / math.sqrt(p0 * (1 - p0) * (a**2).sum())
            ok(math.isclose(z, r["z"], rel_tol=1e-9), f"{sd} {t['id']} {r['row']} {r['col_a']}-{r['col_b']} contribution z {z} vs {r['z']}")
            # 1. chi-square identity for unweighted disjoint pairs
            if study["weight_var"] is None and r["n_ab"] == 0:
                tab = np.array([[(A & y).sum(), (B & y).sum()], [(A & ~y).sum(), (B & ~y).sum()]])
                chi, p, _, _ = stats.chi2_contingency(tab, correction=False)
                ok(math.isclose(chi, r["z"] ** 2, rel_tol=1e-9) and math.isclose(p, r["p_raw"], rel_tol=1e-7),
                   f"{sd} {t['id']} chi2 {chi} vs z2 {r['z']**2}")
        # 5. BH families
        for key in ("tests", "mean_tests", "nps_tests"):
            fams = {}
            for r in t.get(key, []):
                if r["status"] == "tested":
                    fams.setdefault((r["row"], r["group"]), []).append(r)
            for fam in fams.values():
                adj = multipletests([r["p_raw"] for r in fam], method="fdr_bh")[1]
                for r, q in zip(fam, adj):
                    ok(math.isclose(q, r["p_adj"], rel_tol=1e-9), f"{sd} {t['id']} BH {q} vs {r['p_adj']}")
        # 2/3. means
        if "mean_tests" in t:
            for cid, c in t["columns"].items():
                m = sbase & colmask[cid]
                if m.sum() < 2:
                    continue
                ds = DescrStatsW(x[m], weights=V.w[m], ddof=0)
                e = c["stats"]["effective_base"]
                ok(math.isclose(ds.mean, c["stats"]["mean"], rel_tol=1e-10), f"{sd} {t['id']} {cid} mean")
                ok(math.isclose(ds.var * e / (e - 1), c["stats"]["sd"] ** 2, rel_tol=1e-9), f"{sd} {t['id']} {cid} sd")
            if study["weight_var"] is None:
                for r in t["mean_tests"]:
                    if r["status"] != "tested":
                        continue
                    xa = x[sbase & colmask[r["col_a"]]]
                    xb = x[sbase & colmask[r["col_b"]]]
                    res = stats.ttest_ind(xa, xb, equal_var=False)
                    ok(math.isclose(res.statistic, r["t"], rel_tol=1e-9) and math.isclose(res.pvalue, r["p_raw"], rel_tol=1e-7),
                       f"{sd} {t['id']} welch {res.statistic} vs {r['t']}")
        # percentages: pandas groupby route for single-variable tables on TOTAL column
        if t["kind"] in ("single", "scale") and t["base_definition"] == "valid":
            sub = df[base]
            wcol = study["weight_var"]
            ww = sub[wcol] if wcol else pd.Series(1.0, index=sub.index)
            tot = ww.sum()
            for row in t["rows"]:
                pct = 100 * ww[sub[t["variable"]].isin(row["codes"])].sum() / tot if tot > 0 else None
                exp = t["columns"]["TOTAL"]["rows"][row["id"]]["pct"]
                ok((pct is None and exp is None) or math.isclose(pct, exp, rel_tol=1e-9), f"{sd} {t['id']} pct {row['id']}")

print(f"{checks} third-route checks, {fails} failures")
sys.exit(1 if fails else 0)
