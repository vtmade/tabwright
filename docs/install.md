# Install and maintenance

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (manages Python 3.12 and the
  locked dependencies).
- Claude Code 2.1 or later for the plugin.

## Engine (standalone, no LLM)

```sh
git clone <repo> tabwright && cd tabwright
uv sync                          # creates .venv from uv.lock
uv run tabwright --version
uv run pytest                    # 233 tests, about 12 s
```

The MCP server needs the `mcp` extra: it is in the dev group, so `uv sync` installs it. A slim
runtime install is `uv sync --no-dev --extra mcp` (or leave out `--extra mcp` if you only use
the CLI).

Commands (all print JSON; exit 0 ok, 1 blocked by findings, 2 input error):

| command | does |
|---|---|
| `tabwright inspect DATA [--codebook CB] [--id VAR] [--weight VAR] [--out FILE]` | profile the data |
| `tabwright validate-spec SPEC [--draft]` | schema + rule checks against the data |
| `tabwright approve SPEC --by NAME [--date D] [--reference R]` | record a person's approval, bound to the spec content and the data file |
| `tabwright run SPEC --out DIR [--profile P] [--timestamp ISO]` | produce the outputs |
| `tabwright qa DIR` | check a finished run |
| `tabwright schema [--out FILE]` | JSON Schema of the spec |
| `tabwright-mcp` | the same operations as an MCP server over stdio |

## Plugin

**Claude Code**, from GitHub:
```sh
claude plugin marketplace add vtmade/tabwright
claude plugin install tabwright@tabwright
```
From a checkout, one session: `claude --plugin-dir ./plugin`

**Claude Cowork** (desktop app, session on your computer): add the marketplace
`vtmade/tabwright`, or upload the zip made by `uv run python scripts/build_plugin_zip.py`
(`dist/tabwright-plugin.zip`) with **Add > Upload plugin**. In Cowork the engine is reached only
through the plugin's local tool server, which runs on your computer outside the sandbox. It is
started by the launcher, which looks for `uv` on the PATH and then in `~/.local/bin`,
`~/.cargo/bin`, `/opt/homebrew/bin` and `/usr/local/bin`. The `workspace` tool tells Claude
which folder the engine works in; when the app does not pass one, Claude asks you for the
folder's full path. Paths Claude gives from inside the sandbox are mapped onto that folder, and
outputs cannot be written outside it.

First use installs the engine's locked dependencies into
`~/.cache/tabwright/venv-<version>-<hash>` (about a minute, needs PyPI once). Set
`TABWRIGHT_DATA_DIR` to put it elsewhere. Set `TABWRIGHT_DEV=1` to run the repository's engine
instead of the bundled wheel (only when the plugin is loaded from inside the repository).

## Maintenance

After changing the engine or the rulebook:

```sh
uv run python rulebook/tools/validate_rules.py --build   # rulebook schema + generated files
uv run python scripts/build_skill_references.py           # plugin rulebook extracts
uv run python scripts/build_plugin_runtime.py             # plugin wheel + uv.lock
uv run python scripts/build_plugin_zip.py                 # dist/tabwright-plugin.zip for upload
uv run pytest                                             # includes plugin and gate tests
uv run python benchmarks/compare.py                       # writes benchmarks/report.md
claude plugin validate ./plugin --strict
```

`tests/test_plugin.py` fails if the rulebook extracts are stale or the plugin, wheel and package
versions differ. Bump the version in `pyproject.toml`, `src/tabwright/__init__.py` and
`plugin/.claude-plugin/plugin.json` together for a release; the build script refuses a mismatch.

Adding a rule: write `rulebook/rules/<domain>/<ID>.yaml`; if the engine checks it, register a
function with `@check("<automation.check>", "<ID>")` in `src/tabwright/rules/checks.py`; add a
test marked `@pytest.mark.rules("<ID>")`. `test_rulebook_binding.py` and
`test_mandatory_rules.py` enforce the binding and, for mandatory rules, the test.

Reporting styles: copy `rulebook/profiles/reporting/default.yaml`, use `extends: default`, change
only what differs, and point the spec's `reporting_profile` at it. Profiles change presentation,
never numbers.
