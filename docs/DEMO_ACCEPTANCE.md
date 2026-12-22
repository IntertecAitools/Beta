# BRD demo acceptance, UC1A to UC5

**Source.** The BRD "Demo acceptance" lines are copied word for word from `docs/beta/Beta_Industrial___AI_Demo_Platform_on_PRISM_IDP_Business_Requirements_1_1.docx`; the paragraph number is the order of non-empty paragraphs in the docx. Each line is split into its clauses, and each clause gets one status.

**Statuses:**
- **MET**: shown with the files we have, and a test proves it.
- **PARTIAL**: part of it is shown.
- **NOT MET**: built and measured, but below the bar.
- **NOT BUILT**: the feature does not exist.
- **NOT DEMONSTRABLE**: it needs something Beta has not given us.

"Verifier" means `tools/verify_independent.py`, which recomputes the figures from the files and asks the running app over HTTP. It reports 74 checks: 72 VERIFIED, 2 NOT MET. "demo_check" means `scripts/demo_check.ps1`.

## The lines, as written in the BRD

- **Para 47 (overview):** "Demo acceptance uses Beta's complex drawings"
- **Para 212 (UC1A):** "Demo acceptance: on Beta's complex drawings, the count of each symbol on each level equals Beta's own count; a full building set uploads and processes in the background; the Excel report follows Beta's layout; step 2 gives 9 P + 2 C on the sample floor."
- **Para 260 (UC1B):** "Demo acceptance: single selections give the same size and values as today's Beta Selection Software on a test set Beta chooses; at least 95% of specimen 3 lines get the same model and size as Beta's; all 53 lines over the limit are flagged; one level runs in under a minute."
- **Para 294 (UC2):** "Demo acceptance: SCH totals equal Beta's on every column, and the reconciliation shows the 51 and 159 gap and how the car park rows close it."
- **Para 334 (UC3):** "Demo acceptance: the sample tower costs exactly 348,423.53; a change of margin recalculates in under a second; the approved quotation shows on dashboard D3."

## Status of each clause

| # | Clause (BRD wording) | Status | Proof | Cause, and what to say |
|---|---|---|---|---|
| 1A-a | "on Beta's complex drawings, the count of each symbol on each level equals Beta's own count" (also para 47) | **NOT DEMONSTRABLE** | On the two synthetic stand-in drawings, 25 of 25 answer-key rows match: `test_all_25_answer_key_rows_match`, `test_building_totals_match`, verifier, demo_check | Beta's complex drawings and Beta's own counts are not in the files. Say: "The counter matches the answer key on the stand-in drawings, which are a fictional building. To prove this line we need two or three of your drawings with your counts." |
| 1A-b | "a full building set uploads and processes in the background" | **PARTIAL** | Background processing with progress per file: `test_all_25_answer_key_rows_match` waits for it. Upload and size limits: `test_file_over_limit_rejected_with_message` | It is shown on a set of two DXF drawings. DWG needs a converter, which is not in this build (an adapter exists on the separate branch `r1-dwg-converter`, not merged). PDF take-off is not built. Say: "DXF sets work; DWG needs a licensed converter, which is the next step." |
| 1A-c | "the Excel report follows Beta's layout" | **NOT DEMONSTRABLE** | An Excel report with quantities per symbol per level and building totals: `test_excel_report`, `test_uc1a_report_building_total_is_a_plain_number` | No take-off report from Beta is in the files, so there is no layout to follow. Say: "The report has the content; send us one of your take-off sheets and we will match its layout." |
| 1A-d | "step 2 gives 9 P + 2 C on the sample floor" | **NOT BUILT** | None. Beta's answer is in the dataset: `dsg_layout_proposal.csv` LAY00001 (DWG-0001, SP-01 7th floor) has engineer_final_P 9 and engineer_final_C 2, scenario `sample_pack_result`, is_synthetic False | Sensor redesign (UC1A step 2) is not built. The earlier POC derived **14 P + 2 C** (as stated in the brief; I did not find that figure in the `legacy_poc/` files). Say: "Redesign is not in this build. Your result for the sample floor is 9 P + 2 C, and that is the target." |
| 1B-a | "single selections give the same size and values as today's Beta Selection Software on a test set Beta chooses" | **NOT DEMONSTRABLE** | 80 of 80 reference runs reproduce Intertec's engine (`selection_engine.py`): `test_all_80_reference_runs_reproduced_via_api`, verifier | We have no access to Beta's Selection Software and no test set from Beta. Say: "It matches the stand-in reference engine on all 80 runs; it is not Beta-certified. We need your test set and temporary access to your software." |
| 1B-b | "at least 95% of specimen 3 lines get the same model and size as Beta's" | **NOT MET** | Verifier: **46.9%** (925 of 1,974) same model and size on lines we could check. Measured on screen in the schedule acceptance panel | SLD45, RLD45, SADB and RAD have no performance table, and many SARB/SAG sizes are missing from the data (OQ-M3b-3). Say: "Where we have the tables the verdicts agree with yours; the gap is missing performance data, not the method." |
| 1B-c | "all 53 lines over the limit are flagged" | **NOT MET** | Verifier: **2 of 53** flagged; 51 not checked; 0 missed | 46 of the 53 are SLD45/RLD45 lines with no performance table (OQ-M3b-3). None was missed among the lines we could check. Say the same as 1B-b. |
| 1B-d | "one level runs in under a minute" | **MET** | `test_one_schedule_level_in_under_a_minute`: largest level (2nd, 258 lines) 0.51 s; demo level 5th (257 lines) 0.17 s. demo_check: about 1 s over HTTP | None |
| 2-a | "SCH totals equal Beta's on every column" | **PARTIAL** | Totals from Beta's 16 real SCH rows with 5% spare: 2, 328, 89, 42, 3, 0. `test_spare_totals_2_328_89_42_3`, `test_ported_documented_spare_rule_on_beta_totals`, verifier | Beta's own per-column totals are not in the files. Only the presence total is quoted in the BRD (462), and it matches. Say: "The presence total is your 462. Send the SCH totals row and we will check every column." |
| 2-b | "the reconciliation shows the 51 and 159 gap and how the car park rows close it" | **MET** | `test_reconciliation_462_vs_513_gap_51_flagged`, `test_reconciliation_highbay_0_vs_159_flagged`, verifier, demo_check | The rows that close the gap (basement, podiums 1 to 3) are marked illustrative in Beta's own dataset. They are labelled ILLUSTRATIVE and kept out of the totals. Whether spare applies to them is BRD Q4. |
| 3-a | "the sample tower costs exactly 348,423.53" | **MET** | `test_ported_acceptance_totals_at_15pct`, verifier (recomputed from `erp_item_master.csv`), demo_check (all four exports carry it) | Four quantities (push buttons, frames, LCP, cable) are demo defaults, source unverified. Two different splits give the same 44,600 local total, so the total does not prove the split (FR-3-03, OQ-M5-1). Say: "The arithmetic reproduces your total; the related-item quantities still need your ratios." |
| 3-b | "a change of margin recalculates in under a second" | **MET** | `test_margin_change_recalculates_in_under_one_second`: 20 runs, median 9.6 ms, worst 12.3 ms. demo_check over HTTP: median about 13 ms, worst about 33 ms | None |
| 3-c | "the approved quotation shows on dashboard D3" | **PARTIAL** | `test_approved_quotation_reaches_the_home_summary` (API) and `part2.test.tsx` (home screen): after approval the home summary shows Q-BI-0001 v1 (Approved), AED 348,423.53 | PRISM and its dashboard D3 are out of scope. The app's own home summary shows it and says so: "the app's own summary of its quotations, not PRISM dashboard D3". Say exactly that. |

