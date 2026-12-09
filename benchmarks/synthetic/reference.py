"""Independent reference calculator for tabwright synthetic benchmarks.

Written by the QA/red-team role from research/*.md only (no engine code read).
Two implementations of every number:

* ``Vectorised`` — pandas/numpy boolean masks and array sums.
* ``Looped``     — csv module + plain Python loops over respondents, math.erfc for
                   normal p-values, an explicit step-up loop for Benjamini-Hochberg.

``build_expected.py`` runs both and refuses to write expected.json unless every
number agrees to 1e-9 (relative) and every status/letter is identical.

Formulas (research/statistical_methods_review.md):
  W = Σw, S = Σw², e = W²/S                                     (STAT-R01, E1)
  p0 = (W_a p_a + W_b p_b)/(W_a + W_b)                           (STAT-R04)
  z = (p_a − p_b)/sqrt(p0(1−p0)[S_a/W_a² + S_b/W_b² − 2 S_ab/(W_a W_b)])
      → equals the pooled Kish-e z when S_ab = 0               (STAT-R03/R06/R07)
  m = Σwx/W, s² = [Σw(x−m)²/W]·e/(e−1), SE² = s²/e              (STAT-R12)
  Welch t = (m_a−m_b)/sqrt(SE_a²+SE_b²),
      df = (SE_a²+SE_b²)² / (SE_a⁴/(e_a−1) + SE_b⁴/(e_b−1))     (STAT-R11)
  NPS = 100(pP − pD), Var = (pP + pD − (pP−pD)²)/e               (STAT-R15, METH-R14)
  BH = R p.adjust("BH") within row × banner group                (K8, STAT-R16)
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import special, stats

ALPHA = 0.05
MIN_N = 30
MIN_E = 30
VAR_EPS = 1e-12

# --------------------------------------------------------------------------- helpers


def parse_codes(s: str) -> dict:
    """'1=Male;2=Female' -> {1: 'Male', 2: 'Female'}"""
    out = {}
    if not isinstance(s, str) or not s.strip():
        return out
    for part in s.split(";"):
        if not part.strip():
            continue
        k, _, v = part.partition("=")
        out[int(float(k))] = v
    return out


def load_codebook(path) -> dict:
    cb = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cb[r["variable"]] = {
                "label": r["label"],
                "question_type": r["question_type"],
                "codes": parse_codes(r["value_codes"]),
                "missing": parse_codes(r.get("missing_codes", "")),
                "mr_group": r["multi_response_group"],
            }
    return cb


def letters_for(n: int) -> list[str]:
    """A..Z, AA, AB, ... (K11: letters continue across groups)."""
    out = []
    for i in range(n):
        s, k = "", i
        while True:
            s = chr(65 + k % 26) + s
            k = k // 26 - 1
            if k < 0:
                break
        out.append(s)
    return out


def bh_vector(p: list[float]) -> list[float]:
    """R p.adjust(method='BH'), vectorised."""
    if not p:
        return []
    p = np.asarray(p, float)
    m = p.size
    o = np.argsort(p)[::-1]
    ro = np.argsort(o)
    i = np.arange(m, 0, -1)
    q = np.minimum(1.0, np.minimum.accumulate(m / i * p[o]))
    return list(q[ro])


def bh_loop(p: list[float]) -> list[float]:
    """Explicit step-up loop; same definition as R p.adjust BH."""
    m = len(p)
    idx = sorted(range(m), key=lambda k: p[k])
    adj = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        k = idx[rank - 1]
        val = p[k] * m / rank
        if val < running:
            running = val
        adj[k] = min(1.0, running)
    return adj


# --------------------------------------------------------------------------- shared definition logic


@dataclass
class Ctx:
    data_path: str
    codebook: dict
    study: dict  # study_def.json


def filter_eval_row(flt, row_get) -> bool:
    """Tiny filter language used only in study_def.json: {"var":X,"in":[..]}, {"var":X,"eq":v}, {"all":true},
    {"and":[...]}, {"or":[...]}. A blank value never satisfies `in`/`eq` (Kleene unknown -> excluded)."""
    if flt is None or flt.get("all"):
        return True
    if "and" in flt:
        return all(filter_eval_row(f, row_get) for f in flt["and"])
    if "or" in flt:
        return any(filter_eval_row(f, row_get) for f in flt["or"])
    v = row_get(flt["var"])
    if v is None:
        return False
    if "in" in flt:
        return v in flt["in"]
    if "eq" in flt:
        return v == flt["eq"]
    raise ValueError(flt)


# =========================================================================== VECTORISED


class Vectorised:
    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        df = pd.read_csv(ctx.data_path, dtype=str, keep_default_na=False)
        self.df_raw = df
        st = ctx.study
        wvar = st.get("weight_var")
        num = {}
        for c in df.columns:
            s = df[c].replace("", np.nan)
            num[c] = pd.to_numeric(s, errors="coerce").to_numpy(float)
        self.num = num
        if wvar:
            w = num[wvar]
            keep = np.isfinite(w) & (w > 0)
        else:
            w = np.ones(len(df))
            keep = np.ones(len(df), bool)
        self.U = keep
        self.w = np.where(keep, w, 0.0)
        self.n = len(df)

    def col(self, v):
        return self.num[v]

    def filt(self, flt):
        if flt is None or flt.get("all"):
            return np.ones(self.n, bool)
        if "and" in flt:
            m = np.ones(self.n, bool)
            for f in flt["and"]:
                m &= self.filt(f)
            return m
        if "or" in flt:
            m = np.zeros(self.n, bool)
            for f in flt["or"]:
                m |= self.filt(f)
            return m
        x = self.col(flt["var"])
        if "in" in flt:
            return np.isin(x, np.asarray(flt["in"], float)) & np.isfinite(x)
        return (x == flt["eq"]) & np.isfinite(x)

    def wsum(self, m):
        return float(self.w[m].sum()), float((self.w[m] ** 2).sum())

    # ---------------- table base and row indicators
    def table_masks(self, t):
        cb = self.ctx.codebook
        U = self.U
        asked = U & self.filt(t.get("filter"))
        kind = t["kind"]
        if kind in ("single", "scale", "nps", "numeric"):
            v = t["variable"]
            x = self.col(v)
            codes = np.asarray(list(cb[v]["codes"].keys()), float)
            miss = np.asarray(list(cb[v]["missing"].keys()), float)
            nonblank = np.isfinite(x)
            is_miss = np.isin(x, miss) & nonblank
            if kind == "numeric":
                is_code = nonblank & ~is_miss
            else:
                is_code = np.isin(x, codes) & nonblank
            answering = asked & (is_code | is_miss)
            valid = asked & is_code
            ooc = asked & nonblank & ~is_code & ~is_miss
            blank = asked & ~nonblank
        else:  # multi
            mem = t["members"]
            X = np.vstack([self.col(m) for m in mem])
            anyvalid = np.isfinite(X).any(axis=0)
            answering = asked & anyvalid
            valid = answering
            ooc = np.zeros(self.n, bool)
            blank = asked & ~anyvalid
            x = None
        bd = t["base_definition"]
        base = {"total": U.copy(), "asked": asked, "answering": answering, "valid": valid}[bd]
        if bd in ("total", "asked") and ooc.any():
            raise ValueError(f"{t['id']}: out-of-codeframe values inside a total/asked base are not modelled")
        rows = {}
        for r in t["rows"]:
            rid = r["id"]
            if r.get("special") == "blank_or_not_asked":
                rows[rid] = base & ~answering & ~ooc
            elif kind == "multi":
                ms = r["members"]
                ind = np.zeros(self.n, bool)
                for m_ in ms:
                    ind |= self.col(m_) == t.get("counted_value", 1)
                rows[rid] = base & ind
            else:
                rows[rid] = base & np.isin(x, np.asarray(r["codes"], float)) & np.isfinite(x)
        stats_base = None
        if t.get("stats") or kind in ("numeric", "nps"):
            stats_base = valid & np.isin(x, np.asarray(t.get("stats_codes", []), float)) if t.get("stats_codes") else valid
        return base, rows, stats_base, x, {"ooc": ooc, "blank": blank}

    def column_mask(self, c):
        return self.filt(c["definition"])

    # ---------------- compute
    def compute_table(self, t):
        banner = self.ctx.study["banner"]
        base, rows, sbase, x, extra = self.table_masks(t)
        cols = {}
        for c in banner["columns"]:
            cm = self.column_mask(c)
            b = base & cm
            W, S = self.wsum(b)
            cell = {
                "unweighted_base": int(b.sum()),
                "weighted_base": W,
                "effective_base": (W * W / S) if S > 0 else None,
                "rows": {},
            }
            for r in t["rows"]:
                rm = rows[r["id"]] & cm
                Wr, _ = self.wsum(rm)
                cell["rows"][r["id"]] = {
                    "unweighted_count": int(rm.sum()),
                    "weighted_count": Wr,
                    "pct": (100.0 * Wr / W) if W > 0 else None,
                }
            if sbase is not None and t["kind"] != "nps":
                sb = sbase & cm
                cell["stats"] = self.mean_stats(sb, x)
            if t["kind"] == "nps":
                cell["nps"] = self.nps_stats(sbase & cm, x)
            cols[c["id"]] = cell
        out = {"columns": cols}
        out["tests"] = self.prop_tests(t, base, rows)
        if sbase is not None and t["kind"] != "nps":
            out["mean_tests"] = self.mean_tests(sbase, x)
        if t["kind"] == "nps":
            out["nps_tests"] = self.nps_tests(sbase, x)
        return out

    def mean_stats(self, m, x):
        w = self.w[m]
        xv = x[m]
        n = int(m.sum())
        W = float(w.sum())
        if n == 0 or W <= 0:
            return {"unweighted_base": n, "weighted_base": W, "effective_base": None, "mean": None, "sd": None, "se": None}
        S = float((w**2).sum())
        e = W * W / S
        mean = float((w * xv).sum() / W)
        if e <= 1:
            return {"unweighted_base": n, "weighted_base": W, "effective_base": e, "mean": mean, "sd": None, "se": None}
        s2 = float((w * (xv - mean) ** 2).sum() / W * e / (e - 1))
        return {"unweighted_base": n, "weighted_base": W, "effective_base": e, "mean": mean,
                "sd": math.sqrt(s2), "se": math.sqrt(s2 / e)}

    def nps_stats(self, m, x):
        w = self.w[m]
        xv = x[m]
        W = float(w.sum())
        if W <= 0:
            return {"unweighted_base": 0, "weighted_base": 0.0, "effective_base": None, "nps": None, "se": None,
                    "p_promoter": None, "p_detractor": None}
        e = W * W / float((w**2).sum())
        pP = float(w[xv >= 9].sum() / W)
        pD = float(w[xv <= 6].sum() / W)
        var = (pP + pD - (pP - pD) ** 2) / e
        return {"unweighted_base": int(m.sum()), "weighted_base": W, "effective_base": e,
                "nps": 100 * (pP - pD), "se": 100 * math.sqrt(var), "p_promoter": pP, "p_detractor": pD}

    def groups(self):
        b = self.ctx.study["banner"]
        cmap = {c["id"]: c for c in b["columns"]}
        for g in b["groups"]:
            yield g, [cmap[cid] for cid in g["columns"]]

    def eligibility(self, na, nb, ea, eb):
        if na == 0 or nb == 0:
            return "zero_base"
        if na < MIN_N or nb < MIN_N:
            return "below_min_base"
        if ea is None or eb is None or ea < MIN_E or eb < MIN_E:
            return "below_min_effective_base"
        return None

    def prop_tests(self, t, base, rows):
        out = []
        tested_rows = [r for r in t["rows"] if r.get("tested")]
        for g, cols in self.groups():
            for r in tested_rows:
                fam = []
                for i in range(len(cols)):
                    for j in range(i + 1, len(cols)):
                        a, b = cols[i], cols[j]
                        ma = base & self.column_mask(a)
                        mb = base & self.column_mask(b)
                        Wa, Sa = self.wsum(ma)
                        Wb, Sb = self.wsum(mb)
                        Wab, Sab = self.wsum(ma & mb)
                        na, nb = int(ma.sum()), int(mb.sum())
                        ea = Wa * Wa / Sa if Sa > 0 else None
                        eb = Wb * Wb / Sb if Sb > 0 else None
                        ya = rows[r["id"]] & ma
                        yb = rows[r["id"]] & mb
                        pa = self.wsum(ya)[0] / Wa if Wa > 0 else None
                        pb = self.wsum(yb)[0] / Wb if Wb > 0 else None
                        rec = {"row": r["id"], "group": g["id"], "col_a": a["id"], "col_b": b["id"],
                               "method": "overlap_s_form" if Sab > 0 else "pooled_z_kish",
                               "n_a": na, "n_b": nb, "W_a": Wa, "W_b": Wb, "S_a": Sa, "S_b": Sb,
                               "W_ab": Wab, "S_ab": Sab, "n_ab": int((ma & mb).sum()),
                               "e_a": ea, "e_b": eb, "p_a": pa, "p_b": pb,
                               "p0": None, "z": None, "p_raw": None, "p_adj": None, "significant": False}
                        reason = self.eligibility(na, nb, ea, eb)
                        if reason is None:
                            p0 = (Wa * pa + Wb * pb) / (Wa + Wb)
                            rec["p0"] = p0
                            if p0 <= 0 or p0 >= 1:
                                reason = "p0_degenerate"
                            else:
                                f = Sa / Wa**2 + Sb / Wb**2 - 2 * Sab / (Wa * Wb)
                                if f <= VAR_EPS:
                                    reason = "zero_variance"
                                else:
                                    z = (pa - pb) / math.sqrt(p0 * (1 - p0) * f)
                                    rec["z"] = z
                                    rec["p_raw"] = float(2 * stats.norm.sf(abs(z)))
                        rec["status"] = "tested" if reason is None else "not_tested"
                        rec["reason"] = reason
                        out.append(rec)
                        if reason is None:
                            fam.append(rec)
                adj = bh_vector([f["p_raw"] for f in fam])
                for f, q in zip(fam, adj):
                    f["p_adj"] = float(q)
                    f["family_size"] = len(fam)
                    f["significant"] = bool(q <= ALPHA)
        return out

    def mean_tests(self, sbase, x):
        out = []
        for g, cols in self.groups():
            fam = []
            for i in range(len(cols)):
                for j in range(i + 1, len(cols)):
                    a, b = cols[i], cols[j]
                    ma = sbase & self.column_mask(a)
                    mb = sbase & self.column_mask(b)
                    sa, sb = self.mean_stats(ma, x), self.mean_stats(mb, x)
                    rec = {"row": "__mean", "group": g["id"], "col_a": a["id"], "col_b": b["id"], "method": "welch_t_kish",
                           "n_a": sa["unweighted_base"], "n_b": sb["unweighted_base"],
                           "e_a": sa["effective_base"], "e_b": sb["effective_base"],
                           "mean_a": sa["mean"], "mean_b": sb["mean"], "se_a": sa["se"], "se_b": sb["se"],
                           "t": None, "df": None, "p_raw": None, "p_adj": None, "significant": False}
                    if g.get("overlapping"):
                        reason = "unsupported_method"
                    else:
                        reason = self.eligibility(sa["unweighted_base"], sb["unweighted_base"], sa["effective_base"], sb["effective_base"])
                    if reason is None:
                        va, vb = sa["se"] ** 2, sb["se"] ** 2
                        if va + vb <= VAR_EPS:
                            reason = "zero_variance"
                        else:
                            tt = (sa["mean"] - sb["mean"]) / math.sqrt(va + vb)
                            df = (va + vb) ** 2 / (va**2 / (sa["effective_base"] - 1) + vb**2 / (sb["effective_base"] - 1))
                            rec["t"], rec["df"] = tt, df
                            rec["p_raw"] = float(2 * stats.t.sf(abs(tt), df))
                    rec["status"] = "tested" if reason is None else ("unsupported_method" if reason == "unsupported_method" else "not_tested")
                    rec["reason"] = reason
                    out.append(rec)
                    if reason is None:
                        fam.append(rec)
            for f, q in zip(fam, bh_vector([f["p_raw"] for f in fam])):
                f["p_adj"] = float(q)
                f["family_size"] = len(fam)
                f["significant"] = bool(q <= ALPHA)
        return out

    def nps_tests(self, sbase, x):
        out = []
        for g, cols in self.groups():
            fam = []
            for i in range(len(cols)):
                for j in range(i + 1, len(cols)):
                    a, b = cols[i], cols[j]
                    ma = sbase & self.column_mask(a)
                    mb = sbase & self.column_mask(b)
                    sa, sb = self.nps_stats(ma, x), self.nps_stats(mb, x)
                    rec = {"row": "__nps", "group": g["id"], "col_a": a["id"], "col_b": b["id"], "method": "nps_multinomial_z",
                           "n_a": sa["unweighted_base"], "n_b": sb["unweighted_base"],
                           "e_a": sa["effective_base"], "e_b": sb["effective_base"],
                           "nps_a": sa["nps"], "nps_b": sb["nps"], "z": None, "p_raw": None, "p_adj": None, "significant": False}
                    reason = "unsupported_method" if g.get("overlapping") else self.eligibility(
                        sa["unweighted_base"], sb["unweighted_base"], sa["effective_base"], sb["effective_base"])
                    if reason is None:
                        v = (sa["se"] / 100) ** 2 + (sb["se"] / 100) ** 2
                        if v <= VAR_EPS:
                            reason = "zero_variance"
                        else:
                            z = (sa["nps"] - sb["nps"]) / 100 / math.sqrt(v)
                            rec["z"] = z
                            rec["p_raw"] = float(2 * stats.norm.sf(abs(z)))
                    rec["status"] = "tested" if reason is None else ("unsupported_method" if reason == "unsupported_method" else "not_tested")
                    rec["reason"] = reason
                    out.append(rec)
                    if reason is None:
                        fam.append(rec)
            for f, q in zip(fam, bh_vector([f["p_raw"] for f in fam])):
                f["p_adj"] = float(q)
                f["family_size"] = len(fam)
                f["significant"] = bool(q <= ALPHA)
        return out


# =========================================================================== LOOPED


class Looped:
    """Same definitions, written independently as respondent loops over csv rows."""

    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        with open(ctx.data_path, newline="", encoding="utf-8") as f:
            self.rows = list(csv.DictReader(f))
        wvar = ctx.study.get("weight_var")
        self.resp = []
        for r in self.rows:
            if wvar:
                raw = r[wvar].strip()
                if raw == "":
                    continue
                w = float(raw)
                if not (w > 0):
                    continue
            else:
                w = 1.0
            vals = {}
            for k, v in r.items():
                v = v.strip()
                vals[k] = None if v == "" else float(v)
            self.resp.append((w, vals))

    def in_col(self, vals, c):
        return filter_eval_row(c["definition"], lambda k: vals.get(k))

    def classify(self, t, vals):
        """Return (in_total, in_asked, in_answering, in_valid, value_or_None)."""
        cb = self.ctx.codebook
        asked = filter_eval_row(t.get("filter"), lambda k: vals.get(k))
        if t["kind"] == "multi":
            anyv = any(vals[m] is not None for m in t["members"])
            return True, asked, asked and anyv, asked and anyv, None
        v = vals[t["variable"]]
        codes = cb[t["variable"]]["codes"]
        miss = cb[t["variable"]]["missing"]
        if v is None:
            return True, asked, False, False, None
        if v in miss:
            return True, asked, asked, False, v
        if t["kind"] == "numeric" or v in codes:
            return True, asked, asked, asked, v
        return True, asked, False, False, v  # out-of-codeframe

    def in_base(self, t, vals):
        tot, ask, ans, val, _ = self.classify(t, vals)
        return {"total": tot, "asked": ask, "answering": ans, "valid": val}[t["base_definition"]]

    def row_hit(self, t, r, vals):
        if r.get("special") == "blank_or_not_asked":
            _, _, ans, _, _ = self.classify(t, vals)
            return not ans
        if t["kind"] == "multi":
            cv = t.get("counted_value", 1)
            return any(vals[m] == cv for m in r["members"])
        v = vals[t["variable"]]
        return v is not None and v in r["codes"]

    def in_stats(self, t, vals):
        _, _, _, val, v = self.classify(t, vals)
        if not val:
            return False
        if t.get("stats_codes"):
            return v in t["stats_codes"]
        return True

    @staticmethod
    def acc(items):
        W = S = 0.0
        n = 0
        for w in items:
            W += w
            S += w * w
            n += 1
        return n, W, S

    def compute_table(self, t):
        banner = self.ctx.study["banner"]
        cols = {}
        for c in banner["columns"]:
            members = [(w, v) for (w, v) in self.resp if self.in_base(t, v) and self.in_col(v, c)]
            n, W, S = self.acc(w for w, _ in members)
            cell = {"unweighted_base": n, "weighted_base": W, "effective_base": (W * W / S) if S > 0 else None, "rows": {}}
            for r in t["rows"]:
                hit = [(w, v) for (w, v) in members if self.row_hit(t, r, v)]
                k, Wr, _ = self.acc(w for w, _ in hit)
                cell["rows"][r["id"]] = {"unweighted_count": k, "weighted_count": Wr, "pct": (100.0 * Wr / W) if W > 0 else None}
            sm = [(w, v[t["variable"]]) for (w, v) in self.resp
                  if t.get("variable") and self.in_stats(t, v) and self.in_col(v, c)] if (t.get("stats") or t["kind"] in ("numeric", "nps")) else None
            if sm is not None and t["kind"] != "nps":
                cell["stats"] = self.mean_stats(sm)
            if t["kind"] == "nps":
                cell["nps"] = self.nps_stats(sm)
            cols[c["id"]] = cell
        out = {"columns": cols, "tests": self.prop_tests(t)}
        if (t.get("stats") or t["kind"] == "numeric") and t["kind"] != "nps":
            out["mean_tests"] = self.pair_tests(t, "mean")
        if t["kind"] == "nps":
            out["nps_tests"] = self.pair_tests(t, "nps")
        return out

    @staticmethod
    def mean_stats(sm):
        n = len(sm)
        W = sum(w for w, _ in sm)
        if n == 0 or W <= 0:
            return {"unweighted_base": n, "weighted_base": W, "effective_base": None, "mean": None, "sd": None, "se": None}
        S = sum(w * w for w, _ in sm)
        e = W * W / S
        m = sum(w * x for w, x in sm) / W
        if e <= 1:
            return {"unweighted_base": n, "weighted_base": W, "effective_base": e, "mean": m, "sd": None, "se": None}
        ss = 0.0
        for w, x in sm:
            ss += w * (x - m) * (x - m)
        s2 = ss / W * e / (e - 1)
        return {"unweighted_base": n, "weighted_base": W, "effective_base": e, "mean": m, "sd": s2 ** 0.5, "se": (s2 / e) ** 0.5}

    @staticmethod
    def nps_stats(sm):
        W = sum(w for w, _ in sm)
        if W <= 0:
            return {"unweighted_base": 0, "weighted_base": 0.0, "effective_base": None, "nps": None, "se": None,
                    "p_promoter": None, "p_detractor": None}
        S = sum(w * w for w, _ in sm)
        e = W * W / S
        P = sum(w for w, x in sm if x in (9.0, 10.0)) / W
        D = sum(w for w, x in sm if x in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)) / W
        return {"unweighted_base": len(sm), "weighted_base": W, "effective_base": e, "nps": 100 * (P - D),
                "se": 100 * ((P + D - (P - D) ** 2) / e) ** 0.5, "p_promoter": P, "p_detractor": D}

    def _groups(self):
        b = self.ctx.study["banner"]
        cmap = {c["id"]: c for c in b["columns"]}
        return [(g, [cmap[c] for c in g["columns"]]) for g in b["groups"]]

    @staticmethod
    def _elig(na, nb, ea, eb):
        if na == 0 or nb == 0:
            return "zero_base"
        if min(na, nb) < MIN_N:
            return "below_min_base"
        if ea is None or eb is None or min(ea, eb) < MIN_E:
            return "below_min_effective_base"
        return None

    @staticmethod
    def pnorm2(z):
        return math.erfc(abs(z) / math.sqrt(2.0))

    def prop_tests(self, t):
        out = []
        base_resp = [(i, w, v) for i, (w, v) in enumerate(self.resp) if self.in_base(t, v)]
        for g, cols in self._groups():
            colsets = {c["id"]: {i for i, w, v in base_resp if self.in_col(v, c)} for c in cols}
            wmap = {i: w for i, w, v in base_resp}
            vmap = {i: v for i, w, v in base_resp}
            for r in [r for r in t["rows"] if r.get("tested")]:
                fam = []
                for i in range(len(cols)):
                    for j in range(i + 1, len(cols)):
                        A, B = colsets[cols[i]["id"]], colsets[cols[j]["id"]]
                        na, Wa, Sa = self.acc(wmap[k] for k in A)
                        nb, Wb, Sb = self.acc(wmap[k] for k in B)
                        nab, Wab, Sab = self.acc(wmap[k] for k in (A & B))
                        ea = Wa * Wa / Sa if Sa > 0 else None
                        eb = Wb * Wb / Sb if Sb > 0 else None
                        ya = sum(wmap[k] for k in A if self.row_hit(t, r, vmap[k]))
                        yb = sum(wmap[k] for k in B if self.row_hit(t, r, vmap[k]))
                        pa = ya / Wa if Wa > 0 else None
                        pb = yb / Wb if Wb > 0 else None
                        rec = {"row": r["id"], "group": g["id"], "col_a": cols[i]["id"], "col_b": cols[j]["id"],
                               "method": "overlap_s_form" if Sab > 0 else "pooled_z_kish",
                               "n_a": na, "n_b": nb, "W_a": Wa, "W_b": Wb, "S_a": Sa, "S_b": Sb, "W_ab": Wab, "S_ab": Sab,
                               "n_ab": nab, "e_a": ea, "e_b": eb, "p_a": pa, "p_b": pb, "p0": None, "z": None,
                               "p_raw": None, "p_adj": None, "significant": False}
                        reason = self._elig(na, nb, ea, eb)
                        if reason is None:
                            p0 = (ya + yb) / (Wa + Wb)  # algebraically = (Wa pa + Wb pb)/(Wa+Wb)
                            rec["p0"] = p0
                            if p0 <= 0 or p0 >= 1:
                                reason = "p0_degenerate"
                            else:
                                # variance via explicit covariance terms
                                var_a = p0 * (1 - p0) * Sa / (Wa * Wa)
                                var_b = p0 * (1 - p0) * Sb / (Wb * Wb)
                                cov = p0 * (1 - p0) * Sab / (Wa * Wb)
                                v = var_a + var_b - 2 * cov
                                if v <= VAR_EPS * p0 * (1 - p0):
                                    reason = "zero_variance"
                                else:
                                    rec["z"] = (pa - pb) / v ** 0.5
                                    rec["p_raw"] = self.pnorm2(rec["z"])
                        rec["status"] = "tested" if reason is None else "not_tested"
                        rec["reason"] = reason
                        out.append(rec)
                        if reason is None:
                            fam.append(rec)
                for f, q in zip(fam, bh_loop([f["p_raw"] for f in fam])):
                    f["p_adj"] = q
                    f["family_size"] = len(fam)
                    f["significant"] = q <= ALPHA
        return out

    def pair_tests(self, t, what):
        out = []
        for g, cols in self._groups():
            fam = []
            sm = {c["id"]: [(w, v[t["variable"]]) for (w, v) in self.resp if self.in_stats(t, v) and self.in_col(v, c)] for c in cols}
            for i in range(len(cols)):
                for j in range(i + 1, len(cols)):
                    a, b = cols[i]["id"], cols[j]["id"]
                    if what == "mean":
                        sa, sb = self.mean_stats(sm[a]), self.mean_stats(sm[b])
                        rec = {"row": "__mean", "group": g["id"], "col_a": a, "col_b": b, "method": "welch_t_kish",
                               "n_a": sa["unweighted_base"], "n_b": sb["unweighted_base"], "e_a": sa["effective_base"],
                               "e_b": sb["effective_base"], "mean_a": sa["mean"], "mean_b": sb["mean"],
                               "se_a": sa["se"], "se_b": sb["se"], "t": None, "df": None, "p_raw": None, "p_adj": None,
                               "significant": False}
                    else:
                        sa, sb = self.nps_stats(sm[a]), self.nps_stats(sm[b])
                        rec = {"row": "__nps", "group": g["id"], "col_a": a, "col_b": b, "method": "nps_multinomial_z",
                               "n_a": sa["unweighted_base"], "n_b": sb["unweighted_base"], "e_a": sa["effective_base"],
                               "e_b": sb["effective_base"], "nps_a": sa["nps"], "nps_b": sb["nps"], "z": None,
                               "p_raw": None, "p_adj": None, "significant": False}
                    reason = "unsupported_method" if g.get("overlapping") else self._elig(
                        sa["unweighted_base"], sb["unweighted_base"], sa["effective_base"], sb["effective_base"])
                    if reason is None:
                        va, vb = (sa["se"] / (1 if what == "mean" else 100)) ** 2, (sb["se"] / (1 if what == "mean" else 100)) ** 2
                        if va + vb <= VAR_EPS:
                            reason = "zero_variance"
                        elif what == "mean":
                            tt = (sa["mean"] - sb["mean"]) / (va + vb) ** 0.5
                            df = (va + vb) ** 2 / (va * va / (sa["effective_base"] - 1) + vb * vb / (sb["effective_base"] - 1))
                            rec["t"], rec["df"] = tt, df
                            rec["p_raw"] = float(2 * special.stdtr(df, -abs(tt)))  # different routine from stats.t.sf
                        else:
                            z = (sa["nps"] - sb["nps"]) / 100 / (va + vb) ** 0.5
                            rec["z"] = z
                            rec["p_raw"] = self.pnorm2(z)
                    rec["status"] = "tested" if reason is None else ("unsupported_method" if reason == "unsupported_method" else "not_tested")
                    rec["reason"] = reason
                    out.append(rec)
                    if reason is None:
                        fam.append(rec)
            for f, q in zip(fam, bh_loop([f["p_raw"] for f in fam])):
                f["p_adj"] = q
                f["family_size"] = len(fam)
                f["significant"] = q <= ALPHA
        return out


# --------------------------------------------------------------------------- letters


def assign_letters(study):
    """Letter per banner column in banner order, Total excluded (K11/REP-R10)."""
    cols = [c for c in study["banner"]["columns"] if c["group"] != "total"]
    return {c["id"]: L for c, L in zip(cols, letters_for(len(cols)))}


def letters_from_tests(tests, letter_of, value_key_a="p_a", value_key_b="p_b"):
    """cell letters: {row: {col: [letters of lower columns]}}. The higher column carries the lower column's letter."""
    out: dict = {}
    for r in tests:
        if not r.get("significant"):
            continue
        va, vb = r[value_key_a], r[value_key_b]
        hi, lo = (r["col_a"], r["col_b"]) if va > vb else (r["col_b"], r["col_a"])
        out.setdefault(r["row"], {}).setdefault(hi, []).append(letter_of[lo])
    for row in out.values():
        for col in row:
            row[col].sort(key=lambda s: (len(s), s))
    return out


