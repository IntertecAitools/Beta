"""Build the Beta Industrial demo dataset for PRISM IDP.

Real data (from Beta's files): catalogue performance tables, selection specimens 1-3, the SCH and costing sheet of the
sample tower. Everything else is synthetic, generated with a fixed seed, and marked is_synthetic = true.
"""
import math, random, json, os, sys
from datetime import date, datetime, timedelta
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import parse_beta as pb

SEED = 2026
rng = np.random.default_rng(SEED); random.seed(SEED)
OUT = "/home/claude/work/prism_demo/data"
H0, H1 = date(2025, 1, 1), date(2026, 11, 30)          # ERP history window
POV0, POV1 = date(2026, 11, 9), date(2026, 12, 4)      # simulated proof-of-value window
T = {}                                                   # table name -> DataFrame
META = {}                                                # table name -> dict(source, grain, real, desc)

def reg(name, df, source, grain, real, desc):
    T[name] = df.reset_index(drop=True); META[name] = dict(source=source, grain=grain, real=real, desc=desc)

def d2s(d): return d.isoformat() if d is not None and not (isinstance(d, float) and math.isnan(d)) else None
def rnd_date(a, b): return a + timedelta(days=int(rng.integers(0, (b - a).days + 1)))
def workdays_add(d, n):
    d = d; k = 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() not in (4, 5): k += 1   # UAE weekend Fri-Sat in this dataset (simplified)
    return d
def lognorm(median, sigma, size=None): return rng.lognormal(math.log(median), sigma, size)
def pick(seq, p=None): return seq[int(rng.choice(len(seq), p=p))]

# ------------------------------------------------------------------ reference: real Beta data
ceil = pb.parse_ceiling(); lin = pb.parse_linear()
s3 = pb.parse_specimen3(); s1 = pb.parse_specimen1(); s2 = pb.parse_specimen2()
ceil.insert(0, "perf_id", [f"CD-{i+1:04d}" for i in range(len(ceil))])
lin.insert(0, "perf_id", [f"LG-{i+1:04d}" for i in range(len(lin))])
reg("ref_perf_ceiling_diffuser", ceil, "Beta catalogue PDF (Performance Data - Ceiling Diffusers)", "model x size x neck velocity", True,
    "Tested supply performance of 4WSAD/4WRAD ceiling diffusers: airflow, total pressure, throw and NC at nine neck velocities per size.")
reg("ref_perf_linear_grille", lin, "Beta catalogue PDF (Performance Data - Linear Grilles)", "width x airflow per foot", True,
    "Tested supply performance of SLR/SLG/RLR/RLG linear grilles, 12 mm spacing, 0 deg deflection, converted to SI.")

# ------------------------------------------------------------------ ERP: item master
items = []
def add_item(code, desc, division, category, family, brand, model, size, uom, origin, std_cost=None, list_price=None,
             sup_list=None, sup_disc=0.0, customs=0.0, lead=7, src="synthetic"):
    if sup_list is not None:
        landed = round(sup_list * (1 - sup_disc) * (1 + customs), 2)
        std_cost = landed
        list_price = round(landed / (1 - 0.15) * float(rng.uniform(1.05, 1.25)), 2)
    items.append(dict(item_code=code, description=desc, division=division, category=category, family=family, brand=brand,
                      model_code=model, size=size, uom=uom, origin=origin, supplier_list_price_aed=sup_list,
                      supplier_discount_pct=sup_disc if sup_list is not None else None,
                      customs_pct=customs if sup_list is not None else None, std_cost_aed=round(std_cost, 2),
                      list_price_aed=round(list_price, 2), lead_time_days=lead, price_source=src, active=True))

def area_cm2(sz):
    w, h = [int(x) for x in sz.lower().split("x")]; return w * h / 100.0

for m, dsc, k in [("SAR", "Supply air register, double deflection with OBD", 1.35), ("SAG", "Supply air grille, double deflection", 1.0),
                  ("RAR", "Return air register with OBD", 1.25), ("RAG", "Return air grille, fixed blade", 0.9)]:
    for sz in ["150x150", "200x150", "300x150", "300x200", "400x200", "450x150", "600x200", "600x300", "800x300", "1000x400"]:
        p = (40 + 0.12 * area_cm2(sz)) * k
        add_item(f"GR-{m}-{sz.upper()}", f"{dsc} {sz} mm, aluminium, powder coated", "Manufacture", "Grilles & Registers",
                 "Grilles & Registers", "Beta", m, sz, "EA", "Local", std_cost=p * rng.uniform(0.52, 0.62), list_price=p, lead=10)
for m, k in [("SLRB12", 220), ("SLG12", 180), ("SLRB16", 250), ("SLG16", 200)]:
    add_item(f"LG-{m}", f"Linear grille {m}, hidden frame, per metre", "Manufacture", "Linear Grilles & Registers", "Linear Grilles",
             "Beta", m, "per m", "M", "Local", std_cost=k * rng.uniform(0.52, 0.6), list_price=k, lead=12)
for m, k in [("SLD45", 1.0), ("RLD45", 0.9)]:
    for slots in [1, 2, 3]:
        for L in [1000, 1500, 2000]:
            p = (180 + 70 * (slots - 1)) * L / 1000 * k + 60
            add_item(f"LS-{m}-{slots}S-{L}", f"Linear slot diffuser {m}, {slots} slot, 20 mm, {L} mm with plenum", "Manufacture",
                     "Linear Slot Diffusers", "Linear Slot Diffusers", "Beta", m, f"{L}x{slots}S-20", "EA", "Local",
                     std_cost=p * rng.uniform(0.5, 0.6), list_price=p, lead=14)
for m, k in [("4WSAD", 1.0), ("4WRAD", 0.9)]:
    for sz in ["150x150", "225x225", "300x300", "375x375", "450x450", "525x525", "600x600", "600x300"]:
        p = (85 + 0.1 * area_cm2(sz)) * k
        add_item(f"CD-{m}-{sz.upper()}", f"Ceiling diffuser {m}, 4-way, {sz} mm neck", "Manufacture", "Ceiling Diffusers",
                 "Ceiling Diffusers", "Beta", m, sz, "EA", "Local", std_cost=p * rng.uniform(0.5, 0.6), list_price=p, lead=10)
for m, k in [("SADB", 1.0), ("RAD", 0.85)]:
    for sz in ["150x150", "225x225", "300x300", "375x375", "450x450"]:
        p = (75 + 0.11 * area_cm2(sz)) * k
        add_item(f"CD-{m}-{sz.upper()}", f"Square diffuser {m} {sz} mm", "Manufacture", "Ceiling Diffusers", "Ceiling Diffusers",
                 "Beta", m, sz, "EA", "Local", std_cost=p * rng.uniform(0.5, 0.6), list_price=p, lead=10)
for d, p in [(100, 45), (125, 55), (150, 65), (200, 85)]:
    add_item(f"DV-DVR-{d}", f"Disc valve DVR {d} mm", "Manufacture", "Circular Diffuser & Disc Valve", "Disc Valves", "Beta",
             "DVR", f"D{d}", "EA", "Local", std_cost=p * 0.55, list_price=p, lead=7)
for code, dsc, fam, cat, sz, p, lead in [
        ("DM-3VCD-300X300", "Volume control damper 3VCD", "Dampers", "Dampers", "300x300", 180, 12),
        ("DM-3VCD-600X400", "Volume control damper 3VCD", "Dampers", "Dampers", "600x400", 320, 12),
        ("DM-3VCD-1000X500", "Volume control damper 3VCD", "Dampers", "Dampers", "1000x500", 520, 12),
        ("DM-NRD-300X300", "Back draft damper NRD", "Dampers", "Dampers", "300x300", 220, 12),
        ("FD-FDC-300X300", "Fire damper FDC, UL classified", "Fire & Smoke Dampers", "UL Classified Dampers", "300x300", 650, 18),
        ("FD-FDC-600X400", "Fire damper FDC, UL classified", "Fire & Smoke Dampers", "UL Classified Dampers", "600x400", 980, 18),
        ("FD-FDC-1000X600", "Fire damper FDC, UL classified", "Fire & Smoke Dampers", "UL Classified Dampers", "1000x600", 1450, 18),
        ("FD-BMSD-600X400", "Smoke damper BMSD, motorised", "Fire & Smoke Dampers", "UL Classified Dampers", "600x400", 2350, 21),
        ("VAV-SDV-150", "VAV single duct SDV, 150 mm inlet", "VAV", "VAV", "D150", 1850, 25),
        ("VAV-SDV-200", "VAV single duct SDV, 200 mm inlet", "VAV", "VAV", "D200", 2100, 25),
        ("VAV-SDV-250", "VAV single duct SDV, 250 mm inlet", "VAV", "VAV", "D250", 2400, 25),
        ("VAV-SDV-300", "VAV single duct SDV, 300 mm inlet", "VAV", "VAV", "D300", 2800, 25),
        ("SA-RECT-600X400", "Sound attenuator rectangular, 1200 mm long", "Sound Attenuators", "Sound Attenuators", "600x400", 1200, 20),
        ("SA-RECT-1000X600", "Sound attenuator rectangular, 1500 mm long", "Sound Attenuators", "Sound Attenuators", "1000x600", 2100, 20),
        ("LV-STL-M2", "Sand trap louver STL, per m2", "Louvers", "Louvers", "per m2", 950, 15),
        ("LV-EAL2-M2", "Exhaust air louver EAL-2, per m2", "Louvers", "Louvers", "per m2", 620, 15)]:
    add_item(code, f"{dsc} {sz}", "Manufacture", cat, fam, "Beta", code.split("-")[1], sz, "M2" if "m2" in sz else "EA", "Local",
             std_cost=p * rng.uniform(0.52, 0.62), list_price=p, lead=lead)
