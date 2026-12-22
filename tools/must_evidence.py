"""Run the evidence tests named in docs/MUST_TRACEABILITY.md and print each one's outcome.

Usage from the repository root:  .venv\\Scripts\\python.exe -I tools\\must_evidence.py
Fails if a named test does not exist (so the table cannot cite a test that is not there).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = "app/backend/tests/"
EVIDENCE = {
    "FR-1A-01": ["test_m2_uc1a.py::test_all_25_answer_key_rows_match", "test_m2_uc1a.py::test_dwg_needs_conversion_step",
                 "test_m2_uc1a.py::test_dwg_converter_is_pluggable", "test_m2_uc1a.py::test_pdf_without_text_layer_is_reported"],
    "FR-1A-02": ["test_m2_uc1a.py::test_all_25_answer_key_rows_match"],
    "FR-1A-03": ["test_m2_uc1a.py::test_limits_parsed_from_file", "test_m2_uc1a.py::test_file_over_limit_rejected_with_message",
                 "test_m2_uc1a.py::test_over_limit_message_states_the_exact_excess", "test_m2_uc1a.py::test_too_many_files_rejected",
                 "test_m2_uc1a.py::test_set_size_limit", "test_m2_uc1a.py::test_session_limit"],
    "FR-1A-04": ["test_m2_uc1a.py::test_legend_read_per_drawing"],
    "FR-1A-05": ["test_m2_uc1a.py::test_symbol_selection_filters_results_and_is_audited"],
    "FR-1A-06": ["test_m2_uc1a.py::test_all_25_answer_key_rows_match", "test_m2_uc1a.py::test_building_totals_match"],
    "FR-1A-07": ["test_m2_uc1a.py::test_excel_report", "test_m4_platform.py::test_uc1a_report_building_total_is_a_plain_number"],
    "FR-1A-10": ["test_m2_uc1a.py::test_stand_in_files_recognised_and_compared_with_answer_key"],
    "FR-1B-01": ["test_m3_uc1b.py::test_screens_from_csv", "test_m3_uc1b.py::test_run_saved_and_audited"],
    "FR-1B-02": ["test_m3_uc1b.py::test_all_80_reference_runs_reproduced_via_api", "test_m3_uc1b.py::test_smaller_sizes_rejected_with_reason",
                 "test_m3_uc1b.py::test_checking_a_given_size", "test_m3_uc1b.py::test_no_size_meets_limits"],
    "FR-1B-03": ["test_m3_uc1b.py::test_engine_is_the_reference_file", "test_m3_uc1b.py::test_every_value_is_labelled",
                 "test_m3_uc1b.py::test_return_duty_has_no_data", "test_m3_uc1b.py::test_model_without_table_has_no_data",
                 "test_m3_uc1b.py::test_unknown_size_is_reported_not_scaled"],
    "FR-1B-04": ["test_m3_uc1b.py::test_tested_interpolation_is_from_certified_points",
                 "test_m3_uc1b.py::test_explain_agrees_with_engine_on_every_reference_run"],
    "FR-1B-05": ["test_m3_uc1b.py::test_derived_rows_are_labelled_derived", "test_m3_uc1b.py::test_negative_extrapolation_is_flagged_not_changed",
                 "test_m3_uc1b.py::test_suspect_rows_are_the_six_212_lps_points", "test_m3_uc1b.py::test_result_using_a_suspect_row_names_it"],
    "FR-1B-06": ["test_m3_uc1b.py::test_all_80_reference_runs_reproduced_via_api", "test_m3_uc1b.py::test_louver_uses_airflow_per_m2_of_face"],
    "FR-1B-07": ["test_m3b_schedule.py::test_columns_recognised_with_differing_headings",
                 "test_m3b_schedule.py::test_missing_required_column_is_reported",
                 "test_m3b_schedule.py::test_pdf_schedule_import_is_deferred_with_visible_message"],
    "FR-1B-08": ["test_m3b_schedule.py::test_mapping_from_sel_model_map", "test_m3b_schedule.py::test_unmapped_type_flagged_then_type_override",
                 "test_m3b_schedule.py::test_override_to_unknown_model_rejected"],
    "FR-1B-09": ["test_m3b_schedule.py::test_underperforming_grille_gets_engine_smallest_passing_size",
                 "test_m3b_schedule.py::test_underperforming_linear_line_gets_shortest_passing_length",
                 "test_m3b_schedule.py::test_specimen3_verdicts_agree_with_beta_where_checked",
                 "test_m3b_schedule.py::test_brd_acceptance_95_percent_same_model_and_size",
                 "test_m3b_schedule.py::test_brd_acceptance_all_53_over_limit_flagged"],
    "FR-1B-11": ["test_m3b_schedule.py::test_engineer_corrects_a_line_and_it_is_audited",
                 "test_m3b_schedule.py::test_excel_export_has_every_line_and_labels", "test_m3b_schedule.py::test_pdf_export"],
    "FR-1B-12": ["test_m1_sources_users_api.py::test_one_demo_user_per_role_plus_estimator", "test_m1_sources_users_api.py::test_unknown_user_rejected"],
    "FR-2-01": ["test_m1_repository.py::test_floor_schedule_real_and_illustrative_rows"],
    "FR-2-02": ["test_m4_uc2.py::test_sch_has_16_real_and_4_illustrative_rows"],
    "FR-2-03": ["test_m4_uc2.py::test_spare_totals_2_328_89_42_3", "test_m4_uc2.py::test_ported_spare_is_applied_once_per_column",
                "test_m4_uc2.py::test_guard_per_line_rounding_is_not_used", "test_m4_uc2.py::test_spare_percentage_is_editable"],
    "FR-2-04": ["test_m4_uc2.py::test_reconciliation_462_vs_513_gap_51_flagged", "test_m4_uc2.py::test_reconciliation_highbay_0_vs_159_flagged",
                "test_m7_end_to_end.py::test_drawing_upload_to_approved_quotation"],
    "FR-2-05": ["test_m4_uc2.py::test_every_total_drills_to_its_rows"],
    "FR-2-07": ["test_m4_uc2.py::test_ported_workbook_layout_and_plain_number_totals", "test_m4_uc2.py::test_api_schedule_and_export"],
    "FR-3-01": ["test_m5_pricing.py::test_discount_and_customs_come_from_item_master", "test_m5_pricing.py::test_262160_is_total_cost",
                "test_m5_pricing.py::test_ported_frames_not_discounted_but_pay_customs",
                "test_m5_pricing.py::test_ported_local_purchase_no_discount_no_customs"],
    "FR-3-02": ["test_m5_pricing.py::test_settings_cite_costing_fields"],
    "FR-3-03": ["test_m5_pricing.py::test_sp01_quantities_and_their_sources", "test_m1_repository.py::test_demo_quantity_defaults_are_labelled_unverified"],
    "FR-3-04": ["test_m5_pricing.py::test_ported_acceptance_totals_at_15pct", "test_m5_pricing.py::test_acceptance_331_288_89_at_10pct"],
    "FR-3-06": ["test_m6_approval.py::test_each_rule_fires_on_its_own_case", "test_m6_approval.py::test_scenarios_s1_s9_expected_by_the_earlier_poc",
                "test_m6_approval.py::test_full_workflow_and_audit", "test_m6_approval.py::test_rejection_needs_a_comment_and_rejects",
                "test_m6_approval.py::test_wrong_role_gets_403"],
    "FR-3-08": [],
    "FR-4-01": ["test_uc4.py::test_missing_fields_equal_the_dataset_rows_for_all_330", "test_uc4.py::test_new_request_from_the_simulated_portal_form"],
    "FR-4-02": ["test_uc4.py::test_attachment_reading_is_not_built"],
    "FR-4-03": ["test_uc4.py::test_required_fields_are_the_observed_missing_fields_per_scope", "test_uc4.py::test_completeness_reproduced_except_where_the_derived_list_has_9_fields", "test_uc4.py::test_required_fields_editor_is_audited_and_changes_triage"],
    "FR-4-04": ["test_uc4.py::test_draft_reply_lists_exactly_the_missing_fields_for_all_330", "test_uc4.py::test_reply_approval_is_audited_and_sending_simulated", "test_uc4.py::test_triage_of_one_request_takes_under_a_minute"],
    "FR-4-05": ["test_uc4.py::test_complete_request_routed_by_the_demo_rule"],
    "FR-4-06": ["test_uc4.py::test_metrics_from_ptl_request_and_labelled"],
    "FR-5-01": ["test_uc5.py::test_every_bank_question_has_an_approved_query", "test_uc5.py::test_queries_are_read_only", "test_uc5.py::test_free_text_matched_and_confirmed_or_refused"],
    "FR-5-02": ["test_uc5.py::test_answer_shows_tables_filters_and_the_query_that_ran"],
    "FR-5-03": ["test_uc5.py::test_each_restricted_role_is_refused_an_out_of_role_question_and_it_is_logged", "test_uc5.py::test_margin_question_refused_without_can_see_margin_and_answered_with_it", "test_uc5.py::test_own_customers_only_for_sales"],
    "FR-5-04": ["test_uc5.py::test_benchmark_20_of_20_against_the_independent_reference_and_latency"],
}


def main():
    ids = sorted({T + t for tests in EVIDENCE.values() for t in tests})
    p = subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "-v", "-p", "no:cacheprovider", "-W",
                        "ignore::DeprecationWarning", *ids], cwd=ROOT, capture_output=True, text=True)
    out = p.stdout + p.stderr
    outcome = {}
    for line in out.splitlines():
        m = re.match(r"(app/backend/tests/\S+?)(\[[^\]]*\])?\s+(PASSED|FAILED|XFAIL|ERROR|SKIPPED)", line)
        if m:
            outcome.setdefault(m.group(1), set()).add(m.group(3))
    missing = [i for i in ids if i not in outcome]
    for fr, tests in EVIDENCE.items():
        res = [f"{t.split('::')[1]}: {'/'.join(sorted(outcome.get(T + t, {'NOT FOUND'})))}" for t in tests]
        print(f"{fr}: " + ("; ".join(res) if res else "(no test)"))
    print("\n" + "\n".join(l for l in out.splitlines() if re.match(r"=+ .*(passed|failed)", l)))
    if missing:
        print("MISSING TESTS:", missing)
        return 1
    return 0 if p.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
