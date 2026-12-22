# Milestone reports (M4 to M8)

Written for the product owner. Each report gives the test output, the numbers, the deviations and the
open questions. Full decisions are in DECISIONS.md; the earlier build's `git status` is there too.

---

## M4: UC2 SCH floor schedule (commit: see `git log`, "M4: ...")

### Before porting: earlier build state

`git status` in `C:\Users\Admin\Downloads\uc3_data` (HEAD f3415b4) showed six modified files (api/main.py,
frontend/web/screens/uc2.js, tests/test_acceptance_sheet.py, tests/test_verify_labels.py,
tests/test_verify_refusals.py, uc1/export_uc2.py) and one untracked file (tests/test_stage10_fixes.py);
`git diff --stat`: 6 files changed, 157 insertions(+), 40 deletions(-). None of the files ported in any
milestone is among them, so all ports are attributed to HEAD f3415b4 (DECISIONS.md, "Reuse of the earlier POC").

### Tests before the code (ported and new tests failing)

```
FAILED app/backend/tests/test_m4_uc2.py::test_ported_spare_is_applied_once_per_column
FAILED app/backend/tests/test_m4_uc2.py::test_ported_strict_real_row_flag - M...
FAILED app/backend/tests/test_m4_uc2.py::test_api_schedule_and_export - asser...
FAILED app/backend/tests/test_m4_uc2.py::test_ported_workbook_layout_and_plain_number_totals
FAILED app/backend/tests/test_m4_uc2.py::test_reconciliation_sheet_shows_gaps
FAILED app/backend/tests/test_m4_platform.py::test_docs_and_redoc_are_disabled
FAILED app/backend/tests/test_m4_platform.py::test_api_responses_have_no_external_urls
FAILED app/backend/tests/test_m4_platform.py::test_uc1a_report_building_total_is_a_plain_number
        E   AssertionError: formula in Building totals!E2: =SUM(C2:D2)
ERROR app/backend/tests/test_m4_uc2.py::test_ported_documented_spare_rule_on_beta_totals
ERROR app/backend/tests/test_m4_uc2.py::test_ported_pc_three_figures_side_by_side
ERROR app/backend/tests/test_m4_uc2.py::test_sch_has_16_real_and_4_illustrative_rows
ERROR app/backend/tests/test_m4_uc2.py::test_spare_totals_2_328_89_42_3 - Mod...
ERROR app/backend/tests/test_m4_uc2.py::test_guard_per_line_rounding_is_not_used
ERROR app/backend/tests/test_m4_uc2.py::test_guard_spare_on_all_rows_is_not_used
ERROR app/backend/tests/test_m4_uc2.py::test_illustrative_rows_never_get_or_lose_spare
ERROR app/backend/tests/test_m4_uc2.py::test_spare_percentage_is_editable - M...
ERROR app/backend/tests/test_m4_uc2.py::test_reconciliation_462_vs_513_gap_51_flagged
ERROR app/backend/tests/test_m4_uc2.py::test_reconciliation_highbay_0_vs_159_flagged
ERROR app/backend/tests/test_m4_uc2.py::test_reconciliation_light_sensor_matches_but_labels_source
ERROR app/backend/tests/test_m4_uc2.py::test_reconciliation_lists_open_questions
ERROR app/backend/tests/test_m4_uc2.py::test_priced_quantities_come_from_files_not_code
ERROR app/backend/tests/test_m4_uc2.py::test_every_total_drills_to_its_rows
8 failed, 3 passed, 1 warning, 14 errors in 3.75s
```

(Errors are `ModuleNotFoundError: beta_demo.uc2`. The 3 that already passed: no external URLs in the built
frontend or its sources, and run.py binds to 127.0.0.1.)

### After

```
app/backend/tests/test_m4_uc2.py + test_m4_platform.py:  25 passed, 1 warning in 2.90s
Full suite: 130 passed, 2 xfailed, 1 warning in 45.38s      (frontend: tsc -b clean)
```

The 2 xfailed are the UC1B BRD acceptance tests (OQ-M3b-3), unchanged: **NOT MET**.

### Numbers (computed from `dsg_floor_schedule.csv`, nothing typed in)

| | light_sensor | corridor_lobby_P | stair_C | garbage_P | gym_toilet_P | highbay_HB |
|---|---|---|---|---|---|---|
| Total, 16 real rows | 1 | 312 | 84 | 40 | 2 | 0 |
| With 5% spare, per column | **2** | **328** | **89** | **42** | **3** | 0 |
| Guard: rounding per row (not used) | | 337 | 99 | 54 | | |
| Guard: spare on all 20 rows (not used) | | 369 | 101 | 42 | 3 | |

- P+C with spare **462** (438 before spare). Priced **513** (BRD: costing sheet). Gap **51**, flagged.
  The 4 illustrative rows hold 51 P+C (no spare): 462 + 51 = 513 (INT-03).
- High-bay: scheduled **0**, priced **159**, gap 159 flagged; illustrative rows hold 159.
- LC-BRT-TMP: scheduled 2 (1 with spare) vs priced 2 (demo default): matched, labelled.
- Spare % is editable (10% gives 344 corridor/lobby).
- Excel: sheets SCH, Traceability, Reconciliation, Status; every total a plain number (read back with openpyxl, no recalculation).
- UC1A report: BUILDING TOTAL is now a number; before, `=SUM(C2:D2)`.
- `/docs`, `/redoc`, `/openapi.json`: 404. No external URL in the built frontend, its sources or the API responses.
- Server: `Get-NetTCPConnection` shows LocalAddress 127.0.0.1, port 8765.

### Deviations and calls made

- 513 and 159 are labelled **Beta data (BRD)**, not "demo default": the BRD quotes them as the costing sheet's
  priced quantities. Only 55/55/52/58 (and BRT 2) remain demo defaults (D-31).
- FR-2-05 drill-down is partial (floor groups and file lines; the SCH rows name no drawings). FR-2-01
  editable grouping rules: not built. FR-2-06/07 HVAC outlet schedule: out of scope since D-07 (D-33).
- Automation: the M3b file chooser and unrequested downloads trace to a visible browser driven by either the
  Antigravity IDE's `chrome-devtools-mcp --autoConnect` (two instances, attached to your own Chrome) or this
  session's headed Playwright MCP window. Which one cannot be proven now. Nothing stopped (not ours);
  headless Edge with a throwaway profile is used from now on (D-36).
- Environment note: the brief says "no pandas 3.x", but `requirements.txt` pins pandas 3.1.2, which is
  installed here and runs the full suite. I did not change it (it would need a network install and a
  re-test of M1-M3b). Decide whether to pin 2.x; the clean-machine test in M8 reports what happens.

### Open questions

BRD Q4 (51 P+C and 159 HB for basement/podiums), INT-12 (spare on high-bay and basement/podium rows),
BRD Q2 (type C).

---

## M5: UC3 costing

### Tests before the code

```
app/backend/tests/test_m5_pricing.py + test_m5_customer_docs.py (before any module existed):
3 failed, 1 passed, 1 warning, 60 errors in 1.64s
(errors: ModuleNotFoundError beta_demo.pricing / quantities / quote_docs; the one pass is
test_settings_cite_costing_fields, which only reads the new settings CSV)
```

All 35 `test_ported_*` tests were among the failures/errors before the port and pass after.

### After

```
test_m5_pricing.py + test_m5_customer_docs.py: 64 passed + 1 control test added later (7 passed in test_m5_customer_docs.py)
Full suite: 195 passed, 2 xfailed, 1 warning in 45.34s      (frontend: tsc -b clean)
```

One failure was found and fixed on the way, both in the test, not the code:
- the first leak run flagged "margin" in the customer xlsx: it was openpyxl's `<pageMargins>` element name.
  The scan now reads text and attribute values of every part (D-42).
- the first PDF decoder only handled Flate; ReportLab writes ASCII85 + Flate, so the scan saw no text.
  It now decodes every stream with pypdf and fails if no content stream is found; a control test shows the
  scan does find cost and margin in the internal PDF.

### Numbers

Label on screen and in every test: **regression of the demo's arithmetic; quantities partly demo defaults,
source unverified; commercial inputs draft.**

| | 15% | 10% |
|---|---|---|
| Imported after discount | 207,200.00 | |
| Imported with customs | 217,560.00 | |
| Local purchase | 44,600.00 | |
| Total cost | **262,160.00** | 262,160.00 |
| Price | 308,423.53 | 291,288.89 |
| T&C | 40,000.00 | 40,000.00 |
| Total selling value | **348,423.53** | **331,288.89** |
| Overall margin (excl. T&C) | 15.00% | 10.00% |

- VAT on: 17,421.18, grand total 365,844.71 (not in the approval value).
- **Rounding (V5), computed by hand outside the app:** full precision 348,423.53; rounded unit prices
  **348,422.12**; difference **1.41**. The earlier POC's 348,422.10 is right only for its 57/55 split (difference 1.43).
  The customer document shows a "Rounding adjustment" line of 1.41.
