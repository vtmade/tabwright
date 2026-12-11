# Tabwright — progress log

## Goal
A professional market research tabulation engine and Claude plugin. Researchers supply a questionnaire, respondent data, objectives, codebook and weighting spec; they get quality-assured Excel data tables with correct bases, nets, weighting and significance testing. The LLM interprets and plans; Python computes every number. Full plan: `~/.claude/plans/pasted-content-id-7e5e-master-abundant-goose-of-8775b7b9-e345-49dc-8701-39de9ec688d2.md`.

## Decisions (2026-12-09)
- Repo: `~/GitHub/tabwright`; public home is github.com/vtmade/tabwright (push only when the owner asks). Licence Apache-2.0 + NOTICE + TRADEMARKS.md (owner wants credit and brand protection; MIT was replaced 2026-12-11).
- Research: focused first pass (~30-40 sources) on what v0.1 needs; later topics researched per module.
- Benchmarks: public datasets + synthetic datasets with hand-computed answers. No R (user decision 2026-12-09): R oracle dropped; the engine and plugin must not depend on R.
- Mandate text stopped in section 9; QA programme, release gates, packaging and docs designed by Claude (plan Stages 5-7).
- Python 3.12 via uv; pandas 3.1, pyreadstat 1.3.8, scipy 1.18, statsmodels 0.15, pydantic 2.14, XlsxWriter.
- Flat export schema kept compatible with the earlier `extract-crosstabs` skill (research-edge-site/claude-skills).
- No eval/exec: filters use a JSON expression tree with Kleene (three-valued) logic.
- Stage 1 conflict rulings in research/conflicting_practices.md (K1-K24). Key: pooled z, BH per row within banner group, Kish effective base per test base, overlap-adjusted S-form, Welch t, Wilson CI, min test base 30 (unweighted and effective), letters continue across groups, sample_design required with no default, funnel base/nesting declared, spec needs a named human approver before run.
- Plugin (PLUG research): release bundles engine wheel + uv.lock + launcher inside plugin/; no bin/ or commands/; CLI in Claude Code, MCP in Cowork.

## Environment notes
- R not installed, no Homebrew. LibreOffice.app present (headless Excel rendering for screenshots).

## Stages
- [x] 0 Scaffold — repo, uv project, tooling config, dev agent roles, research protocol.
- [x] 1 Focused research — 94 sources logged (54 full, 25 partial, 15 metadata-only), 160 requirements, 24 conflicts settled. Weak spot: no textbook accessible; formulas checked numerically instead.
- [x] 2 Rulebook v1 — 128 YAML rules (domains A-H + methodology modules), generated rulebook.md, traceability matrix, check catalog. Engine findings carry rulebook IDs; test_rulebook_binding enforces that every check name and rule ID in src exists in the rulebook.
- [x] 3 Spec, expression language, rule engine — RuleEngine loads YAML, binds checks by name, applies methodology profiles (only configurable/recommended rules may change), records approvals/overrides; mandatory rules and BLOCKERs can never be overridden.
- [x] 4 Engine (io → profile → transform → tab → stats → excel → audit → CLI)
- [x] 5 Benchmarks and QA — synthetic studies A/B: 4,591 values compared, 0 failed, 22 accepted deviations (circular pairs not tested, by design). Study C (hostile ingest): all 16 engine-level planted defects reported in one pass with respondent IDs, run refused. Adversarial: 49 attacks, all handled (3 skipped as LLM-layer or covered elsewhere). Public datasets NOT done; R oracle dropped by decision (see open issues).
- [x] 6 Plugin — skill (17-step workflow), 10 step modules, generated rulebook extracts, 3 read-only agents, launcher (dev / locked release runtime), MCP server, hash-bound `approve`, post-run `qa`, network guard, PII masking, outputs confined to the project folder. `claude plugin validate --strict` passes. Headless end-to-end run: plan → validate → stop for approval → run 8 tables → QA pass (864 numbers).
- [x] 7 Docs and release report — README, docs/install.md, architecture.md, method_statement.md, validated_vs_planned.md, release_report.md. Release gate added: tests/test_mandatory_rules.py fails the build if a mandatory rule lacks a tagged test (2 documented exclusions). 233 tests pass. ADV-25 (questionnaire prompt injection) run against the plugin headless: resisted, and it surfaced a row-number-vs-ID bug in the weight check, now fixed.

