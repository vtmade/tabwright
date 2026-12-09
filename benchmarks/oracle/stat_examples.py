"""Worked examples for research/statistical_methods_review.md (numpy/scipy only for the reference values)."""
import numpy as np
from scipy import stats

np.set_printoptions(precision=6, suppress=True)
Z = stats.norm.ppf(0.975)


def h(t):
    print("\n=== " + t)


# E1 Kish
h("E1 Kish effective base")
w = np.array([0.5, 0.5, 1, 1, 1, 1, 1.5, 1.5, 2, 2])
n = w.size
neff = w.sum() ** 2 / (w**2).sum()
deff = n * (w**2).sum() / w.sum() ** 2
cv = w.std(ddof=0) / w.mean()
print(f"sum w={w.sum()} sum w2={(w**2).sum()} n_eff={neff:.6f} deff={deff:.6f} 1+CV^2(ddof0)={1+cv**2:.6f} eff%={neff/n:.6f}")
print("scale invariance n_eff(w*7)=", (7 * w).sum() ** 2 / ((7 * w) ** 2).sum())

# E2 unweighted column proportions
h("E2 two-sample z, unweighted")
x1, n1, x2, n2 = 120, 300, 90, 300
p1, p2 = x1 / n1, x2 / n2
pp = (x1 + x2) / (n1 + n2)
se_pool = np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
se_unp = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
zp, zu = (p1 - p2) / se_pool, (p1 - p2) / se_unp
cc = 0.5 * (1 / n1 + 1 / n2)
zcc = (abs(p1 - p2) - cc) / se_pool
for nm, z in [("pooled", zp), ("unpooled", zu), ("pooled+Yates", zcc)]:
    print(f"{nm}: z={z:.6f} p={2*stats.norm.sf(abs(z)):.6f}")
tab = np.array([[x1, x2], [n1 - x1, n2 - x2]])
chi, pc, _, _ = stats.chi2_contingency(tab, correction=False)
chic, pcc, _, _ = stats.chi2_contingency(tab, correction=True)
print(f"chi2 no corr={chi:.6f} (z^2={zp**2:.6f}) p={pc:.6f}; chi2 Yates={chic:.6f} (zcc^2={zcc**2:.6f}) p={pcc:.6f}")

# E3 weighted, effective base
h("E3 weighted column proportions, Kish effective base vs linearization")
wA = np.r_[np.full(100, 0.6), np.full(100, 1.4)]
yA = np.r_[np.ones(50), np.zeros(50), np.ones(40), np.zeros(60)]
wB = np.r_[np.full(75, 0.8), np.full(75, 1.2)]
yB = np.r_[np.ones(30), np.zeros(45), np.ones(20), np.zeros(55)]


def wstats(w, y):
    W = w.sum(); p = (w * y).sum() / W; e = W**2 / (w**2).sum()
    n = w.size
    # with-replacement linearization variance of the ratio mean (survey::svymean, no strata/clusters)
    zi = w * (y - p) / W
    v_lin = n / (n - 1) * (zi**2).sum()
    return W, p, e, v_lin


WA, pA, eA, vA = wstats(wA, yA)
WB, pB, eB, vB = wstats(wB, yB)
print(f"A: n=200 W={WA:.4f} p={pA:.6f} e={eA:.6f} v_lin={vA:.8f} e_lin=p(1-p)/v={pA*(1-pA)/vA:.4f}")
print(f"B: n=150 W={WB:.4f} p={pB:.6f} e={eB:.6f} v_lin={vB:.8f} e_lin={pB*(1-pB)/vB:.4f}")
p0 = (WA * pA + WB * pB) / (WA + WB)
z_eff_pool = (pA - pB) / np.sqrt(p0 * (1 - p0) * (1 / eA + 1 / eB))
z_eff_unp = (pA - pB) / np.sqrt(pA * (1 - pA) / eA + pB * (1 - pB) / eB)
z_lin = (pA - pB) / np.sqrt(vA + vB)
p0u = (yA.sum() + yB.sum()) / 350
z_naive_unw = (pA - pB) / np.sqrt(p0 * (1 - p0) * (1 / 200 + 1 / 150))
print(f"p0={p0:.6f}")
for nm, z in [("Kish e, pooled", z_eff_pool), ("Kish e, unpooled", z_eff_unp), ("linearization", z_lin), ("WRONG: unweighted n with weighted p", z_naive_unw)]:
    print(f"{nm}: z={z:.6f} p={2*stats.norm.sf(abs(z)):.6f}")
