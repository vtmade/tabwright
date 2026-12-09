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
- [ ] 4 Engine (io → profile → transform → tab → stats → excel → audit → CLI)
- [ ] 5 Benchmarks and QA (alongside 4)
- [ ] 6 Plugin
- [ ] 7 Docs and release report

## Done ahead of stage order
- expr/ (restricted language), io/ (readers), profile/, stats/basic.py, spec/models.py, tab/engine.py (counts, bases, %, nets, MR, NPS, funnel) — 79 tests.

## Next
- stats/descriptive.py (mean, SD, SE, median per STAT-R12) and stats/sigtest.py (STAT-R03..R19) using worked examples E1-E10 from research/statistical_methods_review.md.
- Stage 2 rulebook (rulebook-architect agent) in parallel.

## Open issues
- R oracle needs R; plan: install via a user-space route (e.g. micromamba r-base + r-survey) in Stage 5, ask the user if that fails.
