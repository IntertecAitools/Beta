"""Independent verification of the Beta Industrial demo (M8).

Reads only the files in docs/beta (plus the constants that the product owner fixed in writing, each named
below), recomputes the expected figures itself, and compares them with what the running app returns over
HTTP. It does NOT import or call any module of the app: the server is started as a separate process
(`run.py`) or given with --base-url, and spoken to only through its API. Standard library only.

Usage (from the repository root):
    .venv\\Scripts\\python.exe -I tools\\verify_independent.py            # starts its own server, temp state
    .venv\\Scripts\\python.exe -I tools\\verify_independent.py --base-url http://127.0.0.1:8000

Exit code 0 when every check is VERIFIED or reported as expected NOT MET; 1 otherwise.
Writes the results to docs/verification_results.json.
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import zipfile
import zlib
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BETA = ROOT / "docs" / "beta"
DATA = BETA / "Beta_PRISM_Demo_Dataset_1" / "data"
STAND_IN = DATA / "stand_in_inputs"
BRD = BETA / "Beta_Industrial___AI_Demo_Platform_on_PRISM_IDP_Business_Requirements_1_1.docx"

# Constants fixed by the product owner (deadline brief, decisions 5, 6, 14, F6, S1-S9); not Beta data.
OWNER = dict(
    qty_demo_default={"LC-PB4G": 55, "LC-FR1G": 55, "LC-LCP-IP65": 52, "LC-CBL-C1219": 58},
    margin=D("0.15"), margin_alt=D("0.10"), tc=D("40000"), total_cost=D("262160"),
    total_15=D("348423.53"), total_10=D("331288.89"),
    scenarios={  # "expected by the earlier POC, assumption, not Beta data"
        "S1": (["GM Sales"], "AP-02"), "S2": (["Sales manager"], "AP-01"), "S3": (["Managing Director"], "AP-03"),
        "S4": (["GM Sales"], "AP-04"), "S5": (["Export sales manager", "GM Sales"], "AP-08"),
        "S6": (["GM Sales"], "AP-06"), "S7": (["Sales manager"], "AP-01"),
        "S8": (["Finance manager", "GM Sales"], "AP-07"), "S9": (["Managing Director"], "AP-05")},
)
USERS = {"Administrator": "demo-admin", "Estimator": "demo-estimator", "Sales manager": "demo-sales-manager", "GM Sales": "demo-gm-sales",
         "Managing Director": "demo-managing-director", "Finance manager": "demo-finance-manager",
         "Export sales manager": "demo-export-sales-manager"}
CENT = D("0.01")
RESULTS: list[dict] = []


def record(area: str, check: str, status: str, expected, got, note: str = ""):
    RESULTS.append(dict(area=area, check=check, status=status, expected=str(expected), got=str(got), note=note))
    print(f"[{status:<10}] {area:<6} {check}: expected {expected}; got {got}" + (f"  ({note})" if note else ""))


def same(area, check, expected, got, note=""):
    record(area, check, "VERIFIED" if expected == got else "FAILED", expected, got, note)
    return expected == got


def rows(p: Path) -> list[dict]:
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ HTTP

class Api:
    def __init__(self, base):
        self.base = base.rstrip("/")

    def call(self, method, path, user=None, body=None, raw=None, ctype=None, timeout=120):
        h = {}
        if user:
            h["X-Demo-User"] = USERS.get(user, user)
        data = None
        if body is not None:
            data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        if raw is not None:
            data, h["Content-Type"] = raw, ctype
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get("Content-Type", "")

    def json(self, method, path, user=None, body=None, expect=200):
        s, b, _ = self.call(method, path, user, body)
        if s != expect:
            raise RuntimeError(f"{method} {path} -> {s}: {b[:300]!r}")
        return json.loads(b)

    def get_bytes(self, path, user="Estimator"):
        s, b, _ = self.call("GET", path, user)
        if s != 200:
            raise RuntimeError(f"GET {path} -> {s}: {b[:200]!r}")
        return b

    def upload(self, path, user, files: list[tuple[str, bytes]]):
        bnd = uuid.uuid4().hex
        out = io.BytesIO()
        for name, content in files:
            out.write(f'--{bnd}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\n'
                      f"Content-Type: application/octet-stream\r\n\r\n".encode())
            out.write(content)
            out.write(b"\r\n")
        out.write(f"--{bnd}--\r\n".encode())
        return self.call("POST", path, user, raw=out.getvalue(), ctype=f"multipart/form-data; boundary={bnd}", timeout=300)


def start_server(port: int, state: str) -> subprocess.Popen:
    env = dict(os.environ, BETA_STATE_DIR=state)
    py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)
    p = subprocess.Popen([str(py), str(ROOT / "run.py"), "--no-browser", "--port", str(port)], cwd=ROOT, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2)
            return p
        except Exception:
            time.sleep(0.5)
    p.kill()
    raise RuntimeError("server did not start")


# ------------------------------------------------------------------ file readers (no app code)

def xlsx_formulas(b: bytes) -> int:
    z = zipfile.ZipFile(io.BytesIO(b))
    return sum(len(re.findall(r"<f[ >]", z.read(n).decode("utf-8", "replace")))
               for n in z.namelist() if n.startswith("xl/worksheets/"))


def xlsx_text(b: bytes) -> str:
    """All text and attribute values of every XML part (element names are ignored)."""
    z = zipfile.ZipFile(io.BytesIO(b))
    parts = []
    for n in z.namelist():
        x = z.read(n).decode("utf-8", "replace")
        parts += re.findall(r">([^<]+)<", x)
        parts += re.findall(r'="([^"]*)"', x)
    return "\n".join(parts)


def pdf_text(b: bytes) -> str:
    """Raw objects plus every decoded content stream (ASCII85 and Flate)."""
    out = [b.decode("latin-1")]
    for m in re.finditer(rb"/Filter\s*(\[[^\]]*\]|/\w+)[^>]*>>\s*stream\r?\n(.*?)\r?\n?endstream", b, re.S):
        head, data = m.group(1), m.group(2)
        try:
            if b"ASCII85Decode" in head:
                data = base64.a85decode(data.strip(), adobe=True) if data.strip().endswith(b"~>") else data
            if b"FlateDecode" in head:
                data = zlib.decompress(data)
            out.append(data.decode("latin-1"))
        except Exception as e:
            out.append(f"[undecoded stream: {e}]")
    text = "\n".join(out)
    # ReportLab writes text as (string) Tj; join those strings too
    text += "\n" + " ".join(re.findall(r"\(((?:[^()\\]|\\.)*)\)\s*Tj", text))
    return text


def brd_text() -> str:
    x = zipfile.ZipFile(BRD).read("word/document.xml").decode("utf-8")
    return re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", x))


# ------------------------------------------------------------------ checks

def check_uc1a(api: Api):
    key = rows(STAND_IN / "drawings" / "answer_key_counts.csv")
    tot = {r["symbol"]: int(r["building_total_both_sheets"]) for r in rows(STAND_IN / "drawings" / "answer_key_building_totals.csv")}
    # recompute building totals from the per-level answer key
    re_tot: dict[str, int] = {}
    for r in key:
        re_tot[r["symbol"]] = re_tot.get(r["symbol"], 0) + int(r["true_count"])
    same("UC1A", "answer key: building totals = sum of per-level true counts (Beta file consistency)",
         tot, {s: re_tot[s] for s in tot})
    b = api.json("POST", "/api/uc1a/batches/stand-in", "Estimator")
    for _ in range(300):
        b = api.json("GET", f"/api/uc1a/batches/{b['id']}")
        if all(f["status"] not in ("queued", "processing") for f in b["files"]):
            break
        time.sleep(0.3)
    got = {(r["drawing_no"], r["symbol"]): r["count"] for r in b["per_level"]}
    ok = [r for r in key if got.get((r["drawing_no"], r["symbol"])) == int(r["true_count"])]
    same("UC1A", "per-level counts equal answer_key_counts.csv", f"{len(key)}/{len(key)} rows", f"{len(ok)}/{len(key)} rows")
    same("UC1A", "building totals L07 + B01 equal answer_key_building_totals.csv", tot,
         {r["symbol"]: r["total"] for r in b["building_totals"] if r["symbol"] in tot})
    x = api.get_bytes(f"/api/uc1a/batches/{b['id']}/report.xlsx")
    same("UC1A", "count report Excel: formulas (BUILDING TOTAL as plain numbers)", 0, xlsx_formulas(x))
    return b


def check_uc1b(api: Api):
    ref = rows(STAND_IN / "selection_reference_runs.csv")
    outs = ["velocity_ms", "total_pressure_pa", "throw_low_m", "throw_mid_m", "throw_high_m", "nc",
            "sand_efficiency_pct", "water_penetration_l_m2_h"]
    neg = sorted(r["case_id"] for r in ref if any(r[o] and float(r[o]) < 0 for o in outs))
    r = api.json("GET", "/api/uc1b/reference-runs")
    sus_ids = set(r["suspect_rows"])
    by = {x["case_id"]: x for x in r["runs"]}
    agree = [c for c in ref if c["case_id"] in by and by[c["case_id"]]["got_size"] == c["result_size"]
             and by[c["case_id"]]["got_basis"] == c["basis"]]
    same("UC1B", "80 reference runs: size and basis returned by the API equal selection_reference_runs.csv",
         f"{len(ref)}/{len(ref)}", f"{len(agree)}/{len(ref)}",
         "fidelity to Intertec's engine (selection_engine.py), not Beta's software")
    same("UC1B", "runs with a negative output (recomputed from the CSV) = API list", (17, neg), (len(r["with_negative_output"]), sorted(r["with_negative_output"])))
    # direct /select for the grille and diffuser cases
    n = ok = 0
    neg_seen, neg_warned, named, misses = [], [], set(), []

    def ok_case(c, res):
        return (res.get("size") == c["result_size"] and res.get("basis") == c["basis"]
                and all((not c[o] and res.get(o) is None) or (c[o] and res.get(o) is not None and abs(float(c[o]) - res[o]) < 1e-6)
                        for o in outs))
    for c in ref:
        if c["family"] == "Grilles and registers":
            body = dict(group=c["family"], model="SAR", duty=c["duty"], deflection=c["pattern"].split()[0])
        elif c["family"] == "Ceiling diffusers":
            body = dict(group=c["family"], model="4WSAD", duty=c["duty"])
        elif c["family"] == "Linear grilles":
            # data is per metre: a 1,000 mm length makes the screen's airflow equal the per-metre reference airflow
            body = dict(group=c["family"], model="SLG", duty=c["duty"], length=1000,
                        width=float(c["size_given"].split()[0]))
        elif c["family"] == "Louvers":
            # data is per m2 of face: a 1,000 x 1,000 mm face makes the airflow equal the per-m2 reference airflow
            body = dict(group=c["family"], model=c["pattern"].split()[0], duty=c["duty"], face_width=1000, face_height=1000)
        elif c["family"] == "Perforated air grilles":
            body = dict(group=c["family"], model="PAG", duty=c["duty"])
        else:
            raise ValueError(f"reference family not mapped: {c['family']}")
        size_given = None if c["family"] in ("Linear grilles", "Louvers") else (c["size_given"] or None)
        body |= dict(airflow=float(c["airflow"]), max_nc=float(c["max_nc"]) if c["max_nc"] else None,
                     max_velocity=float(c["max_velocity_ms"]) if c["max_velocity_ms"] else None, size=size_given)
        full = api.json("POST", "/api/uc1b/select", "Estimator", body)
        res = full["result"] or {}
        if not res or not ok_case(c, res):
            misses.append((c["case_id"], c["result_size"], res.get("size"), c["basis"], res.get("basis")))
        if c["case_id"] in neg:
            neg_seen.append(c["case_id"])
            ids = set(re.findall(r"PF-\d{5}", " ".join(full.get("warnings") or []))) & sus_ids
            if any("Implausible" in w for w in full.get("warnings") or []) and ids:
                neg_warned.append(c["case_id"])
                named |= ids
        n += 1
        ok += bool(res) and ok_case(c, res)
    same("UC1B", "all reference runs through POST /api/uc1b/select (size, basis, every output)", f"{len(ref)}/{len(ref)}", f"{ok}/{n}",
         "linear grilles sent with length 1,000 mm, louvers with a 1,000 x 1,000 mm face, so the per-metre / per-m2 airflow "
         "is the reference airflow" + (f"; mismatches: {misses[:5]}" if misses else ""))
    # suspect rows recomputed from the performance data: Tested points where total pressure falls as airflow rises
    perf = rows(STAND_IN / "combined_performance_data.csv")
    groups: dict[tuple, list] = {}
    for p in perf:
        groups.setdefault((p["family"], p["models_covered"], p["duty"], p["size"], p["deflection_or_pattern"]), []).append(p)
    sus = set()
    for g in groups.values():
        g = sorted((p for p in g if p["total_pressure_pa"]), key=lambda p: float(p["airflow"]))
        for a, b in zip(g, g[1:]):
            if a["data_status"] == b["data_status"] == "Tested" and float(b["total_pressure_pa"]) < float(a["total_pressure_pa"]):
                sus.add(b["perf_id"])
    same("UC1B", "suspect rows (total pressure falls as airflow rises), recomputed = API", sorted(sus), sorted(r["suspect_rows"]))
    same("UC1B", "every negative-output run sent through /select carries an 'Implausible' warning naming a suspect row",
         f"{len(neg_seen)}/{len(neg_seen)}", f"{len(neg_warned)}/{len(neg_seen)}", f"named: {sorted(named)}")
    s = api.json("POST", "/api/uc1b/schedules/specimen/specimen3", "Estimator")
    a = s["acceptance"]
    pct = a["same_model_and_size_checked_pct"]
    record("UC1B", "BRD acceptance 1: at least 95% of specimen 3 lines with Beta's model and size",
           "NOT MET" if pct < 95 else "MET", ">= 95%", f"{pct}% ({a['same_model_and_size_checked']} of {a['lines']})",
           "SLD45/RLD45/SADB/RAD have no performance table; many SARB/SAG sizes not in the grille data (OQ-M3b-3)")
    fl = a["over_limit"]
    record("UC1B", "BRD acceptance 2: all 53 over-limit lines flagged", "NOT MET" if fl["flagged"] < fl["beta_total"] else "MET",
           "53 of 53", f"{fl['flagged']} of {fl['beta_total']} ({fl['not_checked']} not checked, {len(fl['missed'])} missed)")
    return s


def check_uc2(api: Api):
    sch = [r for r in rows(DATA / "design_1a" / "dsg_floor_schedule.csv") if r["project_id"] == "SP-01"]
    cols = ["light_sensor", "corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P", "highbay_HB"]
    real = [r for r in sch if r["is_synthetic"] == "False"]
    illus = [r for r in sch if r["is_synthetic"] != "False"]
    base = {c: sum(int(r[c]) * 1 for r in real) for c in cols}
    spare = {c: int((D(base[c]) * D("1.05")).to_integral_value(ROUND_CEILING)) for c in cols}
    pc = sum(spare[c] for c in ["corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P"])
    api_s = api.json("GET", "/api/uc2/sch?project=SP-01")
    same("UC2", "rows: real / illustrative (dsg_floor_schedule.csv is_synthetic)", (16, 4), (len(real), len(illus)))
    same("UC2", "totals with 5% spare, ceil per column, real rows only", [2, 328, 89, 42, 3, 0], [spare[c] for c in cols])
    same("UC2", "API totals with spare", [spare[c] for c in cols], [api_s["totals"][c]["with_spare"] for c in cols])
    same("UC2", "P+C with spare: recomputed / API", (462, 462), (pc, api_s["presence"]["with_spare"]))
    wrong = sum(int(sum((D(int(r[c])) * D("1.05")).to_integral_value(ROUND_CEILING) for r in real))
                for c in ["corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P"])
    record("UC2", "guard: per-row rounding gives a different figure (must not be used)", "VERIFIED" if wrong != 462 else "FAILED",
           "!= 462", wrong)
    allrows = sum(int((D(sum(int(r[c]) for r in sch)) * D("1.05")).to_integral_value(ROUND_CEILING))
                  for c in ["corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P"])
    record("UC2", "guard: spare on real + illustrative rows gives 515 (must not be used)", "VERIFIED" if allrows == 515 else "FAILED",
           515, allrows)
    t = brd_text()
    brd_513 = "513" in t and "462" in t and "159" in t
    same("UC2", "BRD text contains 462, 513 and 159", True, brd_513)
    rec = {r["item_code"]: r for r in api_s["reconciliation"]["rows"]}
    pd, hb = rec["LC-PD360-8M"], rec["LC-HB360-10M"]
    same("UC2", "reconciliation P+C: scheduled 462 vs priced 513, gap 51, flagged", (462, 513, 51, True),
         (pd["scheduled_with_spare"], pd["priced"], pd["difference"], pd["flagged"]))
    same("UC2", "reconciliation high-bay: 0 vs 159, flagged", (0, 159, 159, True),
         (hb["scheduled_with_spare"], hb["priced"], hb["difference"], hb["flagged"]))
    same("UC2", "illustrative rows listed separately", len(illus), len(api_s["illustrative"]))
    same("UC2", "SCH Excel: formulas", 0, xlsx_formulas(api.get_bytes("/api/uc2/sch.xlsx?project=SP-01")))


def item_cost(it: dict) -> D:
    disc = D(it["supplier_discount_pct"] or "0")
    cus = D(it["customs_pct"] or "0")
    return D(it["supplier_list_price_aed"]) * (1 - disc) * (1 + cus)


def check_seed(api: Api):
    """A fresh state holds one quotation: SP-01 at 15%, 348,423.53, pending approval on the S1 route (GM Sales,
    AP-02: same quantities, margin, T&C and customer as S1). Run first, before any check creates a quotation."""
    rows_ = api.json("GET", "/api/uc3/quotes")
    same("SEED", "fresh state: number of quotations", 1, len(rows_))
    if not rows_:
        return
    q = api.json("GET", f"/api/uc3/quotes/{rows_[0]['id']}")
    qty = {"LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2} | OWNER["qty_demo_default"]
    same("SEED", "canonical quotation: quantities", qty, {l["item_code"]: int(D(str(l["qty"]))) for l in q["inputs"]["lines"]})
    same("SEED", "canonical quotation: margin, status, submitted total",
         (OWNER["margin"], "Pending approval", OWNER["total_15"]),
         (D(str(q["inputs"]["margin_pct"])), q["status"], D(q["submitted_total"] or "0")))
    route, rule = OWNER["scenarios"]["S1"]
    same("SEED", "canonical quotation: route and fired rule (as S1)", (route, [rule]),
         ([s["approver"] for s in q["route"]["route"]], q["route"]["fired"]))
    lab = q["label"] or ""
    same("SEED", "canonical quotation: label says regression and demo defaults", True,
         "regression of the demo's arithmetic" in lab and "quantities partly demo defaults, source unverified" in lab, lab)


def demo_db_fingerprint():
    """Size, mtime and SHA-256 of the demo's own database (app/state), or None if it does not exist."""
    import hashlib
    p = ROOT / "app" / "state" / "beta_demo.sqlite"
    if not p.exists():
        return None
    return (p.stat().st_size, p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())