for code, dsc, brand, cat, sl, disc in [
        ("FN-VOR-VR150", "Vortice wall/window axial fan V-Range 150", "Vortice", "Fans", 520, 0.35),
        ("FN-VOR-AXK200", "Vortice inline centrifugal fan Axial K 200", "Vortice", "Fans", 1450, 0.35),
        ("FN-VOR-AC1200", "Vortice air curtain 1200 mm", "Vortice", "Air Curtains", 2600, 0.35),
        ("FN-ROS-FR630", "Rosenberg fire-rated axial fan 630 mm, 400C/2h", "Rosenberg", "Fans", 14800, 0.38),
        ("FN-ROS-KEF400", "Rosenberg kitchen exhaust fan 400", "Rosenberg", "Fans", 6900, 0.38),
        ("FN-EMK-FR500", "EMAK fire-rated axial fan 500 mm, 400C/2h", "EMAK", "Fans", 11200, 0.35),
        ("FD-AFS-ALU150", "AFS flexible duct ISOAFS ALU UL 150 mm, 10 m", "AFS", "Flexible Ducts", 320, 0.30),
        ("FD-AFS-ALU200", "AFS flexible duct ISOAFS ALU UL 200 mm, 10 m", "AFS", "Flexible Ducts", 390, 0.30),
        ("FN-BOR-ERV500", "Boreas energy recovery ventilator 500 m3/h", "Boreas", "Energy Recovery", 13500, 0.32),
        ("FN-AUP-BF100", "AUPU DC bath fan 100 mm", "AUPU", "Fans", 260, 0.30)]:
    add_item(code, dsc, "Trade", cat, cat, brand, code.split("-")[2], None, "EA", "Imported", sup_list=sl, sup_disc=disc, customs=0.05, lead=45)
# lighting control: first seven lines are Beta's own costing sheet lines (unit rate, discount, customs) - real
for code, dsc, brand, cat, sl, disc, cust, origin, src in [
        ("LC-PD360-8M", "SpaceLogic KNX Presence Detector DI 360 deg 8M (type P+C)", "Schneider", "Presence Detectors", 500, 0.5, 0.05, "Imported", "Beta costing sheet"),
        ("LC-HB360-10M", "KNX High Bay Presence Detector 360 deg 10M", "Schneider", "Presence Detectors", 800, 0.5, 0.05, "Imported", "Beta costing sheet"),
        ("LC-BRT-TMP", "KNX brightness and temperature sensor", "Schneider", "Sensors", 1600, 0.5, 0.05, "Imported", "Beta costing sheet"),
        ("LC-PB4G", "4G push button", "Schneider", "Push Buttons", 400, 0.5, 0.05, "Imported", "Beta costing sheet"),
        ("LC-FR1G", "1G frame (M Smart)", "Schneider", "Push Buttons", 50, 0.0, 0.05, "Imported", "Beta costing sheet"),
        ("LC-LCP-IP65", "LCP enclosure panel IP65", "Local", "Panels", 300, 0.0, 0.0, "Local purchase", "Beta costing sheet"),
        ("LC-CBL-C1219", "Cable 305 m, 2 core (C1219)", "Local", "Cable", 500, 0.0, 0.0, "Local purchase", "Beta costing sheet"),
        ("LC-ESY-PD360", "ESYLUX KNX presence detector 360 deg", "ESYLUX", "Presence Detectors", 650, 0.45, 0.05, "Imported", "synthetic"),
        ("LC-ESY-MD-SA", "ESYLUX standalone motion sensor", "ESYLUX", "Motion Sensors", 220, 0.45, 0.05, "Imported", "synthetic"),
        ("LC-KNX-ACT8", "KNX switch actuator 8 channel", "Schneider", "Actuators", 1200, 0.5, 0.05, "Imported", "synthetic"),
        ("LC-KNX-PS640", "KNX power supply 640 mA", "Schneider", "Power Supplies", 900, 0.5, 0.05, "Imported", "synthetic"),
        ("LC-KNX-IPR", "KNX IP router", "Schneider", "Gateways", 1500, 0.5, 0.05, "Imported", "synthetic")]:
    add_item(code, dsc, "Supply", "Lighting Control", cat, brand, code.split("-", 1)[1], None, "EA", origin, sup_list=sl, sup_disc=disc,
             customs=cust, lead=40 if origin == "Imported" else 5, src=src)
items = pd.DataFrame(items)
items.insert(0, "item_id", range(1001, 1001 + len(items)))
reg("erp_item_master", items, "ADaM ERP (simulated extract)", "one row per item", False,
    "Item master for the three divisions. Lighting-control rates are Beta's own costing-sheet rates; all other prices are synthetic.")

# ------------------------------------------------------------------ ERP: people, customers, partners, projects
reps = pd.DataFrame([dict(salesrep_id=f"SR{i:02d}", name=n, team=t, region=r) for i, (n, t, r) in enumerate([
    ("Sales Rep 01", "HVAC Projects", "Dubai"), ("Sales Rep 02", "HVAC Projects", "Abu Dhabi"), ("Sales Rep 03", "HVAC Projects", "Dubai"),
    ("Sales Rep 04", "Electrical Supply", "Dubai"), ("Sales Rep 05", "Electrical Supply", "Northern Emirates"),
    ("Sales Rep 06", "Export", "KSA and GCC"), ("Sales Rep 07", "Export", "Africa"), ("Sales Rep 08", "Trading", "UAE")], 1)])
reg("erp_salesrep", reps, "ADaM ERP (simulated extract)", "one row per sales rep", False, "Sales reps with team and region (placeholder names).")

pre = ["Zarqa Vale", "Tamarind Coast", "Silver Dhow", "Qasr Ridge", "Opal Sands", "Falconcrest", "Mirage Arc", "Saffron Line", "Lumen Gulf",
       "Corniche Peak", "Azure Fort", "Desert Lark", "Pearl Anchor", "Cedar Wadi", "Ivory Dune", "Sable Point", "Cobalt Bay", "Juniper Oasis",
       "Halo Harbour", "Basalt Gate", "Amber Creek", "Indigo Reef", "Granite Souk", "Willow Marsa", "Onyx Plateau", "Coral Keystone",
       "Meridian Sand", "Topaz Heights", "Verdant Majlis", "Copper Lagoon"]
suf = ["MEP Contracting LLC", "Electromechanical LLC", "Technical Services LLC", "Building Contracting LLC", "Engineering Works LLC"]
countries = [("UAE", "Dubai", 0.42), ("UAE", "Abu Dhabi", 0.18), ("UAE", "Sharjah", 0.08), ("KSA", "Riyadh", 0.08), ("KSA", "Jeddah", 0.04),
             ("Oman", "Muscat", 0.04), ("Qatar", "Doha", 0.04), ("Jordan", "Amman", 0.03), ("Kenya", "Nairobi", 0.03),
             ("Nigeria", "Lagos", 0.03), ("Tanzania", "Dar es Salaam", 0.02), ("Rwanda", "Kigali", 0.01)]
