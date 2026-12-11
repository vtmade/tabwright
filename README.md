# Tabwright

**Survey data tables, planned by AI and calculated by a program that does not guess.**

Tabwright is a free add-on (a "plugin") for Claude. You give it a questionnaire and your survey
data. It gives you back a finished Excel workbook of data tables: bases, percentages, nets,
means, NPS, weighting and significance letters, the way a data processing (DP) team would
deliver them.

It covers one step in a researcher's work: moving from survey data to exploring analysis with
an LLM, without leaving the arithmetic to the AI. You do not need to write code to use it.

## The idea in one minute

AI is good at reading a questionnaire and working out which tables a study needs. It is not
reliable at arithmetic, and a wrong number in a table looks exactly like a right one.

So Tabwright splits the job:

| Who | Does what |
|---|---|
| **Claude (the AI)** | Reads your brief, questionnaire and data. Proposes the tables, banners and bases. Asks you when something is unclear. **It does not calculate the numbers.** |
| **The rulebook** | 128 written rules, based on the author's own practice, published sources and open-source data and references. They check Claude's plan against your real data. Serious problems stop everything. |
| **You** | Read the plan and approve it by name. Nothing runs before that. If the plan or the data changes afterwards, it asks you again. |
| **The engine (a Python program on your computer)** | Calculates the counts, percentages, means and significance tests, then builds the Excel file. |
| **The self-check** | Confirms the numbers in the workbook match the engine's results and that your data file was not changed. |

## What you need

1. **A Mac (or Linux) computer with Claude Code or Claude Cowork.** Cowork is part of the Claude desktop app and is the easier
   choice if you do not use a terminal.
2. **A small free helper called `uv`.** The engine uses it to set itself up. You install it once
   (steps below).
3. **An internet connection the first time.** The engine downloads what it needs once, which
   takes about a minute. After that it works offline.

## Set it up

### Step 1: install `uv` (once)

