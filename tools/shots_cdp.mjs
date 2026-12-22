// Headless screenshots driven over the DevTools protocol (Node 22+, no packages).
// Starts its own server on 127.0.0.1 with a throwaway state folder and a headless Edge with a throwaway profile,
// seeds demo state over the API, shoots every page and the states that show the must-stay-visible labels,
// then stops both and deletes the temporary folders. Never touches the user's browser or profile.
//
//   node tools/shots_cdp.mjs [outDir]        (default docs/screenshots/after)
//   node tools/shots_cdp.mjs --demo [outDir] the demo script's steps in order, into docs/demo (docs/DEMO_SCRIPT.md);
//                                            exits 1 if any step's expected text is missing or the page requests
//                                            any URL outside 127.0.0.1 (every request is recorded over CDP)
import { spawn, execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const ROOT = resolve(import.meta.dirname, "..");
const DEMO = process.argv.includes("--demo");
const ARGS = process.argv.slice(2).filter((a) => a !== "--demo");
const OUT = resolve(ROOT, ARGS[0] ?? (DEMO ? "docs/demo" : "docs/screenshots/after"));
const PORT = 8797;
const BASE = `http://127.0.0.1:${PORT}`;
const EDGE = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const ROUTES = ["overview", "verify-queue", "uc1a", "uc1b-single", "uc1b-schedule", "uc1b-pdf-import", "handoff", "uc2",
  "uc2-floor-rules", "uc2-hvac", "uc3-costing", "uc3-rules", "uc3-ratios", "uc3-approval", "admin-users",
  "admin-integrations", "build-status", "admin-demo-data", "data", "audit", "login"];

// States that show the labels which must stay visible (frontend brief, step 4). `expect` must appear before the shot.
const LABEL_SHOTS = [
  { name: "label-implausible-and-basis", route: "uc1b-single", expect: ["Implausible", "Not Beta-certified: verify against Beta's Selection Software"],
    act: `await clickText("button", "Grilles and registers"); await wait(300);
          setSelect("SAR"); await wait(200); setInput(/airflow/i, "800"); setInput(/\\bNC\\b/i, "25"); await wait(200);
          await clickText("button", "Select", true);` },
  { name: "label-basis-estimated", route: "uc1b-single", expect: ["Estimated", "Not Beta-certified: verify against Beta's Selection Software"],
    act: `await clickText("button", "Grilles and registers"); await wait(300);
          setSelect("SAR"); await wait(200); setInput(/airflow/i, "20"); setInput(/\\bNC\\b/i, "40"); await wait(200);
          await clickText("button", "Select", true);` },
  { name: "label-basis-tested", route: "uc1b-single", expect: ["Tested", "Not Beta-certified: verify against Beta's Selection Software"],
    act: `await clickText("button", "Grilles and registers"); await wait(300);
          setSelect("SAR"); await wait(200); setInput(/airflow/i, "189"); setInput(/\\bNC\\b/i, "25"); await wait(200);
          await clickText("button", "Select", true);` },
  { name: "label-uc1b-schedule-disclaimer", route: "uc1b-schedule", expect: ["Not Beta-certified: verify against Beta's Selection Software"],
    act: `await clickText("button", "lines)");` },
  { name: "label-certification-classes-and-int08", route: "data", expect: ["Beta-certified", "Intertec-derived", "Stand-in", "Synthetic", "INT-08"] },
  { name: "label-demo-default-quantities", route: "uc3-costing", expect: ["Demo default, source unverified"] },
  { name: "label-reconciliation-462-513-0-159", route: "uc2", expect: ["FLAGGED", "513", "159"] },
  { name: "label-approval-route-fired-rules", route: "uc3-approval", user: "demo-estimator", expect: ["All fired rules"] },
  { name: "label-extracted-pdf-ocr-verify", route: "verify-queue", expect: ["Extracted from PDF/OCR: verify"] },
  { name: "state-uc2-drill-side-panel", route: "uc2", expect: ["Drawings and rules"],
    act: `await clickTitle("Drill to rows");` },
];

// The demo script's steps (docs/DEMO_SCRIPT.md), in order, on one state: each acts as the presenter would and
// must show its expected text. The canonical quotation is seeded at start; nothing else is set up over the API.
const NOT_CERT = "Not Beta-certified: verify against Beta's Selection Software";
const DEMO_STEPS = [
  { name: "01-home", route: "overview", expect: ["A working proof on Beta's stand-in and synthetic data", "348,423.53", "Pending approval"] },
  { name: "02-uc1a-stand-in-counted", route: "uc1a", expect: ["SH-EL-LT-L07", "SH-EL-LT-B01", "matches", "Stand-in"],
    act: `await clickText("button", "Use the stand-in set");` },
  { name: "03-uc1b-single-SEL-REF-017", route: "uc1b-single", expect: ["300x200", "Interpolated", NOT_CERT],
    act: `await clickText("button", "Grilles and registers"); await wait(300);
          setSelect("SAR"); await wait(200); setInput(/airflow/i, "200"); setInput(/\\bNC\\b/i, "30"); await wait(200);
          await clickText("button", "Select", true);` },
  { name: "04-uc1b-single-SEL-REF-047", route: "uc1b-single", expect: ["300x150", "Interpolated", NOT_CERT],
    act: `await clickText("button", "Ceiling diffusers"); await wait(300);
          setSelect("4WSAD"); await wait(200); setInput(/airflow/i, "150"); setInput(/\\bNC\\b/i, "30"); await wait(200);
          await clickText("button", "Select", true);` },
  { name: "05-uc1b-schedule-level-5th", route: "uc1b-schedule", expect: ["completed selections, level 5th", "257 lines", "131 of 257", NOT_CERT],
    act: `await wait(500); setSelect("5th"); await wait(200); await clickText("button", "Run level", true);` },
  { name: "06-uc2-sch-462-vs-513", route: "uc2", expect: ["462", "513", "159", "FLAGGED", "ILLUSTRATIVE"] },
  { name: "07-uc2-drill-to-rows", route: "uc2", expect: ["Drawings and rules"], act: `await clickTitle("Drill to rows");` },
  { name: "08-uc3-costing-sp01", route: "uc3-costing", expect: ["348,423.53", "Demo default, source unverified"] },
  { name: "09-uc3-approval-pending-gm-sales", route: "uc3-approval", expect: ["Q-DEMO-0001", "GM Sales", "AP-02", "Pending approval"] },
  { name: "10-uc3-approval-approved", route: "uc3-approval", user: "demo-gm-sales", expect: ["Approved by demo-gm-sales"],
    act: `await wait(500); await clickText("button", "Approve", true);` },
  { name: "11-home-after-approval", route: "overview", expect: ["Q-DEMO-0001 v1 (Approved)", "not PRISM dashboard D3"] },
  { name: "12-data-and-rules", route: "data", expect: ["Beta-certified", "Stand-in", "Synthetic"] },
  // UC4 (branch uc45; synthetic partner-portal data, simulated portal)
  { name: "13-uc4-request-missing-and-draft", route: "uc4-triage",
    expect: ["PRQ00282", "Airflow per outlet", "Acoustic limit (NC/NR)", "Consultant name", "Completeness: 70%", "reproduced.",
      "To prepare the quotation we still need the following:", "Approve and send (simulated)", "Simulated portal: nothing is received from or sent to a partner"],
    act: `await wait(800); await clickText("button", "PRQ00282", true);` },
  { name: "14-uc4-reply-approved", route: "uc4-triage", user: "demo-gm-sales",
    expect: ["Approved. Sending simulated: no email sent.", "Sent (simulated: no email sent)", "demo-gm-sales"],
    act: `await wait(800); await clickText("button", "PRQ00282", true); await wait(800); await clickText("button", "Approve and send (simulated)", true);` },
  { name: "15-uc4-approval-audited", route: "audit", expect: ["uc4_approve_reply", "PRQ00282"] },
  // UC5 (branch uc45; synthetic ERP, approved question bank)
  { name: "16-uc5-answer-tables-and-query", route: "uc5-ask",
    expect: ["QB07: What is total receivables by ageing bucket?", "Tables: erp_invoice", "SELECT bucket", "4 over 90 days",
      "As of 2026-12-07: a different answer.", "Approved question bank only: 20 questions"],
    act: `await wait(800); setSelect("U015"); await wait(200); setSelect("QB07"); await wait(200); await clickText("button", "Ask", true);` },
  { name: "17-uc5-out-of-role-refused", route: "uc5-ask",
    expect: ["Refused before the query ran: can_see_margin is False for role Sales", "U001"],
    act: `await wait(800); setSelect("U001"); await wait(200); setSelect("QB08"); await wait(200); await clickText("button", "Ask", true);` },
  { name: "18-uc5-thumbs-up", route: "uc5-ask", expect: ["QB06: Which invoices are more than 90 days overdue?", "Recorded: up", "Feedback recorded and audited."],
    act: `await wait(800); setSelect("U015"); await wait(200); setSelect("QB06"); await wait(200); await clickText("button", "Ask", true);
          await wait(1200); await clickText("button", "Thumbs up", true);` },
];

// Runs in the page.
const HELPERS = `
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const setNative = (el, v) => {
    const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, v);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  };
  const setSelect = (value) => { const s = [...document.querySelectorAll("select")].find((x) => [...x.options].some((o) => o.value === value)); if (!s) throw new Error("no select with " + value); setNative(s, value); };
  const setInput = (re, v) => { const l = [...document.querySelectorAll("label")].find((x) => re.test(x.textContent) && x.querySelector("input")); if (!l) throw new Error("no input " + re); setNative(l.querySelector("input"), v); };
  const clickText = async (sel, text, exact) => { const b = [...document.querySelectorAll(sel)].find((x) => exact ? x.textContent.trim() === text : x.textContent.includes(text)); if (!b) throw new Error("no " + sel + " " + text); b.click(); };
  const clickTitle = async (t) => { const a = document.querySelector('[title="' + t + '"]'); if (!a) throw new Error("no title " + t); a.click(); };
`;

async function api(path, init = {}, user = "demo-estimator") {
  const r = await fetch(BASE + path, { ...init, headers: { "X-Demo-User": user, "Content-Type": "application/json", ...(init.headers ?? {}) } });
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r.json();
}

class Page {
  constructor(ws) { this.ws = ws; this.id = 0; this.pending = new Map(); this.events = [];
    this.requests = [];
    ws.onmessage = (m) => { const d = JSON.parse(m.data);
      if (d.method === "Network.requestWillBeSent") this.requests.push(d.params.request.url);
      if (d.id && this.pending.has(d.id)) { this.pending.get(d.id)(d); this.pending.delete(d.id); } }; }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      const t = setTimeout(() => rej(new Error(`timeout ${method}`)), 30000);
      this.pending.set(id, (d) => { clearTimeout(t); d.error ? rej(new Error(`${method}: ${d.error.message}`)) : res(d.result); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async eval(expr) {
    const r = await this.send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  }
  async waitText(texts, ms = 20000) {
    const t0 = Date.now();
    while (Date.now() - t0 < ms) {
      const body = await this.eval("document.body ? document.body.innerText : ''");
      const missing = texts.filter((t) => !body.includes(t));
      if (!missing.length) return [];
      await sleep(250);
    }
    const body = await this.eval("document.body.innerText");
    return texts.filter((t) => !body.includes(t));
  }
  async open(route, user) {
    await this.send("Page.navigate", { url: `${BASE}/?shot=1${user ? `&user=${user}` : ""}#${route}` });
    await sleep(400);
    await this.eval(`location.hash = ${JSON.stringify(route)}; 0`);
    await this.waitText(["Demo build, not Beta-certified"]);
    await sleep(1200);   // first requests of the screen
  }
  async shot(file) {
    const m = await this.send("Page.getLayoutMetrics");
    const h = Math.min(Math.ceil(m.cssContentSize.height), 6000);
    await this.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: Math.max(h, 900), deviceScaleFactor: 1, mobile: false });
    await sleep(300);
    const { data } = await this.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(file, Buffer.from(data, "base64"));
    await this.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }
}

function killTree(pid) { try { execFileSync("taskkill", ["/PID", String(pid), "/T", "/F"], { stdio: "ignore" }); } catch { /* gone */ } }

async function main() {
  if (!EDGE) throw new Error("Microsoft Edge not found");
  mkdirSync(OUT, { recursive: true });
  const state = mkdtempSync(join(tmpdir(), "beta_shots_"));
  const profile = mkdtempSync(join(tmpdir(), "edge-headless-"));
  const server = spawn(join(ROOT, ".venv/Scripts/python.exe"), ["run.py", "--no-browser", "--port", String(PORT)],
    { cwd: ROOT, env: { ...process.env, BETA_STATE_DIR: state }, stdio: "ignore", windowsHide: true });
  let edge;
  const report = [];
  try {
    for (let i = 0; i < 80; i++) { try { if ((await fetch(BASE + "/api/health")).ok) break; } catch { /* starting */ } await sleep(500); }

    // The fresh state already holds the canonical SP-01 quotation (seeded at start, pending GM Sales).
    // Seed only the stand-in drawing set on top of it (not in demo mode: there the presenter's click does it).
    if (!DEMO) await api("/api/uc1a/batches/stand-in", { method: "POST" });

    edge = spawn(EDGE, ["--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", `--user-data-dir=${profile}`,
      "--remote-debugging-port=0", "--window-size=1440,900", "about:blank"], { stdio: "ignore", windowsHide: true });
    let port;
    for (let i = 0; i < 60 && !port; i++) { await sleep(250); try { port = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0]; } catch { /* not yet */ } }
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
    await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    const page = new Page(ws);
    await page.send("Page.enable"); await page.send("Runtime.enable"); await page.send("Network.enable");
    await page.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    if (DEMO) {
      let failed = 0;
      for (const s of DEMO_STEPS) {
        await page.open(s.route, s.user ?? "demo-estimator");
        if (s.act) await page.eval(`(async () => { ${HELPERS} ${s.act} })()`);
        const missing = await page.waitText(s.expect);
        const errs = await page.eval(`[...document.querySelectorAll('.error')].map((e) => e.textContent).join(' | ')`);
        await page.shot(join(OUT, `${s.name}.png`));
        failed += missing.length ? 1 : 0;
        report.push(`${missing.length ? "FAIL" : "PASS"} ${s.name.padEnd(36)} ${missing.length ? "MISSING: " + missing.join(", ") : "shows: " + s.expect.join(" / ")}${errs ? "  [on screen: " + errs.slice(0, 200) + "]" : ""}`);
      }
      const external = [...new Set(page.requests.filter((u) => /^(https?|wss?):/i.test(u) && new URL(u).hostname !== "127.0.0.1"))];
      report.push(`${external.length ? "FAIL" : "PASS"} ${"no-external-requests".padEnd(36)} ${page.requests.length} requests, ` +
        (external.length ? "outside 127.0.0.1: " + external.join(", ") : "all to 127.0.0.1 (or data:/blob:)"));
      process.exitCode = failed || external.length ? 1 : 0;
    }
    for (const r of DEMO ? [] : ROUTES) {
      await page.open(r, "demo-estimator");
      const errs = await page.eval(`[...document.querySelectorAll('.error')].map((e) => e.textContent).join(' | ')`);
      await page.shot(join(OUT, `${r}.png`));
      report.push(`${r.padEnd(22)} ${errs ? "ERROR SHOWN: " + errs.slice(0, 160) : "ok"}`);
    }
    for (const s of DEMO ? [] : LABEL_SHOTS) {
      await page.open(s.route, s.user ?? "demo-estimator");
      if (s.act) await page.eval(`(async () => { ${HELPERS} ${s.act} })()`);
      const missing = await page.waitText(s.expect);
      await page.shot(join(OUT, `${s.name}.png`));
      report.push(`${s.name.padEnd(40)} ${missing.length ? "MISSING: " + missing.join(", ") : "visible: " + s.expect.join(" / ")}`);
    }
    ws.close();
  } finally {
    if (edge) killTree(edge.pid);
    killTree(server.pid);
    await sleep(1500);
    rmSync(profile, { recursive: true, force: true });
    rmSync(state, { recursive: true, force: true });
  }
  console.log(report.join("\n"));
}

main().catch((e) => { console.error(e); process.exit(1); });