- What-if: margin 20% gives 367,700.00 (+19,276.47); supplier discount 40% gives 398,934.71; brand swap to
  ESYLUX gives 416,546.91 (synthetic price); markup 15% gives price 301,484.00, margin 13.04%.
- Margin recalculation: 4 re-pricings in well under 1 s (test); the screen shows the time per change.
- Split note on screen: 52 x 300 + 58 x 500 = 44,600; 57 x 300 + 55 x 500 also = 44,600; 30 whole-number splits give that total.

### Deviations and calls made

- **Markup:** the BRD demo agenda lists a markup what-if, so markup exists as a what-if scenario only; markup on
  quotation lines stays "not built" (D-40). This departs from your F5 wording because the file wins.
- **FR-3-03** related items from Beta's ratios: explicit gap (D-41).
- Quantities 513/159 are derived from UC2 and checked against the BRD figures, not typed in (D-38).
- Not carried over from the earlier tests: the two rules.csv tests (F2 drops rules.csv) and `test_invalid_customs("five")`.

### Open questions

BRD Q5 (currency), BRD Q13 (costing rules), FR-3-03 ratios, the LCP/cable split (BOQ).

---

## M6: approval, audit, exports

### Tests before the code

```
app/backend/tests/test_m6_approval.py (before approval.py / quotes.py existed):
26 failed, 1 passed, 1 warning, 16 errors in 4.49s
(the one pass: test_approver_roles_follow_the_matrix, which reads only the copied CSVs)
```

First run after the code: 2 failed, 41 passed. Both were test mistakes, now fixed: a Decimal formatted
"12.00%" instead of "12%", and a 7% margin case that rightly also fires AP-04. A third, real finding came next:
AP-02's limit "< 500,000" is not written in the matrix text ("to 499,999"). This is your F6 reading (INT-13);
the test now accepts it only in that exact form and says so (D-44).

### After

```
test_m6_approval.py: 43 passed, 1 warning in 7.23s
Full suite: 238 passed, 2 xfailed, 1 warning in 55.92s      (frontend: tsc -b clean)
```

### What is covered

- AP-01 to AP-08: each fires on its own constructed case; the highest-ranked band approver decides; all fired rules shown.
- F6: 499,999.50 -> GM Sales; 500,000.00 -> Managing Director.
- **S1-S9 (expected by the earlier POC, assumption, not Beta data), all through the API:**
  S1 -> GM Sales (AP-02, 348,423.53); S2 -> Sales manager (AP-01); S3 -> Managing Director (AP-03);
  S4 -> GM Sales (AP-04); S5 -> Export sales manager > GM Sales (AP-08); S6 -> GM Sales (AP-06);
  S7 -> Sales manager (AP-01, synthetic grille prices); S8 -> Finance manager > GM Sales (AP-07, C0006 credit 250,000);
  S9 -> Managing Director (AP-05; AP-06 also fires).
- Wrong role -> 403 (each of the 5 other roles); no or unknown user -> 401; a typed name is not a user.
- Submitter cannot approve (403). Rejection without a comment -> 422. One rejection rejects a two-step route.
  All steps must approve (S8: Finance, then GM). Approved only once (409).
- Re-price on approval: changing LC-PB4G's list price after submission -> 409 "total changed since submission"; the quote stays pending.
- Revise: version 2, same number, parent link; version 1 stays Rejected.
- Exports: customer Excel/PDF only after approval, leak-scanned (no cost, discount, customs, margin, approver names);
  internal Excel/PDF with route, fired rules, audit events, quantity sources; all Excel totals plain numbers.
- Audit: every action in the quotation's event list and in the global audit trail.

### Deviations and calls made

- Who may create quotations and set special prices follows `costing_fields.csv` "editable_by" (D-45): Estimator
  and Sales manager prepare; only the Sales manager sets a special price or customer discount.
- "Sent" status not built (no ERP / e-mail; FR-3-08 out of scope).
- Interpretations INT-01/02/13 stay "to confirm with Beta".

## M7: end to end through the API; FR-3-09 HVAC pricing

### Tests before the code

```
Ported HVAC tests with hvac_pricing.py moved aside:
ERROR test_m7_end_to_end.py::test_ported_exact_model_and_size_are_matched_and_priced
ERROR test_m7_end_to_end.py::test_ported_lines_without_an_exact_item_are_flagged_not_guessed
ERROR test_m7_end_to_end.py::test_ported_every_output_says_synthetic_price
2 deselected, 3 errors in 0.44s
```

