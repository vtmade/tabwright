# Research protocol (all Stage 1 agents)

## Honesty rules
- Cite only what you actually opened in this session. Record access status truthfully: `full`, `partial`, `abstract`, `metadata`.
- Never bypass paywalls or copyright restrictions. If a source is inaccessible, log it with status `metadata` and note the limitation; find an accessible alternative.
- Distinguish, for every finding: `statistical_principle` | `industry_convention` | `software_practice` | `agency_preference` | `client_requirement` | `expert_judgment` | `unverified`.
- A common convention is not a statistical requirement. Say which it is.
- Short quotes only (under ~25 words); otherwise paraphrase.

## Source register — your partial file
Write `research/register_parts/<your-agent-id>.csv` with exactly these columns (UTF-8, RFC 4180 quoting):

```
source_id,title,author_org,pub_date_edition,url_or_ref,section,date_accessed,authority_tier,topic,key_finding,applicability_limits,rules_supported,conflicts,access_status,evidence_type
```

- `source_id`: `<AGENT>-<NN>`, e.g. `STAT-07`. Agent prefixes: METH, QDATA, DP, STAT, REP, PLUG.
- `authority_tier`: 1 standards/peer-reviewed, 2 textbook, 3 software docs, 4 practitioner.
- `rules_supported`: leave blank or give proposed rule topics (e.g. "effective base for sig tests"); rule IDs are assigned in Stage 2.
- `date_accessed`: 2026-12-09 (or actual date).

## Your synthesis file
Must end in **engineering requirements**: numbered, testable statements prefixed with your agent prefix, e.g.
`STAT-R07: Column-proportion tests on weighted data use the Kish effective base of each column, not the weighted or unweighted count. [STAT-03, STAT-11] (statistical_principle)`.

Also list:
- **Conflicts** between sources: what each says, under what conditions, your recommended default and whether it should be configurable.
- **Gaps**: what you could not verify.

## Scope
Focus on what tabwright v0.1 needs (see the plan's "Scope of the first release"). Note anything clearly out of scope as a gap rather than researching it deeply.
