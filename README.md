# tabwright

Market research data tables, done the way a DP team would, with an AI planner that never touches
the numbers. A plugin for **Claude Code** and **Claude Cowork**, plus a Python engine that runs
without any AI.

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

## Install the plugin

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) on your computer. The
first run downloads the engine's pinned Python packages once; after that it works offline.

**Claude Code**

```sh
claude plugin marketplace add vtmade/tabwright
claude plugin install tabwright@tabwright
```

**Claude Cowork** (desktop app, session running on your computer): add the marketplace
`vtmade/tabwright` under plugins, or download `tabwright-plugin.zip` from the
[latest release](https://github.com/vtmade/tabwright/releases) and use **Add > Upload plugin**.

Then open a folder that holds your questionnaire and data and ask: *"Make the data tables for
this study."* Claude plans, asks you to approve, and only then runs. Details and limits:
[`plugin/README.md`](plugin/README.md) and [`docs/install.md`](docs/install.md).

## What it covers

- **Questions:** single, multi-response (0/1 columns or coded slots), scales, grids, numeric,
  NPS, brand funnels with conversion ratios; derived variables and bands.
- **Bases:** total, asked, answering, valid. Every table declares its base; routing is checked
  against the data.
- **Banners:** any column defined by a filter, including interlocked and overlapping cuts.
- **Weighting:** existing weights, effective base (Kish) for every test.
- **Tests:** column proportions (pooled z), means (Welch t), NPS, subgroup vs the rest;
  overlap-adjusted tests for columns that share respondents; Benjamini-Hochberg, Holm or
  Bonferroni; minimum-base rules.
- **Output:** Excel workbook with contents, method and disclosure sheet, letters, low-base
  markers and footnotes; plus `results.json`, an audit manifest and a flat CSV.

Not in v0.1 (refused, never approximated): complex sample designs, chi-square, creating weights,
tracking tests, paired tests, ranking and constant-sum tables, row percentages, two-tier banner
headers, open-end coding, conjoint, MaxDiff, segmentation, pricing models.
Full list: [`docs/validated_vs_planned.md`](docs/validated_vs_planned.md).

## Status: read this before using it on client work

v0.1.0 is an early release.

- Every number matches independently hand-computed answers on **synthetic** studies
  (4,591 values). It has **not** yet been compared with a DP team's tables on a real study.
- The 128 rules are written from published sources but **none has been signed off** by an
  outside reviewer. Thresholds such as minimum base 30 are conventions you can change.
- In Cowork, the engine path is tested by simulation; treat it as new.

Evidence and open issues: [`docs/release_report.md`](docs/release_report.md). Method:
[`docs/method_statement.md`](docs/method_statement.md). Issues and corrections are welcome.

## Parts

| Path | What |
|---|---|
| `src/tabwright/` | the engine (Python 3.12): readers, profiling, expression language, rule engine, tabulation, statistics, Excel renderer, audit, CLI, MCP server |
| `rulebook/` | the rulebook: one YAML file per rule, schema, profiles, generated catalog and traceability |
| `plugin/` | the plugin: skill, step modules, rulebook extracts, read-only agents, launcher, bundled runtime |
| `research/` | the desk research: 94 sources, literature and methods reviews, conflicts and how each was settled |
| `benchmarks/` | hand-computed synthetic studies, hostile-ingest study, 49 adversarial specs |
| `examples/demo_brand/` | a synthetic brand study with brief, questionnaire, data and an approved spec |
| `docs/` | install, architecture, method statement, validated vs planned, release report |

## Engine only (no AI)

```sh
git clone https://github.com/vtmade/tabwright && cd tabwright
uv sync
uv run tabwright validate-spec examples/demo_brand/spec.json
uv run tabwright run examples/demo_brand/spec.json --out out/demo
uv run tabwright qa out/demo
uv run pytest
```

## Licence, credit and name

Open source under the [Apache License 2.0](LICENSE). You may use, change and redistribute the
code, including commercially, provided you keep the copyright and [`NOTICE`](NOTICE) (credit to
the author) with it. The names "Tabwright" and "Research Edge" are not licensed: a fork or
product needs its own name. See [`TRADEMARKS.md`](TRADEMARKS.md).

## Feedback

- Something broke, or a number disagrees with yours:
  [open an issue](https://github.com/vtmade/tabwright/issues).
- A rule you would write differently, or a method to cover next:
  [start a discussion](https://github.com/vtmade/tabwright/discussions).