Deviation: the end-to-end test was written after the `quote_id` hook and HVAC endpoint were wired, so it was not
seen failing against missing code. Its first run failed on a test mistake (`building_total` instead of the
batch's `building_totals[].total`), fixed.

### After

```
test_m7_end_to_end.py: 5 passed, 1 warning in 5.31s
Full suite: 243 passed, 2 xfailed, 1 warning in 58.04s      (frontend: tsc -b clean)
```

### The flow (one test, all through the API)

1. Upload the two stand-in DXF drawings (Estimator) -> processing -> building totals equal the answer key -> Excel report.
2. UC2 SCH for SP-01: P+C with spare 462 -> SCH Excel.
3. `/api/uc3/sp01` quantities -> save quotation -> total selling value 348,423.53.
4. UC2 reconciliation against that quotation: LC-PD360-8M 462 scheduled vs 513 priced, gap 51, flagged.
5. Submit -> route GM Sales -> GM Sales approves -> Approved.
6. Customer and internal Excel / PDF; customer Excel holds 348,423.53.
7. The audit trail holds export_count_report, export_sch, create, submit, approve, export_quotation.

The drawings (Saffron Heights) and the SCH (SP-01) are different buildings; no file links them (D-50).

### FR-3-09 HVAC pricing (lower priority, built)

`GET /api/uc3/hvac-pricing/{schedule_id}` plus a panel on the costing screen. Specimen 3: 666 of 1,974 lines
priced (27 manufactured items, price without T&C 160,191.36 AED, **synthetic prices**); 1,308 not priced, chiefly
SLG16 (458) and SLRB16 (454) sold per metre with no conversion, SARB (90), "SARB / SAG" (33), "SADB / RAD" (25);
1,048 lines have a size not verified by UC1B and are counted.

### Not done in M7

- Saffron Heights path (UC1A counts -> UC2 -> UC3 for the stand-in building): **cut** (D-50).
- No browser-driven end-to-end test; the UI was checked by headless screenshots only.

### Open questions added

- HVAC: how are linear grilles (per m) quantified from a schedule line (length per outlet)? Until answered they are not priced.

## M8: independent verification

`tools/verify_independent.py` (standard library only; no app imports: `grep beta_demo` finds 0 lines) and
`docs/VERIFICATION_REPORT.md` (results, clean machine, FR traceability, "Demo-ready for / Not demo-ready for").

### First run (working repository) and what changed in the verifier

61 checks: 53 VERIFIED, 2 NOT MET, 6 FAILED. All six failures were mistakes in the verifier, not the app:
- it expected every warning to name all six suspect rows; each warning names the row its run uses (PF-00360 or PF-00361). Now: 17/17 negative runs carry an "Implausible" warning naming a suspect row;
- S6 was created as the Estimator; a special price needs the Sales manager (403 is the right answer). Now retried as the Sales manager on 403;
- the PDF reader missed ReportLab's streams (`~>endstream` with no newline). Fixed; the control on the internal PDF now finds its content;
- it expected 413 for a single oversized or .exe file; the app rejects such files one by one with a message and keeps the rest of the set (FR-1A-03 asks for a clear message). Now checks the per-file rejection, plus 81 files -> 413;
- the BRD FR parser and the report heading match. Fixed.

### Clean machine (run 1)

```
git clone -> 239 files; docs/beta: 89
scripts\setup.ps1 -> found 0 vulnerabilities; vite build OK; "Setup done"; setup exit 0 in 70 s
Python 3.12.10; fastapi 0.168.3; openpyxl 3.1.5; pandas 3.1.2; reportlab 5.1.3; uvicorn 0.58.0
run.py --no-browser --port 8792: 13 endpoints -> 200
verify_independent.py --base-url http://127.0.0.1:8792: 68 checks: 1 FAILED, 2 NOT MET, 65 VERIFIED
(the FAILED one: traceability, run before docs/VERIFICATION_REPORT.md existed)
```

### Final run (working repository, own server, temporary state)

```
server started on 127.0.0.1:8791, state in C:\Users\Admin\AppData\Local\Temp\beta_verify_hqvtwl8v
[VERIFIED  ] UC1A   answer key: building totals = sum of per-level true counts (Beta file consistency): expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}; got {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}
[VERIFIED  ] UC1A   per-level counts equal answer_key_counts.csv: expected 25/25 rows; got 25/25 rows
[VERIFIED  ] UC1A   building totals L07 + B01 equal answer_key_building_totals.csv: expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}; got {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}
[VERIFIED  ] UC1A   count report Excel: formulas (BUILDING TOTAL as plain numbers): expected 0; got 0
[VERIFIED  ] UC1B   80 reference runs: size and basis returned by the API equal selection_reference_runs.csv: expected 80/80; got 80/80  (fidelity to Intertec's engine (selection_engine.py), not Beta's software)
[VERIFIED  ] UC1B   runs with a negative output (recomputed from the CSV) = API list: expected (17, ['SEL-REF-019', 'SEL-REF-022', 'SEL-REF-023', 'SEL-REF-024', 'SEL-REF-025', 'SEL-REF-026', 'SEL-REF-027', 'SEL-REF-028', 'SEL-REF-029', 'SEL-REF-030', 'SEL-REF-031', 'SEL-REF-032', 'SEL-REF-033', 'SEL-REF-034', 'SEL-REF-035', 'SEL-REF-036', 'SEL-REF-039']); got (17, ['SEL-REF-019', 'SEL-REF-022', 'SEL-REF-023', 'SEL-REF-024', 'SEL-REF-025', 'SEL-REF-026', 'SEL-REF-027', 'SEL-REF-028', 'SEL-REF-029', 'SEL-REF-030', 'SEL-REF-031', 'SEL-REF-032', 'SEL-REF-033', 'SEL-REF-034', 'SEL-REF-035', 'SEL-REF-036', 'SEL-REF-039'])
[VERIFIED  ] UC1B   grille and diffuser reference runs through POST /api/uc1b/select (size, basis, every output): expected 63/63; got 63/63
[VERIFIED  ] UC1B   suspect rows (total pressure falls as airflow rises), recomputed = API: expected ['PF-00360', 'PF-00361', 'PF-00362', 'PF-00363', 'PF-00364', 'PF-00365']; got ['PF-00360', 'PF-00361', 'PF-00362', 'PF-00363', 'PF-00364', 'PF-00365']
[VERIFIED  ] UC1B   every negative-output run sent through /select carries an 'Implausible' warning naming a suspect row: expected 17/17; got 17/17  (named: ['PF-00360', 'PF-00361'])
[NOT MET   ] UC1B   BRD acceptance 1: at least 95% of specimen 3 lines with Beta's model and size: expected >= 95%; got 46.9% (925 of 1974)  (SLD45/RLD45/SADB/RAD have no performance table; many SARB/SAG sizes not in the grille data (OQ-M3b-3))
[NOT MET   ] UC1B   BRD acceptance 2: all 53 over-limit lines flagged: expected 53 of 53; got 2 of 53 (51 not checked, 0 missed)
[VERIFIED  ] UC2    rows: real / illustrative (dsg_floor_schedule.csv is_synthetic): expected (16, 4); got (16, 4)
[VERIFIED  ] UC2    totals with 5% spare, ceil per column, real rows only: expected [2, 328, 89, 42, 3, 0]; got [2, 328, 89, 42, 3, 0]
[VERIFIED  ] UC2    API totals with spare: expected [2, 328, 89, 42, 3, 0]; got [2, 328, 89, 42, 3, 0]
[VERIFIED  ] UC2    P+C with spare: recomputed / API: expected (462, 462); got (462, 462)
[VERIFIED  ] UC2    guard: per-row rounding gives a different figure (must not be used): expected != 462; got 493
[VERIFIED  ] UC2    guard: spare on real + illustrative rows gives 515 (must not be used): expected 515; got 515
[VERIFIED  ] UC2    BRD text contains 462, 513 and 159: expected True; got True
[VERIFIED  ] UC2    reconciliation P+C: scheduled 462 vs priced 513, gap 51, flagged: expected (462, 513, 51, True); got (462, 513, 51, True)
[VERIFIED  ] UC2    reconciliation high-bay: 0 vs 159, flagged: expected (0, 159, 159, True); got (0, 159, 159, True)
[VERIFIED  ] UC2    illustrative rows listed separately: expected 4; got 4
[VERIFIED  ] UC2    SCH Excel: formulas: expected 0; got 0
[VERIFIED  ] UC3    total cost recomputed from erp_item_master.csv: expected 262160; got 262160.00
[VERIFIED  ] UC3    total selling value at 15% (cost / 0.85 + T&C): expected 348423.53; got 348423.53
[VERIFIED  ] UC3    total selling value at 10%: expected 331288.89; got 331288.89
[VERIFIED  ] UC3    SP-01 quantities returned by the API: expected {'LC-PD360-8M': 513, 'LC-HB360-10M': 159, 'LC-BRT-TMP': 2, 'LC-PB4G': 55, 'LC-FR1G': 55, 'LC-LCP-IP65': 52, 'LC-CBL-C1219': 58}; got {'LC-PD360-8M': 513, 'LC-HB360-10M': 159, 'LC-BRT-TMP': 2, 'LC-PB4G': 55, 'LC-FR1G': 55, 'LC-LCP-IP65': 52, 'LC-CBL-C1219': 58}
[VERIFIED  ] UC3    API total selling value at 15%: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    API total selling value at 10%: expected 331288.89; got 331288.89
[VERIFIED  ] UC3    customer document: sum of qty x printed unit price + T&C: expected 348422.12; got 348422.12
[VERIFIED  ] UC3    rounding adjustment line = full total - printed sum: expected 1.41; got 1.41
[VERIFIED  ] UC3    customer document total = 348,423.53: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    the two totals: expected full 348423.53, rounded 348422.12; got difference 1.41
[VERIFIED  ] UC3    LCP/cable 52/58 and 57/55 give the same local total (split not identifiable): expected (Decimal('44600'), Decimal('44600')); got (Decimal('44600.000'), Decimal('44600.000'))
[VERIFIED  ] AP     S1: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-02; recomputed fired ['AP-02']; got GM Sales; fired ['AP-02']  (value 348423.53, margin 0.1500, customer C0001 UAE)
[VERIFIED  ] AP     S2: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales manager; fired ['AP-01']  (value 65147.06, margin 0.1500, customer C0006 UAE)
[VERIFIED  ] AP     S3: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-03; recomputed fired ['AP-03']; got Managing Director; fired ['AP-03']  (value 656847.06, margin 0.1500, customer C0001 UAE)
[VERIFIED  ] AP     S4: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-04; recomputed fired ['AP-04']; got GM Sales; fired ['AP-04']  (value 61805.56, margin 0.1000, customer C0006 UAE)
[VERIFIED  ] AP     S5: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Export sales manager > GM Sales; AP-08; recomputed fired ['AP-02', 'AP-08']; got Export sales manager > GM Sales; fired ['AP-02', 'AP-08']  (value 348423.53, margin 0.1500, customer C0002 Nigeria)
[VERIFIED  ] AP     S6: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-06; recomputed fired ['AP-01', 'AP-06']; got GM Sales; fired ['AP-01', 'AP-06']  (value 65005.88, margin 0.1480, customer C0006 UAE)
[VERIFIED  ] AP     S7: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales manager; fired ['AP-01']  (value 34928.47, margin 0.1500, customer C0007 UAE)
[VERIFIED  ] AP     S8: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Finance manager > GM Sales; AP-07; recomputed fired ['AP-02', 'AP-07']; got Finance manager > GM Sales; fired ['AP-02', 'AP-07']  (value 348423.53, margin 0.1500, customer C0006 UAE)
[VERIFIED  ] AP     S9: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-05; recomputed fired ['AP-04', 'AP-05', 'AP-06']; got Managing Director; fired ['AP-04', 'AP-05', 'AP-06']  (value 59588.24, margin 0.0634, customer C0006 UAE)
[VERIFIED  ] AP     AP-01 to AP-08 each fired by at least one verified scenario: expected ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']; got ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']
[VERIFIED  ] AP     F6 band: value 499999.50 routes to GM Sales: expected (Decimal('499999.50'), 'GM Sales'); got (Decimal('499999.50'), 'GM Sales')
[VERIFIED  ] AP     F6 band: value 500000.00 routes to Managing Director: expected (Decimal('500000.00'), 'Managing Director'); got (Decimal('500000.00'), 'Managing Director')
[VERIFIED  ] SEC    approval by any role other than the route's approver -> 403: expected {'Estimator': 403, 'Sales manager': 403, 'Managing Director': 403, 'Finance manager': 403, 'Export sales manager': 403}; got {'Estimator': 403, 'Sales manager': 403, 'Managing Director': 403, 'Finance manager': 403, 'Export sales manager': 403}
[VERIFIED  ] SEC    no user header -> 401: expected 401; got 401
[VERIFIED  ] SEC    unknown user -> 401: expected 401; got 401
[VERIFIED  ] SEC    rejection without a comment -> 422: expected 422; got 422
[VERIFIED  ] SEC    customer files before approval -> 409: expected 409; got 409
[VERIFIED  ] SEC    approving twice -> 409: expected 409; got 409
[VERIFIED  ] LEAK   customer.xlsx: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the total 348,423.53 must be found)
[VERIFIED  ] LEAK   customer.pdf: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the total 348,423.53 must be found)
[VERIFIED  ] LEAK   control: internal.xlsx does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] LEAK   control: internal.pdf does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] XLSX   customer.xlsx: formulas: expected 0; got 0
[VERIFIED  ] XLSX   internal.xlsx: formulas: expected 0; got 0
[VERIFIED  ] SEC    no external URLs in the page, its assets or API responses: expected []; got []  (allowed: SVG/XML namespaces (w3.org) and React's error-decoder text, never fetched; 5 URLs seen)
[VERIFIED  ] SEC    /docs switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /redoc switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /openapi.json switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    server listens on 127.0.0.1 only: expected ['127.0.0.1:8791']; got ['127.0.0.1:8791']
[VERIFIED  ] SEC    not reachable on the LAN address 192.168.1.5: expected False; got False
[VERIFIED  ] SEC    per-file limits equal upload_limits_proposal.csv (DWG, PDF): expected (50.0, 90.0); got (50.0, 90.0)
[VERIFIED  ] SEC    a DXF one byte over the per-file limit is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected', True)  (File too large: 50.0 MB. The limit for .dxf files is 50 MB (upload_limits_proposal.csv (proposal, pending Beta)
[VERIFIED  ] SEC    a file of a type not accepted (.exe) is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected', True)  (Unsupported file type .exe: upload DXF, DWG or PDF.)
[VERIFIED  ] SEC    a set of 81 files (limit 80) is refused with 413: expected 413; got 413  ({"detail":"Too many files: 81 in one upload. The limit is 80 files per building set (upload_limits_proposal.cs)
[VERIFIED  ] TRACE  every Must FR in the BRD (31) has a row in the report's traceability table: expected []; got []

68 checks in 14.2 s: 2 NOT MET, 66 VERIFIED
```

### Full suite after M8

```
﻿........................................................................ [ 29%]
...............................xx....................................... [ 58%]
........................................................................ [ 88%]
.............................                                            [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
243 passed, 2 xfailed, 1 warning in 56.90s
```

No app code changed in M8.

## Close-out 1: pandas below 3

`requirements.txt`: pandas 3.1.2 -> 2.3.3 (the app needs pandas; see D-56). `.venv` deleted and recreated with
`scripts\setup.ps1`: exit 0 in 106 s; Python 3.12.10, pandas 2.3.3, numpy 2.5.5. Guard test `test_pandas_is_below_3` added
(test_m4_platform.py: 7 passed).

Full suite on the new venv (before the guard test was added):

```
﻿........................................................................ [ 29%]
...............................xx....................................... [ 58%]
........................................................................ [ 88%]
.............................                                            [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
243 passed, 2 xfailed, 1 warning in 72.67s (0:01:12)
```

Independent verifier on the new venv:

```
﻿server started on 127.0.0.1:8791, state in C:\Users\Admin\AppData\Local\Temp\beta_verify_5ekvbgls
[VERIFIED  ] UC1A   answer key: building totals = sum of per-level true counts (Beta file consistency): expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}; got {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}
[VERIFIED  ] UC1A   per-level counts equal answer_key_counts.csv: expected 25/25 rows; got 25/25 rows
[VERIFIED  ] UC1A   building totals L07 + B01 equal answer_key_building_totals.csv: expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}; got {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB': 22, 'KP': 3, 'LC': 5, 'LCP': 2, 'LP': 14, 'MS': 13, 'PD': 5, 'SW1': 31, 'SW2': 10, 'WL': 10}
[VERIFIED  ] UC1A   count report Excel: formulas (BUILDING TOTAL as plain numbers): expected 0; got 0
[VERIFIED  ] UC1B   80 reference runs: size and basis returned by the API equal selection_reference_runs.csv: expected 80/80; got 80/80  (fidelity to Intertec's engine (selection_engine.py), not Beta's software)
[VERIFIED  ] UC1B   runs with a negative output (recomputed from the CSV) = API list: expected (17, ['SEL-REF-019', 'SEL-REF-022', 'SEL-REF-023', 'SEL-REF-024', 'SEL-REF-025', 'SEL-REF-026', 'SEL-REF-027', 'SEL-REF-028', 'SEL-REF-029', 'SEL-REF-030', 'SEL-REF-031', 'SEL-REF-032', 'SEL-REF-033', 'SEL-REF-034', 'SEL-REF-035', 'SEL-REF-036', 'SEL-REF-039']); got (17, ['SEL-REF-019', 'SEL-REF-022', 'SEL-REF-023', 'SEL-REF-024', 'SEL-REF-025', 'SEL-REF-026', 'SEL-REF-027', 'SEL-REF-028', 'SEL-REF-029', 'SEL-REF-030', 'SEL-REF-031', 'SEL-REF-032', 'SEL-REF-033', 'SEL-REF-034', 'SEL-REF-035', 'SEL-REF-036', 'SEL-REF-039'])
[VERIFIED  ] UC1B   grille and diffuser reference runs through POST /api/uc1b/select (size, basis, every output): expected 63/63; got 63/63
[VERIFIED  ] UC1B   suspect rows (total pressure falls as airflow rises), recomputed = API: expected ['PF-00360', 'PF-00361', 'PF-00362', 'PF-00363', 'PF-00364', 'PF-00365']; got ['PF-00360', 'PF-00361', 'PF-00362', 'PF-00363', 'PF-00364', 'PF-00365']
[VERIFIED  ] UC1B   every negative-output run sent through /select carries an 'Implausible' warning naming a suspect row: expected 17/17; got 17/17  (named: ['PF-00360', 'PF-00361'])
[NOT MET   ] UC1B   BRD acceptance 1: at least 95% of specimen 3 lines with Beta's model and size: expected >= 95%; got 46.9% (925 of 1974)  (SLD45/RLD45/SADB/RAD have no performance table; many SARB/SAG sizes not in the grille data (OQ-M3b-3))
[NOT MET   ] UC1B   BRD acceptance 2: all 53 over-limit lines flagged: expected 53 of 53; got 2 of 53 (51 not checked, 0 missed)
[VERIFIED  ] UC2    rows: real / illustrative (dsg_floor_schedule.csv is_synthetic): expected (16, 4); got (16, 4)
[VERIFIED  ] UC2    totals with 5% spare, ceil per column, real rows only: expected [2, 328, 89, 42, 3, 0]; got [2, 328, 89, 42, 3, 0]
[VERIFIED  ] UC2    API totals with spare: expected [2, 328, 89, 42, 3, 0]; got [2, 328, 89, 42, 3, 0]
[VERIFIED  ] UC2    P+C with spare: recomputed / API: expected (462, 462); got (462, 462)
[VERIFIED  ] UC2    guard: per-row rounding gives a different figure (must not be used): expected != 462; got 493
[VERIFIED  ] UC2    guard: spare on real + illustrative rows gives 515 (must not be used): expected 515; got 515
[VERIFIED  ] UC2    BRD text contains 462, 513 and 159: expected True; got True
[VERIFIED  ] UC2    reconciliation P+C: scheduled 462 vs priced 513, gap 51, flagged: expected (462, 513, 51, True); got (462, 513, 51, True)
[VERIFIED  ] UC2    reconciliation high-bay: 0 vs 159, flagged: expected (0, 159, 159, True); got (0, 159, 159, True)
[VERIFIED  ] UC2    illustrative rows listed separately: expected 4; got 4
[VERIFIED  ] UC2    SCH Excel: formulas: expected 0; got 0
[VERIFIED  ] UC3    total cost recomputed from erp_item_master.csv: expected 262160; got 262160.00
[VERIFIED  ] UC3    total selling value at 15% (cost / 0.85 + T&C): expected 348423.53; got 348423.53
[VERIFIED  ] UC3    total selling value at 10%: expected 331288.89; got 331288.89
[VERIFIED  ] UC3    SP-01 quantities returned by the API: expected {'LC-PD360-8M': 513, 'LC-HB360-10M': 159, 'LC-BRT-TMP': 2, 'LC-PB4G': 55, 'LC-FR1G': 55, 'LC-LCP-IP65': 52, 'LC-CBL-C1219': 58}; got {'LC-PD360-8M': 513, 'LC-HB360-10M': 159, 'LC-BRT-TMP': 2, 'LC-PB4G': 55, 'LC-FR1G': 55, 'LC-LCP-IP65': 52, 'LC-CBL-C1219': 58}
[VERIFIED  ] UC3    API total selling value at 15%: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    API total selling value at 10%: expected 331288.89; got 331288.89
[VERIFIED  ] UC3    customer document: sum of qty x printed unit price + T&C: expected 348422.12; got 348422.12
[VERIFIED  ] UC3    rounding adjustment line = full total - printed sum: expected 1.41; got 1.41
[VERIFIED  ] UC3    customer document total = 348,423.53: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    the two totals: expected full 348423.53, rounded 348422.12; got difference 1.41
[VERIFIED  ] UC3    LCP/cable 52/58 and 57/55 give the same local total (split not identifiable): expected (Decimal('44600'), Decimal('44600')); got (Decimal('44600.000'), Decimal('44600.000'))
[VERIFIED  ] AP     S1: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-02; recomputed fired ['AP-02']; got GM Sales; fired ['AP-02']  (value 348423.53, margin 0.1500, customer C0001 UAE)
[VERIFIED  ] AP     S2: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales manager; fired ['AP-01']  (value 65147.06, margin 0.1500, customer C0006 UAE)
[VERIFIED  ] AP     S3: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-03; recomputed fired ['AP-03']; got Managing Director; fired ['AP-03']  (value 656847.06, margin 0.1500, customer C0001 UAE)
[VERIFIED  ] AP     S4: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-04; recomputed fired ['AP-04']; got GM Sales; fired ['AP-04']  (value 61805.56, margin 0.1000, customer C0006 UAE)
[VERIFIED  ] AP     S5: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Export sales manager > GM Sales; AP-08; recomputed fired ['AP-02', 'AP-08']; got Export sales manager > GM Sales; fired ['AP-02', 'AP-08']  (value 348423.53, margin 0.1500, customer C0002 Nigeria)
[VERIFIED  ] AP     S6: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-06; recomputed fired ['AP-01', 'AP-06']; got GM Sales; fired ['AP-01', 'AP-06']  (value 65005.88, margin 0.1480, customer C0006 UAE)
[VERIFIED  ] AP     S7: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales manager; fired ['AP-01']  (value 34928.47, margin 0.1500, customer C0007 UAE)
[VERIFIED  ] AP     S8: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Finance manager > GM Sales; AP-07; recomputed fired ['AP-02', 'AP-07']; got Finance manager > GM Sales; fired ['AP-02', 'AP-07']  (value 348423.53, margin 0.1500, customer C0006 UAE)
[VERIFIED  ] AP     S9: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-05; recomputed fired ['AP-04', 'AP-05', 'AP-06']; got Managing Director; fired ['AP-04', 'AP-05', 'AP-06']  (value 59588.24, margin 0.0634, customer C0006 UAE)
[VERIFIED  ] AP     AP-01 to AP-08 each fired by at least one verified scenario: expected ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']; got ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']
[VERIFIED  ] AP     F6 band: value 499999.50 routes to GM Sales: expected (Decimal('499999.50'), 'GM Sales'); got (Decimal('499999.50'), 'GM Sales')
[VERIFIED  ] AP     F6 band: value 500000.00 routes to Managing Director: expected (Decimal('500000.00'), 'Managing Director'); got (Decimal('500000.00'), 'Managing Director')
[VERIFIED  ] SEC    approval by any role other than the route's approver -> 403: expected {'Estimator': 403, 'Sales manager': 403, 'Managing Director': 403, 'Finance manager': 403, 'Export sales manager': 403}; got {'Estimator': 403, 'Sales manager': 403, 'Managing Director': 403, 'Finance manager': 403, 'Export sales manager': 403}
[VERIFIED  ] SEC    no user header -> 401: expected 401; got 401
[VERIFIED  ] SEC    unknown user -> 401: expected 401; got 401
[VERIFIED  ] SEC    rejection without a comment -> 422: expected 422; got 422
[VERIFIED  ] SEC    customer files before approval -> 409: expected 409; got 409
[VERIFIED  ] SEC    approving twice -> 409: expected 409; got 409
[VERIFIED  ] LEAK   customer.xlsx: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the total 348,423.53 must be found)
[VERIFIED  ] LEAK   customer.pdf: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the total 348,423.53 must be found)
[VERIFIED  ] LEAK   control: internal.xlsx does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] LEAK   control: internal.pdf does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] XLSX   customer.xlsx: formulas: expected 0; got 0
[VERIFIED  ] XLSX   internal.xlsx: formulas: expected 0; got 0
[VERIFIED  ] SEC    no external URLs in the page, its assets or API responses: expected []; got []  (allowed: SVG/XML namespaces (w3.org) and React's error-decoder text, never fetched; 5 URLs seen)
[VERIFIED  ] SEC    /docs switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /redoc switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /openapi.json switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    server listens on 127.0.0.1 only: expected ['127.0.0.1:8791']; got ['127.0.0.1:8791']
[VERIFIED  ] SEC    not reachable on the LAN address 192.168.1.5: expected False; got False
[VERIFIED  ] SEC    per-file limits equal upload_limits_proposal.csv (DWG, PDF): expected (50.0, 90.0); got (50.0, 90.0)
[VERIFIED  ] SEC    a DXF one byte over the per-file limit is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected', True)  (File too large: 50.0 MB. The limit for .dxf files is 50 MB (upload_limits_proposal.csv (proposal, pending Beta)
[VERIFIED  ] SEC    a file of a type not accepted (.exe) is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected', True)  (Unsupported file type .exe: upload DXF, DWG or PDF.)
[VERIFIED  ] SEC    a set of 81 files (limit 80) is refused with 413: expected 413; got 413  ({"detail":"Too many files: 81 in one upload. The limit is 80 files per building set (upload_limits_proposal.cs)
[VERIFIED  ] TRACE  every Must FR in the BRD (31) has a row in the report's traceability table: expected []; got []

68 checks in 15.5 s: 2 NOT MET, 66 VERIFIED
```

## Close-out 2: mutation check

Script: applies one break, runs `test_drawing_upload_to_approved_quotation` and `tools/verify_independent.py`,
then restores the file with `git checkout`. Output:

```

==================== MUTATION a_spare_per_line (app/backend/beta_demo/uc2.py)
app/backend/beta_demo/uc2.py | 2 +-
 1 file changed, 1 insertion(+), 1 deletion(-)
-- end-to-end test (exit 1):
E       assert 493 == 462
1 failed, 1 warning in 2.69s
-- verifier (exit 1):
[FAILED    ] UC2    API totals with spare: expected [2, 328, 89, 42, 3, 0]; got [2, 337, 99, 54, 3, 0]
[FAILED    ] UC2    P+C with spare: recomputed / API: expected (462, 462); got (462, 493)
[FAILED    ] UC2    reconciliation P+C: scheduled 462 vs priced 513, gap 51, flagged: expected (462, 513, 51, True); got (493, 513, 20, True)
[FAILED    ] check_uc3 check raised: expected no error; got RuntimeError("GET /api/uc3/sp01 -> 500: b'Internal Server Error'")
61 checks in 14.7 s: 4 FAILED, 2 NOT MET, 55 VERIFIED
-- reverted: clean

==================== MUTATION b_ap03_route (app/backend/beta_demo/approval.py)
app/backend/beta_demo/approval.py |  2 +
 docs/verification_results.json    | 78 ++++++---------------------------------
 2 files changed, 13 insertions(+), 67 deletions(-)
-- end-to-end test (exit 0):
1 passed, 1 warning in 3.05s
-- verifier (exit 1):
[FAILED    ] AP     S3: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-03; recomputed fired ['AP-03']; got GM Sales; fired ['AP-03']  (value 656847.06, margin 0.1500,
[FAILED    ] AP     AP-01 to AP-08 each fired by at least one verified scenario: expected ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']; got ['AP-01', 'AP-02', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08'
[FAILED    ] AP     F6 band: value 500000.00 routes to Managing Director: expected (Decimal('500000.00'), 'Managing Director'); got (Decimal('500000.00'), 'GM Sales')
68 checks in 15.7 s: 3 FAILED, 2 NOT MET, 63 VERIFIED
-- reverted: clean

==================== MUTATION c_customer_leak (app/backend/beta_demo/quote_docs.py)
app/backend/beta_demo/quote_docs.py |  1 +
 docs/verification_results.json      | 12 ++++++------
 2 files changed, 7 insertions(+), 6 deletions(-)
-- end-to-end test (exit 0):
1 passed, 1 warning in 2.70s
-- verifier (exit 1):
[FAILED    ] LEAK   customer.xlsx: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, ['margin', '15%'])  (control: the total 348,423.53 must be found)
68 checks in 14.8 s: 1 FAILED, 2 NOT MET, 65 VERIFIED
-- reverted: clean
```

(The `docs/verification_results.json` line in the diff stats is the verifier rewriting its own results file; restored with `git checkout` afterwards.)

After reverting every change (`git status --porcelain` empty):

```
5 passed, 1 warning in 5.88s
68 checks in 15.2 s: 2 NOT MET, 66 VERIFIED
```

| Mutation | End-to-end test | Verifier |
|---|---|---|
| (a) spare per line instead of per column total | **fails** (`assert 493 == 462`) | **fails** (4 checks: totals 337 / 99 / 54, P+C 493, reconciliation gap 20; `/api/uc3/sp01` -> 500) |
| (b) AP-03 routed to GM Sales | passes: its quotation (348,423.53) routes on AP-02, so it never reaches AP-03 | **fails** (S3 route, AP-03 coverage, F6 500,000 boundary) |
| (c) margin written into the customer Excel | passes: it checks the customer file's total, not its content | **fails** (leak scan finds "margin" and "15%") |

The verifier caught all three; the end-to-end test caught only (a). The leak and AP-03 checks also exist in
`test_m5_customer_docs.py` and `test_m6_approval.py`, but they were not part of this mutation run.

Finding: under (a), `/api/uc3/sp01` answered HTTP 500. The cause is a deliberate cross-check in
`quantities.py` (UC2's P+C plus the illustrative rows must equal the BRD's 513), raised as a bare `ValueError`.
The check is right, but it reaches the user as "Internal Server Error" instead of its message. Not fixed.

## Close-out 3: negative rounding adjustment at 10%

Independent hand calculation (no app code): at 15% the printed lines + T&C = 348,422.12 (adjustment +1.41); at 10%
they = **331,290.84**, above the full-precision 331,288.89, so the adjustment is **-1.95**.

New tests in `test_m5_customer_docs.py`:
- `test_negative_rounding_adjustment_at_10pct`: total 331,288.89; printed 331,290.84; adjustment -1.95; cost unchanged.
- `test_negative_rounding_adjustment_prints_in_customer_xlsx_and_pdf`: an approved 10% quotation through the API.
  Excel: "Rounding adjustment" is the number -1.95, total 331,288.89, and the 7 line amounts + T&C - 1.95 = 331,288.89.
  PDF: the adjustment line ends in "-1.95", the total line in "331,288.89", and 331,290.84 is not printed.

Both passed on the first run (the code already kept the sign). To show they can fail, the sign was broken on
purpose (`abs()` on the adjustment in `pricing.customer_lines`), then reverted:

```
E       AssertionError: assert Decimal('1.95') == Decimal('-1.95')
E       assert (1.95 == -1.95)
2 failed, 7 deselected, 1 warning in 2.08s
```

Full suite after the revert:

```
﻿........................................................................ [ 29%]
...............................xx....................................... [ 58%]
........................................................................ [ 87%]
................................                                         [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
246 passed, 2 xfailed, 1 warning in 62.60s (0:01:02)
```

## Close-out 4: two explanations

### Why 63 and not 80 runs went through the selection endpoint (now 80)

`selection_reference_runs.csv` states its 80 cases in the engine's own units. The verifier's M8 version sent only
the 63 cases it could map 1:1 onto the screen form: 36 + 3 grilles and registers (model SAR, deflection from the
pattern) and 24 ceiling diffusers (model 4WSAD). The 17 left out:

| Runs | Family | Reference airflow | What `POST /api/uc1b/select` needs |
|---|---|---|---|
| SEL-REF-064 to 068 (5) | Linear grilles, 0 deg 12 mm | 300 L/s **per metre**, width 102 to 305 mm | total airflow, **length** (mm) and width: it divides airflow by length to get L/s per metre; without a length it answers 422 "Length (mm) is needed" |
| SEL-REF-069 to 076 (8) | Louvers STL (intake), EAL-2 (exhaust) | 900 to 3,200 L/s **per m2 of face** | total airflow and the **face width and height** (mm): it divides by the face area; without them it answers 422 |
| SEL-REF-077 to 080 (4) | Perforated air grilles (PAG) | 60 to 500 L/s | model defaults to PAG; the verifier simply had no mapping for it |

All 17 were already checked through `/api/uc1b/reference-runs`, which calls the same engine with the
reference units directly, but not through the screen's endpoint. Fixed in the verifier (no app change): linear grilles
are sent with length 1,000 mm (so L/s per metre = the reference airflow) and the reference width; louvers with a
1,000 x 1,000 mm face (so L/s per m2 = the reference airflow); perforated grilles with model PAG. Result:

```
[VERIFIED  ] UC1B   all reference runs through POST /api/uc1b/select (size, basis, every output): expected 80/80; got 80/80
68 checks in 13.5 s: 2 NOT MET, 66 VERIFIED
```

### The file chooser and the two unrequested downloads during M3b

What happened, from the session transcript (UTC) and the app's own audit trail (`app/state/beta_demo.sqlite`, the
server on port 8000 that I started for M3b):

