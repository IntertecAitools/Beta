# Verification report (M8)

Date: 18 Dec 2026. Build verified: commit a84e55d (M7) plus this M8 commit (verifier and report only; no app code changed).

**Re-run on branch uc45 before the demo-v2.1 tag:** 89 checks: 87 VERIFIED, 2 NOT MET (the same UC1B lines). New since demo-v2: one UC5 check, the answers shown for 7 Dec 2026 equal the reference on that date (OQ-UC5-1; 8 questions differ from 30 Nov).

**Re-run on branch uc45 before the demo-v2 tag:** 88 checks: 86 VERIFIED, 2 NOT MET (the same UC1B lines). 74 + 14 = 88: 14 new checks, UC4 8 and UC5 6; the traceability check already existed and now covers 41 Must rows. (The first summary of this run said "15 new UC4/UC5 checks"; that was wrong.) New: UC4 (required lists = observed missing fields; missing set and draft reply equal the raw rows for all 330; the 55 requests whose completeness_pct does not reproduce are the same in the app and the verifier; triage under a minute; FR-4-02 answers 501; metrics 159 incomplete, median first reply 21.05 h) and UC5 (20 bank questions equal the Intertec reference, not Beta's expected answers; median over HTTP about 33 ms; QB08 refused for all 18 users without can_see_margin and logged; own-customer scope; outside-bank refusal). Traceability now covers 41 Must rows. `tools/must_evidence.py`: 120 passed, 2 xfailed.

**Re-run before the demo-v1 tag (19 Dec 2026, commit 82db9ae):** 74 checks in 22.9 s: 72 VERIFIED, 2 NOT MET (UC1B BRD acceptance 1, 46.9%; acceptance 2, 2 of 53 flagged). The check that the demo's own database `app/state` is unchanged is VERIFIED. The run includes the seed check (Q-BI-0001, 15%, Pending approval, 348,423.53). `tools/must_evidence.py`: 97 passed, 2 xfailed. Full results: `docs/verification_results.json`.

Status words: **VERIFIED** (recomputed independently and equal to what the app returns), **MET** (requirement
built and covered by an app test, not independently recomputed), **NOT MET**, **UNVERIFIED** (could not be
checked), **DEFERRED** (out of scope or later phase by decision).

## How it was verified

`tools/verify_independent.py` uses only the Python standard library. It does **not** import or call any module of
the app. It reads the files in `docs/beta`, recomputes the expected figures, starts the app as a separate process
(`run.py`, temporary state folder) or uses `--base-url`, and compares over HTTP. It reads exported Excel files as
zip/XML and PDF files by decoding every stream itself (ASCII85 + Flate). Results go to `docs/verification_results.json`.

Constants it does not read from `docs/beta`, because the product owner fixed them in writing (deadline brief):
the demo-default quantities 55 / 55 / 52 / 58 ("demo default, source unverified"), margin 15% and 10%, T&C 40,000,
the expected 262,160 / 348,423.53 / 331,288.89, and the S1–S9 expected routes ("expected by the earlier POC,
assumption, not Beta data"). The verifier still recomputes 262,160 and both totals from `erp_item_master.csv`.

Limits of this verification: the UC1B checks show fidelity to Intertec's `selection_engine.py` (whose answers are
in `selection_reference_runs.csv`), not correctness against Beta's Selection Software. The approval checks
recompute the matrix with Intertec's reading of it (INT-01, INT-02, INT-13), so they cannot catch a wrong reading.
The screens were checked by headless screenshots only; there is no browser-driven test.

## Results: 68 checks

Run 1, on the clean clone (new venv, see "Clean machine"): 65 VERIFIED, 2 NOT MET, 1 FAILED. The failure was
the traceability check, run before this report existed.
Run 2, on the working repository with this report: **66 VERIFIED, 2 NOT MET, 0 FAILED** (exit 0, 14.2 s).
The two NOT MET are the BRD UC1B acceptance tests. Full output: the M8 entry in `docs/MILESTONE_REPORTS.md`.

### 1. UC1A take-off: VERIFIED

| Check | Expected | App |
|---|---|---|
| Answer-key consistency: building totals = sum of per-level true counts | 17 symbols | equal |
| Per-level counts vs `answer_key_counts.csv` | 25/25 rows | 25/25 |
| Building totals L07 + B01 vs `answer_key_building_totals.csv` | BT 89, DL 88, SW1 31, HB 22, ... | equal |
| Count report Excel: formulas in any sheet (BUILDING TOTAL must be a number) | 0 | 0 |

### 2. UC1B selection

| Check | Status | Expected | App |
|---|---|---|---|
| 80 reference runs: size and basis via `/api/uc1b/reference-runs` | VERIFIED | 80/80 | 80/80 |
| All 80 runs sent one by one through `POST /api/uc1b/select` (size, basis, every output to 1e-6); linear grilles with length 1,000 mm, louvers with a 1,000 x 1,000 mm face (close-out 4) | VERIFIED | 80/80 | 80/80 |
| Runs with a negative output, recomputed from the CSV | VERIFIED | 17 (SEL-REF-019, 022 to 036, 039) | same 17 |
| Suspect rows recomputed from `combined_performance_data.csv` (Tested, total pressure falls as airflow rises) | VERIFIED | PF-00360 to PF-00365 | same |
| Each negative-output run carries an "Implausible" warning naming the suspect row it uses | VERIFIED | 17/17 | 17/17 (they use PF-00360, PF-00361) |
| BRD acceptance: at least 95% of specimen 3 lines with Beta's model and size | **NOT MET** | >= 95% | 46.9% (925 of 1,974) |
| BRD acceptance: all 53 over-limit lines flagged | **NOT MET** | 53 of 53 | 2 of 53 flagged, 51 not checked, 0 missed |

Cause of both NOT MET (OQ-M3b-3): SLD45 and RLD45 (749 lines, 46 of the 53 over-limit lines), SADB and RAD have
no performance table; many SARB / SAG sizes (150x150 and others) are not in the grille data. Data owed by Beta.

### 3. UC2 SCH: VERIFIED

| Check | Expected | App |
|---|---|---|
| SP-01 rows real / illustrative (`is_synthetic`) | 16 / 4 | 16 / 4 |
| Totals with 5% spare, ceil per column, real rows only | 2 / 328 / 89 / 42 / 3 / HB 0 | equal |
| P+C with spare | 462 | 462 |
| Guard: per-row rounding (must not be used) | not 462 | 493 (not used) |
| Guard: spare on real + illustrative rows (must not be used) | 515 | 515 (not used) |
| BRD text contains 462, 513 and 159 | yes | yes |
| Reconciliation P+C | 462 vs 513, gap 51, flagged | equal |
| Reconciliation high-bay | 0 vs 159, flagged | equal |
| Illustrative rows listed separately | 4 | 4 |
| SCH Excel formulas | 0 | 0 |

### 4. UC3 costing: VERIFIED (regression of the demo's arithmetic)

Label: regression of the demo's arithmetic; quantities partly demo defaults, source unverified; commercial inputs draft.

| Check | Expected | App |
|---|---|---|
| Total cost from `erp_item_master.csv` (513 / 159 / 2 / 55 / 55 / 52 / 58) | 262,160.00 | 262,160.00 |
| Total selling value at 15% (cost / 0.85 + 40,000) | 348,423.53 | 348,423.53 |
| Total selling value at 10% | 331,288.89 | 331,288.89 |
| Customer document: sum of qty x printed 2-dp unit price + T&C | 348,422.12 | 348,422.12 |
| Rounding adjustment line | 1.41 | 1.41 |
| Customer document total | 348,423.53 | 348,423.53 |
| LCP / cable 52 / 58 and 57 / 55 give the same local total | 44,600 and 44,600 | equal (split not identifiable) |

The earlier POC's figure for the rounded total (348,422.10) belongs to the 57 / 55 split; with 52 / 58 it is 348,422.12.

### 5. Approval: VERIFIED (on Intertec's reading of the matrix)

| Scenario | Expected route (earlier POC, assumption, not Beta data) | Fired (recomputed = app) | Value, margin, customer |
|---|---|---|---|
| S1 | GM Sales | AP-02 | 348,423.53, 15%, C0001 UAE |
| S2 | Sales manager | AP-01 | 65,147.06, 15%, C0006 |
| S3 | Managing Director | AP-03 | 656,847.06, 15%, C0001 |
| S4 | GM Sales | AP-04 | 61,805.56, 10%, C0006 |
| S5 | Export sales manager > GM Sales | AP-02, AP-08 | 348,423.53, 15%, C0002 Nigeria |
| S6 | GM Sales | AP-01, AP-06 | 65,005.88, 14.8%, C0006 |
| S7 | Sales manager | AP-01 | 34,928.47, 15%, C0007 |
| S8 | Finance manager > GM Sales | AP-02, AP-07 | 348,423.53, 15%, C0006 (credit 250,000) |
| S9 | Managing Director | AP-04, AP-05, AP-06 | 59,588.24, 6.34%, C0006 |

AP-01 to AP-08 are each fired by at least one verified scenario. F6 through the API: 499,999.50 -> GM Sales;
500,000.00 -> Managing Director.

### 6. Security, leaks, limits, numbers: VERIFIED

- Approval by each of the 5 other roles -> 403; no user header -> 401; unknown user -> 401; rejection without a
  comment -> 422; customer files before approval -> 409; approving twice -> 409.
- Customer Excel (every XML part, text and attribute values) and customer PDF (every decoded stream): no cost,
  discount, customs, margin, supplier, landed, markup, approver role or rule id, no 262,160, no 15%, no unit cost;
  the total 348,423.53 is found (control). The internal files do contain cost and approver names (control: the scan can see them).
- No external URL in the page, its scripts and styles, or six API responses. Allowed and never fetched:
  w3.org namespace strings and React's error-decoder text. `/docs`, `/redoc`, `/openapi.json` -> 404.
- The server listens on 127.0.0.1 only (netstat) and is not reachable on the machine's LAN address.
- Upload limits equal `upload_limits_proposal.csv` (DWG 50 MB, PDF 90 MB; a proposal pending Beta). A DXF one byte
  over the limit and an .exe are each rejected per file with a message, and the rest of the set still uploads;
  81 files (limit 80) -> 413. Wording nit: the message for a file one byte over reads "50.0 MB ... limit 50 MB".
- Excel exports (count report, SCH, customer, internal): no formulas; totals are plain numbers.

### 7. Clean machine: VERIFIED (same machine, new clone and venv)

`git clone` of the repository (239 tracked files, 89 under docs/beta; no .venv, node_modules, state or databases)
into an empty folder; `scripts\setup.ps1`: new Python 3.12.10 venv, `pip install -r requirements.txt`, `npm ci`,
`npm run build`, done in 70 s, exit 0. `run.py --no-browser --port 8792` with a new state folder:
200 on `/`, `/api/health`, `/api/users`, `/api/sources`, `/api/uc1a/limits`, `/api/uc1b/screens`,
`/api/uc1b/reference-runs`, `/api/uc2/sch`, `/api/uc2/sch.xlsx`, `/api/uc3/sp01`, `/api/uc3/scenarios`,
`/api/uc3/quotes`, `/api/audit`; then the verifier ran against it.
Not covered: a different Windows machine, or one without Python 3.12 and Node installed; setup needs the
internet (pip, npm); the app does not at runtime. That run installed pandas 3.1.2, which broke the "no pandas 3.x"
constraint; fixed in the close-out (D-56): pandas 2.3.3, venv recreated, suite and verifier rerun.

### 8. Traceability

Every Must FR in the BRD (41, UC4 and UC5 included on branch uc45) and every Should FR has a row. **Superseded for Must rows by `docs/MUST_TRACEABILITY.md`** (close-out 10), which uses stricter status words (MET only when independently verified) and gives a cause and effort for every gap. "Test" names a test in `app/backend/tests`.

| FR | Priority | Status | Evidence or cause |
|---|---|---|---|
| FR-1A-01 | Must | NOT MET for DWG; MET for DXF and PDF | DWG needs a converter that is not installed (no paid or online service); `test_dwg_needs_conversion_step`, `test_dwg_converter_is_pluggable`; DXF: `test_all_25_answer_key_rows_match`; PDF without a text layer is reported (`test_pdf_without_text_layer_is_reported`) |
| FR-1A-02 | Must | MET | background processing with per-file progress; `test_m2_uc1a.py`, `test_drawing_upload_to_approved_quotation` |
| FR-1A-03 | Must | VERIFIED | section 6; `test_file_over_limit_rejected_with_message`, `test_too_many_files_rejected`, `test_set_size_limit`, `test_session_limit`. Limits are Beta's proposal, pending confirmation |
| FR-1A-04 | Must | MET | `test_legend_read_per_drawing` |
| FR-1A-05 | Must | MET | `test_symbol_selection_filters_results_and_is_audited` |
| FR-1A-06 | Must | VERIFIED | section 1; `test_all_25_answer_key_rows_match` (stacked duplicates, legend-only and unknown symbols flagged) |
| FR-1A-07 | Must | VERIFIED | section 1 (plain-number BUILDING TOTAL); `test_excel_report`, `test_uc1a_report_building_total_is_a_plain_number` |
| FR-1A-08 | Should | MET (highlight); correction on the drawing not built | `test_drawing_view_highlights_counted_and_duplicates` |
| FR-1A-09 | Should (later phase) | DEFERRED | later phase per BRD |
| FR-1A-10 | Must for the demo | MET on the stand-in drawings; NOT MET on Beta's own samples | Beta's sample drawings are not in docs/beta; the stand-in answer key is compared (`test_stand_in_files_recognised_and_compared_with_answer_key`) |
| FR-1B-01 | Must | MET | project and customer fields from `selection_screens_fields.csv`, saved with the selection; `test_screens_from_csv`, `test_run_saved_and_audited` |
| FR-1B-02 | Must | VERIFIED (fidelity to Intertec's engine) | section 2; `test_smaller_sizes_rejected_with_reason`, `test_checking_a_given_size` |
| FR-1B-03 | Must | MET | values labelled Tested / Derived / stand-in; return duty has no data; `test_every_value_is_labelled`, `test_return_duty_has_no_data` |
| FR-1B-04 | Must | VERIFIED (fidelity) | section 2; `test_tested_interpolation_is_from_certified_points` |
| FR-1B-05 | Must | VERIFIED (fidelity); 17 runs extrapolate to a negative pressure (OQ-M3-1) | section 2; `test_negative_extrapolation_is_flagged_not_changed` |
| FR-1B-06 | Must for grilles; Should for louvers | MET | grilles, linear grilles, louvers; `test_linear_grille_uses_airflow_per_metre`, `test_louver_uses_airflow_per_m2_of_face` |
| FR-1B-07 | Must | MET for Excel; NOT MET for PDF schedules | `test_columns_recognised_with_differing_headings`; PDF import deferred with a visible message (`test_pdf_schedule_import_is_deferred_with_visible_message`) |
| FR-1B-08 | Must | MET | `test_mapping_from_sel_model_map`, `test_unmapped_type_flagged_then_type_override` |
| FR-1B-09 | Must | MET; BRD acceptance NOT MET | section 2 (46.9%; 2 of 53); `test_brd_acceptance_*` are xfail |
| FR-1B-10 | Should | MET | `test_schedule_errors_caught_before_selecting` |
| FR-1B-11 | Must | MET | `test_engineer_corrects_a_line_and_it_is_audited`, `test_excel_export_has_every_line_and_labels`, `test_pdf_export` |
| FR-1B-12 | Must | NOT MET | one local service with demo users and no real login, by the brief; no customer login |
| FR-2-01 | Must | NOT MET | floor groups come from `dsg_floor_schedule.csv`; editable grouping rules not built (D-33) |
| FR-2-02 | Must | VERIFIED | section 3; `test_sch_has_16_real_and_4_illustrative_rows` |
| FR-2-03 | Must | VERIFIED | section 3; `test_spare_totals_2_328_89_42_3`, `test_spare_percentage_is_editable` |
| FR-2-04 | Must | VERIFIED | section 3; against a saved quotation too (`test_drawing_upload_to_approved_quotation`) |
| FR-2-05 | Must | NOT MET in full | totals drill to floor groups and file rows; the SCH names no drawings or rules (D-33); `test_every_total_drills_to_its_rows` |
| FR-2-06 | Should | DEFERRED | HVAC outlet schedule out of scope (D-07, D-33) |
| FR-2-07 | Must | MET for the SCH; NOT MET for the HVAC outlet schedule | `test_ported_workbook_layout_and_plain_number_totals`; layout follows Beta's SCH tab as described, not checked against a Beta workbook |
| FR-3-01 | Must | VERIFIED | section 4; `test_discount_and_customs_come_from_item_master` |
| FR-3-02 | Must | MET as data files; NOT MET as an in-app editor | discount and customs in the item master, settings in `costing_settings.csv` (cites costing_fields.csv); margin, T&C, VAT editable per quotation; no screen edits the rules |
| FR-3-03 | Must | NOT MET | ratios from detector counts are not in the files; push buttons, frames, LCP and cable are demo defaults (D-41) |
| FR-3-04 | Must for the demo | VERIFIED for the total (regression, quantities partly demo defaults); layout UNVERIFIED | section 4; no Beta costing workbook in docs/beta to compare the layout with |
| FR-3-05 | Should | MET (markup as a what-if only, deviation D-40) | `test_ported_what_if_*`, `test_what_if_markup_is_a_scenario_only` |
| FR-3-06 | Must (simulated) | VERIFIED | section 5; `test_full_workflow_and_audit` and the M6 workflow tests |
| FR-3-07 | Should | MET as customer PDF / Excel; Beta's format UNVERIFIED | no Beta quotation template in docs/beta; `test_customer_xlsx_and_pdf_do_not_leak` |
| FR-3-08 | Must | NOT MET (out of scope) | no ERP write-back by the brief; "Sent" status not built |
| FR-3-09 | Should | MET (synthetic prices) | `test_ported_*` in test_m7_end_to_end.py, `test_hvac_pricing_of_specimen3_through_the_api`; linear grilles per metre not priced |
| FR-4-01 | Must (portal simulated) | PARTIAL (simulated portal form and the 330 synthetic requests; no webhook or mailbox) | `test_new_request_from_the_simulated_portal_form` |
| FR-4-02 | Must | NOT MET (not demonstrable: no attachment files in the dataset) | 501; verifier UC4 |
| FR-4-03 | Must | VERIFIED for the missing set (330/330, circular: the list is derived from the same table); completeness_pct reproduced 275/330 | verifier UC4; required list derived by Intertec |
| FR-4-04 | Must | VERIFIED (draft lists exactly the missing fields, 330/330; approval audited; sending simulated) | verifier UC4; `test_reply_approval_is_audited_and_sending_simulated` |
| FR-4-05 | Must | PARTIAL (route by scope, owner by a demo rule) | `test_complete_request_routed_by_the_demo_rule` |
| FR-4-06 | Must | VERIFIED on synthetic history (app's own page, not PRISM D4) | verifier UC4 metrics |
| FR-4-07 | Could | NOT MET (Arabic and French replies not built) | English only |
| FR-5-01 | Must | PARTIAL (approved question bank only; no language model; no Trino) | `test_every_bank_question_has_an_approved_query` |
| FR-5-02 | Must | MET-DEMO (tables, filters, SQL shown) | verifier UC5 |
| FR-5-03 | Must | VERIFIED for margin refusals and own-customer scope (rules derived from the simulated log; rep link a demo rule) | verifier UC5 |
| FR-5-04 | Must | PARTIAL (20/20 equal to a reference computed by Intertec, not Beta's expected answers, BRD Q6; no nightly schedule) | verifier UC5; `tools/uc5_benchmark.py` |
| FR-5-05 | Should | MET-DEMO (QB20 drawn as a bar chart) | Uc5 screen |
| FR-5-06 | Should | MET-DEMO (thumbs up/down stored and audited) | `test_feedback_is_stored_and_audited` |
| FR-5-07 | Could | NOT MET (Arabic questions) | not built |

Must FRs: 31. VERIFIED 11 (FR-1A-03, 06, 07; FR-1B-02, 04, 05; FR-2-02, 03, 04; FR-3-01, 06). MET 8. Partly met 8
 (FR-1A-01, FR-1A-10, FR-1B-07, FR-1B-09, FR-2-05, FR-2-07, FR-3-02, FR-3-04). NOT MET 4 (FR-1B-12, FR-2-01, FR-3-03, FR-3-08).

## Demo-ready for / Not demo-ready for

**Demo-ready for:**
- UC1A take-off on the two stand-in DXF drawings: counts, flags, totals and Excel, all equal to the answer key.
- UC1B single selection on grilles, linear grilles, louvers and diffusers, with every value labelled, while
  stating that 80/80 is fidelity to Intertec's engine and showing the PF-00360..365 warning.
- UC1B schedule mode on specimen 3, presented with its acceptance panel as NOT MET.
- UC2 SCH for SP-01 with spare, reconciliation (462 vs 513, 0 vs 159) and Excel.
- UC3 costing at 348,423.53 / 331,288.89 as a regression of the demo's arithmetic, with what-if, the customer
  rounding line and HVAC pricing on synthetic prices.
- The simulated approval workflow (S1–S9 on Intertec's reading of the matrix) with audit trail and exports.

**Not demo-ready for:**
- DWG drawings: no converter installed (FR-1A-01).
- Beta's own sample drawings: not supplied (FR-1A-10).
- The BRD UC1B acceptance (95% same model and size; 53 of 53 flagged): 46.9% and 2 of 53, because performance tables are missing (OQ-M3b-3).
- PDF contractor schedules (FR-1B-07).
- Login and multi-user service (FR-1B-12): demo users only.
- Editable floor-grouping rules and drill-down to drawings (FR-2-01, FR-2-05); HVAC outlet schedule (FR-2-06/07).
- Related-item quantities from detector counts (FR-3-03): demo defaults instead.
- Beta's costing-sheet and quotation layouts (FR-3-04, FR-3-07): not available to compare.
- ERP write-back (FR-3-08): out of scope.
- Approval rules confirmed by Beta: the matrix is a draft and the routing is Intertec's reading (INT-01, INT-02, INT-13).
- A Saffron Heights path from UC1A counts to UC2 and UC3: not built (D-50).
