# Tabwright — working rules for this repo

Read PROGRESS.md first: it holds the goal, decisions, what's done and what's next.

## The one rule
The LLM interprets, plans and orchestrates. Python computes every number. Nothing numerical in an output may come from model reasoning.

## Layout
- `research/` — evidence register and research synthesis (Stage 1).
- `rulebook/rules/<domain>/<RULE-ID>.yaml` — one rule per file; `rulebook/build/` is generated, never hand-edited.
- `src/tabwright/` — the engine. Must run with no LLM.
- `benchmarks/` — owned by the independent QA role. Expected values are written from the rulebook and hand calculation, never by reading engine code.
- `plugin/` — the Claude plugin (skills, agents, commands, MCP wrapper).
- No R anywhere: the engine, plugin and benchmarks are Python only (decision 2026-12-09).

## Engineering rules
- Python 3.12 via `uv`. Run `uv run pytest`, `uv run ruff check`, `uv run mypy src`.
- No `eval`/`exec` anywhere. Filters and derived variables use the restricted expression tree in `src/tabwright/expr/`.
- Raw data files are opened read-only and never written.
- Every table result carries lineage: spec hash, data hash, rule IDs applied.
- Unsupported statistical methods return an `unsupported_method` status; never approximate silently.
- Tests name the rule IDs they cover (`@pytest.mark.rules("TAB-BASE-001")`).
- Commit at the end of each stage; do not push unless the user asks.