| Time (UTC) | Source | Event |
|---|---|---|
| 00:56:22-00:56:32 | my browser calls | open `#uc1b-schedule`, load specimen 3 (audit: `import_schedule` a41e044215) |
| 00:56:37 | Playwright result | page found on `#uc1a`; I had not navigated there |
| 00:56:54 | Playwright result | a file chooser is open on `#uc1a`; I had not clicked any file input |
| 00:56:59 | my call | `browser_file_upload` with no files (dismisses the chooser) |
| 00:56:59 | audit | `upload_batch` of SH-EL-LT-L07.dxf + B01.dxf, i.e. the "Use the stand-in set" button on UC1A; none of my calls pressed it |
| 00:58:11-00:58:31 | my browser calls | upload consultant_schedule_tower_c.xlsx (schedule 383e42a4f6; this file chooser was mine), apply an override |
| 00:58:54, 00:58:55 | audit | `export_schedule` pdf, xlsx of 383e42a4f6: **mine**, made with curl to check the exports |
| 00:58:31-01:08:20 | (no browser calls from me) | I ran the test suite and edited docs |
| 01:06:50, 01:06:59 | audit | `export_schedule` xlsx, then pdf, of 383e42a4f6, nine seconds apart, demo user Estimator |
| 01:08:20 | my `browser_close` | Playwright reports the page on `#uc1a` and two finished downloads, outlet_selection_383e42a4f6.xlsx and .pdf, saved into its own `.playwright-mcp` folder |