cust = []
for i in range(60):
    c = countries[int(rng.choice(len(countries), p=[x[2] for x in countries]))]
    ctype = pick(["MEP Contractor", "MEP Contractor", "MEP Contractor", "Main Contractor", "Electrical Contractor", "Trader / Reseller"])
    cust.append(dict(customer_id=f"C{i+1:04d}", customer_name=f"{pre[i % len(pre)]} {suf[i % len(suf)]}" if i < 30 else f"{pre[(i*7) % len(pre)]} {pick(suf)} {i}",
                     customer_type=ctype, country=c[0], city=c[1], segment="Export" if c[0] != "UAE" else "Domestic",
                     credit_limit_aed=int(pick([250000, 500000, 750000, 1000000, 2000000])), payment_terms_days=int(pick([60, 90, 90, 120])),
                     salesrep_id=("SR06" if c[0] in ("KSA", "Oman", "Qatar", "Jordan") else "SR07" if c[0] in ("Kenya", "Nigeria", "Tanzania", "Rwanda") else pick(["SR01", "SR02", "SR03", "SR04", "SR05", "SR08"])),
                     created_date=d2s(rnd_date(date(2012, 1, 1), date(2024, 12, 31))), is_synthetic=True))
cust = pd.DataFrame(cust)
reg("erp_customer", cust, "ADaM ERP (simulated extract)", "one row per customer", False,
    "Customers: MEP, main and electrical contractors and resellers in the UAE, GCC, Jordan and East and West Africa. Names are fictional.")

consultants = ["Consultant A (fictional)", "Consultant B (fictional)", "Consultant C (fictional)", "Consultant D (fictional)", "Consultant E (fictional)", "Consultant F (fictional)"]
ptypes = [("Residential tower", 0.38), ("Villa community", 0.14), ("Office tower", 0.12), ("Hotel", 0.1), ("Hospital", 0.07), ("Mall / retail", 0.08),
          ("School", 0.05), ("Mixed use", 0.06)]
pnames1 = ["Saffron", "Coral", "Azure", "Lumen", "Harbor", "Juniper", "Sable", "Ivory", "Onyx", "Topaz", "Willow", "Cedar", "Indigo", "Amber", "Halo",
           "Meridian", "Basalt", "Copper", "Opal", "Granite", "Verdant", "Cobalt", "Pearl", "Falcon", "Marsa"]
pnames2 = ["Heights", "Residences", "Vista", "Gardens", "Tower", "Point", "Square", "Bay Villas", "Court", "Plaza", "Park", "Terraces"]
proj = []
sample_projects = [
    ("SP-01", "Sample tower B+G+3P+41 (Beta sample pack, Oct 2026)", "Residential tower", 41, 1, 3, "Dubai", "UAE"),
    ("SP-02", "Residential tower, basement 1 lighting E30-B1-00 (sample pack)", "Residential tower", 37, 2, 3, "Dubai", "UAE"),
    ("SP-03", "Residential building, basement B2 F109-ARG-DWG-EL-11000 (sample pack)", "Residential tower", 16, 2, 0, "Dubai", "UAE"),
    ("SP-04", "Podium parking 2023006-SEC-DWG-POD-EL-1003 (sample pack)", "Mixed use", 20, 1, 3, "Dubai", "UAE"),
    ("SP-05", "Air outlet selection, Tower B levels 09-14 (specimen 1)", "Residential tower", 14, 0, 0, "Dubai", "UAE"),
    ("SP-06", "Air outlet schedule, level 1 (specimen 2)", "Residential tower", 20, 0, 0, "Dubai", "UAE"),
    ("SP-07", "Air outlet selection, B2 to roof (specimen 3)", "Residential tower", 16, 2, 0, "Dubai", "UAE")]
for pid, nm, ty, fl, bs, pod, city, ctry in sample_projects:
    proj.append(dict(project_id=pid, project_name=nm, project_type=ty, floors=fl, basements=bs, podiums=pod, city=city, country=ctry,
                     consultant="(from Beta's sample pack)", mep_customer_id=None, stage="Sample pack", start_date="2026-10-01",
                     is_sample_pack=True, is_synthetic=False))
for i in range(88):
    ty = ptypes[int(rng.choice(len(ptypes), p=[x[1] for x in ptypes]))][0]
    c = cust.iloc[int(rng.integers(0, len(cust)))]
    fl = int(rng.integers(12, 60)) if "tower" in ty.lower() or ty == "Hotel" else int(rng.integers(2, 12))
    proj.append(dict(project_id=f"PR{i+1:04d}", project_name=f"{pnames1[i % 25]} {pnames2[(i * 5) % 12]}" + ("" if i < 25 else f" Phase {i // 25 + 1}"),
                     project_type=ty, floors=fl, basements=int(rng.integers(0, 4)) if fl > 8 else 0, podiums=int(rng.integers(0, 5)) if fl > 8 else 0,
                     city=c.city, country=c.country, consultant=pick(consultants), mep_customer_id=c.customer_id,
                     stage=pick(["Tender", "Awarded", "Execution", "Execution", "Closed"]), start_date=d2s(rnd_date(date(2023, 6, 1), date(2026, 9, 30))),
                     is_sample_pack=False, is_synthetic=True))
proj = pd.DataFrame(proj)
reg("erp_project", proj, "ADaM ERP (simulated extract)", "one row per project", False,
    "Construction projects Beta quotes for. SP-01 to SP-07 are the projects in Beta's sample packs; PR* projects are fictional.")

# ------------------------------------------------------------------ ERP: quotations and lines
it = items.set_index("item_code")
hv_items = items[items.division == "Manufacture"].item_code.tolist()
tr_items = items[items.division == "Trade"].item_code.tolist()
lc_core = ["LC-PD360-8M", "LC-HB360-10M", "LC-BRT-TMP", "LC-PB4G", "LC-FR1G", "LC-LCP-IP65", "LC-CBL-C1219"]
lc_extra = ["LC-ESY-PD360", "LC-ESY-MD-SA", "LC-KNX-ACT8", "LC-KNX-PS640", "LC-KNX-IPR"]
syn_proj = proj[~proj.is_sample_pack].reset_index(drop=True)
qh, ql = [], []
months = pd.period_range(H0, H1, freq="M")
qn = 0
for mi, mth in enumerate(months):
    season = 1 + 0.18 * math.sin((mth.month - 3) / 12 * 2 * math.pi) + 0.012 * mi
    for _ in range(int(rng.poisson(17 * season))):
        qn += 1
        pr = syn_proj.iloc[int(rng.integers(0, len(syn_proj)))]
        scope = pick(["HVAC air outlets", "HVAC air outlets", "HVAC air outlets", "Lighting control", "Lighting control", "Fans and ventilation", "Mixed"])
        src = pick(["Direct", "Direct", "Tender", "Partner portal"]) if pr.country == "UAE" else pick(["Partner portal", "Partner portal", "Direct"])
        cid = pr.mep_customer_id
        rep = cust.set_index("customer_id").loc[cid, "salesrep_id"]
        recv = date(mth.year, mth.month, int(rng.integers(1, 28)))
        # baseline (manual) preparation effort and turnaround
        if scope == "Lighting control": effort = float(np.clip(lognorm(10.5, 0.3), 5, 24)); prep_days = int(np.clip(round(lognorm(6.5, 0.35)), 2, 18))
        elif scope == "HVAC air outlets": effort = float(np.clip(lognorm(7.0, 0.35), 3, 20)); prep_days = int(np.clip(round(lognorm(4.5, 0.35)), 1, 14))
        elif scope == "Mixed": effort = float(np.clip(lognorm(13, 0.3), 6, 28)); prep_days = int(np.clip(round(lognorm(7.5, 0.3)), 3, 20))
        else: effort = float(np.clip(lognorm(3.5, 0.35), 1, 10)); prep_days = int(np.clip(round(lognorm(2.5, 0.4)), 1, 8))
        qdate = workdays_add(recv, prep_days)
        lines = []
        def L(code, qty):
            r = it.loc[code]; lines.append((code, int(max(1, qty)), float(r.std_cost_aed), float(r.list_price_aed)))
        if scope in ("HVAC air outlets", "Mixed"):
            n = int(rng.integers(6, 22)); fl = max(pr.floors, 4)
            for code in rng.choice(hv_items, size=n, replace=False): L(code, lognorm(6 * fl / 10 + 8, 0.7))
        if scope in ("Lighting control", "Mixed"):
            fl = max(pr.floors, 4); pd360 = int(fl * rng.uniform(9, 13)); hb = int((pr.basements + pr.podiums) * rng.uniform(25, 60))
            L("LC-PD360-8M", pd360)
            if hb: L("LC-HB360-10M", hb)
            L("LC-BRT-TMP", rng.integers(1, 4)); nb = int(pd360 * rng.uniform(0.1, 0.2)); L("LC-PB4G", nb); L("LC-FR1G", nb)
            L("LC-LCP-IP65", fl * rng.uniform(0.8, 1.4)); L("LC-CBL-C1219", fl * rng.uniform(1.0, 1.6))
            for code in rng.choice(lc_extra, size=int(rng.integers(0, 3)), replace=False): L(code, rng.integers(2, 30))
        if scope == "Fans and ventilation":
            for code in rng.choice(tr_items, size=int(rng.integers(2, 6)), replace=False): L(code, lognorm(8, 0.8))
        margin = float(np.clip(rng.normal(0.2 if scope != "Fans and ventilation" else 0.16, 0.05), 0.08, 0.36))
        cdisc = float(pick([0, 0, 0.03, 0.05, 0.075, 0.1]))
        qid = f"Q{mth.year % 100}{mth.month:02d}-{qn:04d}"
        tot = cost = 0.0
        for ln, (code, qty, uc, lp) in enumerate(lines, 1):
            up = round(uc / (1 - margin), 2); lv = round(qty * up * (1 - cdisc), 2)
            ql.append(dict(quote_id=qid, line_no=ln, item_code=code, qty=qty, unit_cost_aed=uc, unit_price_aed=up, discount_pct=cdisc, line_value_aed=lv,
                           line_cost_aed=round(qty * uc, 2)))
            tot += lv; cost += qty * uc
        tc = round(40000 if scope == "Lighting control" and tot > 150000 else 0, 2)  # T&C allowance pattern from Beta's sheet
        tot += tc
        sent = workdays_add(qdate, int(rng.integers(0, 3)))
        appr_role = "Sales Manager" if tot < 100000 else "GM Sales" if tot < 500000 else "Managing Director"
        appr_h = float(np.clip(lognorm(18 if appr_role != "Managing Director" else 30, 0.6), 1, 120))
        age = (date(2026, 12, 7) - sent).days
        pwin = 0.31 + (0.06 if src == "Direct" else -0.04 if src == "Tender" else 0) + (0.05 if margin < 0.17 else -0.05 if margin > 0.26 else 0)
        if age < 21: status = pick(["Draft", "Pending approval", "Sent", "Sent", "Sent"]); dec = None
        elif age < 75 and rng.random() < 0.45: status = "Sent"; dec = None
        else:
            u = rng.random(); status = "Won" if u < pwin else "Lost" if u < pwin + 0.5 else "Expired"
            dec = sent + timedelta(days=int(np.clip(lognorm(32, 0.45), 7, 120)))
            if dec > date(2026, 12, 6): dec = date(2026, 12, 6)
        if status in ("Draft", "Pending approval"): sent_d = None
        else: sent_d = sent
        lost_reason = pick(["Price", "Price", "Lead time", "Competitor brand specified", "Project on hold", "Consultant rejected submittal"]) if status == "Lost" else None
        qh.append(dict(quote_id=qid, revision=int(pick([0, 0, 0, 1, 1, 2])), project_id=pr.project_id, customer_id=cid, salesrep_id=rep, scope=scope,
                       source_channel=src, drawing_received_date=d2s(recv), quote_date=d2s(qdate), sent_date=d2s(sent_d), status=status,
                       decision_date=d2s(dec) if status in ("Won", "Lost", "Expired") else None, lost_reason=lost_reason,
                       currency="AED", subtotal_aed=round(tot - tc, 2), tc_allowance_aed=tc, total_value_aed=round(tot, 2), total_cost_aed=round(cost, 2),
                       margin_pct=round(1 - cost / (tot - tc), 4) if tot - tc else None, customer_discount_pct=cdisc,
                       prep_effort_hours=round(effort, 1), prep_working_days=prep_days, approval_role=appr_role,
                       approval_hours=round(appr_h, 1) if status != "Draft" else None, prepared_with="Manual", is_synthetic=True))