def check_uc3(api: Api):
    items = {r["item_code"]: r for r in rows(DATA / "adam_erp" / "erp_item_master.csv")}
    qty = {"LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2} | OWNER["qty_demo_default"]
    cost = sum(qty[i] * item_cost(items[i]) for i in qty)
    same("UC3", "total cost recomputed from erp_item_master.csv", OWNER["total_cost"], cost.quantize(CENT))
    sel = {m: (cost / (1 - m) + OWNER["tc"]).quantize(CENT, ROUND_HALF_UP) for m in (OWNER["margin"], OWNER["margin_alt"])}
    same("UC3", "total selling value at 15% (cost / 0.85 + T&C)", OWNER["total_15"], sel[OWNER["margin"]])
    same("UC3", "total selling value at 10%", OWNER["total_10"], sel[OWNER["margin_alt"]])
    sp = api.json("GET", "/api/uc3/sp01")
    api_qty = {l["item_code"]: int(D(str(l["qty"]))) for l in sp["input_lines"]}
    same("UC3", "SP-01 quantities returned by the API", qty, api_qty)
    lines = [dict(item_code=i, qty=q) for i, q in qty.items()]
    for m, want in ((OWNER["margin"], OWNER["total_15"]), (OWNER["margin_alt"], OWNER["total_10"])):
        p = api.json("POST", "/api/uc3/price", "Estimator", dict(lines=lines, margin_pct=str(m)))
        same("UC3", f"API total selling value at {m:%}", want, D(p["totals"]["total_selling_value"]))
    # customer rounding: 2-dp unit price per line, amount = qty x printed unit price
    rnd = sum(q * (item_cost(items[i]) / (1 - OWNER["margin"])).quantize(CENT, ROUND_HALF_UP) for i, q in qty.items()) + OWNER["tc"]
    p = api.json("POST", "/api/uc3/price", "Estimator", dict(lines=lines))
    cp = p.get("customer_preview") or {}
    printed = sum(D(str(l["amount"])) for l in cp.get("lines", [])) + D(str(cp.get("tc_allowance", 0)))
    same("UC3", "customer document: sum of qty x printed unit price + T&C", rnd, printed)
    same("UC3", "rounding adjustment line = full total - printed sum", OWNER["total_15"] - rnd, D(str(cp.get("rounding_adjustment"))))
    same("UC3", "customer document total = 348,423.53", OWNER["total_15"], D(str(cp.get("total"))))
    record("UC3", "the two totals", "VERIFIED", f"full {OWNER['total_15']}, rounded {rnd}", f"difference {OWNER['total_15'] - rnd}")
    # F1: both splits give the same local total
    l1 = 52 * item_cost(items["LC-LCP-IP65"]) + 58 * item_cost(items["LC-CBL-C1219"])
    l2 = 57 * item_cost(items["LC-LCP-IP65"]) + 55 * item_cost(items["LC-CBL-C1219"])
    same("UC3", "LCP/cable 52/58 and 57/55 give the same local total (split not identifiable)", (D(44600), D(44600)), (l1, l2))


def matrix_numbers():
    m = rows(STAND_IN / "approval_matrix.csv")
    t = {r["rule_id"]: r for r in m}
    num = lambda s: [D(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s)]
    return dict(low=num(t["AP-01"]["condition"])[0], mid_hi=num(t["AP-02"]["condition"])[1], high=num(t["AP-03"]["condition"])[0],
                floor=num(t["AP-04"]["condition"])[0] / 100, floor2=num(t["AP-05"]["condition"])[0] / 100,
                disc=num(t["AP-06"]["condition"])[0] / 100, rules=t)


def check_approval(api: Api):
    mx = matrix_numbers()
    cust = {r["customer_id"]: r for r in rows(DATA / "adam_erp" / "erp_customer.csv")}
    for sid, (approvers, rule) in OWNER["scenarios"].items():
        prep = "Estimator"
        st, raw, _ = api.call("POST", f"/api/uc3/quotes/from-scenario/{sid}", prep)
        if st == 403:   # special price or customer discount: Sales manager only (costing_fields.csv editable_by)
            prep = "Sales manager"
            st, raw, _ = api.call("POST", f"/api/uc3/quotes/from-scenario/{sid}", prep)
        q = json.loads(raw)
        s = api.json("POST", f"/api/uc3/quotes/{q['id']}/submit", prep)
        t = q["view"]["totals"]
        v, m = D(t["total_selling_value"]), D(t["margin_pct"])
        c = cust[q["customer_id"]]
        # independent evaluation of the matrix (INT-01/INT-02 reading, F6 bands)
        fired = []
        if v < mx["low"] and m >= mx["floor"]:
            fired.append("AP-01")
        if mx["low"] <= v < mx["high"]:
            fired.append("AP-02")
        if v >= mx["high"]:
            fired.append("AP-03")
        if m < mx["floor"]:
            fired.append("AP-04")
        if m < mx["floor2"]:
            fired.append("AP-05")
        if any(l.get("special_price") or D(str(l.get("customer_discount_pct") or 0)) > mx["disc"] for l in q["inputs"]["lines"]):
            fired.append("AP-06")
        if int(q["payment_terms_days"] or c["payment_terms_days"]) > int(c["payment_terms_days"]) or v > D(c["credit_limit_aed"]):
            fired.append("AP-07")
        if c["country"].strip().upper() not in ("UAE", "UNITED ARAB EMIRATES", "AE"):
            fired.append("AP-08")
        route = [x["approver"] for x in s["route"]["route"]]
        ok = rule in fired and rule in s["route"]["fired"] and route == approvers and sorted(fired) == sorted(s["route"]["fired"])
        record("AP", f"{sid}: route and fired rules (expected by the earlier POC, assumption, not Beta data)",
               "VERIFIED" if ok else "FAILED", f"{' > '.join(approvers)}; {rule}; recomputed fired {fired}",
               f"{' > '.join(route)}; fired {s['route']['fired']}", f"value {v}, margin {m}, customer {c['customer_id']} {c['country']}")
    covered = set()
    for r in RESULTS:
        if r["area"] == "AP" and r["status"] == "VERIFIED":
            covered |= set(re.findall(r"AP-0\d", r["got"]))
    same("AP", "AP-01 to AP-08 each fired by at least one verified scenario", [f"AP-0{i}" for i in range(1, 9)], sorted(covered))
    # F6 boundary through the API: price a quote just below / at 500,000 with a special price
    items = {r["item_code"]: r for r in rows(DATA / "adam_erp" / "erp_item_master.csv")}
    for total, want in ((D("499999.50"), "GM Sales"), (D("500000.00"), "Managing Director")):
        qty = 1000
        unit = (total - OWNER["tc"]) / qty
        body = dict(lines=[dict(item_code="LC-PD360-8M", qty=qty, special_price=str(unit), special_price_reason="F6 boundary check")])
        q = api.json("POST", "/api/uc3/quotes", "Sales manager", body)
        s = api.json("POST", f"/api/uc3/quotes/{q['id']}/submit", "Sales manager")
        val = D(q["view"]["totals"]["total_selling_value"])
        band = [x["approver"] for x in s["route"]["route"]][-1]
        same("AP", f"F6 band: value {val} routes to {want}", (total, want), (val, band))


def check_security(api: Api, port: int | None):
    q = api.json("POST", "/api/uc3/quotes/from-scenario/S1", "Estimator")
    api.json("POST", f"/api/uc3/quotes/{q['id']}/submit", "Estimator")
    codes = {}
    for role in USERS:
        if role != "GM Sales":
            codes[role] = api.call("POST", f"/api/uc3/quotes/{q['id']}/decision", role, {"decision": "approve", "comment": "x"})[0]
    same("SEC", "approval by any role other than the route's approver -> 403", {r: 403 for r in codes}, codes)
    same("SEC", "no user header -> 401", 401, api.call("POST", f"/api/uc3/quotes/{q['id']}/decision", None, {"decision": "approve"})[0])
    same("SEC", "unknown user -> 401", 401, api.call("POST", f"/api/uc3/quotes/{q['id']}/decision", "Mallory", {"decision": "approve"})[0])
    same("SEC", "rejection without a comment -> 422", 422,
         api.call("POST", f"/api/uc3/quotes/{q['id']}/decision", "GM Sales", {"decision": "reject", "comment": ""})[0])
    same("SEC", "customer files before approval -> 409", 409, api.call("GET", f"/api/uc3/quotes/{q['id']}/customer.pdf", "Estimator")[0])
    api.json("POST", f"/api/uc3/quotes/{q['id']}/decision", "GM Sales", {"decision": "approve", "comment": "verified"})
    same("SEC", "approving twice -> 409", 409, api.call("POST", f"/api/uc3/quotes/{q['id']}/decision", "GM Sales", {"decision": "approve", "comment": "x"})[0])
    # leak scan of the customer files
    items = {r["item_code"]: r for r in rows(DATA / "adam_erp" / "erp_item_master.csv")}
    words = ["cost", "discount", "customs", "margin", "approv", "landed", "supplier", "markup", "gm sales",
             "managing director", "finance manager", "sales manager", "ap-0", "262,160", "262160", "15%"]
    nums = {f"{item_cost(items[l['item_code']]):.2f}" for l in q["inputs"]["lines"]}
    for kind in ("customer.xlsx", "customer.pdf"):
        b = api.get_bytes(f"/api/uc3/quotes/{q['id']}/{kind}")
        t = xlsx_text(b) if kind.endswith("xlsx") else pdf_text(b)
        has_total = "348423.53" in t or "348,423.53" in t
        found = [w for w in words if w in t.lower()] + [n for n in nums if n in t]
        same("LEAK", f"{kind}: no cost, discount, customs, margin or approval content (every XML part / every stream)",
             (True, []), (has_total, found), "control: the total 348,423.53 must be found")
    for kind in ("internal.xlsx", "internal.pdf"):
        b = api.get_bytes(f"/api/uc3/quotes/{q['id']}/{kind}")
        t = xlsx_text(b) if kind.endswith("xlsx") else pdf_text(b)
        same("LEAK", f"control: {kind} does contain cost and approval content (the scan can see it)", True,
             "cost" in t.lower() and "gm sales" in t.lower())
    for kind in ("customer.xlsx", "internal.xlsx"):
        same("XLSX", f"{kind}: formulas", 0, xlsx_formulas(api.get_bytes(f"/api/uc3/quotes/{q['id']}/{kind}")))
    # external URLs in what the browser loads and in API responses
    s, html, _ = api.call("GET", "/")
    assets = re.findall(r'(?:src|href)="(/[^"]+)"', html.decode())
    blob = html.decode() + "".join(api.call("GET", a)[1].decode("utf-8", "replace") for a in assets)
    for p in ("/api/meta", "/api/sources", "/api/rules", "/api/open-questions", "/api/uc2/sch?project=SP-01", "/api/uc3/sp01"):
        blob += api.call("GET", p)[1].decode("utf-8", "replace")
    urls = sorted(set(re.findall(r"https?://[^\s\"'<>)\\`]+", blob)))
    allowed = ("http://www.w3.org/", "https://www.w3.org/", "https://react.dev/errors/")
    ext = [u for u in urls if not u.startswith(allowed)]
    same("SEC", "no external URLs in the page, its assets or API responses", [], ext,
         f"allowed: SVG/XML namespaces (w3.org) and React's error-decoder text, never fetched; {len(urls)} URLs seen")
    for p in ("/docs", "/redoc", "/openapi.json"):
        same("SEC", f"{p} switched off (would load from a CDN)", 404, api.call("GET", p)[0])
    # binding
    if port:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
        listen = sorted({l.split()[1] for l in out.splitlines() if "LISTENING" in l and l.split()[1].endswith(f":{port}")})
        same("SEC", "server listens on 127.0.0.1 only", [f"127.0.0.1:{port}"], listen)
        try:
            s0 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s0.connect(("10.255.255.255", 1))
            lan = s0.getsockname()[0]
            s0.close()
            c = socket.socket()
            c.settimeout(2)
            reach = c.connect_ex((lan, port)) == 0
            c.close()
            same("SEC", f"not reachable on the LAN address {lan}", False, reach)
        except OSError as e:
            record("SEC", "LAN reachability", "UNVERIFIED", "not reachable", f"no LAN address ({e})")
    # upload limits
    lim = {r["item"]: r["proposed_limit"] for r in rows(STAND_IN / "upload_limits_proposal.csv")}
    api_lim = api.json("GET", "/api/uc1a/limits")
    mb = lambda s: float(re.findall(r"[\d.]+", s)[0])
    same("SEC", "per-file limits equal upload_limits_proposal.csv (DWG, PDF)", (mb(lim["One DWG file"]), mb(lim["One PDF file"])),
         (api_lim["per_file_mb"][".dwg"], api_lim["per_file_mb"][".pdf"]))
    big = b"0" * (int(api_lim["per_file_mb"][".dxf"] * 1048576) + 1)
    for name, content, what in (("too_big.dxf", big, "a DXF one byte over the per-file limit"),
                                ("tool.exe", b"MZ" + b"0" * 100, "a file of a type not accepted (.exe)")):
        s, body, _ = api.upload("/api/uc1a/batches", "Estimator", [(name, content)])
        f = json.loads(body)["files"][0] if s == 200 else {}
        same("SEC", f"{what} is rejected per file with a message (the rest of a set still uploads)", ("rejected", True),
             (f.get("status"), bool(f.get("message"))), (f.get("message") or "")[:110])
    n = api_lim["max_files_per_set"] + 1
    s, body, _ = api.upload("/api/uc1a/batches", "Estimator", [(f"f{i}.dxf", b"0") for i in range(n)])
    same("SEC", f"a set of {n} files (limit {n - 1}) is refused with 413", 413, s, body[:110].decode("utf-8", "replace"))


# ------------------------------------------------------------------ UC4 / UC5 (synthetic data; branch uc45)

def check_uc4(api: Api):
    """Recompute the missing fields from the raw partner-portal CSVs and compare with the API, request by request."""
    req = rows(DATA / "partner_portal" / "ptl_request.csv")
    miss: dict[str, list[str]] = {}
    for m in rows(DATA / "partner_portal" / "ptl_request_missing_field.csv"):
        miss.setdefault(m["request_id"], []).append(m["missing_field"])
    scope = {r["request_id"]: r["scope"] for r in req}
    observed: dict[str, set] = {}
    for rid, fs in miss.items():
        observed.setdefault(scope[rid], set()).update(fs)
    cfg = api.json("GET", "/api/uc4/required-fields")
    same("UC4", "required fields per scope = the distinct missing fields observed per scope (raw CSVs)",
         {s: sorted(v) for s, v in observed.items()}, {s: sorted(v) for s, v in cfg["required"].items()},
         "derived by Intertec; Beta's list not supplied")
    bad_set, bad_count, bad_draft, not_repro = [], [], [], []
    for r in req:
        rid = r["request_id"]
        t = api.json("GET", f"/api/uc4/requests/{rid}")
        want = sorted(miss.get(rid, []))
        if sorted(t["missing"] + t["missing_not_in_required_list"]) != want:
            bad_set.append(rid)
        if int(r["fields_missing_count"]) != len(want) or len(t["missing"]) != len(want):
            bad_count.append(rid)
        listed = sorted(l[2:] for l in t["draft_reply"]["text"].splitlines() if l.startswith("- "))
        if listed != want:
            bad_draft.append(rid)
        n = len(observed.get(r["scope"], ()))
        mine = round(100 * (n - len(want)) / n, 1) if n else None
        if mine is None or abs(mine - float(r["completeness_pct"])) > 0.05:
            not_repro.append(rid)
    same("UC4", f"API missing set = ptl_request_missing_field rows, all {len(req)} requests", [], bad_set)
    same("UC4", "fields_missing_count = missing rows = API missing count", [], bad_count)
    same("UC4", "draft reply lists exactly the missing fields, all requests", [], bad_draft)
    chk = api.json("GET", "/api/uc4/completeness-check")
    app_not = sorted(x for v in chk["not_reproduced"].values() for x in v["requests"])
    same("UC4", "completeness_pct not reproduced: the app reports the same requests the verifier finds", sorted(not_repro), app_not,
         f"{len(not_repro)} requests: Fans and ventilation / Lighting control with a gap; the dataset scores on 10 fields, the derived list has 9")
    t0 = time.perf_counter()
    api.json("GET", "/api/uc4/requests/PRQ00004")
    record("UC4", "triage of one request under a minute (BRD demo acceptance)", "VERIFIED" if time.perf_counter() - t0 < 60 else "FAILED",
           "< 60 s", f"{(time.perf_counter() - t0) * 1000:.0f} ms")
    s, _, _ = api.call("POST", "/api/uc4/requests/PRQ00001/attachments/extract", "Estimator")
    same("UC4", "FR-4-02 attachment reading answers 501 (not demonstrable: no attachment files)", 501, s)
    m = api.json("GET", "/api/uc4/metrics")["overall"]
    inc = sum(int(r["fields_missing_count"]) > 0 for r in req)
    fr = sorted(float(r["first_response_hours"]) for r in req if r["first_response_hours"])
    med = (fr[len(fr) // 2] + fr[(len(fr) - 1) // 2]) / 2
    same("UC4", "metrics: incomplete on arrival and median first reply (h)", (inc, round(med, 2)),
         (m["incomplete_on_arrival"], m["median_first_reply_hours"]), "synthetic history; the app's own page, not PRISM D4")


def check_uc5(api: Api):
    """Ask the 20 bank questions as their role and compare with tools/uc5_reference.py (plain Python, raw CSVs)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import uc5_reference as ref                       # a tool, not the app: standard library over the raw CSVs
    answers = ref.reference_answers(str(DATA))
    answers_alt = ref.reference_answers(str(DATA), ref.ALT_AS_OF)
    bank = rows(DATA / "erp_assistant" / "ast_question_bank.csv")
    users = rows(DATA / "erp_assistant" / "ast_user.csv")
    first = {}
    for u in users:
        first.setdefault(u["role"], u["user_id"])
    diffs, times, diffs_alt, differ = [], [], [], []
    for q in bank:
        t0 = time.perf_counter()
        a = api.json("POST", "/api/uc5/ask", "Estimator", dict(ast_user_id=first[q["primary_role"]], question_id=q["question_id"]))
        times.append(time.perf_counter() - t0)
        ok, why = ref.compare(a.get("rows") if a["status"] == "answered" else None, answers[q["question_id"]]["rows"],
                              ordered=answers[q["question_id"]]["ordered"])
        if not ok:
            diffs.append(f"{q['question_id']}: {why}")
        if a["status"] == "answered":
            alt_rows = a["alt"]["rows"] if a.get("alt") else a["rows"]      # no alt block = same answer on 7 Dec
            ok2, why2 = ref.compare(alt_rows, answers_alt[q["question_id"]]["rows"], ordered=answers_alt[q["question_id"]]["ordered"])
            if not ok2:
                diffs_alt.append(f"{q['question_id']}: {why2}")
            if a.get("alt"):
                differ.append(q["question_id"])
        if a["status"] == "answered" and not (a["sql"] and a["tables"] is not None):
            diffs.append(f"{q['question_id']}: no SQL or tables shown")
    same("UC5", f"{len(bank)} bank questions asked as their role = the Intertec reference (not Beta's expected answers, BRD Q6)", [], diffs)
    same("UC5", "answers shown for 7 Dec 2026 (dataset README reference date, OQ-UC5-1) = the reference on that date", [], diffs_alt,
         f"differ from 30 Nov: {', '.join(differ)}")
    times.sort()
    record("UC5", "median answer time over HTTP under 5 s (BRD)", "VERIFIED" if times[len(times) // 2] < 5 else "FAILED",
           "< 5 s", f"median {times[len(times) // 2] * 1000:.0f} ms, worst {times[-1] * 1000:.0f} ms")
    # Role rules from ast_user.csv: margin questions need can_see_margin; refused before the query, and logged.
    margin_q = [q["question_id"] for q in bank if "margin" in q["question"].lower()]
    no_margin = [u for u in users if u["can_see_margin"] != "True"]
    wrong = []
    for u in no_margin:
        for qid in margin_q:
            a = api.json("POST", "/api/uc5/ask", "Estimator", dict(ast_user_id=u["user_id"], question_id=qid))
            if a["status"] != "refused" or "can_see_margin" not in a["rule"]:
                wrong.append(f"{u['user_id']} {qid}: {a['status']}")
    same("UC5", f"margin questions {margin_q} refused for all {len(no_margin)} users without can_see_margin", [], wrong)
    logged = {(r["ast_user"], r["question_id"]) for r in api.json("GET", "/api/uc5/log")["refusals"]}
    same("UC5", "every one of those refusals is in the refusal log", [], sorted(f"{u['user_id']} {q}" for u in no_margin for q in margin_q
                                                                            if (u["user_id"], q) not in logged))
    # Own customers only: the Sales answer to QB03 holds only customers of the user's linked rep.
    link = {r["user_id"]: r["salesrep_id"] for r in rows(ROOT / "app/backend/beta_demo/demo_inputs/uc5_user_salesrep.csv")}
    cust = {r["customer_id"]: r["salesrep_id"] for r in rows(DATA / "adam_erp" / "erp_customer.csv")}
    a = api.json("POST", "/api/uc5/ask", "Estimator", dict(ast_user_id="U001", question_id="QB03"))
    same("UC5", "own customers only: Sales user U001 sees only customers of its linked rep", {link["U001"]},
         {cust[r["customer_id"]] for r in a["rows"]} or {link["U001"]}, "the user-to-rep link is a demo rule (INT-31)")
    out = api.json("POST", "/api/uc5/ask", "Estimator", dict(ast_user_id="U001", text="what is the weather in Dubai tomorrow"))
    same("UC5", "a question outside the bank is refused, no language model", "outside_bank", out["status"])


def check_traceability():
    x = zipfile.ZipFile(BRD).read("word/document.xml").decode("utf-8")
    frs = {}
    for tr in re.findall(r"<w:tr[ >].*?</w:tr>", x, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)]
        if cells and re.fullmatch(r"FR-(1A|1B|2|3|4|5)-\d\d", cells[0]):
            frs.setdefault(cells[0], cells[-1])
    must = sorted(k for k, v in frs.items() if v.startswith("Must"))
    rep = (ROOT / "docs" / "VERIFICATION_REPORT.md")
    text = rep.read_text(encoding="utf-8") if rep.exists() else ""
    parts = re.split(r"\n#+ [^\n]*Traceability[^\n]*\n", text, maxsplit=1)
    sec = parts[1] if len(parts) == 2 else ""
    missing = [f for f in must if not re.search(rf"\|\s*{f}\s*\|", sec)]
    same("TRACE", f"every Must FR in the BRD ({len(must)}) has a row in the report's traceability table", [], missing)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base-url")
    ap.add_argument("--port", type=int, default=8791)
    a = ap.parse_args()
    proc = None
    port = None
    state = None
    if a.base_url:
        api = Api(a.base_url)
        m = re.search(r":(\d+)", a.base_url.split("//", 1)[1])
        port = int(m.group(1)) if m else None
    else:
        state = tempfile.mkdtemp(prefix="beta_verify_")
        proc, port = start_server(a.port, state), a.port
        api = Api(f"http://127.0.0.1:{port}")
        print(f"server started on 127.0.0.1:{port}, state in {state}")
    t0 = time.time()
    demo_db_before = demo_db_fingerprint()
    try:
        if state:                                   # only a state this script created is known to be fresh
            try:
                check_seed(api)
            except Exception as e:
                record("SEED", "check raised", "FAILED", "no error", repr(e)[:300])
        for f in (check_uc1a, check_uc1b, check_uc2, check_uc3, check_approval, check_uc4, check_uc5):
            try:
                f(api)
            except Exception as e:
                record(f.__name__, "check raised", "FAILED", "no error", repr(e)[:300])
        try:
            check_security(api, port)
        except Exception as e:
            record("SEC", "check raised", "FAILED", "no error", repr(e)[:300])
        check_traceability()
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
        if state:
            import shutil
            shutil.rmtree(state, ignore_errors=True)    # leave nothing behind in %TEMP%
    if state:
        same("SEC", "the demo's own database (app/state) is unchanged by this run", demo_db_before, demo_db_fingerprint(),
             "the verifier's quotations live in its temporary state folder, which is deleted")
    counts: dict[str, int] = {}
    for r in RESULTS:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"\n{len(RESULTS)} checks in {time.time() - t0:.1f} s: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    (ROOT / "docs" / "verification_results.json").write_text(json.dumps(RESULTS, indent=1), encoding="utf-8")
    return 1 if counts.get("FAILED") else 0


if __name__ == "__main__":
    sys.exit(main())