What this establishes:
- The downloads happened **inside the headed browser window that the Playwright MCP server (this Claude Code
  session) had opened**: Playwright captured them in its own download folder, and the server logged them under
  that window's demo user. They were not in your own Chrome profile.
- They were **not issued by my tool calls**: none was running a browser action between 00:58:31 and 01:08:20.
- They were **not caused by a test or script of ours**: pytest uses an in-process client with its own temporary
  state and cannot reach schedule 383e42a4f6 on the port-8000 server; my only export requests to that server
  were the curl calls at 00:58:54-55.
- The same pattern (navigation to `#uc1a`, a file chooser, the stand-in button) happened at 00:56 while I was using the window.

**Cause: not found.** Two candidates remain and the evidence does not separate them: (1) someone clicking in the
visible Playwright window (it was on screen, headed, for the whole of M3b); (2) another automation driving that
window: two `chrome-devtools-mcp --autoConnect` processes started by the Antigravity IDE (local 04:59 and 05:01,
still running now, PIDs 31656 and 20200) were running throughout. It was not a leftover process of ours: the
Playwright MCP server (PID 32940) is this session's own tool server; it has had no browser open since 01:08:20.
Since M4 I have used headless Edge only, and no unexplained requests appear in later audits.

## Close-out 5: clean-up outside the repository