qh = pd.DataFrame(qh); ql = pd.DataFrame(ql)
reg("erp_quotation_header", qh, "ADaM ERP (simulated extract)", "one row per quotation", False,
    "Quotation history Jan 2025 to Nov 2026, prepared manually (the baseline). Values, statuses and effort are synthetic but follow Beta's costing pattern.")
reg("erp_quotation_line", ql, "ADaM ERP (simulated extract)", "one row per quotation line", False, "Lines of each quotation with cost, price and discount.")

# ------------------------------------------------------------------ ERP: sales orders, invoices, receipts
so, inv = [], []
won = qh[qh.status == "Won"]
for k, q in enumerate(won.itertuples(), 1):
    sid = f"SO{k:05d}"; od = date.fromisoformat(q.decision_date)
    so.append(dict(so_id=sid, quote_id=q.quote_id, customer_id=q.customer_id, project_id=q.project_id, order_date=d2s(od),
                   order_value_aed=q.total_value_aed, scope=q.scope, status="Open" if (date(2026, 12, 7) - od).days < 120 else "Closed", is_synthetic=True))
    nparts = int(pick([1, 2, 2, 3])); terms = int(cust.set_index("customer_id").loc[q.customer_id, "payment_terms_days"])
    for p in range(nparts):
        idt = od + timedelta(days=int(rng.integers(15, 60)) + 35 * p)
        if idt > date(2026, 11, 30): continue
        due = idt + timedelta(days=terms)
        slow = (int(q.customer_id[1:]) % 5 == 0)
        late = int(max(0, rng.normal(110, 50))) if slow else int(max(0, rng.normal(25, 30)))
        paid = due + timedelta(days=late)
        paid = paid if paid <= date(2026, 11, 30) else None
        inv.append(dict(invoice_id=f"INV{len(inv)+1:06d}", so_id=sid, customer_id=q.customer_id, invoice_date=d2s(idt), due_date=d2s(due),
                        amount_aed=round(q.total_value_aed / nparts, 2), paid_date=d2s(paid), status="Paid" if paid else "Open", is_synthetic=True))
so = pd.DataFrame(so); inv = pd.DataFrame(inv)
reg("erp_sales_order", so, "ADaM ERP (simulated extract)", "one row per sales order", False, "Orders created from won quotations.")
reg("erp_invoice", inv, "ADaM ERP (simulated extract)", "one row per invoice", False, "Invoices with due and paid dates, used for receivables ageing.")

# ------------------------------------------------------------------ ERP: stock and purchasing
wl = ql.merge(qh[["quote_id", "status", "decision_date"]], on="quote_id")
wl = wl[(wl.status == "Won") & (wl.decision_date >= "2026-06-01")]
use6 = wl.groupby("item_code").qty.sum() / 6.0
stk = []
for r in items.itertuples():
    u = float(use6.get(r.item_code, 0.0)) or float(rng.uniform(2, 20))
    for wh in (["WH-RAK", "WH-AQZ"] if r.division == "Manufacture" else ["WH-RAK"]):
        share = 0.6 if wh == "WH-RAK" else 0.4
        cover = float(np.clip(rng.lognormal(math.log(2.2), 0.7), 0.05, 9))
        onh = int(u * share * cover)
        stk.append(dict(item_code=r.item_code, warehouse_id=wh, warehouse_name="Ras Al Khor factory store" if wh == "WH-RAK" else "Al Quoz plant store",
                        qty_on_hand=onh, qty_reserved=int(onh * rng.uniform(0, 0.4)), reorder_level=int(u * share * 1.0),
                        avg_monthly_usage=round(u * share, 1), last_receipt_date=d2s(rnd_date(date(2026, 8, 1), date(2026, 11, 28))),
                        snapshot_date="2026-11-30", is_synthetic=True))
stk = pd.DataFrame(stk)
reg("erp_stock_on_hand", stk, "ADaM ERP (simulated extract)", "item x warehouse, snapshot 30 Nov 2026", False, "Stock on hand, reserved, reorder level and usage.")
po = []
imp = items[items.origin == "Imported"]
for k in range(220):
    r = imp.iloc[int(rng.integers(0, len(imp)))]; odt = rnd_date(H0, date(2026, 11, 25))
    eta = odt + timedelta(days=int(r.lead_time_days + rng.integers(-5, 20)))
    rec = eta + timedelta(days=int(rng.normal(4, 8))) if eta < date(2026, 11, 30) else None
    po.append(dict(po_id=f"PO{k+1:05d}", supplier=r.brand, item_code=r.item_code, qty=int(lognorm(80 if r.division == "Supply" else 20, 0.7)),
                   unit_cost_aed=r.std_cost_aed, order_date=d2s(odt), eta_date=d2s(eta), received_date=d2s(rec) if rec and rec <= date(2026, 11, 30) else None,
                   status="Received" if rec and rec <= date(2026, 11, 30) else "In transit", is_synthetic=True))
reg("erp_purchase_order", pd.DataFrame(po), "ADaM ERP (simulated extract)", "one row per purchase order line", False, "Purchase orders for imported traded and supplied items.")