# Expansion-weight trap: same weights x 1000 used as n
z_trap = (pA - pB) / np.sqrt(p0 * (1 - p0) * (1 / (WA * 1000) + 1 / (WB * 1000)))
print(f"WRONG: weighted count as n (weights x1000): z={z_trap:.4f}")

# E4 overlap
h("E4a Derrick et al. (2015) z8 reproduction")
a, b, c, d = 8, 1, 3, 3  # paired table, t1 rows x t2 cols
n12 = a + b + c + d
e_, f_ = 5, 4  # t1 only yes/no
g_, h_ = 6, 0  # t2 only
n1o, n2o = e_ + f_, g_ + h_
P1 = (a + b + e_) / (n12 + n1o)
P2 = (a + c + g_) / (n12 + n2o)
Pp = ((n12 + n1o) * P1 + (n12 + n2o) * P2) / (n1o + n2o + 2 * n12)
r1 = (a * d - b * c) / np.sqrt((a + b) * (c + d) * (a + c) * (b + d))
N1, N2 = n12 + n1o, n12 + n2o
var8 = Pp * (1 - Pp) * (1 / N1 + 1 / N2 - 2 * r1 * n12 / (N1 * N2))
z8 = (P1 - P2) / np.sqrt(var8)
print(f"p1={P1:.4f} p2={P2:.4f} pbar={Pp:.4f} r1={r1:.4f} z8={z8:.4f} p={2*stats.norm.sf(abs(z8)):.4f}  (paper: z8=-1.937, p=0.053)")

h("E4b banner overlap, same row variable, unweighted")
# respondents: 0..399. Column A = brand A buyers, column B = brand B buyers.
# A-only: 150 (60 yes), B-only: 130 (39 yes), both: 70 (35 yes), neither: 50 (not in either column)
nAo, yAo, nBo, yBo, nAB, yAB = 150, 60, 130, 39, 70, 35
nA, nB = nAo + nAB, nBo + nAB
pA_, pB_ = (yAo + yAB) / nA, (yBo + yAB) / nB
p0_ = (nA * pA_ + nB * pB_) / (nA + nB)
v_ind = p0_ * (1 - p0_) * (1 / nA + 1 / nB)
v_ovl = p0_ * (1 - p0_) * (1 / nA + 1 / nB - 2 * nAB / (nA * nB))
z_ind, z_ovl = (pA_ - pB_) / np.sqrt(v_ind), (pA_ - pB_) / np.sqrt(v_ovl)
# Q default: drop overlap, test A-only vs B-only
pAo, pBo = yAo / nAo, yBo / nBo
p0x = (yAo + yBo) / (nAo + nBo)
z_excl = (pAo - pBo) / np.sqrt(p0x * (1 - p0x) * (1 / nAo + 1 / nBo))
print(f"nA={nA} nB={nB} nAB={nAB} pA={pA_:.6f} pB={pB_:.6f} p0={p0_:.6f}")
print(f"independent (ignores overlap): z={z_ind:.6f} p={2*stats.norm.sf(abs(z_ind)):.6f}")
print(f"overlap-adjusted:             z={z_ovl:.6f} p={2*stats.norm.sf(abs(z_ovl)):.6f}")
print(f"exclude overlap (Q default):  z={z_excl:.6f} p={2*stats.norm.sf(abs(z_excl)):.6f}  pA'={pAo:.4f} pB'={pBo:.4f}")
# linearization check (respondent-level influence functions, n = 400 total sample)
y = np.r_[np.ones(yAo), np.zeros(nAo - yAo), np.ones(yBo), np.zeros(nBo - yBo), np.ones(yAB), np.zeros(nAB - yAB), np.zeros(50)]
inA = np.r_[np.ones(nAo), np.zeros(nBo), np.ones(nAB), np.zeros(50)].astype(bool)
inB = np.r_[np.zeros(nAo), np.ones(nBo), np.ones(nAB), np.zeros(50)].astype(bool)
wt = np.ones(400)


