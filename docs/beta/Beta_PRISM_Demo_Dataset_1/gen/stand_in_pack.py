"""Stand-ins for what Beta still owes: selection software reference runs and screen fields, upload limits,
costing fields and approval rules. Every table says what it stands in for and what replaces it."""
import os, sys, math, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from selection_engine import Engine

S = "/home/claude/work/prism_demo/stand_in"
perf = pd.read_csv(f"{S}/combined_performance_data.csv")
eng = Engine(perf)

# ---------------------------------------------------------------- selection software: screens and fields
fields = []
def F(screen, field, kind, unit="", values="", note=""):
    fields.append(dict(screen=screen, field=field, input_or_output=kind, unit=unit, allowed_values=values, note=note))
for f in ["Project name", "Project location", "Consultant", "Main contractor", "MEP contractor", "Building type", "Submittal reference", "Revision", "Date"]:
    F("1 Project details", f, "Input")
for f in ["Customer name", "Contact person", "Email", "Phone", "Country", "Beta salesperson"]:
    F("2 Customer details", f, "Input")
F("3 Product group", "Product group", "Input", values="Grilles and registers; Perforated air grilles; Louvers; Linear grilles; Ceiling diffusers; Linear slot diffusers; Flow bar (future)",
  note="Coloured buttons in today's software")
for fam, ins, outs in [
    ("Grilles and registers", [("Model", "", "SAR; SAG; RAR; RAG"), ("Duty", "", "Supply; Return"), ("Deflection", "deg", "0; 45"), ("Airflow (duty point)", "L/s", ""),
                               ("Maximum NC", "NC", "e.g. 25"), ("Maximum velocity", "m/s", ""), ("Size (optional, to check)", "mm", "")],
     [("Suggested size", "mm"), ("Core velocity", "m/s"), ("Total pressure", "Pa"), ("Throw at 0.25 / 0.5 / 0.75 m/s", "m"), ("NC", "NC"), ("Basis of each value", "")]),
    ("Linear grilles", [("Model", "", "SLR; SLG; RLR; RLG"), ("Width", "mm", ""), ("Length", "mm", ""), ("Airflow", "L/s", ""), ("Maximum NC", "NC", "")],
     [("Airflow per metre", "L/s/m"), ("Neck velocity", "m/s"), ("Total pressure", "Pa"), ("NC", "NC"), ("Basis", "")]),
    ("Ceiling diffusers", [("Model", "", "4WSAD; 4WRAD; SADB; RAD"), ("Neck size", "mm", ""), ("Airflow", "L/s", ""), ("Maximum NC", "NC", ""), ("Required throw", "m", "")],
     [("Suggested neck size", "mm"), ("Neck velocity", "m/s"), ("Total pressure", "Pa"), ("Throw", "m"), ("NC", "NC"), ("Basis", "")]),
    ("Louvers", [("Model", "", "STL; EAL-2"), ("Duty", "", "Intake; Exhaust"), ("Airflow", "L/s", ""), ("Maximum face velocity", "m/s", ""), ("Available face size", "mm", "")],
     [("Face area needed", "m2"), ("Face velocity", "m/s"), ("Pressure drop", "Pa"), ("Sand efficiency", "%"), ("Water penetration", "L/m2/h"), ("Free area", "%")]),
    ("Perforated air grilles", [("Size", "mm", "300x300; 450x450; 600x300; 600x600"), ("Airflow", "L/s", ""), ("Maximum NC", "NC", "")],
     [("Suggested size", "mm"), ("Velocity", "m/s"), ("Total pressure", "Pa"), ("Throw", "m"), ("NC", "NC"), ("Basis", "")])]:
    for n, u, v in ins: F(f"4 Selection: {fam}", n, "Input", u, v)
    for n, u in outs: F(f"4 Selection: {fam}", n, "Output", u)
for f in ["Schedule file (Excel or PDF)", "Column mapping (auto, editable)", "Project NC or NR limit"]:
    F("5 Schedule import", f, "Input")
for f in ["Beta model per line", "Nearest size per line", "Velocity, pressure, throw, NC per line", "Flag: over limit / underperforming / schedule error", "Proposed size"]:
    F("5 Schedule import", f, "Output")
for f in ["Engineer comments and corrections", "Export PDF for submittal", "Export Excel"]:
    F("6 Review and export", f, "Input" if "comments" in f else "Output")
