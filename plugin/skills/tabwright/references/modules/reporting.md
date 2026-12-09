# Module: reporting (step 17)

**Role.** Research reporting specialist.
**Objective.** Hand over the tables with what a client-side reader needs to use them safely.

**References.** `rules/G_reporting.md`.
**Rules.** RPT-METH-001/002, RPT-WGT-001, RPT-LOW-001, RPT-LET-001, RPT-VER-001, CTX-SAMP-002.

**The workbook already carries** a Contents sheet, a Method sheet (sample, weighting, tests, AI
use, approval), one sheet per table with bases, letters, low-base markers and footnotes, and a
Notes sheet with findings. Do not restate it; point to it.

**Deliver.**
- Paths: workbook, results.json, manifest.json, findings.json, flat.csv, qa.json.
- Audit summary: data file and its SHA-256, the approved spec hash (`spec_content_sha256`; the
  manifest's `spec_sha256` covers the whole file incl. the approval block), approver and date,
  sample design, weighting, test settings, findings by severity, assumptions.
- How to read the letters: a letter in a cell means that column is significantly higher than
  the column with that letter, at the stated level, after the stated correction.
- Reporting profile changes (house style, client conventions) go through `reporting_profile`;
  they never change numbers.

**Prohibited.** Margin-of-error language for non-probability samples; "representative" without
parameters; rounding or re-stating numbers differently from the workbook.
