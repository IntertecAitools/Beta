"""Pre-demo check (Part 1.2). Prints PASS or FAIL per item; exit code 1 if any item fails.

Starts the app (run.py) on 127.0.0.1 with a throwaway state folder (the canonical quotation is seeded there; your
app/state is not touched) and speaks to it only over HTTP, like a browser would. Then:
  - the page and its assets, and the API endpoints the demo uses, answer;
  - the seeded quotation Q-BI-0001 is pending GM Sales at 348,423.53;
  - the labels that must stay visible are in the served UI and in the exports;
  - the server answers on 127.0.0.1 only;
  - the demo steps, clicked in headless Edge, show their expected text and request nothing outside 127.0.0.1
    (node tools/shots_cdp.mjs --demo, into a temporary folder);
  - the independent verifier (tools/verify_independent.py) passes.

Run from the repository root with python -I (scripts\\demo_check.ps1 does it after setup):
    .venv\\Scripts\\python.exe -I tools\\demo_check.py [--port 8799] [--no-browser-steps] [--no-verifier]
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
RESULTS: list[tuple[str, bool, str]] = []

NOT_CERT = "Not Beta-certified: verify against Beta's Selection Software"
UI_LABELS = [
    NOT_CERT,
    "AED (assumed; currency is an open BRD question)",
    "Demo build, not Beta-certified",
    "on stand-in and synthetic data",
    "A working proof on Beta's stand-in and synthetic data",
    "PR0001 in the demo dataset",
    "not PRISM dashboard D3",
    "no real authentication",
    "Simulated portal: nothing is received from or sent to a partner",
    "not demonstrable: no attachment files in the dataset",
    "Approved question bank only: 20 questions",
    "Reference computed by Intertec, not Beta's expected answers (BRD Q6 open).",
]
META_CLASSES = ["beta_certified", "intertec_derived", "stand_in", "synthetic", "illustrative", "demo_default"]


def item(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  -  ' + detail if detail else ''}", flush=True)
    return ok


class Api:
    def __init__(self, base: str):
        self.base = base

    def raw(self, method: str, path: str, user: str = "demo-estimator", body=None, timeout=120):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"X-Demo-User": user, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get("Content-Type", "")

    def json(self, method: str, path: str, user: str = "demo-estimator", body=None):
        st, b, _ = self.raw(method, path, user, body)
        if st != 200:
            raise RuntimeError(f"{method} {path}: HTTP {st} {b[:200]!r}")
        return json.loads(b)


def start_server(port: int, state: str) -> subprocess.Popen:
    env = {**os.environ, "BETA_STATE_DIR": state}
    env.pop("BETA_SEED_DEMO", None)
    return subprocess.Popen([PY, "run.py", "--no-browser", "--port", str(port)], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def wait_up(api: Api, s: float = 90) -> bool:
    t = time.time()
    while time.time() - t < s:
        try:
            if api.raw("GET", "/api/health", timeout=3)[0] == 200:
                return True
        except OSError:
            pass
        time.sleep(0.5)
    return False


def check_listen_address(port: int) -> None:
    others = sorted({a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} - {"127.0.0.1"})
    reached = []
    for ip in others:
        try:
            with socket.create_connection((ip, port), timeout=2):
                reached.append(ip)
        except OSError:
            pass
    item("server listens on 127.0.0.1 only", not reached,
         f"refused on this machine's other addresses {others}" if not reached else f"reachable on {reached}")


def check_pages(api: Api) -> None:
    st, html, _ = api.raw("GET", "/")
    html = html.decode("utf-8", "replace")
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    item("page / serves the web app", st == 200 and '<div id="root">' in html and bool(assets), f"HTTP {st}, {len(assets)} assets")
    ext = re.findall(r'(?:src|href)="((?:https?:)?//[^"]+)"', html)
    item("index.html loads nothing from outside", not ext, ", ".join(ext) or "only /assets/*")
    bundle = ""
    bad = []
    for a in assets:
        s, b, _ = api.raw("GET", a)
        if s != 200:
            bad.append(f"{a} HTTP {s}")
        if a.endswith(".js"):
            bundle += b.decode("utf-8", "replace")
    item("page assets answer", not bad, "; ".join(bad) or f"{len(assets)} of {len(assets)} HTTP 200")
    missing = [l for l in UI_LABELS if l not in bundle and l not in html]
    item("labels present in the served UI", not missing, "missing: " + "; ".join(missing) if missing else f"{len(UI_LABELS)} labels found")


GETS = ["/api/health", "/api/meta", "/api/steps", "/api/features", "/api/users", "/api/projects",
        "/api/uc1a/limits", "/api/uc1a/batches", "/api/uc1b/screens", "/api/uc1b/reference-runs", "/api/uc1b/data-quality",
        "/api/uc1b/schedule-sources", "/api/uc1b/schedules", "/api/uc2/sch", "/api/uc3/sp01", "/api/uc3/settings",
        "/api/uc3/customers", "/api/uc3/items", "/api/uc3/scenarios", "/api/uc3/quotes",
        "/api/uc4/requests", "/api/uc4/required-fields", "/api/uc4/metrics", "/api/uc5/bank", "/api/uc5/history"]


def check_api(api: Api) -> None:
    bad = []
    for p in GETS:
        st = api.raw("GET", p)[0]
        if st != 200:
            bad.append(f"{p} HTTP {st}")
    item("API endpoints the demo reads answer", not bad, "; ".join(bad) or f"{len(GETS)} of {len(GETS)} HTTP 200")
    meta = api.json("GET", "/api/meta")
    miss = [c for c in META_CLASSES if c not in meta.get("cert_classes", {})]
    item("data classes served for labels", not miss, "missing " + ", ".join(miss) if miss else ", ".join(META_CLASSES))


def check_seed_and_flow(api: Api) -> None:
    qs = api.json("GET", "/api/uc3/quotes")
    q = [x for x in qs if x["quote_no"] == "Q-BI-0001"]
    ok = len(qs) == 1 and q and q[0]["status"] == "Pending approval" and q[0]["submitted_total"] == "348423.53"
    item("seeded quotation Q-BI-0001 pending, 348,423.53", bool(ok),
         f"{[(x['quote_no'], x['status'], x['submitted_total']) for x in qs]}")
    if not q:
        return
    d = api.json("GET", f"/api/uc3/quotes/{q[0]['id']}")
    item("route GM Sales by AP-02", d["route"]["approver"] == "GM Sales" and d["route"]["decided_by"] == "AP-02",
         f"{d['route']['approver']} ({d['route']['decided_by']})")

    # UC1A: stand-in set, every per-level row matches the answer key
    b = api.json("POST", "/api/uc1a/batches/stand-in")
    for _ in range(240):
        u = api.json("GET", f"/api/uc1a/batches/{b['id']}")
        if all(f["status"] not in ("queued", "processing") for f in u["files"]):
            break
        time.sleep(0.5)
    rows = [r for r in u["per_level"] if r["answer_key_match"] is not None]
    item("UC1A stand-in set matches the answer key", rows and all(r["answer_key_match"] for r in rows),
         f"{sum(r['answer_key_match'] for r in rows)} of {len(rows)} rows")
    # UC1B: the demo's two picks, no suspect row, disclaimer kept
    for ref, body, size in [("SEL-REF-017", dict(group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=200, max_nc=30), "300x200"),
                            ("SEL-REF-047", dict(group="Ceiling diffusers", model="4WSAD", duty="Supply", airflow=150, max_nc=30), "300x150")]:
        r = api.json("POST", "/api/uc1b/select", body=body)
        res = r.get("result") or {}
        sus = re.findall(r"PF-0036[0-5]", json.dumps(r))
        item(f"UC1B {ref} gives {size}, no suspect row", res.get("size") == size and not sus,
             f"{res.get('size')} {res.get('basis')}" + (f"; suspect {sorted(set(sus))}" if sus else ""))
    t = time.perf_counter()
    s = api.json("POST", "/api/uc1b/schedules/specimen/specimen3?level=5th")
    dt = time.perf_counter() - t
    item("UC1B specimen 3 level 5th in under a minute", len(s["lines"]) == 257 and dt < 60, f"{len(s['lines'])} lines in {dt:.1f} s")
    st, x, _ = api.raw("GET", f"/api/uc1b/schedules/{s['id']}/export.xlsx")
    item("UC1B schedule Excel export keeps the disclaimer", st == 200 and NOT_CERT in xlsx_text(x), f"HTTP {st}")
    # UC2
    sch = api.json("GET", "/api/uc2/sch")
    rec = {r["item_code"]: r for r in sch["reconciliation"]["rows"]}
    p = rec.get("LC-PD360-8M", {})
    item("UC2 SCH 462 scheduled vs 513 priced, flagged", p.get("scheduled_with_spare") == 462 and p.get("priced") == 513 and p.get("flagged"),
         f"{p.get('scheduled_with_spare')} vs {p.get('priced')}")
    # UC3 margin change timing
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in api.json("GET", "/api/uc3/sp01")["lines"]]
    times = []
    for i in range(20):
        t = time.perf_counter()
        api.json("POST", "/api/uc3/price", body=dict(lines=lines, margin_pct=f"{0.10 + i * 0.005:.3f}", tc_allowance="40000", vat_enabled=False))
        times.append(time.perf_counter() - t)
    times.sort()
    item("UC3 margin change recalculates in under 1 s over HTTP", times[-1] < 1,
         f"20 runs: median {times[10] * 1000:.0f} ms, worst {times[-1] * 1000:.0f} ms")
    # approval and exports
    r = api.json("POST", f"/api/uc3/quotes/{q[0]['id']}/decision", user="demo-gm-sales", body=dict(decision="approve", comment="demo check"))
    item("GM Sales approves Q-BI-0001", r.get("status") == "Approved", r.get("status", ""))
    after = [x for x in api.json("GET", "/api/uc3/quotes") if x["id"] == q[0]["id"]][0]
    item("home summary source shows it approved", after["status"] == "Approved" and after["submitted_total"] == "348423.53",
         f"{after['quote_no']} {after['status']} {after['submitted_total']}")
    for kind in ("customer.pdf", "customer.xlsx", "internal.pdf", "internal.xlsx"):
        st, data, ctype = api.raw("GET", f"/api/uc3/quotes/{q[0]['id']}/{kind}")
        text = pdf_text(data) if kind.endswith("pdf") else xlsx_text(data)
        ok = st == 200 and "348,423.53" in text.replace("348423.53", "348,423.53")
        item(f"export {kind} has the total", ok, f"HTTP {st}, {len(data)} bytes")


def xlsx_text(b: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            return " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.endswith(".xml"))
    except zipfile.BadZipFile:
        return ""


def pdf_text(b: bytes) -> str:
    try:
        from pypdf import PdfReader
        return " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)
    except Exception as e:                              # noqa: BLE001
        return f"(unreadable: {e})"


def run_step(name: str, cmd: list[str], pattern: str | None = None, timeout: int = 900) -> None:
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except FileNotFoundError as e:
        item(name, False, f"cannot run: {e}")
        return
    except subprocess.TimeoutExpired:
        item(name, False, f"timed out after {timeout} s")
        return
    out = (p.stdout or "") + (p.stderr or "")
    lines = [l for l in out.splitlines() if l.strip()]
    if pattern:
        lines = [l for l in lines if re.search(pattern, l)]
    for l in lines:
        print(f"        {l}")
    item(name, p.returncode == 0, f"exit {p.returncode} in {time.time() - t:.0f} s")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--no-browser-steps", action="store_true")
    ap.add_argument("--no-verifier", action="store_true")
    a = ap.parse_args()
    print(f"Python {sys.version.split()[0]} at {PY}\n")
    state = tempfile.mkdtemp(prefix="beta_demo_check_")
    api = Api(f"http://127.0.0.1:{a.port}")
    proc = start_server(a.port, state)
    try:
        if item("server starts on 127.0.0.1", wait_up(api), f"http://127.0.0.1:{a.port}, state in a temporary folder"):
            check_listen_address(a.port)
            for f in (check_pages, check_api, check_seed_and_flow):
                try:
                    f(api)
                except Exception as e:                   # noqa: BLE001
                    item(f.__name__, False, repr(e)[:300])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(state, ignore_errors=True)
    if not a.no_browser_steps:
        node = shutil.which("node")
        out = tempfile.mkdtemp(prefix="beta_demo_steps_")
        if node:
            run_step("demo steps clicked in headless Edge; no request outside 127.0.0.1", [node, "tools/shots_cdp.mjs", "--demo", out],
                     pattern=r"^(PASS|FAIL)|Error")
        else:
            item("demo steps clicked in headless Edge", False, "node not found")
        shutil.rmtree(out, ignore_errors=True)
    if not a.no_verifier:
        run_step("independent verifier", [PY, "-I", "tools/verify_independent.py"], pattern=r"checks in|FAILED")
    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} PASS, {len(failed)} FAIL" + (": " + "; ".join(failed) if failed else ""))
    print("DEMO CHECK: " + ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