**Mac:** open the Terminal app, paste this line and press Enter:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then close and reopen Claude. (These are the official install commands from
[the uv website](https://docs.astral.sh/uv/getting-started/installation/). Tabwright works on Mac and Linux for now.
Windows is not supported yet.)

### Step 2: add Tabwright to Claude

**In Claude Cowork**

1. Download `tabwright-plugin.zip` from the
   [Releases page](https://github.com/vtmade/tabwright/releases) or from
   [theresearchedge.co/tools](https://theresearchedge.co/tools/).
2. In Cowork, choose **Add**, then **Upload plugin**, and pick the zip file.

**In Claude Code**, type these two lines, one at a time:

```
claude plugin marketplace add vtmade/tabwright
claude plugin install tabwright@tabwright
```

## Use it

1. **Put your study in one folder.** The questionnaire (Word, PDF or text), the data file, and
   the brief if you have one.
2. **Open that folder** in Cowork or Claude Code.
3. **Ask in plain words**, for example:

   > Here is a brand study: questionnaire, brief and SPSS data. Please make the data tables.

4. **Answer Claude's questions.** It will ask about anything the documents do not settle: who
   the base should be, whether to weight, how to treat "Don't know".
5. **Read the plan and approve it.** Claude shows the tables it intends to run and every
   assumption it made. When you are happy, say so and give your name.
6. **Open your tables.** They are in a new folder called `tabwright/out` inside your study
   folder.

If Claude asks for "the full path of your project folder" in Cowork, it means the location of
your study folder on your computer, for example `/Users/yourname/Documents/BrandStudy`. On a
Mac, right-click the folder, hold the Option key and choose "Copy as Pathname".

### What you get

| File | What it is |
|---|---|
| The Excel workbook | A contents page, a method and disclosure page, and one sheet per table with bases, percentages, nets, means, significance letters, low-base markers and footnotes |
| `results.json` | The numbers and tests behind the workbook, unrounded |
| `manifest.json` | The audit record: which data, which plan, who approved it, which rules ran and what they found |
| `flat.csv` | The same tables in one long list, handy for charts or other tools |

## What it can handle

- **Data:** SPSS (`.sav`) files, or CSV and Excel files with a codebook.
- **Questions:** single choice, multiple choice, rating scales, grids, numeric answers, NPS and
  brand funnels.
- **Bases:** the whole sample, those asked, those who answered, or valid answers only. Each table
  states its base, and routing is checked against the data.
- **Banners:** any group you can describe, such as "women aged 18 to 34" or "buyers of Brand A",
  including groups that overlap.
- **Weighting:** uses the weights already in your file, and tests on the effective base.
- **Significance tests:** percentages and means between columns, with letters. Columns that
  share respondents get a test built for that. Small bases are flagged and not tested.

### Mistakes it is built to catch

- "Don't know" left inside a rating scale, pulling the mean.
- People who answered a question they were not meant to be asked.
- A net that counts one person twice.
- Duplicate respondents, impossible codes and odd weights.
- A significance test run on the weighted count.
- A margin of error claimed for an opt-in panel.

## What it does not do yet

Tabwright declines these and tells you so. It does not give a rough answer in their place.

- Complex sample designs (strata, clusters), chi-square tests, paired tests
- Creating or raking weights
- Wave-on-wave tracking tests
- Ranking and constant-sum tables, row percentages, two-level banner headings
- Coding open-ended answers
- Conjoint, MaxDiff, segmentation and pricing models

## Please read before using it on client work

This is **version 0.1**, an early release.

- Its numbers match hand-calculated answers on **made-up test studies**. It has **not** yet been
  compared with a DP team's finished tables on a real study.
- The 128 rules are based on the author's own practice, published sources and open-source
  references. They have **not yet been reviewed by an outside expert**.
- It has been tested end to end in Claude Code. In Cowork the engine was tested under simulated
  conditions, so treat that route as new.

The sensible first test: run it on a study where you already have correct tables, and compare.

## Your data

- Your respondent file stays on your computer. The engine opens it read-only and sends nothing
  anywhere.
- Claude does see what it reads: the questionnaire, the brief, and summaries of the data such
  as question labels, answer codes and counts. That goes to Anthropic as in any Claude
  conversation. Claude is not given respondent-by-respondent rows, and columns that look like
  names, e-mails or free text are withheld.
- For confidential client studies, check your company's rules on AI tools first.

## Tell me what you find

Tabwright is working towards a complete open-source alternative to the popular
cross-tabulation tools. Input from people who do this work would help a great deal.

- **A number disagrees with yours, or something broke:**
  [open an issue](https://github.com/vtmade/tabwright/issues). Say what you expected and what
  you got. Please do not attach real respondent data.
- **You would write a rule differently, or want a method added:**
  [start a discussion](https://github.com/vtmade/tabwright/discussions).
- **You have a table that tools usually get wrong:** share an anonymised or made-up version.
  Hard cases are the most useful gift.

## Licence, credit and name

Tabwright is open source under the [Apache License 2.0](LICENSE). You may use it, change it and
share it, including at work, as long as you keep the credit in the [`NOTICE`](NOTICE) file.

The names "Tabwright" and "Research Edge" are not part of that licence. If you build your own
version, please give it its own name. Details: [`TRADEMARKS.md`](TRADEMARKS.md).

Made by Vinay Thakur as part of the [Research Edge Series](https://theresearchedge.co).

---

## For developers

The engine is an ordinary Python 3.12 package and runs without any AI.

```sh
git clone https://github.com/vtmade/tabwright && cd tabwright
uv sync
uv run tabwright validate-spec examples/demo_brand/spec.json
uv run tabwright run examples/demo_brand/spec.json --out out/demo
uv run tabwright qa out/demo
uv run pytest
```

| Path | What |
|---|---|
| `src/tabwright/` | the engine: readers, profiling, expression language, rule engine, tabulation, statistics, Excel renderer, audit, CLI, MCP server |
| `rulebook/` | one YAML file per rule, with schema, profiles and generated traceability |
| `plugin/` | the Claude plugin: skill, references, agents, launcher, bundled runtime |
| `research/` | the desk research behind the rules: 94 sources and how conflicts were settled |
| `benchmarks/` | hand-computed synthetic studies, a hostile-data study, 49 adversarial cases |
| `examples/demo_brand/` | a synthetic brand study with an approved table plan |
| `docs/` | [install](docs/install.md), [architecture](docs/architecture.md), [method statement](docs/method_statement.md), [validated vs planned](docs/validated_vs_planned.md), [release report](docs/release_report.md) |