Deleted (all created by this build):
- the clean-clone copy `...\scratchpad\clean` (329.8 MB) and everything else in the session scratchpad (helper
  scripts, screenshots, the port-8765 demo state, test files); scratchpad now empty;
- `C:\Users\Admin\Downloads\beta-industrial-poc-complete\.playwright-mcp` (59 files: Playwright screenshots, snapshots and
  the two M3b downloads) and seven test-output text files in the same parent folder; the parent folder now holds
  only `beta-industrial-poc`;
- nine `%TEMP%\beta_verify_*` state folders left by verifier runs. The verifier now deletes its temporary state
  folder when it finishes (checked: the count did not grow after a run).

Checked and left alone:
- `%TEMP%\edge-headless-*` (headless screenshot profiles): none left; the screenshot script deleted each one.
- `%TEMP%\edge_shot_profile`, `edge_shot_profile2`, `edge_cdp_profile`, `edge_DO_*`, `HeadlessEdge*`: not created by
  this build (no command of mine names them; they predate it).
- `C:\Users\Admin\Downloads\uc3_data` (read-only reference): HEAD f3415b4, `git status` shows the same 6 modified and
  1 untracked files recorded before porting; `git diff --stat` unchanged (6 files, 157 insertions, 40 deletions).
- No process of ours is running and nothing listens on ports 8000, 8765, 8791 or 8792. The Playwright MCP server and
  the two Antigravity `chrome-devtools-mcp` processes are not ours to stop (D-57).
- Not removed: pip's and npm's download caches under the user profile, which `setup.ps1` filled as any install does.

Kept in the repository: `tools/mutation_check.py` (the close-out 2 script, so the check can be repeated).

## Close-out 6: README

"What this demo does not do" added at the top of README.md: drawings and quotation are different buildings and
not linked; no Saffron Heights path to UC2/UC3; BRD UC1B acceptance NOT MET (46.9%; 2 of 53) and why; approval
routing is Intertec's reading of a draft matrix. Full suite after the close-out: 246 passed, 2 xfailed, 1 warning in 54.97s.

## Close-out 7: leak-test proof, and the end-to-end test now catches (b) and (c)

Mutation (c) re-run with the margin **and** a discount written into both customer files (xlsx cell and PDF paragraph).
Named tests failing under it, before any test change: `test_m5_customer_docs.py::test_customer_xlsx_and_pdf_do_not_leak`
and `test_m6_approval.py::test_customer_exports_only_after_approval_and_without_leaks`. Both already search every
xlsx part (text and attribute values) and every decoded PDF stream, so the leak test was not changed.

Test change (small, in `test_m7_end_to_end.py::test_drawing_upload_to_approved_quotation`): it now runs the same
M5 leak scan on the approved quotation's customer xlsx and PDF, and checks that scenario S3 (656,847.06) routes to
the Managing Director on AP-03. `tools/mutation_check.py` (c) now writes into both files as well.