fields = pd.DataFrame(fields)

# ---------------------------------------------------------------- selection reference runs (stand-in for access to today's software)
cases = []
def C(case, family, pattern, q, duty="Supply", nc=None, v=None, size=None, why=""):
    r = eng.select(family, pattern, q, duty=duty, max_nc=nc, max_velocity=v, size=size)
    cases.append(dict(case_id=case, family=family, pattern=pattern, duty=duty, airflow=q, max_nc=nc, max_velocity_ms=v, size_given=size, purpose=why,
                      result_size=r.get("size"), meets_limits=r.get("meets_limits"), basis=r.get("basis"), velocity_ms=r.get("velocity_ms"),
                      total_pressure_pa=r.get("total_pressure_pa"), throw_low_m=r.get("throw_low_m"), throw_mid_m=r.get("throw_mid_m"), throw_high_m=r.get("throw_high_m"),
                      nc=r.get("nc"), sand_efficiency_pct=r.get("sand_efficiency_pct"), water_penetration_l_m2_h=r.get("water_penetration_l_m2_h")))
n = 0
def nid():
    global n; n += 1; return f"SEL-REF-{n:03d}"
C(nid(), "Grilles and registers", "0 deg", 25, nc=25, why="Meeting example: max NC 25 at 25 L/s, below the tested range")
C(nid(), "Grilles and registers", "0 deg", 180, size="450x150", nc=30, why="Meeting example: contractor asks for 450 x 150 at 180 L/s; check it")
C(nid(), "Grilles and registers", "0 deg", 180, nc=30, why="Same duty, let the tool pick the size")
for q in (60, 100, 118, 150, 200, 260, 350, 500, 755, 800, 1000):
    for nc in (25, 30, 35):
        C(nid(), "Grilles and registers", "0 deg", q, nc=nc, why="Grille sweep")
for q in (100, 200, 400):
    C(nid(), "Grilles and registers", "45 deg", q, nc=30, why="45 deg deflection")
for q in (50, 107, 150, 250, 400, 700, 1000, 1600):
    for nc in (25, 30, 35):
        C(nid(), "Ceiling diffusers", "4-way", q, nc=nc, why="Ceiling diffuser sweep" + (" (above every tested size)" if q > 1510 else ""))
for w in (102, 152, 203, 254, 305):
    C(nid(), "Linear grilles", "0 deg, 12 mm spacing", 300, size=f"{w} mm wide", why="Linear grille at 300 L/s per metre")
for q in (900, 1500, 2500, 3200):
    C(nid(), "Louvers", "STL sand trap louver", q, duty="Intake", why="Sand trap louver, L/s per m2 of face")
    C(nid(), "Louvers", "EAL-2 exhaust air louver", q, duty="Exhaust", why="Exhaust louver, L/s per m2 of face")
for q in (60, 150, 300, 500):
    C(nid(), "Perforated air grilles", "perforated face, 51% free area", q, nc=30, why="Perforated grille")
ref = pd.DataFrame(cases)

# ---------------------------------------------------------------- upload limits, from the real sample files
samples = []
for f in glob.glob("/home/claude/work/mail_in/x/*") + glob.glob("/home/claude/work/beta_zip/*"):
    ext = os.path.splitext(f)[1].lower()
    if ext in (".dwg", ".pdf", ".xls", ".xlsx", ".rar"):
        samples.append(dict(file=os.path.basename(f), type=ext.strip(".").upper(), size_mb=round(os.path.getsize(f) / 1e6, 2)))