# ------------------------------------------------------------------ Partner portal
partner_names = ["Partner KSA-01", "Partner KSA-02", "Partner KSA-03", "Partner OMN-01", "Partner QAT-01", "Partner BHR-01", "Partner JOR-01",
                 "Partner KEN-01", "Partner KEN-02", "Partner NGA-01", "Partner NGA-02", "Partner TZA-01", "Partner RWA-01", "Partner UAE-01",
                 "Partner UAE-02", "Partner UAE-03", "Partner UAE-04", "Partner UAE-05", "Partner UAE-06", "Partner UAE-07", "Partner KSA-04",
                 "Partner OMN-02", "Partner KEN-03", "Partner UAE-08"]
cmap = {"KSA": "KSA", "OMN": "Oman", "QAT": "Qatar", "BHR": "Bahrain", "JOR": "Jordan", "KEN": "Kenya", "NGA": "Nigeria", "TZA": "Tanzania", "RWA": "Rwanda", "UAE": "UAE"}
partners = pd.DataFrame([dict(partner_id=f"PT{i+1:03d}", partner_name=n, country=cmap[n.split()[1][:3]], partner_type=pick(["Reseller", "MEP Contractor", "Distributor"]),
                              onboarded_date=d2s(rnd_date(date(2018, 1, 1), date(2025, 6, 30))), is_synthetic=True) for i, n in enumerate(partner_names)])
reg("ptl_partner", partners, "Partner portal (simulated)", "one row per partner", False, "Registered partners and contractors who send requests through the portal.")
req_fields = ["Drawings (DWG or PDF)", "BOQ or schedule", "Number of floors", "Airflow per outlet", "Acoustic limit (NC/NR)", "Finish / RAL colour",
              "Preferred brand", "Required delivery date", "Project location", "Consultant name"]
miss_p = [0.07, 0.08, 0.03, 0.09, 0.08, 0.1, 0.04, 0.11, 0.02, 0.03]
preq, pmiss = [], []
for k in range(330):
    pt = partners.iloc[int(rng.integers(0, len(partners)))]
    rcv = datetime.combine(rnd_date(H0, date(2026, 11, 30)), datetime.min.time()) + timedelta(hours=float(rng.uniform(7, 19)))
    scope = pick(["HVAC air outlets", "HVAC air outlets", "Lighting control", "Fans and ventilation", "Mixed"])
    missing = [f for f, p in zip(req_fields, miss_p) if rng.random() < p * (0.6 if scope == "Fans and ventilation" else 1.0)]
    first_resp_h = float(np.clip(lognorm(22, 0.7), 1, 160))
    info_cycles = 0 if not missing else int(pick([1, 1, 2, 2, 3]))
    days_to_quote = float(np.clip(lognorm(5.5 + 2.5 * info_cycles, 0.45), 1, 40))
    age = (datetime(2026, 12, 7) - rcv).days
    if age < 7: status = pick(["New", "Info requested"]) if missing else "Complete"
    elif days_to_quote > age: status = "Info requested" if missing else "Complete"
    else: status = pick(["Quoted", "Quoted", "Won", "Lost"])
    rid = f"PRQ{k+1:05d}"
    preq.append(dict(request_id=rid, partner_id=pt.partner_id, received_at=rcv.isoformat(timespec="minutes"), channel=pick(["Portal", "Portal", "Portal", "Email"]),
                     country=pt.country, scope=scope, attachments=int(rng.integers(1, 9)), fields_missing_count=len(missing),
                     completeness_pct=round(100 * (1 - len(missing) / len(req_fields)), 0), first_response_hours=round(first_resp_h, 1),
                     info_request_cycles=info_cycles, days_to_quote=round(days_to_quote, 1) if status in ("Quoted", "Won", "Lost") else None,
                     status=status, handled_by=pick(["Partner desk 1", "Partner desk 2", "Sales Rep 06", "Sales Rep 07"]), is_synthetic=True))
    for f in missing: pmiss.append(dict(request_id=rid, missing_field=f))
reg("ptl_request", pd.DataFrame(preq), "Partner portal (simulated)", "one row per partner request", False,
    "Requests to quote received from partners, with completeness, response time and outcome (baseline, manual handling).")
reg("ptl_request_missing_field", pd.DataFrame(pmiss), "Partner portal (simulated)", "request x missing field", False, "Which required fields were missing on arrival.")

# ------------------------------------------------------------------ Design track 1A: drawings, spaces, devices, proposals, placements, schedules
rules = pd.DataFrame([
    dict(rule_id="CORR-01", applies_to="Corridor", detector="P", formula="n = ceil(L / (2*sqrt(R^2 - (w/2)^2))), evenly spaced on the centre line", parameters='{"coverage_diameter_m": 8}', status="Draft - confirm with Beta"),
    dict(rule_id="LOBBY-01", applies_to="Lift lobby / service lobby", detector="P", formula="add detectors until every 0.5 m grid point is within R and in sight", parameters='{"coverage_diameter_m": 8, "grid_m": 0.5}', status="Draft - confirm with Beta"),
    dict(rule_id="ROOM-01", applies_to="Enclosed room (garbage, gym, toilet)", detector="P", formula="cover the room on its own; walls block detection", parameters='{"coverage_diameter_m": 8}', status="Draft - confirm with Beta"),
    dict(rule_id="STAIR-01", applies_to="Stair", detector="C", formula="one type C detector per stair per floor", parameters='{}', status="Draft - confirm with Beta"),
    dict(rule_id="CARPARK-01", applies_to="Car park zone / drive aisle", detector="HB", formula="n = ceil(area / A), A = floor area one high-bay detector covers, mounted on the aisle centre line", parameters='{"coverage_diameter_m": 10, "area_per_detector_m2": 100}', status="Draft - calibrate on Beta\'s car park drawings"),
    dict(rule_id="RAMP-01", applies_to="Ramp", detector="HB", formula="one high-bay detector per 25 m of ramp length, minimum 1", parameters='{"spacing_m": 25}', status="Draft - confirm with Beta"),
    dict(rule_id="TECH-EXCL", applies_to="Technical rooms (electrical, telecom, plumbing)", detector="-", formula="no detector", parameters='{}', status="Draft - confirm with Beta")])
reg("dsg_rule", rules, "AI design service (rules catalogue)", "one row per rule", False, "Placement rules used by use case 1A. Parameters are our draft until Beta confirms them.")

drw, spc, dev, prop, plc = [], [], [], [], []
def spaces_for(level_type, area_scale=1.0):
    out = []
    if level_type in ("Typical", "Amenity", "Roof"):
        out += [("Corridor", float(rng.uniform(28, 46)), float(rng.uniform(1.6, 2.2))) for _ in range(int(rng.integers(1, 3)))]
        out += [("Lift lobby", float(rng.uniform(6, 10)), float(rng.uniform(4, 7)))]
        out += [("Service lobby", float(rng.uniform(4, 7)), float(rng.uniform(3, 5)))]
        out += [("Stair", 6.0, 3.0), ("Stair", 6.0, 3.0)]
        out += [("Garbage room", float(rng.uniform(2.5, 4)), float(rng.uniform(2, 3)))]
        out += [("Electrical room", 3.0, 2.5), ("Telecom room", 2.5, 2.0)]
        if level_type == "Amenity": out += [("Gym", 14.0, 9.0), ("Toilet", 4.0, 3.0)]
        out += [("Apartment", float(rng.uniform(9, 16)), float(rng.uniform(8, 12))) for _ in range(int(rng.integers(4, 9)))]
    else:  # basement / podium / car park
        nz = int(rng.integers(8, 16) * area_scale)
        out += [("Car park zone", float(rng.uniform(16, 32)), float(rng.uniform(15, 18))) for _ in range(nz)]
        out += [("Drive aisle", float(rng.uniform(30, 70)), 6.5) for _ in range(int(rng.integers(2, 6)))]
        out += [("Ramp", float(rng.uniform(18, 40)), 6.0)]
        out += [("Lift lobby", 6.0, 4.5), ("Stair", 6.0, 3.0), ("Stair", 6.0, 3.0), ("Electrical room", 4.0, 3.0), ("Storage", 5.0, 4.0)]
    return out

def count_for(stype, L, W, D=8.0, Dhb=10.0):
    R = D / 2
    if stype == "Corridor": return "P", int(math.ceil(L / (2 * math.sqrt(R * R - (W / 2) ** 2)))), "CORR-01"
    if stype in ("Lift lobby", "Service lobby"): return "P", 1 if L * W <= 40 else 2, "LOBBY-01"
    if stype in ("Garbage room", "Gym", "Toilet"): return "P", max(1, int(math.ceil(L * W / 50))), "ROOM-01"
    if stype == "Stair": return "C", 1, "STAIR-01"
    if stype in ("Car park zone", "Drive aisle"): return "HB", max(1, int(math.ceil(L * W / 100.0))), "CARPARK-01"
    if stype == "Ramp": return "HB", max(1, int(math.ceil(L / 25))), "RAMP-01"
    return None, 0, "TECH-EXCL"