```
-- end-to-end test, clean code (exit 0):
1 passed, 1 warning in 2.92s

==================== MUTATION (c) margin and discount in the customer xlsx and PDF
app/backend/beta_demo/quote_docs.py | 4 +++-
 1 file changed, 3 insertions(+), 1 deletion(-)
-- end-to-end test, under the mutation (exit 1):
E           AssertionError: ('customer.xlsx', ['discount', 'margin', 'supplier', '15%'])
E           assert ['discount', ...plier', '15%'] == []
E             
1 failed, 1 warning in 3.09s
-- full suite (exit 1):
FAILED app/backend/tests/test_m5_customer_docs.py::test_customer_xlsx_and_pdf_do_not_leak
FAILED app/backend/tests/test_m6_approval.py::test_customer_exports_only_after_approval_and_without_leaks
FAILED app/backend/tests/test_m7_end_to_end.py::test_drawing_upload_to_approved_quotation
3 failed, 243 passed, 2 xfailed, 1 warning in 53.83s
-- reverted: clean

==================== MUTATION (b) AP-03 routed to GM Sales
app/backend/beta_demo/approval.py | 2 ++
 1 file changed, 2 insertions(+)
-- end-to-end test, under the mutation (exit 1):
E       AssertionError: assert ('GM Sales', 'AP-03') == ('Managing Director', 'AP-03')
E         
E         At index 0 diff: 'GM Sales' != 'Managing Director'
1 failed, 1 warning in 3.19s
-- full suite (exit 1):
FAILED app/backend/tests/test_m6_approval.py::test_each_rule_fires_on_its_own_case[AP-03-metrics2-Managing Director]
FAILED app/backend/tests/test_m6_approval.py::test_ported_value_bands_and_f6_boundary
FAILED app/backend/tests/test_m6_approval.py::test_scenarios_s1_s9_expected_by_the_earlier_poc[S3]
FAILED app/backend/tests/test_m7_end_to_end.py::test_drawing_upload_to_approved_quotation
4 failed, 242 passed, 2 xfailed, 1 warning in 54.17s
-- reverted: clean

-- end-to-end test, after both reverts (exit 0):
1 passed, 1 warning in 3.18s
```

Full suite with the changed test:

```
........................................................................ [ 29%]
...............................xx....................................... [ 58%]
........................................................................ [ 87%]
................................                                         [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
246 passed, 2 xfailed, 1 warning in 55.12s
```

## Close-out 8: /api/uc3/sp01 gives a readable 409 when UC2 no longer matches the BRD

`quantities.sp01_quantities` now collects every mismatched detector item and raises `QuantityMismatch`; the route
answers **409** with the message; the UC3 costing screen shows it in a red panel instead of "Loading...".

Test first (`test_m5_pricing.py::test_sp01_mismatch_with_the_brd_is_a_readable_409`, which patches UC2 to apply
spare per row, the mutation (a) fault). Before the fix:

```
E               ValueError: LC-PD360-8M: schedule gives 544, the BRD's costing sheet 513
1 failed, 1 passed, 58 deselected, 1 warning in 2.27s
```

After: `3 passed, 57 deselected`. Through a real server with the same fault applied for a moment (then reverted):

```
HTTP 409: {"detail":"The SP-01 quotation cannot be built: its detector quantities no longer match Beta's costing sheet.
LC-PD360-8M: the UC2 schedule gives 544 (493 scheduled with spare + 51 illustrative), Beta's costing sheet in the BRD 513.
Check the spare setting and the floor schedule on the UC2 screen."}
```

Headless screenshot of `#uc3-costing` on that server: heading "UC3: Costing and quotation", red panel
"SP-01 cannot be priced. The SP-01 quotation cannot be built: ... LC-PD360-8M: the UC2 schedule gives 544 (493
scheduled with spare + 51 illustrative), Beta's costing sheet in the BRD 513. Check the spare setting and the floor
schedule on the UC2 screen."

Full suite (`tsc -b` clean):

```
........................................................................ [ 28%]
...............................xx....................................... [ 57%]
........................................................................ [ 86%]
..................................                                       [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
248 passed, 2 xfailed, 1 warning in 57.69s
```

## Close-out 9: the 1,000 mm / 1,000 x 1,000 mm inputs, and the upload-limit message

**Source of the 1,000 mm length and 1,000 x 1,000 mm face: none in the files; a unit choice made for the verifier.**
`selection_reference_runs.csv` has columns case_id, family, pattern, duty, airflow, max_nc, max_velocity_ms,
size_given, purpose, result_size, ... and no length or face: its airflow is already per metre / per m2 of face.
The screens (`selection_screens_fields.csv`) take total airflow plus "Length" (linear grilles) or "Available face
size" (louvers), and the app divides. Probe through `POST /api/uc1b/select` (size, basis, velocity, pressure, NC,
sand efficiency, water penetration):

```
Linear grille SEL-REF-064 (reference: 300 L/s per metre, 102 mm wide -> size '102 mm wide'):
  length 1000 mm, airflow  300 L/s  (= 300 L/s/m): ('102 mm wide', 'Interpolated', 2.95, 14.19, 24.37, None, None)
  length 2000 mm, airflow  600 L/s  (= 300 L/s/m): ('102 mm wide', 'Interpolated', 2.95, 14.19, 24.37, None, None)
  length  500 mm, airflow  150 L/s  (= 300 L/s/m): ('102 mm wide', 'Interpolated', 2.95, 14.19, 24.37, None, None)
  length 3000 mm, airflow  900 L/s  (= 300 L/s/m): ('102 mm wide', 'Interpolated', 2.95, 14.19, 24.37, None, None)
  length 2000 mm, airflow  300 L/s  (= 150 L/s/m): ('102 mm wide', 'Interpolated', 1.48, 6.46, 16.69, None, None)
  length  500 mm, airflow  300 L/s  (= 600 L/s/m): ('102 mm wide', 'Extrapolated', 5.87, 48.22, 54.56, None, None)
Louver SEL-REF-069 (reference: STL intake 900 L/s per m2 of face):
  face 1000x1000 mm, airflow  900 L/s  (= 900 L/s/m2): ('per m2 of face', 'Interpolated (Stand-in)', 0.9, 35.7, None, 95.6, 0.0)
  face 2000x1000 mm, airflow 1800 L/s  (= 900 L/s/m2): ('per m2 of face', 'Interpolated (Stand-in)', 0.9, 35.7, None, 95.6, 0.0)
  face 500x500 mm, airflow  225 L/s  (= 900 L/s/m2): ('per m2 of face', 'Interpolated (Stand-in)', 0.9, 35.7, None, 95.6, 0.0)
  face 1500x800 mm, airflow 1080 L/s  (= 900 L/s/m2): ('per m2 of face', 'Interpolated (Stand-in)', 0.9, 35.7, None, 95.6, 0.0)
  face 2000x1000 mm, airflow  900 L/s  (= 450 L/s/m2): ('per m2 of face', 'Estimated (scaled below range, Stand-in)', 0.45, 8.51, None, None, None)
  face 500x500 mm, airflow  900 L/s  (= 3600 L/s/m2): ('per m2 of face', 'Extrapolated (Stand-in)', 3.6, 541.8, None, 65.38, 30.14)
```

The outputs depend only on the ratio (airflow per metre, airflow per m2). Any length or face with the reference
ratio reproduces the reference; changing the ratio changes every output and even the basis. Recorded as D-59.

**Upload message** (D-60). Tests first (`test_over_limit_message_states_the_exact_excess`,
`test_real_limit_one_byte_over_reads_clearly`); before the change:

```
E       KeyError: 'files'          <- my test mistake: two files together hit the test fixture's set limit; split into two uploads
E       ImportError: cannot import name 'over_limit_message' from 'beta_demo.uc1a'
2 failed, 19 deselected, 1 warning in 1.96s
```

After: `test_m2_uc1a.py: 21 passed`. The message for a DXF one byte over the real limit now reads:
"File too large: 52,428,801 bytes (50.00 MB). The limit for .dxf files is 50 MB = 52,428,800 bytes; this file is
1 byte over (upload_limits_proposal.csv (proposal, pending Beta))."

Full suite:

```
........................................................................ [ 28%]
.................................xx..................................... [ 57%]
........................................................................ [ 85%]
....................................                                     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
250 passed, 2 xfailed, 1 warning in 57.27s
```

## Close-out 10: Must-requirement traceability

`docs/MUST_TRACEABILITY.md`: all 31 Must rows of UC1A, UC1B, UC2, UC3 in the BRD. MET 8, MET-DEMO 6, PARTIAL 13, NOT MET 3,
OUT OF SCOPE 1. Evidence: `tools/must_evidence.py` runs exactly the named tests (97 passed, 2 xfailed; fails if a
named test is missing) plus the independent verifier (66 VERIFIED, 2 NOT MET). Nothing built from the table.

Full suite:

```
........................................................................ [ 28%]
.................................xx..................................... [ 57%]
........................................................................ [ 85%]
....................................                                     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
250 passed, 2 xfailed, 1 warning in 57.74s
```

## Frontend pass (UI and states only; no backend feature built)