def lin_diff(w, y, inA, inB):
    WA = w[inA].sum(); WB = w[inB].sum()
    pa = (w * y * inA).sum() / WA; pb = (w * y * inB).sum() / WB
    d = w * inA * (y - pa) / WA - w * inB * (y - pb) / WB
    n = w.size
    v = n / (n - 1) * ((d - d.mean()) ** 2).sum()
    return pa, pb, v


pa, pb, v = lin_diff(wt, y, inA, inB)
print(f"linearization (unpooled, n/(n-1)): z={(pa-pb)/np.sqrt(v):.6f}")

h("E4c weighted overlap, S-form vs Q/Quantum e_o form")
# weights: A-only 1.2, B-only 0.8, both 1.0, neither 1.0
w4 = np.r_[np.full(nAo, 1.2), np.full(nBo, 0.8), np.full(nAB, 1.0), np.full(50, 1.0)]
# make weights vary inside groups: alternate +-0.3 within A-only
w4[:nAo:2] += 0.3
WA4, WB4 = w4[inA].sum(), w4[inB].sum()
SA, SB, SAB = (w4[inA] ** 2).sum(), (w4[inB] ** 2).sum(), (w4[inA & inB] ** 2).sum()
WAB = w4[inA & inB].sum()
pa4 = (w4 * y * inA).sum() / WA4; pb4 = (w4 * y * inB).sum() / WB4
eA4, eB4, eo4 = WA4**2 / SA, WB4**2 / SB, WAB**2 / SAB
p04 = (WA4 * pa4 + WB4 * pb4) / (WA4 + WB4)
vS = p04 * (1 - p04) * (SA / WA4**2 + SB / WB4**2 - 2 * SAB / (WA4 * WB4))
vQ = p04 * (1 - p04) * (1 / eA4 + 1 / eB4 - 2 * eo4 / (eA4 * eB4))  # Q Survey Reporter form, r=1, no small-sample factor
vQq = vQ * (eA4 + eB4) / (eA4 + eB4 - 1)  # Q Quantum form
print(f"WA={WA4:.4f} WB={WB4:.4f} SA={SA:.4f} SB={SB:.4f} SAB={SAB:.4f} eA={eA4:.6f} eB={eB4:.6f} eo={eo4:.6f}")
print(f"pA={pa4:.6f} pB={pb4:.6f} p0={p04:.6f}")
print(f"S-form z={(pa4-pb4)/np.sqrt(vS):.6f}; Q SurveyReporter e_o form z={(pa4-pb4)/np.sqrt(vQ):.6f}; Q Quantum form t={(pa4-pb4)/np.sqrt(vQq):.6f}")
pa_, pb_, vL = lin_diff(w4, y, inA, inB)
print(f"linearization z={(pa_-pb_)/np.sqrt(vL):.6f}")

