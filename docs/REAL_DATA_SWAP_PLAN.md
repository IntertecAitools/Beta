# Real-data swap plan

This plan covers what happens when each Beta file arrives: what it replaces, where to plug it in, what to re-run, and what it unlocks. The list of owed files comes from the stand-in README, the BRD acceptance lines ([DEMO_ACCEPTANCE.md](DEMO_ACCEPTANCE.md)) and the "BLOCKED BY BETA DATA" causes in [MUST_TRACEABILITY.md](MUST_TRACEABILITY.md).

## How data is plugged in

All reference data is read through `LocalFileRepository` (`app/backend/beta_demo/repository.py`). Each logical table maps to a path in `TABLE_PATHS`, and the root folder is `docs/beta` (env `BETA_DOCS_DIR`). Every table must have a source type in the source registry (`sources.py`); `test_p3_provenance.py` fails otherwise.

For each swap:
1. Put the file in `docs/beta/...`.
2. Point `TABLE_PATHS` at it, or match its columns to the existing ones.
3. Set its source type in `SOURCES`, for example `beta_certified` or `beta_data` instead of `stand_in`.
4. Re-run the tests listed, the verifier and `scripts\demo_check.ps1`.
5. Update `feature_status.csv`, MUST_TRACEABILITY and DEMO_ACCEPTANCE.

A swap after the `demo-v1` tag goes on a branch, never into the frozen build.

**Efforts** are Intertec estimates for wiring and re-testing, assuming the file arrives in a readable form (CSV, XLSX or DXF with layers and legends similar to the stand-ins). Where MUST_TRACEABILITY already gives an estimate, it is quoted. Every estimate is to be confirmed once the file is seen.

## Table