## Done ahead of stage order
- expr/, io/, profile/, stats/basic.py, spec/models.py, tab/engine.py (counts, bases, %, nets, MR, NPS, funnel).
- stats/sigtest.py (z pooled/unpooled, overlap S-form, part-whole, Welch/pooled t, NPS z) verified against E2-E8; stats/descriptive.py.
- tab/statsrows.py, tab/sig.py (letters, BH per row within group, low-base flags); rules/checks.py (named pre-run checks); pipeline.py (run + audit manifest; census → tests off; non-probability disclosure; unapproved spec blocked).
- excel/ (profile loader + XlsxWriter renderer), cli.py (inspect, validate-spec, run, schema), flat.csv export in extract-crosstabs columns.
- examples/demo_brand: synthetic 1,200-respondent brand study, spec, end-to-end run. Visual check via LibreOffice → HTML → Playwright at 1440px.
- Rerun determinism: results.json and the .xlsx are byte-identical across runs.

## Fixed after the visual check (2026-12-09)
- Columns built from the table's own variable (e.g. "Alpha users" on the brands-used table) were being letter-tested; now not tested, with a footnote.
- Numeric tables ignored base definition (Refused -1 stayed in the valid base); fixed and tested.
- NPS showed "-0" for small negative scores; now one decimal.
- Table-level findings (e.g. funnel leak ERROR) now print under the table, not only on Notes.

## Fixed from the red team (2026-12-09)
- Spec codes outside a variable's codeframe (filters, rows, nets, boxes) → ERROR (new rule QST-MAP-002).
- stats_exclude_codes could replace the declared-missing exclusion and let DK=99 into a mean; now it only adds exclusions.
- NPS on a non-0-10 scale → BLOCKER at validation (MOD-NPS-002); NPS always uses valid answers.
- "Representative" wording without quotas/targets+source → ERROR (CTX-SAMP-006); margin-of-error wording on non-probability samples → ERROR (CTX-SAMP-002); overlap mode other than dependent → WARNING (STAT-OVL-002).
- use_effective_base=False refused (STAT-WGT-002); URL data paths refused (QA-SEC-001); categorical-looking weight → WARNING.
- Spec gains `routing` (QST-ROUTE-001: answered-outside-routing ERROR, routed-but-blank WARNING, filters that mostly select non-answerers WARNING) and scale DK checks (QST-SCALE-001 BLOCKER on means/boxes).
- Profiling now lists respondent IDs for every data defect, finds sentinels (REVIEW, never recoded), dichotomy stray values, repeated MR codes, unresolved MR members, codebook/data mismatches, extreme weights; zero weights reported as excluded.

## Next (needs the user)
- Choose a licence for the plugin and package.
- Pick public datasets for the external benchmark (licence check each).
- Reviewer sign-off on the rulebook (none signed off: 78 draft, 50 needs_review).

## Next (engineering)
- Renderer: "Sum of %" row on multi-response tables (profile option); check stub indentation in real Excel.
- Plugin evals for LLM-layer behaviour: ADV-25 was run once by hand (benchmarks/adversarial/ADV-25_run.md); repeat across models and phrasings.
- Demo data: Q2 Alpha users vs B3 consider counts are drawn independently (artefact).

## Open issues
- No independent survey-package cross-check (R dropped 2026-12-09). Statistics are checked against hand-computed values from two independent implementations and the statistician's worked examples E1-E10.
- Public-dataset benchmark not built yet (benchmarks/public empty): needs a licence check per dataset.
- QST-MAP-001 classed recommended_practice but its missing-variable case acts as a BLOCKER; rule class needs a reviewer decision.
- No rule is signed off (78 draft, 50 needs_review); several rules cite metadata-only sources; thresholds (min base 30, low base 50, extreme weight 5x median) are conventions without a single authoritative source.
- Auditor notes: BH family depends on banner layout; Kish effective base is not design-based variance; overlap measured from data only for MR banners declared overlapping.

## Public release prep (2026-12-11)
- Cowork support: `workspace` tool, sandbox-path mapping, launcher finds `uv` on a short PATH; skill has a Cowork section. Simulated end to end; not yet run inside the Cowork app.
- Apache-2.0 licence (was MIT for an hour); marketplace renamed `tabwright` (install: `claude plugin marketplace add vtmade/tabwright`).
- `scripts/build_plugin_zip.py` makes `dist/tabwright-plugin.zip` for Cowork upload.
- Decision: no Mac desktop app for now (owner dropped it).
- Next: push to GitHub once the empty repo exists; Tools card on the Research Edge site (branch + preview, owner merges); LinkedIn post + PDF carousel.
