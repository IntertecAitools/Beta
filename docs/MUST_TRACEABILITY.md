# Must-requirement traceability (UC1A, UC1B, UC2, UC3, UC4, UC5)

Source: `docs/beta/Beta_Industrial___AI_Demo_Platform_on_PRISM_IDP_Business_Requirements_1_1.docx`, every table
row whose priority starts with "Must" in the UC1A to UC5 sections: 41 rows (including "Must for the
demo", "Must (simulated)", "Must (portal simulated)" and FR-1B-06 "Must for grilles; Should for louvers"). UC4 and UC5
(branch uc45, tag demo-v2) run on the synthetic partner-portal, assistant and ERP tables only.

Status words:
- **MET**: independently verified, meaning `tools/verify_independent.py` recomputes it from docs/beta and the app agrees, and a
  named test passes in the evidence run below.
- **MET-DEMO**: works and is tested, but with demo defaults, stand-in or synthetic data, or a draft source.
- **PARTIAL**: part built, or built and app-tested but not independently verified.
- **NOT MET**.
- **OUT OF SCOPE**: your decision.

Cause, for anything not fully met:
- **BLOCKED BY BETA DATA**: names the missing table or file.
- **BUILDABLE TODAY**: with an hour estimate.
- **NEEDS DECISION FROM ME**: the decision is yours.

Nothing in this table was built from it.

| ID | Requirement (one line) | Status | Evidence | If not fully met: cause |
|---|---|---|---|---|
| FR-1A-01 | Upload a full drawing set, one drawing per level, as DWG or PDF; keep originals in the bronze zone | PARTIAL | DXF only: `test_all_25_answer_key_rows_match`; DWG refused with a conversion step: `test_dwg_needs_conversion_step`, `test_dwg_converter_is_pluggable`; PDF without text layer reported: `test_pdf_without_text_layer_is_reported` | NEEDS DECISION FROM ME: which DWG converter to install (none is bundled; free options are a separate install). About 4 h to wire it once chosen. PDF: BLOCKED BY BETA DATA (vector PDF drawings with a text layer; the stand-in PDFs have none). Bronze zone: OUT OF SCOPE (PRISM) |
| FR-1A-02 | Run uploads and processing in the background with progress per file | PARTIAL | Processing runs in the background and tests wait for it (`test_all_25_answer_key_rows_match`), but no test asserts that the upload returns before processing ends or that per-file progress is reported | BUILDABLE TODAY: 1 h (a test only; the status and progress fields exist) |
| FR-1A-03 | Enforce Beta's per-file and per-upload size limits with a clear message | MET-DEMO | `test_limits_parsed_from_file`, `test_file_over_limit_rejected_with_message`, `test_over_limit_message_states_the_exact_excess`, `test_too_many_files_rejected`, `test_set_size_limit`, `test_session_limit`; verifier: limits equal the file, per-file rejection, 81 files -> 413 | BLOCKED BY BETA DATA: limits Beta has set (`upload_limits_proposal.csv` is a proposal, pending Beta) |
| FR-1A-04 | Find the legend table on each drawing and read its symbols and descriptions | MET-DEMO | `test_legend_read_per_drawing` (stand-in drawings) | BLOCKED BY BETA DATA: Beta's own drawings in DXF/DWG (only the Saffron Heights stand-in pair is in docs/beta) |
| FR-1A-05 | Let the user choose which legend symbols to count | MET-DEMO | `test_symbol_selection_filters_results_and_is_audited` (stand-in drawings) | BLOCKED BY BETA DATA: as FR-1A-04 |
| FR-1A-06 | Count each chosen symbol per level; flag symbols not in the legend and duplicated blocks | MET-DEMO | `test_all_25_answer_key_rows_match`, `test_building_totals_match`; verifier: 25/25 rows, building totals | BLOCKED BY BETA DATA: as FR-1A-04 (answer key is the stand-in pack's) |
| FR-1A-07 | Excel report: quantities per symbol per level and a building total per type | MET-DEMO | `test_excel_report`, `test_uc1a_report_building_total_is_a_plain_number`; verifier: 0 formulas | BLOCKED BY BETA DATA: as FR-1A-04 |
| FR-1A-10 | Compare counts and layouts with Beta's own results on its sample drawings | PARTIAL | Compared with the stand-in answer key only: `test_stand_in_files_recognised_and_compared_with_answer_key` | BLOCKED BY BETA DATA: Beta's sample drawings and Beta's counts for them; layouts (step 2, FR-1A-09) not built |
| FR-1B-01 | Capture project and customer details, then product group, model, supply or return | PARTIAL | Built from `selection_screens_fields.csv`; `test_screens_from_csv`, `test_run_saved_and_audited` (project saved with the run). Not in the independent verifier | BUILDABLE TODAY: 1 h (verifier check) |
| FR-1B-02 | Single selection: from model, airflow, max NC and velocity, suggest the size that meets them, with all outputs | MET | `test_all_80_reference_runs_reproduced_via_api`, `test_smaller_sizes_rejected_with_reason`, `test_checking_a_given_size`, `test_no_size_meets_limits`; verifier: 80/80 through `/select` (size, basis, every output) | Verified against the answers of Intertec's engine in docs/beta, not Beta's Selection Software (see FR-1B-12) |
| FR-1B-03 | Read performance only from Beta's certified tables; one curve may serve several models; supply and return separate | PARTIAL | `test_engine_is_the_reference_file`, `test_every_value_is_labelled`, `test_return_duty_has_no_data`, `test_model_without_table_has_no_data`, `test_unknown_size_is_reported_not_scaled`. Not in the independent verifier | BUILDABLE TODAY: 1 h (verifier check). Return sheets: BLOCKED BY BETA DATA (no return-duty tables) |
| FR-1B-04 | Interpolate each output separately between tested points | MET | `test_tested_interpolation_is_from_certified_points`, `test_explain_agrees_with_engine_on_every_reference_run`; verifier: 80/80 | Against Intertec's engine answers |
| FR-1B-05 | Extrapolate above the range from the last points; scale below by engineering ratio; label every such value | MET | `test_derived_rows_are_labelled_derived`, `test_negative_extrapolation_is_flagged_not_changed`, `test_suspect_rows_are_the_six_212_lps_points`, `test_result_using_a_suspect_row_names_it`; verifier: 17 negative runs, suspect rows PF-00360..365, 17/17 warned | Behaviour as specified. BLOCKED BY BETA DATA: check of the six suspect rows against the catalogue PDF (OQ-M3-1) |
| FR-1B-06 | Product-specific inputs and outputs: grilles first (Must), then louvers (Should) | MET (grilles) | `test_all_80_reference_runs_reproduced_via_api`; verifier: 39 grille runs through `/select`; louvers (Should) on stand-in data: `test_louver_uses_airflow_per_m2_of_face` | Louvers are Should; their data is stand-in |
| FR-1B-07 | Schedule mode: import contractor schedules from Excel or PDF; recognise columns with differing headings | PARTIAL | Excel: `test_columns_recognised_with_differing_headings`, `test_missing_required_column_is_reported`; PDF deferred with a message: `test_pdf_schedule_import_is_deferred_with_visible_message` | BLOCKED BY BETA DATA: a sample contractor schedule in PDF (none in docs/beta); then about 10 h |
| FR-1B-08 | Map consultant outlet types to Beta models with sel_model_map; allow overrides | PARTIAL | `test_mapping_from_sel_model_map`, `test_unmapped_type_flagged_then_type_override`, `test_override_to_unknown_model_rejected`. Not in the independent verifier | BUILDABLE TODAY: 1 h (verifier check) |
| FR-1B-09 | Check each line against NC, velocity, pressure; flag underperformers; propose the smallest passing size | PARTIAL | `test_underperforming_grille_gets_engine_smallest_passing_size`, `test_underperforming_linear_line_gets_shortest_passing_length`, `test_specimen3_verdicts_agree_with_beta_where_checked`; BRD acceptance XFAIL: `test_brd_acceptance_95_percent_same_model_and_size` (46.9%), `test_brd_acceptance_all_53_over_limit_flagged` (2 of 53); verifier: both NOT MET | BLOCKED BY BETA DATA: performance tables for SLD45 and RLD45 (749 lines, 46 of the 53 over-limit lines), SADB, RAD; SARB / SAG sizes missing from the grille data (150x150 and others) |
| FR-1B-11 | Engineer corrects any line, then exports PDF and Excel ready for the customer's submittal | PARTIAL | `test_engineer_corrects_a_line_and_it_is_audited`, `test_excel_export_has_every_line_and_labels`, `test_pdf_export` | BLOCKED BY BETA DATA: Beta's submittal format (no template in docs/beta) |
| FR-1B-12 | One central multi-user service with login, for staff and customers; match today's software before AI features | NOT MET | Demo users only: `test_one_demo_user_per_role_plus_estimator`, `test_unknown_user_rejected` | NEEDS DECISION FROM ME: login and a central service were excluded by the original brief ("no real authentication"). BLOCKED BY BETA DATA: access to Beta's Selection Software to compare results (BRD Q3) |
| FR-2-01 | Group floors as Beta does (typical, amenity, differing, roof, landscape) with editable rules | MET-DEMO | Editable floor-grouping rules (one rule per real SCH row: typical, amenity, differing, roof, landscape, or excluded) applied to the SCH roll-up, versioned, Estimator only, audited with before and after: `test_defaults_cover_every_real_sch_row_and_are_labelled`, `test_default_rollup_keeps_every_existing_number`, `test_edit_is_role_limited_audited_and_recalculates`, `test_spare_is_five_percent_rounded_up_per_column`; verifier: default roll-up 462 vs 513, 0 vs 159 | Default rules derived by Intertec from Beta's SCH tab (INT, labelled on screen); Beta's SCH is not changed. BLOCKED BY BETA DATA: Beta's own grouping rules and per-floor counts for SP-01 (`dsg_floor_schedule.csv` is already grouped, so rules regroup SCH rows, not single floors) |
| FR-2-02 | Roll detector counts up by floor group and type in the SCH layout | MET | `test_sch_has_16_real_and_4_illustrative_rows`; verifier: 16 / 4 rows, totals | 4 rows are illustrative in the dataset and are kept apart |
| FR-2-03 | Apply a spare percentage (default 5%, rounded up per column) | MET | `test_spare_totals_2_328_89_42_3`, `test_ported_spare_is_applied_once_per_column`, `test_guard_per_line_rounding_is_not_used`, `test_spare_percentage_is_editable`; verifier: 2 / 328 / 89 / 42 / 3, guards 493 and 515 | Whether spare applies to high-bay and basement/podium rows is open (OQ-M4-1) |
| FR-2-04 | Reconcile schedule totals with costing quantities and flag every difference | MET | `test_reconciliation_462_vs_513_gap_51_flagged`, `test_reconciliation_highbay_0_vs_159_flagged`, `test_drawing_upload_to_approved_quotation`; verifier: 462 vs 513, 0 vs 159 | |
| FR-2-05 | Drill from any total to its floors, drawings and rules | PARTIAL | Drills to floor groups and file rows: `test_every_total_drills_to_its_rows` | BUILDABLE TODAY: about 4 h to link each SCH column to its `dsg_rule.csv` rules (CORR-01, LOBBY-01, ROOM-01, STAIR-01, CARPARK-01, RAMP-01; all "Draft") and the 7TH-9TH group to DWG-0001 / DWG-0002. BLOCKED BY BETA DATA: drawings for the other 19 floor groups |
| FR-2-07 | Export both schedules (SCH and HVAC outlet) to Excel in Beta's layout | PARTIAL | SCH Excel: `test_ported_workbook_layout_and_plain_number_totals`, `test_api_schedule_and_export` | NEEDS DECISION FROM ME: the HVAC outlet schedule was deferred (D-07); `sel_outlet_schedule.csv` (specimen 1, 367 lines with level, apartment, model) would feed it, about 8 h. BLOCKED BY BETA DATA: Beta's SCH workbook to compare the layout (none in docs/beta) |
| FR-3-01 | Price every line from the item master: list price, discount, customs, local purchase, standard cost | MET | `test_discount_and_customs_come_from_item_master`, `test_262160_is_total_cost`, `test_ported_frames_not_discounted_but_pay_customs`, `test_ported_local_purchase_no_discount_no_customs`; verifier: 262,160 recomputed from `erp_item_master.csv` (price_source "Beta costing sheet") | |
| FR-3-02 | Hold costing rules as editable data: discount by brand, customs %, margin, T&C, rounding | PARTIAL | Rules are data files (item master, `costing_settings.csv` citing `costing_fields.csv`): `test_settings_cite_costing_fields`; margin, T&C and VAT editable per quotation | BUILDABLE TODAY: about 6 h for an in-app editor with audit (the rounding policy is code, not data) |
| FR-3-03 | Work out push buttons, frames, LCP enclosures, cable from the detector count with Beta's ratios | NOT MET | Demo defaults, labelled: `test_sp01_quantities_and_their_sources`, `test_demo_quantity_defaults_are_labelled_unverified` | BLOCKED BY BETA DATA: Beta's ratios (no file has them; 52 / 58 and 57 / 55 both fit the 44,600 total) |
| FR-3-04 | Reproduce Beta's costing sheet layout and total | PARTIAL | Total 348,423.53 / 331,288.89: `test_ported_acceptance_totals_at_15pct`, `test_acceptance_331_288_89_at_10pct`; verifier recomputes both | BLOCKED BY BETA DATA: the costing sheet itself (layout; no Beta workbook in docs/beta) and FR-3-03 ratios (55 / 55 / 52 / 58 are demo defaults) |
| FR-3-06 | Route for approval by value band, with comments and an audit trail (simulated) | MET-DEMO | `test_each_rule_fires_on_its_own_case`, `test_scenarios_s1_s9_expected_by_the_earlier_poc`, `test_full_workflow_and_audit`, `test_rejection_needs_a_comment_and_rejects`, `test_wrong_role_gets_403`; verifier: S1-S9, AP-01..08, F6 boundary, 403s | BLOCKED BY BETA DATA: a confirmed approval matrix (`approval_matrix.csv` is a draft) and Beta's confirmation of the routing reading (INT-01, INT-02, INT-13) |
| FR-3-08 | Create the approved quotation in the ERP through its API | PARTIAL | UC3-ERP-POSTING, INT-ERP | Posted to Odoo as a sales quotation on approval (XML-RPC, customer view only, idempotent); tested against a stand-in Odoo, not yet against Beta's Odoo |
| FR-4-01 | Receive requests from the partner portal (API or webhook) and a shared mailbox | PARTIAL | Simulated portal only: the 330 synthetic `ptl_request` rows plus a "new request" form; `test_missing_fields_equal_the_dataset_rows_for_all_330`, `test_new_request_from_the_simulated_portal_form` | NEEDS DECISION FROM ME: no webhook and no mailbox connection (the brief said none). BLOCKED BY BETA DATA: the portal's API and a mailbox to read |
| FR-4-02 | Read attachments (PDF, DWG, Excel) and extract project facts | NOT MET | Not demonstrable: no attachment files in the dataset (`ptl_request` has an attachment count only); the endpoint answers 501: `test_attachment_reading_is_not_built` | BLOCKED BY BETA DATA: real partner attachments |
| FR-4-03 | Check required fields per scope from a configurable list, and score completeness | PARTIAL | Editable, audited list derived by Intertec from the observed missing fields (`uc4_required_fields.csv`); missing set equals `ptl_request_missing_field` for 330 of 330; `completeness_pct` reproduced for 275 of 330 (the 55 Fans and ventilation / Lighting control requests with a gap: the dataset scores on 10 fields, the derived list has 9); verifier recomputes from raw CSVs; `test_required_fields_are_the_observed_missing_fields_per_scope`, `test_completeness_reproduced_except_where_the_derived_list_has_9_fields`, `test_required_fields_editor_is_audited_and_changes_triage` | BLOCKED BY BETA DATA: Beta's required-field list per scope (the config was not tuned to reproduce the 55) |
| FR-4-04 | Draft the reply that asks for missing items; a person approves before it is sent | MET-DEMO | Draft lists exactly the missing fields for all 330; approval audited with user, role and time; sending simulated; `test_draft_reply_lists_exactly_the_missing_fields_for_all_330`, `test_reply_approval_is_audited_and_sending_simulated`, `test_triage_of_one_request_takes_under_a_minute` | English only (FR-4-07 Arabic/French is Could and not built); no email is sent |
| FR-4-05 | Route complete requests into use cases 1 to 3 and assign an owner | PARTIAL | Route by scope to the UC1A / UC1B / UC3 screen with an owner from a documented demo rule (most frequent `handled_by` per scope); `test_complete_request_routed_by_the_demo_rule` | BLOCKED BY BETA DATA: Beta's routing and ownership rules; the route records a hand-off, it does not create a UC1-3 job |
| FR-4-06 | Track first reply time, information cycles and days to quotation | MET-DEMO | App's own metrics page from `ptl_request` (synthetic history), not PRISM dashboard D4: 48% incomplete, median first reply 21 h, median 7.1 days to quote (BRD's story figures); `test_metrics_from_ptl_request_and_labelled` | Synthetic history; D4 is PRISM (out of scope) |
| FR-5-01 | Turn a question into read-only SQL on the silver and gold layers through Trino | PARTIAL | Approved question bank only: 20 parameterised read-only queries on in-memory SQLite (query_only) loaded from the synthetic ERP CSVs; free text matched to the closest bank question and confirmed, otherwise refused. Answers run on PRISM (Trino, iceberg.beta_silver) when it is up. Chat with the data: Claude on Amazon Bedrock writes read-only SQL that the server checks and rewrites for the role rules, plus document search, every fact cited; `test_every_bank_question_has_an_approved_query`, `test_queries_are_read_only`, `test_free_text_matched_and_confirmed_or_refused`, `test_uc5_chat.py` | Not yet validated by Beta. gold.quote_kpis_monthly and gold.ar_ageing derived (QB04, QB07) |
| FR-5-02 | Show each answer with its source tables, filters and SQL | MET-DEMO | `test_answer_shows_tables_filters_and_the_query_that_ran` | Synthetic ERP |
| FR-5-03 | Apply role rules before running a query (margin, own customers only) and log every refusal | MET-DEMO | Rules from `ast_user` (role, can_see_margin, can_see_all_customers) checked before the query; refusals logged and audited; own customers by a demo user-to-rep link; `test_each_restricted_role_is_refused_an_out_of_role_question_and_it_is_logged`, `test_margin_question_refused_without_can_see_margin_and_answered_with_it`, `test_own_customers_only_for_sales` | Which question needs which permission is derived by Intertec from the simulated `ast_query_log` (INT-33); the user-to-sales-rep link is a demo rule (INT-31): BLOCKED BY BETA DATA (Beta's role rules and user list) |
| FR-5-04 | Keep a benchmark of Beta's 20 most-asked questions with expected answers, and re-test it every night | PARTIAL | 20 of 20 equal to a reference computed by Intertec (`tools/uc5_reference.py`, plain Python over the raw CSVs); median and worst latency reported; re-run by script or endpoint; `test_benchmark_20_of_20_against_the_independent_reference_and_latency` | BLOCKED BY BETA DATA: Beta's own 20 questions with expected answers (BRD Q6 open; the bank is Intertec's draft). Nightly schedule not built (no scheduler) |

**Totals (41 Must rows):**

| Status | Count | Rows |
|---|---|---|
| MET | 8 | FR-1B-02, FR-1B-04, FR-1B-05, FR-1B-06 (grilles), FR-2-02, FR-2-03, FR-2-04, FR-3-01 |
| MET-DEMO | 11 | FR-1A-03, FR-1A-04, FR-1A-05, FR-1A-06, FR-1A-07, FR-2-01, FR-3-06, FR-4-04, FR-4-06, FR-5-02, FR-5-03 |
| PARTIAL | 19 | FR-1A-01, FR-1A-02, FR-1A-10, FR-1B-01, FR-1B-03, FR-1B-07, FR-1B-08, FR-1B-09, FR-1B-11, FR-2-05, FR-2-07, FR-3-02, FR-3-04, FR-3-08, FR-4-01, FR-4-03, FR-4-05, FR-5-01, FR-5-04 |
| NOT MET | 3 | FR-1B-12, FR-3-03, FR-4-02 |
| OUT OF SCOPE | 0 | |

Cause summary:
- **BUILDABLE TODAY:** about 14 h.
  - FR-1A-02: 1 h.
  - FR-1B-01, 03, 08: 3 h.
  - FR-2-05: 4 h (rules and the 7th-floor drawing).
  - FR-3-02: 6 h.
- **NEEDS DECISION FROM ME:**
  - DWG converter (FR-1A-01).
  - Login and central service (FR-1B-12).
  - HVAC outlet schedule (FR-2-07, D-07).
  - Mailbox/webhook intake (FR-4-01); validation by Beta of the chat answers (FR-5-01).
- **BLOCKED BY BETA DATA:**
  - Beta drawings and counts (FR-1A-04..10).
  - Confirmed upload limits (FR-1A-03).
  - Performance tables SLD45, RLD45, SADB, RAD and the missing SARB/SAG sizes (FR-1B-09).
  - Return-duty tables (FR-1B-03).
  - A PDF contractor schedule (FR-1B-07).
  - Submittal format (FR-1B-11).
  - Selection Software access (FR-1B-12).
  - Per-floor counts (FR-2-01).
  - Drawings for other floors (FR-2-05).
  - SCH and costing workbooks (FR-2-07, FR-3-04).
  - Related-item ratios (FR-3-03).
  - Confirmed approval matrix (FR-3-06).
  - UC4: Beta's required-field lists, real attachments, routing rules (FR-4-02, 03, 05).
  - UC5: Beta's 20 questions with expected answers, Beta's role rules (FR-5-03, 04).

## Evidence run (`tools/must_evidence.py`: exactly the tests named above, verbose; fails if a named test is missing)

```
FR-1A-01: test_all_25_answer_key_rows_match: PASSED; test_dwg_needs_conversion_step: PASSED; test_dwg_converter_is_pluggable: PASSED; test_pdf_without_text_layer_is_reported: PASSED
FR-1A-02: test_all_25_answer_key_rows_match: PASSED
FR-1A-03: test_limits_parsed_from_file: PASSED; test_file_over_limit_rejected_with_message: PASSED; test_over_limit_message_states_the_exact_excess: PASSED; test_too_many_files_rejected: PASSED; test_set_size_limit: PASSED; test_session_limit: PASSED
FR-1A-04: test_legend_read_per_drawing: PASSED
FR-1A-05: test_symbol_selection_filters_results_and_is_audited: PASSED
FR-1A-06: test_all_25_answer_key_rows_match: PASSED; test_building_totals_match: PASSED
FR-1A-07: test_excel_report: PASSED; test_uc1a_report_building_total_is_a_plain_number: PASSED
FR-1A-10: test_stand_in_files_recognised_and_compared_with_answer_key: PASSED
FR-1B-01: test_screens_from_csv: PASSED; test_run_saved_and_audited: PASSED
FR-1B-02: test_all_80_reference_runs_reproduced_via_api: PASSED; test_smaller_sizes_rejected_with_reason: PASSED; test_checking_a_given_size: PASSED; test_no_size_meets_limits: PASSED
FR-1B-03: test_engine_is_the_reference_file: PASSED; test_every_value_is_labelled: PASSED; test_return_duty_has_no_data: PASSED; test_model_without_table_has_no_data: PASSED; test_unknown_size_is_reported_not_scaled: PASSED
FR-1B-04: test_tested_interpolation_is_from_certified_points: PASSED; test_explain_agrees_with_engine_on_every_reference_run: PASSED
FR-1B-05: test_derived_rows_are_labelled_derived: PASSED; test_negative_extrapolation_is_flagged_not_changed: PASSED; test_suspect_rows_are_the_six_212_lps_points: PASSED; test_result_using_a_suspect_row_names_it: PASSED
FR-1B-06: test_all_80_reference_runs_reproduced_via_api: PASSED; test_louver_uses_airflow_per_m2_of_face: PASSED
FR-1B-07: test_columns_recognised_with_differing_headings: PASSED; test_missing_required_column_is_reported: PASSED; test_pdf_schedule_import_is_deferred_with_visible_message: PASSED
FR-1B-08: test_mapping_from_sel_model_map: PASSED; test_unmapped_type_flagged_then_type_override: PASSED; test_override_to_unknown_model_rejected: PASSED
FR-1B-09: test_underperforming_grille_gets_engine_smallest_passing_size: PASSED; test_underperforming_linear_line_gets_shortest_passing_length: PASSED; test_specimen3_verdicts_agree_with_beta_where_checked: PASSED; test_brd_acceptance_95_percent_same_model_and_size: XFAIL; test_brd_acceptance_all_53_over_limit_flagged: XFAIL
FR-1B-11: test_engineer_corrects_a_line_and_it_is_audited: PASSED; test_excel_export_has_every_line_and_labels: PASSED; test_pdf_export: PASSED
FR-1B-12: test_one_demo_user_per_role_plus_estimator: PASSED; test_unknown_user_rejected: PASSED
FR-2-01: test_floor_schedule_real_and_illustrative_rows: PASSED
FR-2-02: test_sch_has_16_real_and_4_illustrative_rows: PASSED
FR-2-03: test_spare_totals_2_328_89_42_3: PASSED; test_ported_spare_is_applied_once_per_column: PASSED; test_guard_per_line_rounding_is_not_used: PASSED; test_spare_percentage_is_editable: PASSED
FR-2-04: test_reconciliation_462_vs_513_gap_51_flagged: PASSED; test_reconciliation_highbay_0_vs_159_flagged: PASSED; test_drawing_upload_to_approved_quotation: PASSED
FR-2-05: test_every_total_drills_to_its_rows: PASSED
FR-2-07: test_ported_workbook_layout_and_plain_number_totals: PASSED; test_api_schedule_and_export: PASSED
FR-3-01: test_discount_and_customs_come_from_item_master: PASSED; test_262160_is_total_cost: PASSED; test_ported_frames_not_discounted_but_pay_customs: PASSED; test_ported_local_purchase_no_discount_no_customs: PASSED
FR-3-02: test_settings_cite_costing_fields: PASSED
FR-3-03: test_sp01_quantities_and_their_sources: PASSED; test_demo_quantity_defaults_are_labelled_unverified: PASSED
FR-3-04: test_ported_acceptance_totals_at_15pct: PASSED; test_acceptance_331_288_89_at_10pct: PASSED
FR-3-06: test_each_rule_fires_on_its_own_case: PASSED; test_scenarios_s1_s9_expected_by_the_earlier_poc: PASSED; test_full_workflow_and_audit: PASSED; test_rejection_needs_a_comment_and_rejects: PASSED; test_wrong_role_gets_403: PASSED
FR-3-08: test_approval_posts_the_customer_view_to_odoo; test_retry_does_not_post_twice; test_failure_keeps_the_approval_and_can_be_retried; test_without_odoo_settings_it_waits_and_says_why; test_only_approved_quotations_and_only_allowed_roles; test_connection_status_never_shows_the_key
FR-4-01: test_missing_fields_equal_the_dataset_rows_for_all_330: PASSED; test_new_request_from_the_simulated_portal_form: PASSED
FR-4-02: test_attachment_reading_is_not_built: PASSED
FR-4-03: test_required_fields_are_the_observed_missing_fields_per_scope: PASSED; test_completeness_reproduced_except_where_the_derived_list_has_9_fields: PASSED; test_required_fields_editor_is_audited_and_changes_triage: PASSED
FR-4-04: test_draft_reply_lists_exactly_the_missing_fields_for_all_330: PASSED; test_reply_approval_is_audited_and_sending_simulated: PASSED; test_triage_of_one_request_takes_under_a_minute: PASSED
FR-4-05: test_complete_request_routed_by_the_demo_rule: PASSED
FR-4-06: test_metrics_from_ptl_request_and_labelled: PASSED
FR-5-01: test_every_bank_question_has_an_approved_query: PASSED; test_queries_are_read_only: PASSED; test_free_text_matched_and_confirmed_or_refused: PASSED; test_uc5_chat.py: PASSED
FR-5-02: test_answer_shows_tables_filters_and_the_query_that_ran: PASSED
FR-5-03: test_each_restricted_role_is_refused_an_out_of_role_question_and_it_is_logged: PASSED; test_margin_question_refused_without_can_see_margin_and_answered_with_it: PASSED; test_own_customers_only_for_sales: PASSED
FR-5-04: test_benchmark_20_of_20_against_the_independent_reference_and_latency: PASSED

============ 120 passed, 2 xfailed, 1 warning in 82.48s (0:01:22) =============
```

## Independent verifier run (`tools/verify_independent.py`)

On `demo-v2.1`: 89 checks, 87 VERIFIED, 2 NOT MET (one more UC5 check: the 7 Dec answers). On `demo-v2` (branch uc45): 88 checks, 86 VERIFIED, 2 NOT MET (the same UC1B acceptance lines); the 14 new checks (UC4 8, UC5 6) are VERIFIED, and the existing traceability check now covers 41 Must rows (74 + 14 = 88 checks; 72 + 14 = 86 VERIFIED). An earlier version of this line said "15"; that was wrong. The older run below is kept as it was.

```
server started on 127.0.0.1:8791, state in C:\Users\Admin\AppData\Local\Temp\beta_verify_2nu2pnzi
[VERIFIED  ] UC1A   answer key: building totals = sum of per-level true counts (Beta file consistency): expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP
[VERIFIED  ] UC1A   per-level counts equal answer_key_counts.csv: expected 25/25 rows; got 25/25 rows
[VERIFIED  ] UC1A   building totals L07 + B01 equal answer_key_building_totals.csv: expected {'BL': 0, 'BT': 89, 'BT-EM': 19, 'DL': 88, 'DL-EM': 13, 'DL-IP': 13, 'EX': 9, 'HB'
[VERIFIED  ] UC1A   count report Excel: formulas (BUILDING TOTAL as plain numbers): expected 0; got 0
[VERIFIED  ] UC1B   80 reference runs: size and basis returned by the API equal selection_reference_runs.csv: expected 80/80; got 80/80  (fidelity to Intertec's engine (select
[VERIFIED  ] UC1B   runs with a negative output (recomputed from the CSV) = API list: expected (17, ['SEL-REF-019', 'SEL-REF-022', 'SEL-REF-023', 'SEL-REF-024', 'SEL-REF-025',
[VERIFIED  ] UC1B   all reference runs through POST /api/uc1b/select (size, basis, every output): expected 80/80; got 80/80  (linear grilles sent with length 1,000 mm, louvers
[VERIFIED  ] UC1B   suspect rows (total pressure falls as airflow rises), recomputed = API: expected ['PF-00360', 'PF-00361', 'PF-00362', 'PF-00363', 'PF-00364', 'PF-00365']; 
[VERIFIED  ] UC1B   every negative-output run sent through /select carries an 'Implausible' warning naming a suspect row: expected 17/17; got 17/17  (named: ['PF-00360', 'PF-0
[NOT MET   ] UC1B   BRD acceptance 1: at least 95% of specimen 3 lines with Beta's model and size: expected >= 95%; got 46.9% (925 of 1974)  (SLD45/RLD45/SADB/RAD have no perf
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
[VERIFIED  ] UC3    SP-01 quantities returned by the API: expected {'LC-PD360-8M': 513, 'LC-HB360-10M': 159, 'LC-BRT-TMP': 2, 'LC-PB4G': 55, 'LC-FR1G': 55, 'LC-LCP-IP65': 52, 
[VERIFIED  ] UC3    API total selling value at 15%: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    API total selling value at 10%: expected 331288.89; got 331288.89
[VERIFIED  ] UC3    customer document: sum of qty x printed unit price + T&C: expected 348422.12; got 348422.12
[VERIFIED  ] UC3    rounding adjustment line = full total - printed sum: expected 1.41; got 1.41
[VERIFIED  ] UC3    customer document total = 348,423.53: expected 348423.53; got 348423.53
[VERIFIED  ] UC3    the two totals: expected full 348423.53, rounded 348422.12; got difference 1.41
[VERIFIED  ] UC3    LCP/cable 52/58 and 57/55 give the same local total (split not identifiable): expected (Decimal('44600'), Decimal('44600')); got (Decimal('44600.000'), Dec
[VERIFIED  ] AP     S1: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-02; recomputed fired ['AP-02']; got GM Sales; fir
[VERIFIED  ] AP     S2: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales ma
[VERIFIED  ] AP     S3: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-03; recomputed fired ['AP-03']; got Mana
[VERIFIED  ] AP     S4: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-04; recomputed fired ['AP-04']; got GM Sales; fir
[VERIFIED  ] AP     S5: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Export sales manager > GM Sales; AP-08; recomputed fired ['AP-
[VERIFIED  ] AP     S6: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected GM Sales; AP-06; recomputed fired ['AP-01', 'AP-06']; got GM S
[VERIFIED  ] AP     S7: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Sales manager; AP-01; recomputed fired ['AP-01']; got Sales ma
[VERIFIED  ] AP     S8: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Finance manager > GM Sales; AP-07; recomputed fired ['AP-02', 
[VERIFIED  ] AP     S9: route and fired rules (expected by the earlier POC, assumption, not Beta data): expected Managing Director; AP-05; recomputed fired ['AP-04', 'AP-05', 
[VERIFIED  ] AP     AP-01 to AP-08 each fired by at least one verified scenario: expected ['AP-01', 'AP-02', 'AP-03', 'AP-04', 'AP-05', 'AP-06', 'AP-07', 'AP-08']; got ['AP-01
[VERIFIED  ] AP     F6 band: value 499999.50 routes to GM Sales: expected (Decimal('499999.50'), 'GM Sales'); got (Decimal('499999.50'), 'GM Sales')
[VERIFIED  ] AP     F6 band: value 500000.00 routes to Managing Director: expected (Decimal('500000.00'), 'Managing Director'); got (Decimal('500000.00'), 'Managing Director')
[VERIFIED  ] SEC    approval by any role other than the route's approver -> 403: expected {'Estimator': 403, 'Sales manager': 403, 'Managing Director': 403, 'Finance manager':
[VERIFIED  ] SEC    no user header -> 401: expected 401; got 401
[VERIFIED  ] SEC    unknown user -> 401: expected 401; got 401
[VERIFIED  ] SEC    rejection without a comment -> 422: expected 422; got 422
[VERIFIED  ] SEC    customer files before approval -> 409: expected 409; got 409
[VERIFIED  ] SEC    approving twice -> 409: expected 409; got 409
[VERIFIED  ] LEAK   customer.xlsx: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the t
[VERIFIED  ] LEAK   customer.pdf: no cost, discount, customs, margin or approval content (every XML part / every stream): expected (True, []); got (True, [])  (control: the to
[VERIFIED  ] LEAK   control: internal.xlsx does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] LEAK   control: internal.pdf does contain cost and approval content (the scan can see it): expected True; got True
[VERIFIED  ] XLSX   customer.xlsx: formulas: expected 0; got 0
[VERIFIED  ] XLSX   internal.xlsx: formulas: expected 0; got 0
[VERIFIED  ] SEC    no external URLs in the page, its assets or API responses: expected []; got []  (allowed: SVG/XML namespaces (w3.org) and React's error-decoder text, never
[VERIFIED  ] SEC    /docs switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /redoc switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    /openapi.json switched off (would load from a CDN): expected 404; got 404
[VERIFIED  ] SEC    server listens on 127.0.0.1 only: expected ['127.0.0.1:8791']; got ['127.0.0.1:8791']
[VERIFIED  ] SEC    not reachable on the LAN address 192.168.1.5: expected False; got False
[VERIFIED  ] SEC    per-file limits equal upload_limits_proposal.csv (DWG, PDF): expected (50.0, 90.0); got (50.0, 90.0)
[VERIFIED  ] SEC    a DXF one byte over the per-file limit is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected',
[VERIFIED  ] SEC    a file of a type not accepted (.exe) is rejected per file with a message (the rest of a set still uploads): expected ('rejected', True); got ('rejected', T
[VERIFIED  ] SEC    a set of 81 files (limit 80) is refused with 413: expected 413; got 413  ({"detail":"Too many files: 81 in one upload. The limit is 80 files per building s
[VERIFIED  ] TRACE  every Must FR in the BRD (31) has a row in the report's traceability table: expected []; got []

68 checks in 13.9 s: 2 NOT MET, 66 VERIFIED
```
