"""Excel edition of the demo dataset: README, table list, data dictionary, KPI definitions, then one sheet per table."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

D = "/home/claude/work/prism_demo/data"
OUT = "/home/claude/work/prism_demo/out/Beta_PRISM_Demo_Sample_Dataset.xlsx"
F = "Arial"
HDR = PatternFill("solid", fgColor="1F3A5F"); HF = Font(name=F, bold=True, color="FFFFFF", size=10)
BODY = Font(name=F, size=10); BOLD = Font(name=F, size=10, bold=True); TITLE = Font(name=F, size=14, bold=True)
REAL = PatternFill("solid", fgColor="E2F0D9"); PART = PatternFill("solid", fgColor="FFF2CC")
PARTLY = {"erp_item_master": "Real: the seven lighting-control rates from Beta's costing sheet.",
          "erp_project": "Real: the SP-* sample-pack projects.",
          "dsg_drawing": "Real: DWG-0001 to DWG-0005 are Beta's files.",
          "dsg_layout_proposal": "Real: LAY00001, the 9 P + 2 C result on Beta's sample floor.",
          "dsg_floor_schedule": "Real: rows reproducing Beta's SCH tab."}; thin = Side(style="thin", color="D0D0D0")

man = pd.read_csv(f"{D}/_manifest.csv"); dd = pd.read_csv(f"{D}/_data_dictionary.csv")
wb = Workbook(); ws = wb.active; ws.title = "README"
wb._named_styles["Normal"].font = Font(name=F, size=10)

readme = [
    ("Beta Industrial: AI demo sample dataset for PRISM IDP", TITLE),
    ("Prepared by Intertec Systems, 7 December 2026. Companion to the BRD 'Beta Industrial: AI Demo Platform on PRISM IDP'.", BODY),
    ("", BODY),
    ("What is in this workbook", BOLD),
    ("Tables: every table with its source, grain, row count and whether it is Beta's real data or synthetic.", BODY),
    ("Data dictionary: every column with its Trino type, an example and a description.", BODY),
    ("KPI definitions: the measures the six demo dashboards show, and the gold view that computes each.", BODY),
    ("One sheet per table after that. The same tables ship as CSV files, one folder per source system, for NiFi ingestion.", BODY),
    ("", BODY),
    ("Real versus synthetic", BOLD),
    ("Green rows in 'Tables' are Beta's own data: catalogue performance tables and air outlet selection specimens 1 to 3.", BODY),
    ("Yellow rows mix Beta's data with synthetic rows: the SCH tab, the costing-sheet rates, the sample-pack projects and drawings, and the 9 P + 2 C sample result.", BODY),
    ("Everything else is generated with a fixed seed (2026) to look like Beta's business. Customer, partner, project and person names are fictional.", BODY),
    ("Columns is_synthetic and scenario mark each row. scenario = pov_simulated means a simulated proof-of-value run, not a measured result.", BODY),
    ("", BODY),
    ("Conventions", BOLD),
    ("Currency AED (assumed; Beta's costing sheet does not name one). Dates ISO 8601. History window: Jan 2025 to Nov 2026. Simulated PoV window: 9 Nov to 4 Dec 2026.", BODY),
    ("Keys: SP-* projects come from Beta's sample packs; DWG-0001 to DWG-0005 are Beta's real drawings; PR*, C*, PT* are fictional.", BODY),
]
for i, (t, f) in enumerate(readme, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = f
ws.column_dimensions["A"].width = 140

# Tables sheet with live row counts
tsh = wb.create_sheet("Tables")
cols = ["Table", "Folder (CSV)", "Rows", "Columns", "Beta's real data", "Source", "Grain", "Description"]
for j, h in enumerate(cols, 1):
    c = tsh.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR; c.alignment = Alignment(vertical="center", wrap_text=True)
for i, r in enumerate(man.itertuples(), 2):
    partly = r.table in PARTLY
    vals = [r.table, r.folder, f"=COUNTA('{r.table}'!A:A)-1", r.columns, "Yes" if r.real_data else ("Partly" if partly else "No"), r.source, r.grain, r.description + (" " + PARTLY[r.table] if partly else "")]
    for j, v in enumerate(vals, 1):
        c = tsh.cell(row=i, column=j, value=v); c.font = BODY; c.alignment = Alignment(vertical="top", wrap_text=j >= 6)
        if r.real_data: c.fill = REAL
        elif partly: c.fill = PART
    tsh.cell(row=i, column=3).number_format = "#,##0"
n = len(man) + 1
tsh.cell(row=n + 1, column=1, value="Total rows").font = BOLD
tsh.cell(row=n + 1, column=3, value=f"=SUM(C2:C{n})").font = BOLD; tsh.cell(row=n + 1, column=3).number_format = "#,##0"
for j, w in enumerate([28, 20, 10, 9, 10, 40, 30, 80], 1): tsh.column_dimensions[get_column_letter(j)].width = w
tsh.freeze_panes = "A2"; tsh.auto_filter.ref = f"A1:H{n}"

# Data dictionary
dsh = wb.create_sheet("Data dictionary")
dcols = ["table", "column", "trino_type", "nulls_pct", "example", "description", "origin"]
for j, h in enumerate(["Table", "Column", "Trino type", "Nulls %", "Example", "Description", "Origin"], 1):
    c = dsh.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR
for i, r in enumerate(dd[dcols].itertuples(index=False), 2):
    for j, v in enumerate(r, 1):
        c = dsh.cell(row=i, column=j, value=v if not (isinstance(v, float) and pd.isna(v)) else None); c.font = BODY
for j, w in enumerate([26, 28, 15, 9, 30, 70, 32], 1): dsh.column_dimensions[get_column_letter(j)].width = w
dsh.freeze_panes = "A2"; dsh.auto_filter.ref = f"A1:G{len(dd)+1}"

# KPI definitions
kpis = [
    ("D1 Executive impact", "Hours saved in the proof of value", "Sum of (manual baseline minutes - AI minutes) / 60 over AI runs", "gold.ai_impact.hours_saved", "Management"),
    ("D1 Executive impact", "Turnaround, drawing to quotation", "Median working days from drawings received to quotation ready; baseline from ERP history, AI from PoV runs", "gold.quote_kpis_monthly.median_turnaround_days", "Management"),
    ("D1 Executive impact", "Win rate", "Won / (won + lost + expired), quotations decided in the period", "gold.quote_kpis_monthly.win_rate", "Management"),
    ("D1 Executive impact", "Open pipeline", "Value of quotations in Draft, Pending approval or Sent", "gold.quote_pipeline_open", "Management, Sales"),
    ("D1 Executive impact", "Drafts accepted without edit", "AI runs whose output was accepted as is / all runs", "gold.ai_impact.accepted_without_edit_rate", "Management"),
    ("D2 Design and selection", "Detector count accuracy", "1 - sum |AI count - engineer count| / sum engineer count", "gold.design_accuracy", "Design engineers"),
    ("D2 Design and selection", "Layouts approved without change", "Layouts where AI count = engineer count / all layouts", "gold.design_accuracy.count_difference = 0", "Design engineers"),
    ("D2 Design and selection", "Minutes to approval", "Median minutes from layout proposed to approved", "gold.design_accuracy.minutes_to_approval", "Design lead"),
    ("D2 Design and selection", "Outlets over the NR limit", "Selection lines whose NC exceeds the project's upper NR value", "gold.selection_compliance.lines_over_limit", "HVAC application engineers"),
    ("D2 Design and selection", "Outlets resized", "Selection lines where a larger size was proposed", "gold.selection_compliance.lines_resized", "HVAC application engineers"),
    ("D3 Estimation and quotations", "Quotations prepared and sent", "Count by month and scope", "gold.quote_kpis_monthly", "Estimators, Sales managers"),
    ("D3 Estimation and quotations", "Estimator effort per quotation", "Average preparation hours", "gold.quote_kpis_monthly.avg_effort_hours", "Estimation lead"),
    ("D3 Estimation and quotations", "Margin", "Average margin on price of quotations", "gold.quote_kpis_monthly.avg_margin_pct", "Sales managers, Finance"),
    ("D3 Estimation and quotations", "Approval wait", "Median hours waiting for approval", "gold.quote_kpis_monthly.median_approval_hours", "Sales managers"),
    ("D3 Estimation and quotations", "Lost reasons", "Lost quotations by reason", "silver.erp_quotation_header.lost_reason", "Sales managers"),
    ("D4 Partner requests", "Incomplete on arrival", "Requests missing at least one required field / all requests", "gold.partner_request_kpis_monthly", "Partner desk"),
    ("D4 Partner requests", "First response time", "Median hours from request to first reply", "gold.partner_request_kpis_monthly.median_first_response_h", "Partner desk"),
    ("D4 Partner requests", "Days to quotation", "Median days from request to quotation", "gold.partner_request_kpis_monthly.median_days_to_quote", "Partner desk, Export sales"),
    ("D4 Partner requests", "Top missing fields", "Count of missing fields across requests", "silver.ptl_request_missing_field", "Partner desk"),
    ("D5 ERP insights and assistant", "Order intake", "Sales order value by month and scope", "silver.erp_sales_order", "Management"),
    ("D5 ERP insights and assistant", "Receivables ageing", "Open invoice value by days past due", "gold.ar_ageing", "Finance"),
    ("D5 ERP insights and assistant", "Items below reorder level", "Available quantity below reorder level", "gold.stock_cover.below_reorder", "Store, Procurement"),
    ("D5 ERP insights and assistant", "Assistant answer rate", "Answered questions / questions asked", "gold.assistant_usage_daily.answered_rate", "Management, IT"),
    ("D5 ERP insights and assistant", "Blocked by access rule", "Questions refused because of the user's role", "gold.assistant_usage_daily.blocked_by_role", "IT, Audit"),
    ("D6 Platform health", "Pipeline success rate", "Succeeded runs / all runs by job and layer", "gold.platform_health.success_rate", "IT, Intertec support"),
    ("D6 Platform health", "Data quality pass rate", "Rows passing each data quality rule", "silver.ops_dq_result.pass_rate_pct", "IT, Intertec support"),
]
ksh = wb.create_sheet("KPI definitions")
for j, h in enumerate(["Dashboard", "KPI", "Definition", "Gold view / column", "Audience"], 1):
    c = ksh.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR
for i, r in enumerate(kpis, 2):
    for j, v in enumerate(r, 1):
        c = ksh.cell(row=i, column=j, value=v); c.font = BODY; c.alignment = Alignment(vertical="top", wrap_text=True)
for j, w in enumerate([28, 32, 70, 44, 28], 1): ksh.column_dimensions[get_column_letter(j)].width = w
ksh.freeze_panes = "A2"

# data sheets
for r in man.itertuples():
    df = pd.read_csv(f"{D}/{r.folder}/{r.table}.csv")
    sh = wb.create_sheet(r.table[:31])
    for j, h in enumerate(df.columns, 1):
        c = sh.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR
    for i, row in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and pd.isna(v): v = None
            elif isinstance(v, str) and v.startswith("="): v = "'" + v
            sh.cell(row=i, column=j, value=v)
    for j, h in enumerate(df.columns, 1):
        w = max(len(str(h)), int(df[h].astype(str).str.len().quantile(0.9)) if len(df) else 8)
        sh.column_dimensions[get_column_letter(j)].width = min(max(9, w + 2), 48)
        if h.endswith("_aed"):
            for i in range(2, len(df) + 2): sh.cell(row=i, column=j).number_format = "#,##0.00"
        elif h.endswith("_pct") and df[h].dropna().le(1).all():
            for i in range(2, len(df) + 2): sh.cell(row=i, column=j).number_format = "0.0%"
    sh.freeze_panes = "A2"; sh.auto_filter.ref = f"A1:{get_column_letter(df.shape[1])}{len(df)+1}"
wb.save(OUT); print("saved", OUT)