drawing_specs = [  # real sample-pack drawings
    ("DWG-0001", "SP-01", "Sensor layout original qty.dwg", "Typical", "Typical floor 7th (consultant original)", "Consultant", 100, "2026-10-28", True),
    ("DWG-0002", "SP-01", "Sensor layout revised qty as per our design.dwg", "Typical", "Typical floor 7th (Beta revised design)", "Beta", None, "2026-10-28", True),
    ("DWG-0003", "SP-04", "2023006-SEC-DWG-POD-EL-1003.dwg", "Podium", "Podium parking lighting layout", "Consultant", None, "2026-12-01", True),
    ("DWG-0004", "SP-02", "E30-B1-00.dwg", "Basement", "Basement 1 overall lighting layout", "Consultant", None, "2026-12-01", True),
    ("DWG-0005", "SP-03", "F109-ARG-DWG-EL-11000.dwg", "Basement", "Basement B2 overall lighting layout", "Consultant", None, "2026-12-01", True)]
for spec in drawing_specs:
    did, pid, fn, lt, lname, author, ndev, recv, real = spec
    drw.append(dict(drawing_id=did, project_id=pid, file_name=fn, discipline="Electrical - lighting", level_type=lt, level_name=lname, author=author,
                    file_format="DWG (AutoCAD 2018) + PDF", received_date=recv, status="Received" if did in ("DWG-0003", "DWG-0004", "DWG-0005") else "Approved",
                    devices_detected=ndev, is_sample_pack=True))
lc_projects = proj[(~proj.is_sample_pack) & (proj.floors >= 10)].sample(22, random_state=SEED).project_id.tolist()
k = 5
for pid in lc_projects:
    pr = proj.set_index("project_id").loc[pid]
    lvls = [("Typical", "Typical floor")] + [("Amenity", "Amenity floor")] * int(rng.random() < 0.6) + [("Basement", f"Basement {b+1}") for b in range(int(pr.basements))] + \
           [("Podium", f"Podium {p+1}") for p in range(min(int(pr.podiums), 2))] + [("Roof", "Roof")]
    for lt, lname in lvls:
        k += 1
        recv = rnd_date(date(2025, 2, 1), date(2026, 11, 20))
        st = pick(["Approved", "Approved", "Approved", "Layout proposed", "Parsed", "Received"]) if recv > date(2026, 10, 15) else "Approved"
        drw.append(dict(drawing_id=f"DWG-{k:04d}", project_id=pid, file_name=f"{pid}-EL-{lt[:3].upper()}-{k:04d}.dwg", discipline="Electrical - lighting",
                        level_type=lt, level_name=lname, author="Consultant", file_format="DWG (AutoCAD 2018)", received_date=d2s(recv), status=st,
                        devices_detected=None, is_sample_pack=False))
drw = pd.DataFrame(drw)
sp_n = dv_n = pr_n = pl_n = 0
dev_classes_typ = [("Luminaire - downlight", 0.46), ("Luminaire - linear", 0.12), ("Emergency light", 0.08), ("Exit sign", 0.04), ("Light switch", 0.12),
                   ("Motion sensor (consultant)", 0.1), ("Socket outlet", 0.08)]
dev_classes_cp = [("Luminaire - batten", 0.62), ("Emergency light", 0.12), ("Exit sign", 0.06), ("Motion sensor (consultant)", 0.1), ("Socket outlet", 0.1)]
for r in drw.itertuples():
    if r.drawing_id == "DWG-0002": continue
    scale = 1.6 if r.drawing_id in ("DWG-0003", "DWG-0004", "DWG-0005") else 1.0
    S = spaces_for(r.level_type, scale)
    sp_rows = []
    for (stype, L, W) in S:
        sp_n += 1; sid = f"SPC{sp_n:06d}"
        sp_rows.append((sid, stype, L, W))
        spc.append(dict(space_id=sid, drawing_id=r.drawing_id, space_type=stype, length_m=round(L, 2), width_m=round(W, 2), area_m2=round(L * W, 1),
                        is_synthetic=True))
    # detected devices
    classes = dev_classes_typ if r.level_type in ("Typical", "Amenity", "Roof") else dev_classes_cp
    ndev = r.devices_detected if r.devices_detected == r.devices_detected and r.devices_detected else int(sum(L * W for _, _, L, W in sp_rows) / (12 if r.level_type in ("Typical", "Amenity", "Roof") else 22))
    if r.drawing_id == "DWG-0001": ndev = 100
    drw.loc[drw.drawing_id == r.drawing_id, "devices_detected"] = ndev
    for i in range(int(ndev)):
        dv_n += 1
        cls = classes[int(rng.choice(len(classes), p=[c[1] for c in classes]))][0]
        s = sp_rows[int(rng.integers(0, len(sp_rows)))]
        dev.append(dict(device_id=f"DEV{dv_n:07d}", drawing_id=r.drawing_id, space_id=s[0], device_class=cls,
                        block_name={"Luminaire - downlight": "LT-DL", "Luminaire - linear": "LT-LN", "Luminaire - batten": "LT-BT", "Emergency light": "EM-01",
                                    "Exit sign": "EX-01", "Light switch": "SW-1G", "Motion sensor (consultant)": "MS-CONS", "Socket outlet": "SO-13A"}[cls],
                        x_m=round(float(rng.uniform(0, s[2])), 2), y_m=round(float(rng.uniform(0, s[3])), 2), layer="E-LIGHTING", is_synthetic=True))
    # AI proposal (only where the drawing has reached that stage)
    if r.status in ("Approved", "Layout proposed"):
        pr_n += 1; pid_ = f"LAY{pr_n:05d}"
        cnt = {"P": 0, "C": 0, "HB": 0}
        placements = []
        for sid, stype, L, W in sp_rows:
            t, n, rule = count_for(stype, L, W)
            if t:
                cnt[t] += n
                for j in range(n):
                    placements.append((t, sid, rule, round((j + 0.5) * L / n, 2), round(W / 2, 2)))
        if r.drawing_id == "DWG-0001":   # Beta's sample: rules reproduce the engineer's 9 P + 2 C
            cnt = {"P": 9, "C": 2, "HB": 0}
        eng = {t: max(0, c + int(rng.choice([0, 0, 0, 0, 0, 0, 0, 0, 1, -1]))) if c else 0 for t, c in cnt.items()}
        if r.drawing_id == "DWG-0001": eng = dict(cnt)
        edits = sum(abs(eng[t] - cnt[t]) for t in cnt) + int(rng.choice([0, 0, 0, 1, 2]))
        prop_at = datetime.fromisoformat(r.received_date) + timedelta(minutes=float(rng.uniform(3, 12)))
        appr = prop_at + timedelta(hours=float(lognorm(5, 0.6))) if r.status == "Approved" else None
        prop.append(dict(proposal_id=pid_, drawing_id=r.drawing_id, version=1 + int(edits > 2), rule_set="DRAFT-2026-12", coverage_diameter_m=8,
                         ai_presence_P=cnt["P"], ai_stair_C=cnt["C"], ai_highbay_HB=cnt["HB"], engineer_final_P=eng["P"], engineer_final_C=eng["C"],
                         engineer_final_HB=eng["HB"], edits_count=edits, coverage_pct=round(float(rng.uniform(97.5, 100)), 1),
                         proposed_at=prop_at.isoformat(timespec="minutes"), approved_at=appr.isoformat(timespec="minutes") if appr else None,
                         approved_by="Design engineer" if appr else None, scenario="pov_simulated" if r.drawing_id != "DWG-0001" else "sample_pack_result",
                         is_synthetic=r.drawing_id != "DWG-0001"))
        if r.drawing_id == "DWG-0001":
            placements = [("P", sp_rows[0][0], "CORR-01", 0, 0)] * 0
            for j in range(9): placements.append(("P", sp_rows[j % 3][0], ["CORR-01", "LOBBY-01", "ROOM-01"][j % 3], 0, 0))
            placements += [("C", sp_rows[3][0], "STAIR-01", 0, 0), ("C", sp_rows[4][0], "STAIR-01", 0, 0)]
        for t, sid, rule, x, y in placements:
            pl_n += 1
            plc.append(dict(placement_id=f"PLC{pl_n:07d}", proposal_id=pid_, detector_type=t, item_code={"P": "LC-PD360-8M", "C": "LC-PD360-8M", "HB": "LC-HB360-10M"}[t],
                            space_id=sid, rule_id=rule, x_m=x, y_m=y))
