# Conflicting practices: decisions

Where sources or tools disagree, tabwright makes the disagreement a setting with a stated default. The orchestrator settled each conflict below on evidence; the detailed arguments are in the specialist files cited. "Configurable" means the setting lives in the spec or a profile and is printed in the footnote and run manifest.

| # | Topic | Positions found | Default chosen | Configurable | Basis |
|---|---|---|---|---|---|
| K1 | Pooled vs unpooled z for column proportions | Q, Derrick z8: pooled. WinCross: unpooled. SPSS: not stated | **Pooled** for tests; unpooled only for a CI of a difference | yes `proportion_test` | STAT C1 overrides DP C4: the statistician owns test formulas, and pooled matches Q and the overlap derivation (STAT-R04) |
| K2 | Continuity correction | Usually none; Yates for small samples (Derrick) | **Off** | yes | STAT C2 |
| K3 | Base for weighted tests | Kish (WinCross, UNICOM), Taylor (Q auto), rounded counts (SPSS Weight Cases) | **Kish effective base over each test's own base**; never the weighted count; Taylor → `unsupported_method` | partly (unweighted only in disclosed replication mode) | STAT C4, DP C5, DP-R25 |
| K4 | Overlapping banner columns | Q default excludes overlap; WinCross and Q Quantum use dependent tests; naive tests ignore it | **Dependent overlap-adjusted S-form** | yes `overlap = dependent / exclude / independent` (non-default prints a warning) | STAT C5, DP C7, STAT-R06..R09 |
| K5 | Subgroup vs Total | Q: vs complement; naive independent test is wrong | **Subgroup vs complement**. Identical to the part-whole S-form only when p0 = p_total; the general S-form's pooled p0 double-counts the subgroup (E5: 1.959 vs 1.974), so the engine never routes subgroup-vs-total through it (found in Stage 4 testing) | label only | STAT C7, STAT-R10 |
| K6 | Column-mean test | Welch (WinCross), equal variance (Q for small n), pooled (SPSS) | **Welch** with Kish e when weighted | yes `mean_test` | STAT C8, DP C3 |
| K7 | Weighted SD in t-test | WinCross: unweighted SD/√e; others: weighted SD | **Weighted SD with e/(e−1) correction**, SE² = s²/e (STAT-R12) | WinCross variant later, benchmarking only | STAT-R12, DP C6 |
| K8 | Multiple-comparison correction | Q: BH default; SPSS: Bonferroni in examples; WinCross: none | **BH per row within each banner group**; `none` allowed but footnoted "no adjustment" | yes `adjust`, `family` | STAT C9 overrides DP C1: the statistician's recommendation, and Q's default; DP's concern (agency specs often use none) is met by configurability |
| K9 | Nets in tests | SPSS optional; Q tests but outside family | **Tested, outside the correction family** | yes | DP C10, DP-R18 |
| K10 | Minimum base for testing | Q 2; Ipsos 30; WinCross skips 0% | **No test if unweighted < 30 or effective < 30 or p0 ∈ {0,1}; flag low base below unweighted 50**; Excel "*"/"**" markers from the reporting profile | yes (profile) | STAT C11, REP 4.4; expert judgment, no authoritative source |
| K11 | Significance letters | Q lowercase/uppercase by level; SPSS/WinCross uppercase = stricter | **One 95% level, uppercase; second level optional, uppercase = stricter**; letters continue across groups (AA after Z) | yes | DP C8, REP-R10. DP-R16 said letters restart per group; REP and Ipsos practice continue them. Continuing letters is unambiguous, so it wins |
| K12 | Tests on non-probability samples | AAPOR: no margin of sampling error; MR practice: routine sig letters | **Run tests with mandatory SRS-assumption disclosure; the phrase "margin of error" is never printed for non-probability**; census: tests off | yes (strict profile can suppress) | METH C1, STAT C12, REP 4.7 |
| K13 | Representativeness labels | AAPOR 2010 against; AAPOR 2013 / ESOMAR / MRS allow with disclosure | Allowed only with disclosed quota/weighting parameters | no (floor) | METH C2 |
| K14 | Funnel base and nesting | Qualtrics total base, no nesting; others nested | **No default**: spec must declare `funnel_stage_base` and `funnel_nested`; nesting diagnostic always reported | — | METH C3 |
| K15 | Sequential monadic headline | first-position vs all-position | Produce both; profile picks headline (planned with concept-test module) | yes | METH C4 |
| K16 | NPS display | Bain silent | Signed number, no % sign, 0 dp | yes | METH C6 |
| K17 | Blank meaning (not shown vs skipped) | Qualtrics blanks both; GSS typed codes; SPSS one system-missing | Closed missing-state enum; per-source profile; blank = `unknown_missing` unless routing says `not_asked` | yes (per study) | QDATA C1 |
| K18 | DK in bases | SPSS excludes user-missing; Triple-S keeps in % base, drops from stats | **Separate % base and stats base.** Base definition `answering` keeps DK as a row; `valid` drops it. Stats always exclude declared-missing unless overridden | yes `base.definition`, `stats_exclude_codes` | QDATA C2, DP-R03/R05 |
| K19 | MR dichotomy base | SPSS counted-value only; Qualtrics unseen = blank | `answering`/`valid`: any member answered; `total`/`asked`: everyone in filter, with a "Not answered" row | yes via base definition | QDATA C3, QDATA-R08 |
| K20 | Base row order | Ipsos unweighted first; YouGov weighted first | Unweighted then weighted at top; effective row optional | yes | REP 4.1 |
| K21 | Net position | YouGov below; common practice above | Above members, members indented | yes `position` | REP 4.3 |
| K22 | CI method | Wilson, Clopper-Pearson, Korn-Graubard | **Wilson with n or e** | yes; KG planned | STAT C13 |
| K23 | Plugin engine route | plan: CLI; Cowork: only MCP reaches host Python | CLI in Claude Code, MCP in Cowork, same functions | by surface | PLUG C4 |
| K24 | Engine location in plugin | `${CLAUDE_PLUGIN_ROOT}/..` (dev) vs bundled wheel (release) | Bundled wheel + pinned `uv.lock` + launcher; dev path behind `TABWRIGHT_DEV=1` | — | PLUG C5 |
