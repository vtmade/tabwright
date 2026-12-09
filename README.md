# tabwright

Market research data tables, done the way a DP team would, with an AI planner that never touches
the numbers.

A researcher gives Claude a questionnaire, respondent data (SPSS `.sav`, or CSV/Excel with a
codebook) and the brief. Claude reads them, maps questions to variables, proposes banners, bases,
nets and tests, and writes a **tabulation spec**: declarative JSON, validated against a schema
and a rulebook of 128 rules. The researcher approves it. A deterministic Python engine then
computes every count, percentage, mean, NPS, effective base and significance letter, writes an
Excel workbook and checks its own output.

```
questionnaire + data + brief
        │  Claude (plugin skill): interpret, plan, ask, never compute
        ▼
  tabwright/spec.json ──► validate-spec (schema + 128 rules) ──► researcher approves
        │                                                         (hash-bound)
        ▼  Python engine: no LLM, no network
  run ──► workbook.xlsx, results.json, manifest.json, findings.json, flat.csv
        ▼
  qa  ──► every workbook number traced to results.json; raw data unchanged
```

## Parts

| Path | What |
|---|---|
| `src/tabwright/` | the engine (Python 3.12): readers, profiling, expression language, rule engine, tabulation, statistics, Excel renderer, audit, CLI, MCP server |
| `rulebook/` | the Research Intelligence Rulebook: one YAML file per rule, schema, profiles, generated catalog and traceability |
| `plugin/` | the Claude Code plugin: skill, step modules, rulebook extracts, read-only agents, launcher, bundled runtime |
| `research/` | the desk research: 94 sources, literature and methods reviews, conflicts and how each was settled |
| `benchmarks/` | hand-computed synthetic studies, hostile-ingest study, 49 adversarial specs, ADV-25 plugin run |
| `examples/demo_brand/` | a synthetic brand study with brief, questionnaire, data and an approved spec |
| `docs/` | install, architecture, method statement, validated vs planned, release report |

## Quick start (engine only)

```sh
uv sync
uv run tabwright inspect examples/demo_brand/demo_brand.sav --out /tmp/profile.json
uv run tabwright validate-spec examples/demo_brand/spec.json
uv run tabwright run examples/demo_brand/spec.json --out /tmp/demo_out
uv run tabwright qa /tmp/demo_out
```

Plugin install: see `plugin/README.md` and `docs/install.md`.

## Status

v0.1.0. What is validated and what is planned: `docs/validated_vs_planned.md`. Evidence and open
issues: `docs/release_report.md`.