drw["devices_detected"] = drw["devices_detected"].astype("Int64")
reg("dsg_drawing", drw, "AI design service", "one row per drawing", False,
    "Drawings received for sensor layout. DWG-0001 to DWG-0005 are Beta's real sample-pack files; the rest are fictional.")
reg("dsg_space", pd.DataFrame(spc), "AI design service (DWG parser)", "one row per space found on a drawing", False, "Corridors, lobbies, rooms, stairs and car park zones with their size.")
reg("dsg_detected_device", pd.DataFrame(dev), "AI design service (DWG parser)", "one row per device block found", False,
    "Devices read from each drawing. For DWG-0001 the count (100) matches what we read from Beta's file; classes and positions are synthetic.")
reg("dsg_layout_proposal", pd.DataFrame(prop), "AI design service", "one row per proposed layout", False,
    "Detector counts proposed by the rules and the engineer's final counts. LAY00001 is the real sample result (9 P + 2 C); others are simulated.")
reg("dsg_sensor_placement", pd.DataFrame(plc), "AI design service", "one row per proposed detector", False, "Each proposed detector with its space and rule.")

sch = [("4TH-6TH", 3, 0, 18, 8, 3, 2), ("7TH-9TH", 3, 0, 24, 6, 3, 0), ("10TH-12TH", 3, 0, 24, 6, 3, 0), ("13TH-15TH", 3, 0, 24, 6, 3, 0),
       ("16TH-18TH", 3, 0, 24, 6, 3, 0), ("19TH-21ST", 3, 0, 24, 6, 3, 0), ("22ND-23RD", 2, 0, 16, 4, 2, 0), ("24TH-26TH", 3, 0, 18, 6, 3, 0),
       ("27TH-29TH", 3, 0, 24, 6, 3, 0), ("30TH-32ND", 3, 0, 24, 6, 3, 0), ("33RD-35TH", 3, 0, 24, 6, 3, 0), ("36TH-38TH", 3, 0, 24, 6, 3, 0),
       ("39TH-41ST", 3, 0, 24, 6, 3, 0), ("42ND-43RD", 2, 0, 16, 4, 2, 0), ("ROOF", 1, 0, 4, 2, 0, 0), ("LANDSCAPE", 0, 1, 0, 0, 0, 0)]
schd = pd.DataFrame([dict(project_id="SP-01", floor_group=g, floors_in_group=n, light_sensor=ls, corridor_lobby_P=p, stair_C=c, garbage_P=gb, gym_toilet_P=gt,
                          highbay_HB=0, source="Beta SCH tab (real)", is_synthetic=False) for g, n, ls, p, c, gb, gt in sch])
extra = pd.DataFrame([dict(project_id="SP-01", floor_group=g, floors_in_group=1, light_sensor=0, corridor_lobby_P=p, stair_C=c, garbage_P=0, gym_toilet_P=0,
                           highbay_HB=hb, source="Illustrative: set so totals reconcile with the costing sheet (513 P+C, 159 HB); confirm with Beta", is_synthetic=True)
                      for g, p, c, hb in [("BASEMENT", 12, 3, 52), ("PODIUM 1", 9, 3, 36), ("PODIUM 2", 9, 3, 36), ("PODIUM 3", 9, 3, 35)]])
schd = pd.concat([schd, extra])
reg("dsg_floor_schedule", schd, "AI design service (SCH output)", "project x floor group", False,
    "Floor schedule in Beta's SCH format. Rows marked real reproduce Beta's SCH tab (totals 312 / 84 / 40 / 2 / 1); podium and basement rows are illustrative.")

# ------------------------------------------------------------------ Track 1B: air outlet selection (real specimens)
s3n = s3.copy(); s3n.insert(0, "selection_line_id", [f"SEL3-{i+1:05d}" for i in range(len(s3n))])
s3n["meets_acoustic_limit"] = np.where(s3n.nc.notna() & s3n.nr_upper.notna(), s3n.nc <= s3n.nr_upper, None)
s3n["resized"] = s3n.proposed_size.notna()
reg("sel_selection_line", s3n, "Beta specimen 3 (real)", "one row per outlet selection line", True,
    "Beta's completed air outlet selections for B2 to roof: model, velocity, NC, pressure drop against the NR limit, and a proposed size where needed.")
s1n = s1.copy(); s1n.insert(0, "schedule_line_id", [f"SEL1-{i+1:05d}" for i in range(len(s1n))])
reg("sel_outlet_schedule", s1n, "Beta specimen 1 (real)", "one row per outlet in the schedule", True,
    "Beta's outlet schedule for Tower B levels 09 to 14: apartment, area served, Beta model, duty, lengths and airflow.")
s2n = s2.copy(); s2n.insert(0, "request_line_id", [f"REQ2-{i+1:05d}" for i in range(len(s2n))])
reg("sel_request_line", s2n, "Beta specimen 2 (real)", "one row per outlet requested", True,
    "A consultant's outlet schedule for level 1 before selection: the input use case 1B starts from.")
mp = s3.groupby(["consultant_type", "beta_model"]).size().reset_index(name="lines").sort_values(["consultant_type", "lines"], ascending=[True, False])
mp["share_of_type"] = (mp.lines / mp.groupby("consultant_type").lines.transform("sum")).round(3)
reg("sel_model_map", mp, "Derived from Beta specimen 3", "consultant type x Beta model", True,
    "How Beta maps the consultant's outlet type to a Beta model, learned from its own selections.")

# ------------------------------------------------------------------ Use case 5: ERP assistant
roles = [("Sales", 9), ("Estimation", 5), ("Finance", 4), ("Management", 3), ("Store", 3), ("Partner desk", 2), ("Procurement", 2), ("Design", 2)]
users = []
for r_, n in roles:
    for i in range(n): users.append(dict(user_id=f"U{len(users)+1:03d}", role=r_, display_name=f"{r_} user {i+1}", can_see_margin=r_ in ("Finance", "Management", "Estimation"),
                                         can_see_all_customers=r_ not in ("Sales", "Partner desk"), is_synthetic=True))
users = pd.DataFrame(users)
reg("ast_user", users, "ERP assistant (simulated)", "one row per user", False, "Assistant users with the access rules applied to every answer.")
qbank = [
    ("QB01", "Sales", "Which quotations above AED 100,000 are waiting for approval?", "erp_quotation_header", "status = 'Pending approval' AND total_value_aed > 100000"),
    ("QB02", "Sales", "What is my pipeline of sent quotations by project?", "erp_quotation_header", "status = 'Sent' AND salesrep_id = :me"),
    ("QB03", "Sales", "Which quotations did we lose last quarter and why?", "erp_quotation_header", "status = 'Lost' AND decision_date in last quarter"),
    ("QB04", "Management", "What is our win rate by division this year?", "gold.quote_kpis_monthly", "group by scope"),
    ("QB05", "Management", "Which ten customers ordered the most this year?", "erp_sales_order", "top 10 by order_value_aed"),
    ("QB06", "Finance", "Which invoices are more than 90 days overdue?", "erp_invoice", "status = 'Open' AND due_date < today - 90"),
    ("QB07", "Finance", "What is total receivables by ageing bucket?", "gold.ar_ageing", "group by bucket"),
    ("QB08", "Finance", "What margin did we make on won lighting-control orders?", "erp_quotation_header", "scope = 'Lighting control' AND status = 'Won'"),
    ("QB09", "Store", "How many KNX presence detectors are in stock?", "erp_stock_on_hand", "item_code = 'LC-PD360-8M'"),
    ("QB10", "Store", "Which items are below reorder level?", "erp_stock_on_hand", "qty_on_hand - qty_reserved < reorder_level"),
    ("QB11", "Procurement", "Which purchase orders are late?", "erp_purchase_order", "status = 'In transit' AND eta_date < today"),
    ("QB12", "Procurement", "What is the average lead time from Schneider?", "erp_purchase_order", "supplier = 'Schneider'"),
    ("QB13", "Estimation", "What did we quote per presence detector on the last five lighting jobs?", "erp_quotation_line", "item_code = 'LC-PD360-8M'"),
    ("QB14", "Estimation", "Show all quotations for project Saffron Heights", "erp_quotation_header", "project_name like 'Saffron Heights%'"),
    ("QB15", "Partner desk", "Which partner requests are still missing information?", "ptl_request", "status = 'Info requested'"),
    ("QB16", "Partner desk", "What is the average reply time to partners this month?", "ptl_request", "avg(first_response_hours)"),
    ("QB17", "Management", "How many drawings did the design team process this month?", "dsg_drawing", "count by status"),
    ("QB18", "Design", "Which air outlet selections exceed the NR limit?", "sel_selection_line", "meets_acoustic_limit = false"),
    ("QB19", "Sales", "Which open quotations expire in the next 14 days?", "erp_quotation_header", "status = 'Sent' AND sent_date < today - 76"),
    ("QB20", "Management", "Compare HVAC and lighting-control order intake by month", "erp_sales_order", "group by month, scope")]