| # | Beta file expected | Replaces (stand-in) | Adapter / table to configure | Tests to re-run | Line it unlocks | Effort |
|---|---|---|---|---|---|---|
| 1 | **2 to 3 complex drawings (DXF) with Beta's own counts per symbol per level** | `drawings/SH-EL-LT-L07`, `B01` and `answer_key_counts.csv`, `answer_key_building_totals.csv` (Saffron Heights, fictional) | `FILE_PATHS["drawings_dir"]`; answer keys `answer_key_counts` and `answer_key_building_totals` (same columns as now: `drawing_no, level, symbol, description, in_legend, block_inserts_on_plan, duplicate_inserts, true_count, expected_flag` and `symbol, description, building_total_both_sheets`); `FILE_SOURCES` class to `beta_data` | `test_m2_uc1a.py`, `test_existing_counter.py`, `test_p0_ui.py` (step texts name the stand-in), verifier `check_uc1a`, demo_check | 1A-a "count of each symbol on each level equals Beta's own count"; FR-1A-04..07, FR-1A-10 | 1 to 2 days: legend-layer and block-name differences are the unknown |
| 2 | **The same drawings as DWG**, plus a decision on the converter (ODA File Converter licence or LibreDWG) | Nothing in the demo (DWG is refused with a message) | DWG adapter on branch `r1-dwg-converter` (`dwg.py`, Admin > Integrations); install the converter, merge the branch after review | `test_r1_dwg.py` (on the branch), `test_m2_uc1a.py`, demo_check | 1A-b "a full building set uploads" for DWG; FR-1A-01 | 0.5 day once the converter is installed and the licence decided |
| 3 | **Beta's take-off Excel report** (one filled example) | The report layout written by Intertec | `uc1a.py` report writer | `test_m2_uc1a.py::test_excel_report`, `test_m4_platform.py::test_uc1a_report_building_total_is_a_plain_number` | 1A-c "the Excel report follows Beta's layout" | 0.5 day |
| 4 | **Sensor placement rules signed off** (coverage, spacing, type C meaning) | None: redesign is not built. LAY00001 (9 P + 2 C) is the target | New feature: `dsg_rule` and `dsg_space` tables, plus a redesign service | New tests: LAY00001 gives 9 P + 2 C | 1A-d "step 2 gives 9 P + 2 C"; BRD Q2 | 3 to 5 days (a feature, not a swap) |
| 5 | **Beta's compiled performance data file** (all models, incl. SLD45, RLD45, SADB, RAD, missing SARB/SAG sizes, return duty) | `combined_performance_data.csv` (Tested + Intertec-derived + stand-in louvers and perforated grilles) | `TABLE_PATHS["performance"]`; same columns as the stand-in; `PERF_STATUS` maps `data_status` to a class; `schedule_model_coverage.csv` (which table checks each model) | `test_m3_uc1b.py`, `test_m3b_schedule.py`, verifier `check_uc1b` (suspect rows recomputed), demo_check | 1B-b "at least 95% of specimen 3 lines" and 1B-c "all 53 lines over the limit are flagged"; FR-1B-03, FR-1B-09 | 1 day if the columns match; 2 to 3 days if the layout differs |
| 6 | **Answer on the suspect rows PF-00360 to PF-00365** (189 to 212 L/s, pressure falls as airflow rises) | The same rows, kept with a red warning | `combined_performance_data.csv` corrected rows | `test_m3_uc1b.py` (warning tests), verifier | Clears the "Implausible" warnings; OQ-M3-1 | 1 h |
| 7 | **Temporary access to the Beta Selection Software and a test set Beta chooses** | `selection_reference_runs.csv` (80 runs computed by Intertec's `selection_engine.py`) and `selection_screens_fields.csv` | Re-run the test set there; store the answers as a new reference table with columns like `selection_reference_runs`; class `beta_data` | `test_m3_uc1b.py::test_all_80_reference_runs_reproduced_via_api` (pointed at the new table), verifier | 1B-a "same size and values as today's Beta Selection Software"; FR-1B-01, FR-1B-12 (matching part) | 1 day plus Beta's time to run the cases |
| 8 | **Upload size limits set by Beta** | `upload_limits_proposal.csv` | `TABLE_PATHS["upload_limits"]`; class `beta_data` | `test_m2_uc1a.py` (limit tests) | FR-1A-03 (MET-DEMO to MET); BRD Q9 | 1 h |
| 9 | **SCH totals row for SP-01** (Beta's per-column totals) | None: totals are computed from Beta's 16 SCH rows | Add the totals to `dsg_floor_schedule` or a new `sch_totals` table; compare in `uc2.py` | `test_m4_uc2.py`, verifier `check_uc2` | 2-a "SCH totals equal Beta's on every column" | 2 h |
| 10 | **Answer to BRD Q4** (basement, podium and car-park rows; spare on high-bay) | The illustrative rows 18 to 21 in `dsg_floor_schedule.csv` (from Beta's dataset) | `dsg_floor_schedule.csv` real rows; `sch_columns.csv` `spare_applies` | `test_m4_uc2.py` (reconciliation and guard tests), verifier | 2-b with real rows instead of illustrative; FR-2-01 | 2 h |
| 11 | **Per-floor counts and drawings for the other floors** | Floor groups as given in the SCH tab | `dsg_floor_schedule.csv`, drill links in `uc2.py` | `test_m4_uc2.py::test_every_total_drills_to_its_rows` | FR-2-01, FR-2-05 | about 4 h (MUST_TRACEABILITY estimate for FR-2-05) |
| 12 | **Beta's related-item ratios** (push buttons, frames, LCP, cable per detector) | `demo_quantity_defaults.csv` (demo default, source unverified) | New ratio table; `uc3.py` SP-01 quantities; `Uc3Ratios` screen (not built) | `test_m5_pricing.py` (348,423.53 must still hold), `test_m7_end_to_end.py`, verifier `check_uc3` | FR-3-03; removes the "Demo default" label from 4 lines; OQ-M5-1 | 1 day (screen included) |
| 13 | **Costing fields and approval rules confirmed** (incl. Finance and Export sales manager ranking) | `costing_fields.csv`, `approval_matrix.csv` (stand-in) and the Intertec translations `approval_limits.csv`, `approver_roles.csv` | `TABLE_PATHS["costing_fields"]`, `["approval_matrix"]`; `approval.py` reads the limits | `test_m5_pricing.py`, `test_m6_approval.py` (S1 to S9), verifier `check_approval` | FR-3-02 (editable rules, about 6 h for the editor), FR-3-06 to MET; BRD Q13; INT-01, INT-02 | 0.5 day for the swap; 6 h more for the rules editor |
| 14 | **Currency and exchange rates** | AED assumed (`costing_settings.csv`) | `costing_settings.csv` currency row; item master import rates | `test_m5_pricing.py`, `test_p0_ui.py` (currency note) | Removes "AED (assumed ...)"; BRD Q5 | 2 h |
| 15 | **A PDF contractor schedule and Beta's submittal format** | Excel schedules only; Intertec's export layout | Schedule importer (`uc1b_schedule.py`); export writers | `test_m3b_schedule.py` | FR-1B-07 (PDF import), FR-1B-11 | 1 to 2 days (PDF parsing depends on the file) |
| 16 | **Beta's HVAC outlet schedule layout** | None (screen not built) | New export in `uc2` | New tests | FR-2-07 (HVAC part); D-07 | 1 day |
| 17 | **Real customer, project and item master extract** | `erp_customer.csv`, `erp_project.csv` (synthetic PR rows), synthetic prices in `erp_item_master.csv` | Same tables; source types to `beta_data` per row | `test_m1_repository.py`, `test_m1_sources_users_api.py`, `test_p3_provenance.py`, `test_m5_pricing.py` | Removes the "Synthetic" labels on customers and prices | 0.5 day, if the columns match |

## After each swap

- Re-run the full suite, `npx tsc -b`, the verifier and `scripts\demo_check.ps1`.
- Retake `node tools/shots_cdp.mjs --demo` if a demo screen changed.
- Change a label only when the file behind it changes. A Beta file that arrives does not by itself make a result Beta-certified: certification needs Beta's sign-off.