samples = pd.DataFrame(samples).sort_values(["type", "size_mb"])
dmax = samples[samples.type == "DWG"].size_mb.max(); pmax = samples[samples.type == "PDF"].size_mb.max()
limits = pd.DataFrame([
    dict(item="One DWG file", proposed_limit="50 MB", evidence=f"Beta's samples: largest DWG {dmax} MB", note="About 5 times the largest sample"),
    dict(item="One PDF file", proposed_limit="90 MB", evidence=f"Largest sample PDF {pmax} MB; 80 to 90 MB suggested in the meeting", note="Covers scanned A0 sheets"),
    dict(item="One schedule (Excel or CSV)", proposed_limit="20 MB", evidence="Specimen schedules are well under 1 MB", note=""),
    dict(item="One building set in a single upload", proposed_limit="500 MB and up to 80 files", evidence="One drawing per level; a 60-level tower fits", note="Zip or multi-select"),
    dict(item="One upload session", proposed_limit="800 MB", evidence="Upper figure discussed in the meeting", note="Larger sets go in two sessions"),
    dict(item="Transfer method", proposed_limit="Resumable, 8 MB chunks, background", evidence="Meeting: uploads must run in the background", note="A dropped line resumes, not restarts"),
    dict(item="Bandwidth use", proposed_limit="Up to 50% of the line by default", evidence="Meeting: a 5 GB upload would choke a shared internet line",
         note=f"500 MB takes about {round(500 * 8 / 20 / 60, 1)} min on a 20 Mbit/s line at full speed, about {round(500 * 8 / 10 / 60, 1)} min at 50%"),
    dict(item="Parallel uploads per user", proposed_limit="2", evidence="Keeps the line usable for others", note=""),
    dict(item="Retention of uploaded originals", proposed_limit="Per Beta policy; 12 months suggested", evidence="Originals stay in the bronze zone", note="")])

# ---------------------------------------------------------------- costing fields and approval rules
cf = []
def K(section, field, ftype, source, rule, editable, required="Yes", origin="Beta costing sheet"):
    cf.append(dict(section=section, field=field, type=ftype, source=source, rule_or_formula=rule, editable_by=editable, required=required, origin=origin))
for f, t, s_, r, e, req, o in [
    ("Quotation number", "Text", "System", "Next number in series", "-", "Yes", "Standard"), ("Revision", "Number", "System", "+1 on each change after sending", "-", "Yes", "Standard"),
    ("Project", "Lookup", "ERP projects", "", "Estimator", "Yes", "Standard"), ("Customer", "Lookup", "ERP customers", "", "Estimator", "Yes", "Standard"),
    ("Salesperson", "Lookup", "ERP users", "", "Sales manager", "Yes", "Standard"), ("Currency", "Choice", "ERP", "AED assumed until Beta confirms", "Finance", "Yes", "Open question Q5"),
    ("Exchange rate per supplier currency", "Number", "Finance table", "Applied to imported list prices", "Finance", "Yes", "Open question Q5"),
    ("Validity (days)", "Number", "Default 30", "", "Sales manager", "Yes", "Standard"), ("Payment terms", "Choice", "Customer record", "Default from customer", "Finance", "Yes", "Standard"),
    ("Delivery terms", "Choice", "Default", "Ex-works / delivered", "Sales manager", "No", "Standard")]:
    K("Header", f, t, s_, r, e, req, o)
for f, t, s_, r, e, req, o in [
    ("Item code", "Lookup", "ERP item master", "", "Estimator", "Yes", "Beta costing sheet"), ("Description", "Text", "ERP item master", "", "-", "Yes", "Beta costing sheet"),
    ("Brand", "Text", "ERP item master", "", "-", "Yes", "Beta costing sheet"), ("Quantity", "Number", "Use case 2 schedule", "Schedule total incl. spare", "Estimator", "Yes", "Beta costing sheet"),
    ("Unit rate (supplier list)", "Money", "ERP price list", "", "Purchasing", "Yes", "Beta costing sheet (U. Rate)"),
    ("Supplier discount %", "Percent", "Discount table by brand", "50% on imported items except frames (sample)", "Purchasing", "Yes", "Beta costing sheet"),
    ("Net rate", "Money", "Rule", "Unit rate x (1 - supplier discount)", "-", "Yes", "Beta costing sheet"),
    ("Customs %", "Percent", "Rule", "5% on imported items (sample)", "Finance", "Yes", "Beta costing sheet"),
    ("Landed unit cost", "Money", "Rule", "Net rate x (1 + customs)", "-", "Yes", "Beta costing sheet"),
    ("Line cost", "Money", "Rule", "Quantity x landed unit cost", "-", "Yes", "Beta costing sheet"),
    ("Markup %", "Percent", "Default by division", "Alternative to margin: price = cost x (1 + markup)", "Estimator", "No", "Meeting: markup"),
    ("Margin %", "Percent", "Default 15% (sample)", "Price = cost / (1 - margin)", "Estimator", "Yes", "Beta costing sheet; meeting"),
    ("Special price", "Money", "User", "Overrides the computed unit price; needs a reason and triggers approval", "Sales manager", "No", "Meeting: special pricing"),
    ("Special price reason", "Text", "User", "Required when a special price is set", "Sales manager", "Conditional", "Meeting: special pricing"),
    ("Customer discount %", "Percent", "User", "Applied to the line selling price", "Sales manager", "No", "Standard"),
    ("Unit selling price", "Money", "Rule", "From margin or markup, or the special price", "-", "Yes", "Beta costing sheet"),
    ("Line selling value", "Money", "Rule", "Quantity x unit selling price x (1 - customer discount)", "-", "Yes", "Beta costing sheet")]:
    K("Line", f, t, s_, r, e, req, o)