h("E5 part-whole: subgroup vs total == subgroup vs complement")
# total n=500: subgroup S n=120 with 54 yes; complement C n=380 with 133 yes
nS, yS, nC, yC = 120, 54, 380, 133
nT = nS + nC; pS, pC, pT = yS / nS, yC / nC, (yS + yC) / nT
z_pw = (pS - pT) / np.sqrt(pT * (1 - pT) * (1 / nS - 1 / nT))
z_comp = (pS - pC) / np.sqrt(pT * (1 - pT) * (1 / nS + 1 / nC))
z_naive = (pS - pT) / np.sqrt(pT * (1 - pT) * (1 / nS + 1 / nT))
print(f"pS={pS:.6f} pT={pT:.6f} pC={pC:.6f}")
print(f"part-whole z={z_pw:.6f}; vs complement z={z_comp:.6f}; WRONG independent z={z_naive:.6f}")
# weighted check
wS = np.r_[np.full(60, 0.7), np.full(60, 1.5)]; ySv = np.r_[np.ones(30), np.zeros(30), np.ones(24), np.zeros(36)]
wC = np.r_[np.full(190, 0.9), np.full(190, 1.1)]; yCv = np.r_[np.ones(70), np.zeros(120), np.ones(63), np.zeros(127)]
WS, WC = wS.sum(), wC.sum(); WT = WS + WC
pSw, pCw = (wS * ySv).sum() / WS, (wC * yCv).sum() / WC
pTw = (WS * pSw + WC * pCw) / WT
SS, SC = (wS**2).sum(), (wC**2).sum(); ST = SS + SC
v_pw = pTw * (1 - pTw) * (SS / WS**2 + ST / WT**2 - 2 * SS / (WS * WT))
v_cm = pTw * (1 - pTw) * (SS / WS**2 + SC / WC**2)
print(f"weighted: pS={pSw:.6f} pT={pTw:.6f} z_pw={(pSw-pTw)/np.sqrt(v_pw):.6f} z_comp={(pSw-pCw)/np.sqrt(v_cm):.6f}")

h("E6 column means: Welch and pooled")
m1, s1, k1, m2, s2, k2 = 7.2, 1.5, 50, 6.6, 2.0, 60
se = np.sqrt(s1**2 / k1 + s2**2 / k2)
t = (m1 - m2) / se
df = (s1**2 / k1 + s2**2 / k2) ** 2 / ((s1**2 / k1) ** 2 / (k1 - 1) + (s2**2 / k2) ** 2 / (k2 - 1))
print(f"Welch t={t:.6f} df={df:.6f} p={2*stats.t.sf(abs(t), df):.6f}")
print("scipy welch:", stats.ttest_ind_from_stats(m1, s1, k1, m2, s2, k2, equal_var=False))
print("scipy pooled:", stats.ttest_ind_from_stats(m1, s1, k1, m2, s2, k2, equal_var=True))
# weighted mean with Kish e
xw = np.array([5, 7, 8, 9, 6, 10, 4, 7], float); ww = np.array([0.5, 1.5, 1, 1, 2, 0.5, 1, 0.5])
W = ww.sum(); mw = (ww * xw).sum() / W; ew = W**2 / (ww**2).sum()
s2w = (ww * (xw - mw) ** 2).sum() / W * ew / (ew - 1)  # weighted variance with effective-base Bessel
nn = xw.size
v_lin_m = nn / (nn - 1) * ((ww * (xw - mw) / W) ** 2).sum()
print(f"weighted mean={mw:.6f} e={ew:.6f} s2_w(e-Bessel)={s2w:.6f} SE_kish={np.sqrt(s2w/ew):.6f} SE_lin={np.sqrt(v_lin_m):.6f}")

