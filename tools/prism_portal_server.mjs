// PRISM portal for the demo: serves the existing build of the Intertec IDP portal (Intertec-IDP/frontend/dist, read
// only, nothing written there) on 127.0.0.1:8090 with the forwarding its dev server has:
//   /platform-api -> the portal API (PLATFORM_API_TARGET, default 127.0.0.1:8001), /svc/<id> -> each local container.
// Usage: node tools/prism_portal_server.mjs   (the portal API must already run; see docs/DEMO_SCRIPT_PRESENTER.md)
import http from "node:http";
import https from "node:https";
import { readFileSync, existsSync, statSync, writeFileSync } from "node:fs";
import { join, extname, normalize } from "node:path";

const ROOT = "C:/Users/Admin/Downloads/Intertec-IDP/Intertec-IDP/frontend";
// The Beta copy of the portal (live Lakehouse and Studio) when it is built; the original otherwise.
const BETA_COPY = "C:/Users/Admin/Downloads/beta-industrial-poc-complete/prism-portal/dist";
const DIST = process.env.PRISM_PORTAL_DIST || (existsSync(join(BETA_COPY, "index.html")) ? BETA_COPY : join(ROOT, "dist"));
const API = process.env.PLATFORM_API_TARGET || "http://127.0.0.1:8001";
const reg = readFileSync(join(ROOT, "src/services/registry.ts"), "utf8");
const SVC = {};
for (const m of reg.matchAll(/\{ id: '([^']+)'[^}]*?port: (\d+)[^}]*?scheme: '(https?)', protocol: 'http'/g)) SVC[m[1]] = `${m[3]}://localhost:${m[2]}`;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png",
  ".woff2": "font/woff2", ".woff": "font/woff", ".json": "application/json", ".ico": "image/x-icon", ".map": "application/json" };

function forward(req, res, target, path) {
  const u = new URL(path || "/", target);
  const lib = u.protocol === "https:" ? https : http;
  const headers = { ...req.headers, host: u.host };
  const p = lib.request({ protocol: u.protocol, hostname: u.hostname === "localhost" && u.protocol === "http:" ? "127.0.0.1" : u.hostname,
    port: u.port, path: u.pathname + u.search, method: req.method, headers, rejectUnauthorized: false, servername: u.hostname }, (r) => {
    res.writeHead(r.statusCode || 502, r.headers); r.pipe(res);
  });
  p.on("error", (e) => { if (!res.headersSent) res.writeHead(502, { "content-type": "text/plain" }); res.end(String(e.message)); });
  req.pipe(p);
}

// Beta's Lakehouse and Studio queries: run here on Trino, kept (also on disk) and refreshed every 8 minutes, so the
// pages open at once. Only single read-only SELECT or SHOW statements are accepted.
const TRINO = process.env.BETA_TRINO_URL || "http://127.0.0.1:8085";
const CACHE_FILE = join(BETA_COPY, "..", ".sql-cache.json");
const CACHE = new Map(existsSync(CACHE_FILE) ? Object.entries(JSON.parse(readFileSync(CACHE_FILE, "utf8"))) : []);
const saveCache = () => { try { writeFileSync(CACHE_FILE, JSON.stringify(Object.fromEntries(CACHE))); } catch {} };
let running = 0; const queue = [];
async function trino(sql) {
  if (running >= 2) await new Promise((r) => queue.push(r));
  running++;
  try {
    let d = await (await fetch(TRINO + "/v1/statement", { method: "POST", body: sql, headers: { "X-Trino-User": "beta-portal" } })).json();
    let columns = [], data = [];
    for (;;) {
      if (d.error) throw new Error(d.error.message);
      if (!columns.length && d.columns) columns = d.columns.map((c) => c.name);
      if (d.data) data.push(...d.data);
      if (!d.nextUri) break;
      d = await (await fetch(d.nextUri)).json();
    }
    const rows = data.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i] ?? null])));
    CACHE.set(sql, { at: Date.now(), rows }); saveCache();
    return rows;
  } finally { running--; queue.shift()?.(); }
}
const pending = new Map();
const fresh = (sql) => pending.get(sql) || (pending.set(sql, trino(sql).finally(() => pending.delete(sql))), pending.get(sql));
setInterval(async () => { for (const sql of CACHE.keys()) await fresh(sql).catch(() => {}); }, 8 * 60_000);
function betaSql(req, res) {
  let body = "";
  req.on("data", (c) => (body += c));
  req.on("end", async () => {
    const sql = body.trim();
    const send = (code, obj) => { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(obj)); };
    if (!/^(select|show|with)\b/i.test(sql) || sql.includes(";")) return send(400, { error: "Only one SELECT or SHOW statement." });
    const hit = CACHE.get(sql);
    if (hit) { if (Date.now() - hit.at > 8 * 60_000) fresh(sql).catch(() => {}); return send(200, { rows: hit.rows, at: hit.at }); }
    try { send(200, { rows: await fresh(sql), at: Date.now() }); } catch (e) { send(502, { error: String(e.message || e) }); }
  });
}

http.createServer((req, res) => {
  if (req.method === "POST" && req.url === "/beta-sql") return betaSql(req, res);
  const url = req.url || "/";
  if (url.startsWith("/platform-api")) return forward(req, res, API, url.replace(/^\/platform-api/, "") || "/");
  const m = url.match(/^\/svc\/([^/?]+)(.*)$/);
  if (m && SVC[m[1]]) return forward(req, res, SVC[m[1]], m[2] || "/");
  if (url.startsWith("/api/v1")) return forward(req, res, "http://127.0.0.1:9080", url);
  let f = normalize(join(DIST, decodeURIComponent(url.split("?")[0])));
  if (!f.startsWith(normalize(DIST)) || !existsSync(f) || statSync(f).isDirectory()) f = join(DIST, "index.html");
  let body;
  try { body = readFileSync(f); } catch { res.writeHead(503, { "retry-after": "2" }); return res.end("The portal is being rebuilt; reload in a moment."); }
  res.writeHead(200, { "content-type": TYPES[extname(f)] || "application/octet-stream" });
  res.end(body);
}).listen(8090, "127.0.0.1", () => console.log("PRISM portal on http://127.0.0.1:8090 from", DIST, "->", API, Object.keys(SVC).length, "services"));