for f, t, s_, r, e, req, o in [
    ("T&C allowance", "Money", "Rule or user", "40,000 on the sample; rule to confirm with Beta", "Estimator", "Yes", "Beta costing sheet (T&C)"),
    ("Total cost", "Money", "Rule", "Sum of line costs", "-", "Yes", "Beta costing sheet"), ("Total selling value", "Money", "Rule", "Sum of line values + T&C", "-", "Yes", "Beta costing sheet"),
    ("Overall margin %", "Percent", "Rule", "1 - total cost / (total selling value - T&C)", "-", "Yes", "Beta costing sheet"),
    ("VAT", "Money", "Rule", "5% UAE VAT where applicable", "-", "Yes", "Standard"), ("Grand total", "Money", "Rule", "Total selling value + VAT", "-", "Yes", "Standard")]:
    K("Totals", f, t, s_, r, e, req, o)
for f, t, s_, r, e, req, o in [
    ("Approval route", "Computed", "Approval matrix", "Highest rule that fires decides the approver", "-", "Yes", "Stand-in"),
    ("Approver", "Lookup", "Approval matrix", "", "-", "Yes", "Stand-in"), ("Approval status", "Choice", "Workflow", "Draft, Pending approval, Approved, Rejected, Sent", "-", "Yes", "Stand-in"),
    ("Approver comment", "Text", "User", "Required on rejection", "Approver", "Conditional", "Stand-in"), ("Approved at", "Timestamp", "System", "", "-", "Yes", "Stand-in")]:
    K("Approval", f, t, s_, r, e, req, o)
costing = pd.DataFrame(cf)
approval = pd.DataFrame([
    dict(rule_id="AP-01", condition="Total selling value below AED 100,000 and margin at or above the floor", approver="Sales manager", target_hours=8, note="Value bands as in the demo dataset"),
    dict(rule_id="AP-02", condition="Total selling value AED 100,000 to 499,999", approver="GM Sales", target_hours=24, note=""),
    dict(rule_id="AP-03", condition="Total selling value AED 500,000 or more", approver="Managing Director", target_hours=48, note=""),
    dict(rule_id="AP-04", condition="Overall margin below 12%", approver="GM Sales", target_hours=24, note="Floor to confirm with Beta"),
    dict(rule_id="AP-05", condition="Overall margin below 8%", approver="Managing Director", target_hours=48, note="Floor to confirm with Beta"),
    dict(rule_id="AP-06", condition="Any special price, or a customer discount above 10% on a line", approver="GM Sales", target_hours=24, note="Meeting: special pricing"),
    dict(rule_id="AP-07", condition="Payment terms longer than the customer's standard, or order above the customer's credit limit", approver="Finance manager", target_hours=24, note=""),
    dict(rule_id="AP-08", condition="Export customer (outside UAE)", approver="Export sales manager, then the value-band approver", target_hours=24, note="")])

# ---------------------------------------------------------------- write CSVs and the workbook
fields.to_csv(f"{S}/selection_screens_fields.csv", index=False); ref.to_csv(f"{S}/selection_reference_runs.csv", index=False)
limits.to_csv(f"{S}/upload_limits_proposal.csv", index=False); samples.to_csv(f"{S}/upload_sample_file_sizes.csv", index=False)
costing.to_csv(f"{S}/costing_fields.csv", index=False); approval.to_csv(f"{S}/approval_matrix.csv", index=False)
print(len(fields), "fields;", len(ref), "reference runs;", ref.basis.str.split(" ").str[0].value_counts().to_dict())
print(ref[ref.purpose.str.startswith("Meeting")][["purpose", "result_size", "meets_limits", "basis", "velocity_ms", "total_pressure_pa", "nc"]].to_string())
print(samples.to_string()); print(len(costing), "costing fields;", len(approval), "approval rules")