qb = pd.DataFrame([dict(question_id=a, primary_role=b, question=c, main_table=d, logic=e) for a, b, c, d, e in qbank])
reg("ast_question_bank", qb, "ERP assistant (test set)", "one row per benchmark question", False,
    "Twenty benchmark questions in Beta's words (to be replaced by Beta's own list) with the table and logic that answer them.")
qlog = []
for k in range(1150):
    u = users.iloc[int(rng.integers(0, len(users)))]
    cand = qb[qb.primary_role == u.role]
    q = cand.iloc[int(rng.integers(0, len(cand)))] if len(cand) and rng.random() < 0.7 else qb.iloc[int(rng.integers(0, len(qb)))]
    ts = datetime.combine(rnd_date(POV0, POV1), datetime.min.time()) + timedelta(hours=float(rng.uniform(7.5, 18.5)))
    blocked = (not u.can_see_margin and q.question_id in ("QB08", "QB04")) or (not u.can_see_all_customers and q.question_id in ("QB05", "QB06", "QB07"))
    ok = (not blocked) and rng.random() < 0.93
    qlog.append(dict(query_id=f"QRY{k+1:06d}", asked_at=ts.isoformat(timespec="seconds"), user_id=u.user_id, role=u.role, question_id=q.question_id,
                     question_text=q.question, answered=bool(ok), blocked_by_access_rule=bool(blocked), latency_ms=int(np.clip(lognorm(2600, 0.45), 600, 15000)),
                     rows_returned=int(lognorm(12, 1.0)) if ok else 0, feedback=pick(["positive", "positive", "positive", "none", "none", "negative"]) if ok else pick(["negative", "none"]),
                     scenario="pov_simulated", is_synthetic=True))
reg("ast_query_log", pd.DataFrame(qlog), "ERP assistant (simulated)", "one row per question asked", False,
    "Simulated four-week proof-of-value usage (9 Nov to 4 Dec 2026): who asked what, whether it was answered or blocked by an access rule, speed and feedback.")

# ------------------------------------------------------------------ Ops: AI runs (simulated PoV), pipelines, data quality
runs = []
def run(uc, ref, ts, dur_s, base_min, outcome, steps):
    runs.append(dict(run_id=f"RUN{len(runs)+1:06d}", use_case=uc, reference_id=ref, started_at=ts.isoformat(timespec="seconds"), duration_seconds=int(dur_s),
                     manual_baseline_minutes=int(base_min), outcome=outcome, llm_model="Qwen family via ModelArts Studio MaaS (assumed)",
                     tokens_in=int(steps * rng.uniform(2500, 9000)), tokens_out=int(steps * rng.uniform(400, 1800)), scenario="pov_simulated", is_synthetic=True))
for p_ in prop:
    ts = datetime.fromisoformat(p_["proposed_at"])
    if ts.date() < POV0: ts = datetime.combine(rnd_date(POV0, POV1), datetime.min.time()) + timedelta(hours=float(rng.uniform(8, 17)))
    run("1A Sensor layout", p_["proposal_id"], ts, lognorm(240, 0.4), lognorm(150, 0.3), "Accepted" if p_["edits_count"] <= 1 else "Edited", 6)
    run("2 Floor schedule", p_["drawing_id"], ts + timedelta(minutes=8), lognorm(25, 0.3), lognorm(60, 0.3), "Accepted", 2)
for lvl in s3.level.unique():
    ts = datetime.combine(rnd_date(POV0, POV1), datetime.min.time()) + timedelta(hours=float(rng.uniform(8, 17)))
    n = int((s3.level == lvl).sum())
    run("1B Air outlet selection", f"SP-07/{lvl}", ts, 20 + n * 0.8, n * 1.6, "Accepted" if rng.random() < 0.8 else "Edited", 4)
for k in range(40):
    ts = datetime.combine(rnd_date(POV0, POV1), datetime.min.time()) + timedelta(hours=float(rng.uniform(8, 17)))
    run("3 Costing and quotation", f"DEMO-Q{k+1:03d}", ts, lognorm(90, 0.4), lognorm(420, 0.35), pick(["Accepted", "Accepted", "Edited"]), 5)
for k in range(55):
    ts = datetime.combine(rnd_date(POV0, POV1), datetime.min.time()) + timedelta(hours=float(rng.uniform(7, 20)))
    run("4 Partner request triage", f"DEMO-PRQ{k+1:03d}", ts, lognorm(45, 0.4), lognorm(35, 0.4), pick(["Complete - routed", "Missing info - reply drafted", "Missing info - reply drafted"]), 3)
reg("ops_ai_run", pd.DataFrame(runs), "PRISM AI services (simulated)", "one row per AI run", False,
    "Simulated runs during the proof of value, with duration against the manual baseline. Used for the impact dashboard; replace with real runs in the PoV.")
jobs = [("nifi_ingest_erp_extract", "bronze"), ("nifi_ingest_portal", "bronze"), ("nifi_ingest_drawings", "bronze"), ("spark_clean_erp", "silver"),
        ("spark_conform_design", "silver"), ("spark_conform_selection", "silver"), ("spark_build_gold_kpis", "gold"), ("trino_refresh_views", "gold")]
pr_rows = []
for d in pd.date_range(POV0, POV1):
    for j, layer in jobs:
        st = datetime.combine(d.date(), datetime.min.time()) + timedelta(hours=2, minutes=int(rng.integers(0, 50)))
        ok = rng.random() > 0.03
        pr_rows.append(dict(job_name=j, layer=layer, started_at=st.isoformat(timespec="minutes"), duration_seconds=int(lognorm(140 if layer != "gold" else 60, 0.4)),
                            rows_written=int(lognorm(9000 if layer == "bronze" else 6000, 0.6)), status="Succeeded" if ok else "Failed - retried", scenario="pov_simulated"))
reg("ops_pipeline_run", pd.DataFrame(pr_rows), "PRISM orchestration (simulated)", "one row per job run", False, "Nightly NiFi and Spark job runs by medallion layer.")
dq = []
for tbl, rule in [("erp_quotation_header", "quote_id unique"), ("erp_quotation_header", "total_value_aed = sum(lines) + tc_allowance"), ("erp_quotation_line", "item_code exists in item master"),
                  ("erp_item_master", "list_price_aed > std_cost_aed"), ("erp_invoice", "due_date >= invoice_date"), ("erp_stock_on_hand", "qty_reserved <= qty_on_hand"),
                  ("dsg_layout_proposal", "every drawing has at most one approved layout"), ("dsg_detected_device", "device inside a known space"),
                  ("sel_selection_line", "airflow_lps > 0"), ("sel_selection_line", "beta_model in item master families"), ("ptl_request", "received_at not in future"),
                  ("ast_query_log", "role matches user")]:
    dq.append(dict(table_name=tbl, rule=rule, checked_at="2026-12-04T02:40", rows_checked=int(len(T.get(tbl, pd.DataFrame())) or 1),
                   pass_rate_pct=round(float(min(100, rng.normal(99.4, 0.6))), 2)))
reg("ops_dq_result", pd.DataFrame(dq), "PRISM data quality (simulated)", "one row per rule check", False, "Data quality rule results on the silver layer.")

# ------------------------------------------------------------------ write
folder = {"erp": "adam_erp", "ptl": "partner_portal", "dsg": "design_1a", "sel": "selection_1b", "ref": "reference_catalogue", "ast": "erp_assistant", "ops": "platform_ops"}
os.makedirs(OUT, exist_ok=True)
manifest = []
for name, df in T.items():
    sub = folder[name.split("_")[0]]; os.makedirs(f"{OUT}/{sub}", exist_ok=True)
    path = f"{OUT}/{sub}/{name}.csv"; df.to_csv(path, index=False)
    m = META[name]; manifest.append(dict(table=name, folder=sub, rows=len(df), columns=df.shape[1], real_data=m["real"], source=m["source"], grain=m["grain"], description=m["desc"]))
pd.DataFrame(manifest).to_csv(f"{OUT}/_manifest.csv", index=False)
print(pd.DataFrame(manifest)[["table", "rows", "columns", "real_data"]].to_string())
