# Reporting conventions for data tables (tab books)

Agent: reporting-specialist (prefix REP). Date: 2026-12-09.
Note: the agent's Write call was refused by the harness, so the orchestrator saved its returned text here unchanged in substance.
Scope: the Excel deliverable for tabwright v0.1. Profile: `rulebook/profiles/reporting/default.yaml`. Sources: `research/register_parts/REP.csv`.

## 1. What was read

| ID | Source | Access | Used for |
|---|---|---|---|
| REP-01 | BPC Rules of Disclosure | full | what computer tables must contain |
| REP-02 | AAPOR Code, Disclosure Standards III.A | full (web page, via summary) | method/disclosure sheet |
| REP-03 | ESOMAR/WAPOR Guideline 2026 | partial (researcher obligations, 7.1-7.4) | disclosure, DK, small subgroups, synthetic data |
| REP-04 | MRS "How to read opinion polls" (2024) | partial | reader checklist |
| REP-05 | YouGov / Mayor of London tables, Dec 2017 | partial (pp1-2) | layout: bases, nets, integer % |
| REP-06 | Economist/YouGov tab report, Aug 2020 | partial | contents, totals row, method block |
| REP-07 | UVA/Ipsos tables, Feb 2018 | full (1 p) | letters, low-base markers, footer legend |
| REP-08 | Q wiki, Cell comparisons | partial | letter case, min sample, no-test symbol |
| REP-09 | IBM SPSS Custom Tables, column proportions example | full | letter placement, no-test marker |
| REP-10 | UNICOM Intelligence column proportions | partial | letters only on visible columns |
| REP-11 | Q help article on column comparisons | metadata (403) | corroboration only |
| REP-12 | ESOMAR/WAPOR 2014 | metadata (timed out) | not used |

Not opened: WinCross docs, Pew toplines, ONS tables, MRS Code full text, ISO 20252 (paywalled).

## 2. Findings

### 2.1 Disclosure
- BPC: computer tables with exact questions in order, all response codes, weighted and unweighted bases; weighting description with weighted and unweighted figures for every weighting variable. [REP-01] (industry_convention)
- ESOMAR/WAPOR 2026: weighted and unweighted distributions of weighting variables; % don't know; exact wording and options; AI use; share of synthetic data. Warns against claims on subgroups too small for reliability, sets no number. [REP-03] (industry_convention)
- AAPOR III.A: strategy, sponsor, wording, population, sample source and probability status, mode, dates, completes; margin of error only for probability samples (non-probability must say precision is not provided); weighting or "unweighted"; processing and exclusions; limitations; AI use with human oversight. [REP-02] (industry_convention)
- MRS: is the sub-sample robust, are differences significant. [REP-04]
- These govern published polls; tabwright uses them as defaults for client tab books (expert judgment).

### 2.2 Table layout in real tab books
- Title block: table number and title, question text, base. Ipsos labels base rows "(unwtd)" / "(wtd)". [REP-05..07] (agency_preference)
- Banner: Total first, then spanning groups; Ipsos letters A..M across groups. [REP-07]
- Base order: YouGov GLA weighted then unweighted; Ipsos unweighted then weighted; Economist unweighted only at bottom. (conflict 4.1)
- Cells: Ipsos stacks count, %, letter rows; YouGov/Economist % only; all whole-number %.
- Rounding: nothing forced to 100 (Economist Totals row 99%/101%; Ipsos Sigma row).
- Nets: YouGov puts capitalised nets after members. [REP-05]
- Ipsos footer: columns tested, "Minimum Base: 30 (**), Small Base: 100 (*)", "Overlap formulae used", contents link. [REP-07]

### 2.3 Significance letters
- Placement is the same in every tool read: the lower column's letter goes in the higher column's cell. [REP-08..10] (software_practice)
- Letters only on visible columns. [REP-10]
- Case: Q lowercase p≤0.05 / uppercase p≤0.001; SPSS capitals for smaller alpha; Ipsos one level uppercase. Shared rule: uppercase = stricter level.
- No-test markers: SPSS "." when a proportion is 0 or 1; Q "-" when not tested, default minimum sample 2; Ipsos minimum 30.

### 2.4 Low bases
- Ipsos: "*" below 100, "**" below 30 ("not tested" is an inference). No code sets a number; thresholds are agency defaults.

## 3. Recommended layout

### 3.1 Contents sheet
```
ACME Brand Tracker 2026 - Data tables
Client | Fieldwork | Sample | Unweighted total | Weighted by
tabwright version | rulebook | profile | run id | spec sha256
Table | Q id | Title | Base | Unwtd | Wtd | Link
Sheets: Contents | Method | T1..Tn | Weighting | Notes
```

### 3.2 Table sheet
```
 Table 3   Q3   Satisfaction with Brand X                         [Back to contents]
 Q3. How satisfied are you with Brand X overall? (0-10)
 Base: Users of Brand X   Filter: Q2 = 1   Weighted by: wt_final

                                 |       |    Gender     |        Age         |
                                 | Total | Male | Female | 18-34| 35-54| 55+ |
                                 |       |  A   |   B    |  C   |  D   |  E  |
 Unweighted base                 |  487  | 251  |  236   |  97* | 212  | 178 |
 Weighted base                   |  502  | 246  |  256   | 140  | 205  | 157 |
 NET: Satisfied (8-10)           |  281  | 125  |  156   |  63  | 120  |  98 |
                                 |  56%  | 51%  |  61%   | 45%  | 59%  | 62% |
                                 |       |      |   A    |      |  C   |  C  |
   10 Completely satisfied       |  ...                                       |
 Don't know                      |    6  |   2  |    4   |   -  |   3  |   3 |
 Mean / SD / SE / Base for mean  |  ...                                       |

 Footer: base and weight; rounding note; test, level, correction, effective base,
 overlap; columns tested; low-base legend; version stamp.
```
Why: numbers stay numeric with letters on their own row; unweighted base first because it drives low-base markers; nets above with members indented (configurable); low-base markers in the base row; % stored unrounded with format `0%;-0%;"-"`.

