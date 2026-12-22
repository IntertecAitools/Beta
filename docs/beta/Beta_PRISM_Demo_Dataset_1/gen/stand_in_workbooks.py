"""Excel editions of the stand-in pack and the combined performance data file."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

S = "/home/claude/work/prism_demo/stand_in"
OUT = "/home/claude/work/prism_demo/out"
F = "Arial"
HDR = PatternFill("solid", fgColor="1F3A5F"); HF = Font(name=F, bold=True, color="FFFFFF", size=10)
B = Font(name=F, size=10); BB = Font(name=F, size=10, bold=True); T = Font(name=F, size=14, bold=True)
FILL = {"Tested": PatternFill("solid", fgColor="E2F0D9"), "Derived": PatternFill("solid", fgColor="FFF2CC"), "Stand-in": PatternFill("solid", fgColor="FCE4D6")}

def book():
    wb = Workbook(); wb._named_styles["Normal"].font = Font(name=F, size=10); return wb

def readme(ws, lines, width=150):
    for i, (t, f) in enumerate(lines, 1): ws.cell(row=i, column=1, value=t).font = f
    ws.column_dimensions["A"].width = width

def sheet(wb, name, df, widths=None, status_col=None, wrap=()):
    ws = wb.create_sheet(name[:31])
    for j, h in enumerate(df.columns, 1):
        c = ws.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR; c.alignment = Alignment(vertical="center", wrap_text=True)
    for i, row in enumerate(df.itertuples(index=False), 2):
        fill = FILL.get(getattr(row, status_col)) if status_col else None
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and pd.isna(v): v = None
            c = ws.cell(row=i, column=j, value=v)
            if fill: c.fill = fill
            if df.columns[j - 1] in wrap: c.alignment = Alignment(wrap_text=True, vertical="top")
    for j, h in enumerate(df.columns, 1):
        w = (widths or {}).get(h) or min(45, max(10, len(str(h)) + 2, int(df[h].astype(str).str.len().fillna(10).quantile(0.9)) + 2 if len(df) and df[h].notna().any() else 10))
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"; ws.auto_filter.ref = f"A1:{get_column_letter(df.shape[1])}{len(df) + 1}"
    return ws

# ---------------------------------------------------------------- combined performance data
perf = pd.read_csv(f"{S}/combined_performance_data.csv")
wb = book(); ws = wb.active; ws.title = "README"
readme(ws, [
    ("Beta Industrial: combined performance data (stand-in until Beta's compiled file arrives)", T),
    ("Prepared by Intertec Systems, 7 December 2026, for the PRISM IDP demo of the AI selection tool.", B), ("", B),
    ("Every row carries a data_status, shaded the same way on the 'Performance data' sheet:", BB),
    ("Tested (green): read from Beta's own catalogue PDFs: 4WSAD ceiling diffusers, SLR/SLG/RLR/RLG linear grilles, and the one grille page that parses cleanly.", B),
    ("Derived (yellow): SAR/SAG/RAR/RAG grilles for other sizes and airflows, fitted to Beta's 80 tested grille points with standard scaling laws.", B),
    ("Stand-in (orange): louvers (STL, EAL-2) and perforated air grilles. Plausible values for the demo only. Never quote them to a customer.", B), ("", B),
    ("What replaces this file: Beta's compiled performance file (all families, supply and return), as agreed in the meeting.", BB),
    ("Units: airflow as stated per row (per grille, per metre, or per m2 of louver face); velocity m/s; pressure Pa; throw m; NC.", B),
    ("Coverage: counts of rows by family and status, computed with formulas from the 'Performance data' sheet.", B)])
sheet(wb, "Performance data", perf, status_col="data_status", widths={"source": 60, "models_covered": 30})
cov = wb.create_sheet("Coverage")
heads = ["Family", "Tested", "Derived", "Stand-in", "Total"]
for j, h in enumerate(heads, 1):
    c = cov.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR
fams = list(dict.fromkeys(perf.family)); n = len(perf) + 1
fcol = get_column_letter(list(perf.columns).index("family") + 1); scol = get_column_letter(list(perf.columns).index("data_status") + 1)
for i, fam in enumerate(fams, 2):
    cov.cell(row=i, column=1, value=fam).font = B
    for j, st in enumerate(["Tested", "Derived", "Stand-in"], 2):
        cov.cell(row=i, column=j, value=f"=COUNTIFS('Performance data'!${fcol}$2:${fcol}${n},$A{i},'Performance data'!${scol}$2:${scol}${n},\"{st}\")").font = B
    cov.cell(row=i, column=5, value=f"=SUM(B{i}:D{i})").font = BB
last = len(fams) + 2
cov.cell(row=last, column=1, value="Total").font = BB
for j in range(2, 6):
    L = get_column_letter(j); cov.cell(row=last, column=j, value=f"=SUM({L}2:{L}{last - 1})").font = BB
cov.column_dimensions["A"].width = 28
sheet(wb, "Families", pd.read_csv(f"{S}/performance_families.csv"), widths={"inputs": 50, "outputs": 50, "needed_from_beta": 40}, wrap=("inputs", "outputs"))
sheet(wb, "Selection method", pd.read_csv(f"{S}/selection_method.csv"), widths={"detail": 110})
wb.save(f"{OUT}/Beta_Combined_Performance_Data_STAND-IN.xlsx")

# ---------------------------------------------------------------- stand-in inputs
wb = book(); ws = wb.active; ws.title = "README"
readme(ws, [
    ("Beta Industrial: stand-ins for the inputs Beta still owes", T),
    ("Prepared by Intertec Systems, 7 December 2026. Each sheet lets the demo build go ahead now, and each is replaced when Beta's real input arrives.", B), ("", B),
    ("Sheet / what it stands in for / what replaces it", BB),
    ("Drawing answer key and Building totals: the true counts for two synthetic complex drawings, SH-EL-LT-L07 and SH-EL-LT-B01 (DXF and PDF in the pack). Replaced by Beta's complex drawings and their counts.", B),
    ("Selection screens: the screens and fields of today's Beta Selection Software, as shown in the meeting. Replaced by temporary access to the software.", B),
    ("Selection reference runs: 80 selections with the answers the new tool must reproduce, computed with the method Beta described. Re-run in Beta's software when access arrives.", B),
    ("Upload limits and Sample file sizes: a proposed policy built from the sizes of Beta's own files. Replaced by the limits Beta sets.", B),
    ("Costing fields and Approval matrix: the fields from Beta's costing sheet plus markup, margin and special pricing from the meeting, and a draft approval route. Replaced by Beta's list.", B),
    ("", B), ("All project, consultant and person names in the synthetic drawings are fictional. Currency AED is assumed.", B)])
key = pd.read_csv(f"{S}/drawings/answer_key_counts.csv")
sheet(wb, "Drawing answer key", key, widths={"description": 44, "expected_flag": 40})
bt = wb.create_sheet("Building totals")
for j, h in enumerate(["Symbol", "Level 07", "Basement 01", "Building total"], 1):
    c = bt.cell(row=1, column=j, value=h); c.font = HF; c.fill = HDR
syms = sorted(key.symbol.unique()); nk = len(key) + 1
sc = get_column_letter(list(key.columns).index("symbol") + 1); dc = get_column_letter(list(key.columns).index("drawing_no") + 1); tc = get_column_letter(list(key.columns).index("true_count") + 1)
for i, s_ in enumerate(syms, 2):
    bt.cell(row=i, column=1, value=s_).font = B
    for j, d in enumerate(["SH-EL-LT-L07", "SH-EL-LT-B01"], 2):
        bt.cell(row=i, column=j, value=f"=SUMIFS('Drawing answer key'!${tc}$2:${tc}${nk},'Drawing answer key'!${sc}$2:${sc}${nk},$A{i},'Drawing answer key'!${dc}$2:${dc}${nk},\"{d}\")").font = B
    bt.cell(row=i, column=4, value=f"=B{i}+C{i}").font = BB
lt = len(syms) + 2
bt.cell(row=lt, column=1, value="All symbols").font = BB
for j in range(2, 5):
    L = get_column_letter(j); bt.cell(row=lt, column=j, value=f"=SUM({L}2:{L}{lt - 1})").font = BB
for j, w in enumerate([14, 12, 14, 16], 1): bt.column_dimensions[get_column_letter(j)].width = w
sheet(wb, "Selection screens", pd.read_csv(f"{S}/selection_screens_fields.csv"), widths={"allowed_values": 60})
sheet(wb, "Selection reference runs", pd.read_csv(f"{S}/selection_reference_runs.csv"), widths={"purpose": 50, "basis": 40})
sheet(wb, "Upload limits", pd.read_csv(f"{S}/upload_limits_proposal.csv"), widths={"evidence": 55, "note": 60})
sheet(wb, "Sample file sizes", pd.read_csv(f"{S}/upload_sample_file_sizes.csv"), widths={"file": 60})
sheet(wb, "Costing fields", pd.read_csv(f"{S}/costing_fields.csv"), widths={"rule_or_formula": 60, "origin": 32})
sheet(wb, "Approval matrix", pd.read_csv(f"{S}/approval_matrix.csv"), widths={"condition": 80, "approver": 40, "note": 36})
wb.save(f"{OUT}/Beta_Stand_In_Inputs.xlsx")
print("ok")
