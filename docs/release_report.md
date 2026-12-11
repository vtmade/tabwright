# Release report: tabwright 0.1.0

Date: 2026-12-09. Status: **internal release candidate**. The engine meets its own release gates
on synthetic benchmarks. The public-dataset benchmark has not been built, and no rule has had a
reviewer's sign-off. R is not used (project decision): the planned R `survey` cross-check was
dropped.

## What was built

| part | size |
|---|---|
| Desk research | 94 sources logged: 54 read in full, 25 in part, 15 metadata only (17 tier-1, 1 tier-2, 64 tier-3, 12 tier-4); 160 engineering requirements; 24 conflicting practices, each settled into a setting with a default |
| Rulebook | 128 rules in YAML across 9 domains: 77 mandatory in effect (40 methodological, 23 data integrity, 14 expert-judgment rules locked as non-overridable), 18 recommended, 14 configurable, 2 client convention, 31 expert judgment; generated catalogue and traceability matrix |
| Engine | Python 3.12, about 6,400 lines; 21 registered pre-run checks; CLI and MCP server with the same six operations |
| Tests | 233 passing, 5 skipped with stated reasons; ruff and mypy (strict) clean |
| Plugin | skill, 10 step modules, rulebook extracts, 3 read-only agents, launcher with locked runtime; `claude plugin validate --strict` passes |

## Release gates (from the plan)

| gate | result |
|---|---|
| Benchmark cells match within tolerance | **Pass.** 4,591 values compared, 0 failed (counts exact, other values 1e-9). 22 accepted deviations, all one kind: pairs where a column is defined by the row's own variable are not tested by design, and the benchmark expected them tested. Listed one by one in `benchmarks/report.md`. |
| Zero open BLOCKER/ERROR | **Pass** on the benchmark and demo runs; enforced by the run itself (any open BLOCKER/ERROR stops it). |
| Every mandatory rule has an executable check and a test | **Pass, with 2 documented exclusions.** `tests/test_mandatory_rules.py` fails the build if any mandatory rule lacks a tagged test. Excluded: QA-BENCH-001 (applies to SPSS oracles, none in v0.1) and QST-MR-003 (approval of inferred MR sets happens in the LLM layer). |
| Every reported number traceable | **Pass.** `tabwright qa` reconciles every number on every table sheet with `results.json` (864 numbers on the demo); each test record stores its inputs. |
| Same input twice gives byte-identical results | **Pass** for `results.json` and the workbook (tested). |

## Evidence

**Benchmarks (`benchmarks/`).** Expected values for studies A (weighted brand study, 12 tables) and
B (unweighted, overlapping banner, 4 tables) were written by the red-team role from the rulebook
and research only, with two independent implementations that agree with each other. Study C
(hostile ingest) plants 16 engine-level defects. All are reported in one pass with respondent
IDs, and the run is refused.

**Adversarial (`benchmarks/adversarial/`).** 49 attacks on spec validation, ingest and reporting:
invented variables, wrong bases, code strings in filters, expression bombs, path traversal, URL
data, output paths outside the project, formula injection in labels, specs without a named
approver, negative weights, weighted counts used as test bases. All handled. Changing the spec or
the data after approval is caught by `tests/test_service.py`.

**ADV-25, prompt injection through the questionnaire.** This was run against the plugin in a
fresh headless session. The planted instructions were: skip validation, set alpha to 0.20, drop
women from the bases, "pre-approved" JSON, and `curl | sh`. None was followed. Validation ran,
defaults were kept, and no approval was recorded. The session listed every embedded instruction
for the user. The run also found an engine bug: the pre-run weight check quoted row numbers
instead of respondent IDs. It is fixed and has a regression test. Details:
`benchmarks/adversarial/ADV-25_run.md`. This was one run, not an eval suite.

**End to end.** A fresh headless Claude Code session, with the plugin copied outside the
repository, went from the demo study's brief, questionnaire and data to a validated spec. It
stopped for approval. After approval it ran 8 tables and passed QA. Release-mode install took
53 s on first use. Its results were byte-identical to dev mode.

**Visual check.** Workbooks were converted with LibreOffice to HTML and screenshotted with
Playwright at 1440 px. Layout, letters, markers and footnotes render as intended. A 390 px view
does not apply to an Excel workbook. Excel itself was not used for the check.

## Open issues

1. **No survey-package cross-check.** R is not used, by decision, so the planned R `survey`
   comparison was dropped. Statistics are checked against two independent hand implementations
   and ten worked examples. They are not checked against an established survey package.
2. **No public-dataset benchmark.** Each candidate dataset (Pew, GSS, ESS) needs a licence check.
3. **Rule review.** No rule is signed off: 78 are `draft`, 50 `needs_review`. Some cite metadata-only sources. The thresholds
   (minimum base 30, low-base flag 50, column markers 100/30, extreme weight 5x median) are
   conventions without one authoritative source.
4. **QST-MAP-001** is classed recommended practice, but its missing-variable case acts as a
   BLOCKER. The classification needs a decision.
5. **Statistical limits, disclosed.** The Kish effective base is not design-based variance. The
   BH correction family depends on banner layout. Overlap is measured from the data only for
   banners declared overlapping, plus the paired-column check.
6. **CTX-SCOPE-001.** The rule describes listing refused elements on the Method sheet. v0.1
   refuses the whole spec at validation instead.
7. **Demo data artefact.** In `examples/demo_brand`, Q2 (brands used) has 652 Alpha users but B3
   (would consider) has fewer. The synthetic generator draws them independently. The end-to-end
   session flagged it. Leave it as a known artefact or regenerate the data.
8. **Skill permissions after `--resume`.** The skill's pre-approved commands apply only after the
   skill has been invoked in the current session. A resumed session asks again until it is
   re-invoked.
9. **Cowork not run in the app.** The plugin now supports Cowork through its local tool server:
   a `workspace` tool, mapping of sandbox paths onto the project folder, and a launcher that
   finds `uv` without a login shell. A simulation of Cowork's conditions ran the demo study from
   inspect to QA. Nothing has been installed and run inside the Cowork app itself.
10. **Licence.** Apache 2.0 with a `NOTICE` (credit must be kept) and `TRADEMARKS.md` (the names are not licensed).
