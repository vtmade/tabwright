# Tabwright — progress log

## Goal
A professional market research tabulation engine and Claude plugin. Researchers supply a questionnaire, respondent data, objectives, codebook and weighting spec; they get quality-assured Excel data tables with correct bases, nets, weighting and significance testing. The LLM interprets and plans; Python computes every number. Full plan: `~/.claude/plans/pasted-content-id-7e5e-master-abundant-goose-of-8775b7b9-e345-49dc-8701-39de9ec688d2.md`.

## Decisions (2026-12-09)
- Repo: `~/GitHub/tabwright`, local git only, no push unless asked.
- Research: focused first pass (~30-40 sources) on what v0.1 needs; later topics researched per module.
- Benchmarks: public datasets + synthetic datasets with hand-computed answers + R `survey` oracle.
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
- [ ] 2 Rulebook v1
- [ ] 3 Spec, expression language, rule engine
- [x] 4 Engine (io → profile → transform → tab → stats → excel → audit → CLI) — first full pass done; rule IDs still requirement IDs until Stage 2 mapping
- [ ] 5 Benchmarks and QA (alongside 4)
- [ ] 6 Plugin
- [ ] 7 Docs and release report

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

## Next
- Integrate rulebook agent output (Stage 2): remap requirement IDs to rule IDs in Findings / rules_applied / pytest marks; generate rulebook.md + traceability matrix; rule engine loads YAML and binds checks (Stage 3).
- Integrate red-team benchmarks (Stage 5): compare.py, report.md, release gates.
- Plugin (Stage 6), docs (Stage 7).
- Renderer gaps: "Sum of %" row on multi-response tables (profile option), stub indentation not visible in LibreOffice HTML (check in Excel).

## Open issues
- R oracle needs R; plan: install via a user-space route (e.g. micromamba r-base + r-survey) in Stage 5, ask the user if that fails.