Commits: d056c25 (1 inventory), e08ccc9 (2 shell, feature flags, 501 stubs), 697d1bd (3 new screens and states),
e635b88 (4 theme and labels), and this one (5 checks, screenshots, component tests).

- `docs/UI_INVENTORY.md`: screen | status | missing states, taken before any change.
- `docs/feature_status.csv`: 28 features (5 BUILT, 7 BUILT-UNVALIDATED, 16 NOT-BUILT), served by `/api/features`.
  `test_fe_features.py` fails in two cases: a BUILT or BUILT-UNVALIDATED feature's endpoint answers 501, or a
  NOT-BUILT feature's endpoint stops answering 501 (D-61, D-62).
- Shell: grouped navigation (UC1A, UC1B, UC2, UC3, Admin), breadcrumbs, one banner slot, footer "Demo build, not
  Beta-certified", user name and role badge, "view only" and "not built" tags. The demo-user picker stays when
  BETA_DEMO_MODE is on (D-63, D-64).
- New screens, all NOT-BUILT, so none of them is working: login, admin users, admin integrations, UC1B PDF import,
  verify queue, UC2 HVAC schedule, floor-grouping rules, costing rules, related-item ratios, UC1A-to-UC2 handoff.
  New parts on existing screens: the UC2 drill side panel (floors section BUILT-UNVALIDATED, drawings and rules
  section NOT-BUILT), the ERP posting status on approved quotations (NOT-BUILT, FR-3-08 out of scope), and the
  per-file text-layer or converter column on UC1A.
  The build status screen is BUILT.
- Theme: neutral, with tokens in `theme.css` and a WCAG AA test (D-68). The UC1B disclaimer was added word for word
  (D-69). The demo-default badge now uses the backend's wording (D-70).
- Checks: `tsc -b` clean. Backend suite: 300 passed, 2 xfailed. Verifier: 66 VERIFIED, 2 NOT MET (unchanged).
  Frontend component tests: 15 passed, with vitest 3.2.7 and jsdom 26.1.0, which run under Application Control.
  Screenshots are in `docs/screenshots/before` (9) and `docs/screenshots/after` (20 pages + 10 label states).

### Restyle to the user's mockup (D-71)
Sidebar, top bar and home dashboard follow the mockup. The home page data is real: quotations from `/api/uc3/quotes` (AED) and the flags from `feature_status.csv`. Not reproduced: logo, photo, invented projects and statistics, notification bell, Projects and Reports. Checks: `tsc -b` clean; backend 310 passed, 2 xfailed (incl. 10 new contrast pairs); vitest 15 passed. Screenshots in `docs/screenshots/after` were retaken, and every must-visible label was still found.

## Part 0 checks and the Sunday demo build (19 Dec 2026 briefs)

Commits:
- d02704f: Part 0.1, 0.2, 0.6.
- 200da57: the reset race fix.
- b6c8864: 0.4 wording.
- 2804ac2: 0.8 and 0.9.
- 4fffdc2: Part 1 and 2.2.
- 82db9ae: Part 2.1, 2.3 and 3.
- Then the reports commit and the tag `demo-v1`.

The DWG adapter (R1) is on branch `r1-dwg-converter` (31b9506) and is not merged into the demo build.

- **0.1 Seeding.** Q-BI-0001 is seeded once in a fresh state: SP-01 at 15%, 348,423.53, pending GM Sales. Tests use their own state. Admin > Demo data resets it (demo mode, Demo administrator, audited). Reset now waits for drawings still being processed, and answers 409 if they do not finish. The cause was a Windows file lock, which a full-suite run found.
- **0.2 Build status** comes from `feature_status.csv` through `/api/features`, and is checked against MUST_TRACEABILITY (D-75).
- **0.4 Texts.** Unsupported claims are gone, and each step says plainly what it does and on which data.
- **0.6** The AED note sits on every money total.
- **0.8 UC1B picks.** The demo uses SEL-REF-017, SEL-REF-047 and specimen 3 level 5th, none of which touches PF-00360 to PF-00365. The warnings are unchanged (D-84).
- **0.9** Saffron Heights is PR0001 in the demo dataset (D-83, OQ-BI-1).
- **Part 1.**
  - DEMO_SCRIPT.md.
  - `scripts\demo_check.ps1`: 25 items PASS on this machine, including the 12 steps in headless Edge with no request outside 127.0.0.1, and the verifier.
  - `backup_demo.ps1` and `restore_demo.ps1`.
  - `docs/demo/` holds 12 step screenshots.
- **Part 2.**
  - DEMO_ACCEPTANCE.md, with 13 BRD clauses: 4 MET, 3 PARTIAL, 2 NOT MET, 1 NOT BUILT, 3 NOT DEMONSTRABLE.
  - Timing tests: margin change median 9.6 ms and worst 12.3 ms over 20 runs; one schedule level 0.51 s at most. Approval reaches the home summary, which is labelled "not PRISM dashboard D3".
  - DEMO_QA.md.
- **Part 3.** REAL_DATA_SWAP_PLAN.md. The source registry now covers every dataset the app reads, and a test fails on a gap (D-86).
- **Checks before the tag:**
  - Backend: 352 passed, 2 xfailed.
  - `tsc -b`: clean.
  - vitest: 22 passed.
  - Verifier: 74 checks, 72 VERIFIED, 2 NOT MET (UC1B acceptance 1 and 2; unchanged).
  - must_evidence: 97 passed, 2 xfailed.
- **Test count since the frontend pass.** 312 collected became 354 collected: Part 0 added 28, the reset race fix 2, Part 2.2 4, Part 3.2 6, and 0.4 2. None was removed.


## UC4 and UC5 on branch `uc45` (tag `demo-v2`; not merged into demo-v1)

Built on synthetic data for:
- **UC4:** request intake on a simulated portal (330 dataset requests plus a new-request form), required fields per scope (derived by Intertec, editable, audited), missing fields and completeness, a draft English reply approved by a person (audited; sending simulated), routing of complete requests to UC1A / UC1B / UC3 with an owner by a demo rule, and the app's own metrics page (not PRISM D4).
- **UC5:** the 20 approved bank questions as read-only parameterised queries; matching of typed text to a bank question with confirmation; role rules before the query with every refusal logged; tables, filters and query on every answer; thumbs feedback (audited); a bar chart for QB20; the benchmark against `tools/uc5_reference.py`; the simulated-history page.

Not demonstrable:
- FR-4-02 attachment reading: no attachment files in the dataset.
- "Correct" answers for UC5: the bank has no expected answers (BRD Q6 open); the reference is Intertec's.
- Dashboard D4: PRISM, out of scope.

Not built: mailbox and webhook intake, Arabic/French replies (FR-4-07), free-text questions (need a language model), Arabic questions (FR-5-07), Trino, the nightly benchmark schedule.

Checks before the tag:
- Backend: 378 passed, 2 xfailed (26 new UC4/UC5 tests).
- `tsc -b`: clean. vitest: 27 passed (5 new).
- Verifier: 88 checks, 86 VERIFIED, 2 NOT MET (UC1B, unchanged).
- must_evidence: 120 passed, 2 xfailed.
- demo_check: 25 PASS, 0 FAIL (the 12 browser steps cover UC1A to UC3; UC4/UC5 labels and endpoints are checked over HTTP, not clicked).

## demo-v2.1 on branch `uc45` (not merged into main; demo-v2 untouched)

- **Verifier count, reconciled.** demo-v2's 88 checks are 74 + 14: UC4 8, UC5 6. The traceability check existed before and now covers 41 Must rows; 72 + 14 = 86 VERIFIED. The earlier report's "15 new UC4/UC5 checks" was wrong and is corrected in MUST_TRACEABILITY and VERIFICATION_REPORT. demo-v2.1 adds one UC5 check (7 Dec answers): 89 checks, 87 VERIFIED, 2 NOT MET.
- **As-of date (OQ-UC5-1).** The app keeps 30 Nov 2026 (stock snapshot). The dataset README and `sql/prism_gold_views.sql` use 7 Dec 2026. Both are run; where they differ the screen shows both. Differ: QB04, QB05, QB06, QB07, QB11, QB13, QB16, QB17. Same: the other 12 (QB19 empty on both).
- **Gold views (OQ-UC5-2).** `gold.quote_kpis_monthly` and `gold.ar_ageing` are defined in the dataset's SQL; the earlier "not in the dataset" notes were wrong and are corrected. QB04's reading differs from the view (Expired, quote month).
- **Empty answers.** QB01: filter (4 qualifying quotations, none for SR01). QB11: data (earliest in-transit ETA 4 Dec). QB19: data (oldest Sent quotation 24 Sep). The screen says "No rows at this date", the WHERE clause, parameters and the reason.
- **Demo steps 13 to 18** (UC4 open, draft, approve, audit; UC5 answer with tables and query, refusal, thumbs up) run in headless Edge from `scripts\demo_check.ps1`. They passed on a fresh clone of uc45 (c2e72f2) in an empty folder, setup included: 25 PASS, 0 FAIL, 114 requests all to 127.0.0.1. Setup reinstalled the pinned Python and npm packages into the clone (npm prefer-offline); no new package or binary.
