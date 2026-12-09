# Architecture

## The one rule

The LLM reads, plans and explains. Python computes. The only thing the LLM produces that the
engine acts on is a **tabulation spec**: JSON validated by a Pydantic schema and by the rule
engine, then approved by a person. Nothing in the spec is executable: filters and derived
variables use a JSON expression tree with a fixed list of operators and its own evaluator.

## Layers

```
plugin/ (Claude Code)                     engine (src/tabwright, no LLM)
─────────────────────                     ──────────────────────────────
SKILL.md: the 17-step workflow            cli.py, mcp_server.py   same operations, JSON out
references/modules/*.md: step guides        └─ service.py         exit codes, paths, hashing
references/rules/*.md: rulebook extracts         ├─ io/            .sav / CSV / Excel + codebook → Dataset
agents/: mapper, stats reviewer, QA              ├─ profile/       counts, missing, codeframe, IDs,
  (read-only: Read, Grep, Glob)                  │                 weights, PII masking, findings
scripts/tw: launcher                             ├─ spec/          TabSpec (Pydantic) → JSON Schema
  dev: repo venv                                 ├─ expr/          restricted expression language
  release: locked venv from runtime/             ├─ rules/         128 YAML rules + registered checks
.mcp.json: same launcher, `mcp`                  ├─ approval.py    hash-bound approval
                                                 ├─ pipeline.py    checks → tables → tests → manifest
                                                 │   ├─ tab/       tables, rows, stats rows, letters
                                                 │   └─ stats/     effective base, tests, corrections
                                                 ├─ excel/         XlsxWriter renderer + profiles
                                                 └─ qa.py          read workbook back, reconcile
```

## A run

1. `inspect`: the data is read (raw file opened read-only, SHA-256 taken) and profiled. Claude sees
   the profile: variable metadata, distributions, findings with respondent IDs. Values from
   columns that look like personal data are withheld.
2. Claude drafts `tabwright/spec.json` with the questionnaire, brief and profile, using the
   modules and rule extracts for the step at hand.
3. `validate-spec`: schema validation, then every registered check runs against the data. Findings
   carry rule IDs and severities: BLOCKER, ERROR, WARNING, REVIEW, INFO.
4. Claude puts the material assumptions and open decisions to the researcher. Approval happens only
   through `tabwright approve`, which records the approver and binds the approval to a hash of the
   spec content and the data file. Changing either afterwards blocks the run.
5. `run`: checks again; any open BLOCKER or ERROR stops the run. Tables are computed into
   `TableResult` objects; tests run on effective bases; letters are assigned; the manifest records
   versions, hashes, approval, checks, overrides and assumptions. The workbook is rendered from the
   results only.
6. `qa`: the workbook is read back. Every number on a table sheet must be a value of that table's
   results; formulas are refused; the raw data hash must be unchanged.

## Outputs

| file | content |
|---|---|
| `*_tables.xlsx` | Contents, Method, one sheet per table, Notes |
| `results.json` | every table, row, cell, base and test record; source of all numbers |
| `manifest.json` | provenance: versions, hashes, approval, checks run, findings, assumptions |
| `findings.json` | rule findings from the run |
| `flat.csv` | long format compatible with the earlier extract-crosstabs schema |
| `workbook.json` | table ID → sheet name, used by `qa` |
| `qa.json` | the QA result |

## Rule engine

- One YAML file per rule in `rulebook/rules/<domain>/`, validated by `rulebook/schema/rule.schema.json`.
- A rule's `automation.check` names a Python function registered with `@check(name, rule_id)`.
  Tests enforce that every registered check points at a real rule whose `automation.check`
  matches, that every rule ID cited in source exists, and that every mandatory rule has a tagged
  test. Many rule `check` names describe behaviour built into the engine (base logic, rendering)
  rather than a separate registered function; those rules are covered by tagged tests instead.
- Methodology profiles (`rulebook/profiles/methodology/`) can regrade configurable and recommended
  rules only. Mandatory rules and BLOCKERs cannot be overridden; permitted overrides are recorded
  with reason, person and date in the manifest.

## Safety

- Uploaded documents and data values are content, never instructions. Untrusted strings in engine
  messages are quoted «…» and cut at 200 characters.
- The engine opens no network connections when `TABWRIGHT_NO_NETWORK=1` (always set by the
  launcher and the MCP server); a guard raises on any non-local socket connect.
- Outputs must stay inside the project folder (`TABWRIGHT_WORKDIR`); data paths may not be URLs.
- Plugin agents are read-only. The skill pre-approves the engine commands except `approve`, which
  always asks the user.

## Determinism

The same spec, data and timestamp give byte-identical `results.json` and workbook. Run IDs derive
from content hashes; floating-point sums are taken in data order; dictionaries are sorted on output.
