# Sources ported from the earlier POC (read-only copies)

These files are copies of the product owner's earlier build of the same project, kept only so the
ports in `app/` can be compared with their origin. They are **not Beta data and not a source of truth**;
where they disagree with the BRD or `docs/beta`, the files in `docs/beta` win (see DECISIONS.md).

- Origin: `C:\Users\Admin\Downloads\uc3_data`, branch `poc-complete`, **commit f3415b4**
  ("Record the independent verification's open defects (V1-V16)").
- Every file here is unchanged relative to that commit: `git status --porcelain` on these paths printed
  nothing on 18 Dec 2026. The earlier build's uncommitted Stage 10 changes (api/main.py,
  frontend/web/screens/uc2.js, uc1/export_uc2.py, three tests and tests/test_stage10_fixes.py) are not
  copied and not ported.
- Not copied: `.venv`, `node_modules`, `.git`, databases, backups, Streamlit and DuckDB code.

| File | Ported into | Notes |
|---|---|---|
| uc2/schedule.py | app/backend/beta_demo/uc2.py (`apply_spare`) | only `apply_spare` |
| uc2/reconciliation.py | app/backend/beta_demo/uc2.py | `_is_real`, `column_totals_with_spare`, `reference_pc_comparison` |
| uc2/sch_export.py | app/backend/beta_demo/uc2.py (`workbook_bytes`) | workbook layout only |
| pricing.py | app/backend/beta_demo/pricing.py | discount/customs from the item master instead of rules.csv |
| rules.py | app/backend/beta_demo/quantities.py | only `alternative_splits`, `sensitivity_note`, override helper |
| whatif.py | app/backend/beta_demo/whatif.py | overrides on settings, not on rules.csv |
| approval.py | app/backend/beta_demo/approval.py | limits and roles as app inputs (INT-01/02) |
| hvac_pricing.py | app/backend/beta_demo/hvac_pricing.py | input from UC1B schedule mode |
| data/approval_limits.csv, data/approver_roles.csv | app/backend/beta_demo/demo_inputs/ | unchanged |
| config/demo_scenarios.csv, config/demo_lines.csv | demo_inputs/demo_scenarios.csv, demo_scenario_lines.csv | labelled "expected by the earlier POC, assumption, not Beta data"; LCP/cable 57/55 -> 52/58 (F1) |
| tests/*, uc2/tests/* | app/backend/tests/test_m4..m7_* | adapted; marked PORTED in each test docstring |