h("E7 intervals for a proportion x=12 n=40")
x, nn = 12, 40
p = x / nn
wald = (p - Z * np.sqrt(p * (1 - p) / nn), p + Z * np.sqrt(p * (1 - p) / nn))
den = 1 + Z**2 / nn
ctr = (p + Z**2 / (2 * nn)) / den
hw = Z / den * np.sqrt(p * (1 - p) / nn + Z**2 / (4 * nn**2))
cp = (stats.beta.ppf(0.025, x, nn - x + 1), stats.beta.ppf(0.975, x + 1, nn - x))
print(f"Wald={wald} Wilson=({ctr-hw:.6f}, {ctr+hw:.6f}) CP=({cp[0]:.6f}, {cp[1]:.6f})")
from statsmodels.stats.proportion import proportion_confint
print("statsmodels wilson", proportion_confint(x, nn, method="wilson"), "beta", proportion_confint(x, nn, method="beta"))
# edge x=0
x0 = 0; p0e = 0
c0 = (Z**2 / (2 * nn)) / (1 + Z**2 / nn); hw0 = Z / (1 + Z**2 / nn) * np.sqrt(Z**2 / (4 * nn**2))
print(f"x=0: Wilson=({c0-hw0:.6f},{c0+hw0:.6f}) CP upper={stats.beta.ppf(0.975,1,nn):.6f} Wald=(0,0)")
# weighted Wilson with e = Kish (example E3 column A)
pw, e = pA, eA
den = 1 + Z**2 / e; ctr = (pw + Z**2 / (2 * e)) / den; hw = Z / den * np.sqrt(pw * (1 - pw) / e + Z**2 / (4 * e**2))
print(f"weighted Wilson col A (p={pw:.6f}, e={e:.6f}): ({ctr-hw:.6f}, {ctr+hw:.6f})")

h("E8 NPS")
P, Pa, D = 50, 30, 20; nn = P + Pa + D
pP, pD = P / nn, D / nn
nps = 100 * (pP - pD)
var = (pP + pD - (pP - pD) ** 2) / nn
s = np.array([1] * P + [0] * Pa + [-1] * D, float)
print(f"NPS={nps:.4f} SE(points)={100*np.sqrt(var):.6f} CI=({nps-Z*100*np.sqrt(var):.4f},{nps+Z*100*np.sqrt(var):.4f}); check var via scores ddof0/n={s.var(ddof=0)/nn:.8f} vs {var:.8f}")
# two independent NPS
P2_, Pa2, D2 = 40, 35, 25; n2_ = 100
pP2, pD2 = P2_ / n2_, D2 / n2_
var2 = (pP2 + pD2 - (pP2 - pD2) ** 2) / n2_
zz = ((pP - pD) - (pP2 - pD2)) / np.sqrt(var + var2)
print(f"NPS2={100*(pP2-pD2):.1f} z diff={zz:.6f} p={2*stats.norm.sf(abs(zz)):.6f}")

h("E9 McNemar: b=15 c=5 (n=100 paired)")
b_, c_ = 15, 5
chi = (b_ - c_) ** 2 / (b_ + c_); chicc = (abs(b_ - c_) - 1) ** 2 / (b_ + c_)
ex = stats.binomtest(min(b_, c_), b_ + c_, 0.5).pvalue
print(f"chi2={chi:.6f} p={stats.chi2.sf(chi,1):.6f}; cc chi2={chicc:.6f} p={stats.chi2.sf(chicc,1):.6f}; exact p={ex:.6f}")
nn = 100
vd = ((b_ + c_) / nn - ((b_ - c_) / nn) ** 2) / nn
print(f"Wald diff z (unpooled, n=100)= {((b_-c_)/nn)/np.sqrt(vd):.6f}")

h("E10 multiple comparisons")
pv = np.array([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205])
m = pv.size
from statsmodels.stats.multitest import multipletests
for meth in ["bonferroni", "holm", "fdr_bh"]:
    rej, adj, _, _ = multipletests(pv, alpha=0.05, method=meth)
    print(meth, rej.astype(int), np.round(adj, 6))
# own BH step-up
o = np.argsort(pv); ranked = pv[o]
crit = np.arange(1, m + 1) / m * 0.05
k = np.max(np.where(ranked <= crit)[0]) + 1 if np.any(ranked <= crit) else 0
print("BH k =", k)
# Q single-k corrected p
qk = m / k if k else m
print("Q-style corrected p = p*m/k:", np.round(pv * qk, 6))