# --------------------------------------------------------------------------- self-test against the statistician's worked examples


def selftest():
    """Reproduce E3, E4b, E4c, E6-weighted and E10 with the formulas above."""
    # E3
    wA = np.r_[np.full(100, 0.6), np.full(100, 1.4)]
    yA = np.r_[np.ones(50), np.zeros(50), np.ones(40), np.zeros(60)]
    wB = np.r_[np.full(75, 0.8), np.full(75, 1.2)]
    yB = np.r_[np.ones(30), np.zeros(45), np.ones(20), np.zeros(55)]
    WA, WB, SA, SB = wA.sum(), wB.sum(), (wA**2).sum(), (wB**2).sum()
    pa, pb = (wA * yA).sum() / WA, (wB * yB).sum() / WB
    p0 = (WA * pa + WB * pb) / (WA + WB)
    z = (pa - pb) / math.sqrt(p0 * (1 - p0) * (SA / WA**2 + SB / WB**2))
    assert abs(z - 2.005443) < 1e-6, z
    # E4b
    nA, nB, nAB = 220, 200, 70
    pa, pb = 95 / 220, 74 / 200
    p0 = (nA * pa + nB * pb) / (nA + nB)
    z = (pa - pb) / math.sqrt(p0 * (1 - p0) * (1 / nA + 1 / nB - 2 * nAB / (nA * nB)))
    assert abs(z - 1.580275) < 1e-6, z
    # E4c reported W/S values
    WA, WB, SA, SB, SAB = 272.5, 174.0, 346.75, 153.2, 70.0
    pa, pb = 0.425688073394495, 0.3804597701149425
    p0 = (WA * pa + WB * pb) / (WA + WB)
    z = (pa - pb) / math.sqrt(p0 * (1 - p0) * (SA / WA**2 + SB / WB**2 - 2 * SAB / (WA * WB)))
    assert abs(z - 1.117859) < 2e-6, z
    # E6 weighted mean SE
    x = np.array([5, 7, 8, 9, 6, 10, 4, 7], float)
    w = np.array([0.5, 1.5, 1, 1, 2, 0.5, 1, 0.5])
    s = Looped.mean_stats(list(zip(w, x)))
    assert abs(s["se"] - 0.717163) < 1e-6 and abs(s["mean"] - 6.8125) < 1e-12, s
    # E6 Welch from summary stats (unweighted special case)
    va, vb = 1.5**2 / 50, 2.0**2 / 60
    t = (7.2 - 6.6) / math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va**2 / 49 + vb**2 / 59)
    assert abs(t - 1.795517) < 1e-6 and abs(df - 106.890636) < 1e-6
    # E10 BH
    pv = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205]
    exp = [0.008, 0.032, 0.0672, 0.0672, 0.0672, 0.08, 0.084571, 0.205]
    for a, b, c in zip(bh_vector(pv), bh_loop(pv), exp):
        assert abs(a - c) < 1e-6 and abs(b - c) < 1e-6
    from statsmodels.stats.multitest import multipletests
    assert np.allclose(multipletests(pv, method="fdr_bh")[1], bh_vector(pv))
    # E8 NPS
    s = Looped.nps_stats([(1.0, 10.0)] * 50 + [(1.0, 7.0)] * 30 + [(1.0, 3.0)] * 20)
    assert abs(s["nps"] - 30) < 1e-12 and abs(s["se"] - 7.810250) < 1e-6
    # letters
    assert letters_for(28)[-2:] == ["AA", "AB"]
    return True