## Count

| Status | Clauses |
|---|---|
| MET | 4: 1B-d, 2-b, 3-a, 3-b |
| PARTIAL | 3: 1A-b, 2-a, 3-c |
| NOT MET | 2: 1B-b, 1B-c |
| NOT BUILT | 1: 1A-d |
| NOT DEMONSTRABLE | 3: 1A-a, 1A-c, 1B-a |

These statuses are for the BRD acceptance clauses. The Must requirements (FR rows) have their own statuses in [MUST_TRACEABILITY.md](MUST_TRACEABILITY.md).

## UC4 and UC5 (branch `uc45`, tag `demo-v2`; synthetic data)

The lines, as written in the BRD:
- UC4: "Demo acceptance: triage takes under a minute; the draft reply lists exactly the missing fields; the request appears on dashboard D4."
- UC5: "Demo acceptance: all 20 benchmark questions answered correctly on the sample data; out-of-role questions refused; median answer under 5 seconds."

| # | Clause (BRD wording) | Status | Proof | What is circular, and what Beta must supply |
|---|---|---|---|---|
| 4-a | "triage takes under a minute" | **MET** (synthetic data) | `test_triage_of_one_request_takes_under_a_minute` (about 8 ms); verifier | None for the timing. The triage runs on synthetic requests. |
| 4-b | "the draft reply lists exactly the missing fields" | **MET** (synthetic data) | `test_draft_reply_lists_exactly_the_missing_fields_for_all_330`; verifier recomputes the missing fields of all 330 from the raw CSVs and compares with the API | Circular in part: the required-field lists are derived from the same missing-field table. Beta must supply its required-field list per scope; `completeness_pct` is reproduced for 275 of 330 only (D-90). |
| 4-c | "the request appears on dashboard D4" | **PARTIAL** | `test_metrics_from_ptl_request_and_labelled`; UC4 metrics page | D4 is PRISM, out of scope. The app's own page shows the metrics and says "not PRISM dashboard D4". |
| 5-a | "all 20 benchmark questions answered correctly on the sample data" | **PARTIAL** | 20 of 20 equal to the reference (`test_benchmark_20_of_20_against_the_independent_reference_and_latency`, verifier) | "Correctly" cannot be shown: the bank has no expected answers. The reference is computed by Intertec with the same interpretations (BRD Q6 open). Beta must supply its own 20 questions with expected answers. 3 answers are empty at the as-of date. |
| 5-b | "out-of-role questions refused" | **MET** (synthetic users) | `test_each_restricted_role_is_refused_an_out_of_role_question_and_it_is_logged`, `test_margin_question_refused_without_can_see_margin_and_answered_with_it`, `test_own_customers_only_for_sales`; verifier (18 users without margin, refusal log) | Which question needs which permission is derived from the simulated log (D-94); the user-to-rep link is a demo rule. Beta must supply its role rules. Estimation, Finance and Management have both permissions, so no bank question is out of role for them. |
| 5-c | "median answer under 5 seconds" | **MET** | Benchmark: median under 1 ms in-process; verifier over HTTP: median about 33 ms | None. Small in-memory data; not a load test. |

UC4/UC5 count: MET 4 (4-a, 4-b, 5-b, 5-c), PARTIAL 2 (4-c, 5-a). Not demonstrable on this dataset: FR-4-02 attachment reading (no attachment files).