### 3.3 Method sheet
Project, sponsor, conducted by, fieldwork, population, coverage, sample type and source, mode/languages, achieved n, weighting statement and diagnostics (min, max, mean, SD, Kish efficiency), precision statement (no MoE for non-probability), statistical tests (generated from Results), data processing (from audit log), AI use, limitations, not tabulated, version stamp.

## 4. Conflicts
1. **Base row order:** both bases required (BPC, ESOMAR/WAPOR). Default unweighted first, at top; effective base row available, off. Configurable.
2. **Letter case/levels:** default one 95% level, uppercase; with two levels uppercase = stricter; footer explains. Configurable.
3. **Net position:** YouGov below; default above, indented, "NET: " prefix. Configurable.
4. **Minimum base:** Q 2, Ipsos 30, codes none. Decided with STAT: no test below 30 unweighted or effective (STAT C11); flags configurable.
5. **Totals/sigma row:** default off for single, on for multi. Configurable.
6. **Publication window:** BPC 2 working days vs ESOMAR/WAPOR 48 h; not a software concern.
7. **MoE for non-probability:** default follows AAPOR, driven by `project.sample_design`; client override must be recorded.

## 5. Gaps
- WinCross, Quantum/UNICOM table spec and full SPSS CTABLES manuals not opened.
- Meaning of Ipsos "**" not stated by source.
- No statistical basis for 100/30 thresholds.
- MRS Code and ISO 20252 not read.
- Statistical disclosure control not researched (`suppress_threshold` off by default).
- Tracking tables, charts, PPT export, RTL out of scope.
- Accessibility: "colour never the only marker" is expert judgment.

## 6. Engineering requirements
- **REP-R01** Renderer reads only Result objects plus a reporting profile; no arithmetic on survey values; changing the profile never changes a stored number, base or sig flag. (expert_judgment)
- **REP-R02** Reporting profile validated against a schema; unknown keys → ERROR; `extends` deep-merges. (expert_judgment)
- **REP-R03** Contents sheet: table no., question id, title, base, unweighted/weighted base, filter, hyperlink to each table; every link resolves. [REP-06, REP-07]
- **REP-R04** Each table links back to Contents. [REP-07]
- **REP-R05** Sheet names unique, ≤31 chars, no `[]:*?/\`, deterministic.
- **REP-R06** Title block order: number, question id, title, verbatim question, base, filter, weight or "Unweighted". [REP-01, REP-02, REP-06]
- **REP-R07** Question text and labels copied byte-for-byte from metadata; edited labels recorded with original. [REP-01..03]
- **REP-R08** Every weighted table shows unweighted and weighted base rows. [REP-01, REP-03]
- **REP-R09** Tables in spec order; stable table numbers. [REP-01]
- **REP-R10** Letters continue across groups (AA after Z), visible tested columns only, lower column's letter in higher column, uppercase = stricter level, footer explains. [REP-07..10]
- **REP-R11** Counts, %, bases, stats written as Excel numbers; letters/markers in separate cells.
- **REP-R12** % stored unrounded; text renderings round half away from zero (0.125 → 13%, 0.005 → 1% at 0 dp).
- **REP-R13** Summary rows after categories; differing stat base shown in its own row.
- **REP-R14** Never force sums to 100; rounding footnote. [REP-06]
- **REP-R15** DK/refused shown unless excluded; exclusion stated in base description. [REP-03]
- **REP-R16** Low-base markers from unweighted (or effective) base vs profile thresholds; in base row; legend in footer. [REP-03, REP-04, REP-07]
- **REP-R17** Footer generated from methods recorded in the Result: base, weight, filter, MR note, rounding, sig method (test, levels, correction, effective base, overlap), columns tested, legends, notes. [REP-07]
- **REP-R18** Nets visually distinct; members indented with cell indent. [REP-05]
- **REP-R19** Empty labelled categories shown as "-", not dropped. [REP-01]
- **REP-R20** Method sheet with the fields in 3.3. [REP-01..04, REP-06]
- **REP-R21** Missing Method field → REVIEW finding; never invented.
- **REP-R22** Weighting sheet when weighted; Method prints weight min/max/mean/SD/efficiency. [REP-01, REP-03, REP-06]
- **REP-R23** MoE printed only for probability samples, else the non-probability statement unless a recorded override. [REP-02]
- **REP-R24** AI-use statement generated automatically. [REP-02, REP-03]
- **REP-R25** Colour highlighting optional, off; never the only marker. [REP-08]
- **REP-R26** Not-tested cells show the no-test symbol; footer explains. [REP-08, REP-09]
- **REP-R27** Version stamp on Contents, Method and under every table.
- **REP-R28** Identical inputs and manifest → byte-identical .xlsx (created date from manifest).
- **REP-R29** MR tables say "Multiple answers allowed"; sum-of-% row on by default. [REP-06, REP-07]
- **REP-R30** `suppress_threshold` > 0 replaces % and letters below it; bases stay; footer states rule.
