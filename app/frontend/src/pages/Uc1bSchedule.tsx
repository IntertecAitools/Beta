import { useEffect, useMemo, useState } from "react";
import { api, ApiError, download } from "../api";
import { Badge } from "../components/Badge";
import { Disclaimer } from "../components/Disclaimer";
import { userLabel } from "../userLabel";

type Flag = { code: string; severity: "info" | "warn" | "error"; text: string };
type Point = { perf_id: string; airflow: number; data_status: string; source: string };
type Check = {
  size: string | null; data_row: string | null; meets_limits: boolean; basis: string | null; nc: number | null;
  velocity_ms: number | null; total_pressure_pa: number | null; data_class: string | null; points_used: Point[];
  calculated?: { airflow_per_m: number; basis: string; width_row: string }; how?: string;
};
type Line = {
  id: string; seq: number; ref: string | null; level: string | null; location: string | null; consultant_type: string | null;
  specified_size: string | null; qty: number | null; airflow_lps: number | null; acoustic_limit: string | null;
  beta_model: string | null; mapping: string; max_nc: number | null; limit_source: string | null; status: string;
  status_text: string; check: Check | null; proposal: Check | null; final_size: string | null; final_size_verified: boolean;
  flags: Flag[]; checked_model?: string;
  corrected: { by: string; role: string; at: string; note: string | null; fields: Record<string, unknown>; original: Record<string, unknown> } | null;
  beta?: { beta_model: string; final_size: string; nc: number | null; velocity_ms: number | null; pressure_drop_pa: number | null; meets_limit: boolean | null; proposed_size: string | null };
};
type ByModel = { model: string; lines: number; checked: number; verdict_agree: number; velocity_within_0_05: number; nc_within_1: number; not_checked?: Record<string, number> };
type Acceptance = {
  lines: number; limit_rule: { lines_with_verdict: number; agree: number; text: string }; model: { same: number; note: string };
  same_model_and_size_checked: number; same_model_and_size_checked_pct: number; same_model_and_size_any: number;
  same_model_and_size_any_pct: number; any_note: string; checked_lines: number;
  verdict: { checked: number; agree: number; disagreements: Record<string, unknown>[] };
  over_limit: { beta_total: number; flagged: number; not_checked: number; missed: Record<string, unknown>[] };
  by_model: ByModel[]; compute_seconds: number; brd: string;
};
type Mapping = { field: string; column: number; heading: string; synonym: string; how: string };
type Schedule = {
  id: string; name: string; source: string; created_at: string; created_by: string;
  columns: { sheets: { sheet: string; header_row: number | null; mapping: Mapping[]; unrecognised: string[]; missing: string[]; used: boolean; note?: string }[] } | null;
  settings: { default_max_nc: number | null; max_velocity: number | null; max_pressure: number | null; type_overrides: Record<string, string> };
  lines: Line[]; summary: { lines: number; by_status: Record<string, number>; by_flag: Record<string, number>; corrected: number };
  acceptance: Acceptance | null; compute_seconds: number;
};
type Sources = {
  specimens: { id: string; title: string; lines: number; note: string; location: string; levels?: Record<string, number> }[];
  formats: { format: string; status: string; message: string }[];
  model_coverage: { beta_model: string; family: string | null; pattern: string | null; size_rule: string; status: string; note: string }[];
};
type ListItem = { id: string; name: string; source: string; created_at: string; created_by: string; lines: number };

const STATUS_LABEL: Record<string, string> = {
  passes: "Passes", underperforming: "Underperforming", no_size_passes: "No size passes", not_checked: "Not checked", error: "Schedule error",
};
const PAGE = 100;
const fmt = (v: number | null | undefined) => (v === null || v === undefined ? "" : String(v));

export function Uc1bSchedule() {
  const [src, setSrc] = useState<Sources | null>(null);
  const [list, setList] = useState<ListItem[]>([]);
  const [s, setS] = useState<Schedule | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [level, setLevel] = useState("");
  const [fStatus, setFStatus] = useState("");
  const [fFlag, setFFlag] = useState("");
  const [page, setPage] = useState(0);
  const [sel, setSel] = useState<string | null>(null);
  const [settings, setSettings] = useState({ nc: "", v: "", p: "" });
  const [ovr, setOvr] = useState<Record<string, string>>({});

  const refreshList = () => api<ListItem[]>("/api/uc1b/schedules").then(setList).catch(() => undefined);
  useEffect(() => {
    api<Sources>("/api/uc1b/schedule-sources").then(setSrc).catch((e) => setErr(e.message));
    refreshList();
  }, []);

  const show = (d: Schedule) => {
    setS(d); setPage(0); setSel(null); setErr("");
    setSettings({ nc: fmt(d.settings.default_max_nc), v: fmt(d.settings.max_velocity), p: fmt(d.settings.max_pressure) });
    setOvr({ ...d.settings.type_overrides });
  };
  const run = async (label: string, f: () => Promise<Schedule>) => {
    setBusy(label); setErr("");
    try { show(await f()); refreshList(); } catch (e) {
      const ae = e as ApiError; setErr(ae.message);
    } finally { setBusy(""); }
  };

  const loadSpecimen = (id: string, lvl?: string) =>
    run(`Loading ${id}…`, () => api<Schedule>(`/api/uc1b/schedules/specimen/${id}${lvl ? `?level=${encodeURIComponent(lvl)}` : ""}`, { method: "POST" }));
  const upload = (f: File) => {
    const fd = new FormData(); fd.append("file", f);
    run(`Reading ${f.name}…`, () => api<Schedule>("/api/uc1b/schedules", { method: "POST", body: fd }));
  };
  const open = (id: string) => run("Opening…", () => api<Schedule>(`/api/uc1b/schedules/${id}`));
  const num = (x: string) => (x.trim() === "" ? null : Number(x));
  const saveSettings = () => s && run("Re-checking every line…", () => api<Schedule>(`/api/uc1b/schedules/${s.id}/settings`, {
    method: "PUT", body: JSON.stringify({ default_max_nc: num(settings.nc), max_velocity: num(settings.v), max_pressure: num(settings.p), type_overrides: ovr }),
  }));

  const lines = useMemo(() => (s?.lines ?? []).filter((l) =>
    (!fStatus || l.status === fStatus) && (!fFlag || l.flags.some((f) => f.code === fFlag))), [s, fStatus, fFlag]);
  const unmapped = useMemo(() => {
    const m = new Map<string, number>();
    (s?.lines ?? []).forEach((l) => {
      if (l.consultant_type && (l.mapping === "none" || l.mapping === "override (type)")) m.set(l.consultant_type, (m.get(l.consultant_type) ?? 0) + 1);
    });
    return Array.from(m.entries());
  }, [s]);
  const models = useMemo(() => Array.from(new Set((src?.model_coverage ?? []).map((m) => m.beta_model))).sort(), [src]);
  const selLine = s?.lines.find((l) => l.id === sel) ?? null;
  const pdfFmt = src?.formats.find((f) => f.format === "pdf");
  const spec3 = src?.specimens.find((x) => x.id === "specimen3");

  return (
    <div>
      <h1>UC1B: Air outlet selection, schedule mode</h1>
      <p className="lead">
        A consultant schedule is read from Excel, each outlet type is mapped to a Beta model (<code>sel_model_map</code>, with
        overrides), each line is checked at its specified size against its NC limit, and a failing line gets the smallest size that
        passes. Every number comes from the reference engine and Beta's performance data; nothing is typed in.
      </p>
      {err && <div className="error">{err}</div>}
      {busy && <div className="notice">{busy}</div>}

      <div className="cols">
        <div className="panel">
          <h3>Upload a consultant schedule</h3>
          <input type="file" accept=".xlsx,.xlsm,.pdf" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
          {src?.formats.map((f) => (
            <div key={f.format} className={f.status === "deferred" ? "notice" : "small"}>
              <b>{f.format.toUpperCase()}</b>: {f.status === "deferred" ? <><b>deferred.</b> {f.message}</> : f.message}
            </div>
          ))}
        </div>
        <div className="panel">
          <h3>Or use Beta's specimens</h3>
          {src?.specimens.map((x) => (
            <div key={x.id} style={{ marginBottom: 8 }}>
              <button onClick={() => loadSpecimen(x.id)} disabled={!!busy}>{x.title} ({x.lines} lines)</button> <Badge cls="beta_data" />
              <div className="small">{x.note} <code>{x.location}</code></div>
            </div>
          ))}
          {spec3?.levels && (
            <div className="small">
              One level of specimen 3:{" "}
              <select value={level} onChange={(e) => setLevel(e.target.value)}>
                <option value="">pick a level</option>
                {Object.entries(spec3.levels).map(([k, v]) => <option key={k} value={k}>{k} ({v})</option>)}
              </select>{" "}
              <button disabled={!level || !!busy} onClick={() => loadSpecimen("specimen3", level)}>Run level</button>
            </div>
          )}
        </div>
        {list.length > 0 && (
          <div className="panel">
            <h3>Earlier schedules</h3>
            {list.slice(0, 6).map((x) => (
              <div key={x.id} className="small">
                <a href="#uc1b-schedule" onClick={(e) => { e.preventDefault(); open(x.id); }}>{x.name}</a> · {x.lines} lines · {userLabel(x.created_by)} · {x.created_at}
              </div>
            ))}
          </div>
        )}
      </div>

      {pdfFmt && !s && <p className="small">PDF schedules: {pdfFmt.message}</p>}

      {s && (
        <>
          <h2>{s.name}</h2>
          <Disclaimer />
          <p className="small">
            {s.summary.lines} lines · checked in {s.compute_seconds} s · created by {userLabel(s.created_by)} · {s.summary.corrected} corrected{" "}
            <button onClick={() => download(`/api/uc1b/schedules/${s.id}/export.xlsx`, `outlet_selection_${s.id}.xlsx`).catch((e) => setErr(e.message))}>Export Excel</button>
            <button onClick={() => download(`/api/uc1b/schedules/${s.id}/export.pdf`, `outlet_selection_${s.id}.pdf`).catch((e) => setErr(e.message))}>Export PDF</button>
          </p>

          {s.columns && (
            <div className="panel">
              <h3>Columns recognised (FR-1B-07)</h3>
              {s.columns.sheets.map((sh) => (
                <div key={sh.sheet} className="small">
                  <b>{sh.sheet}</b>{sh.header_row ? `, heading row ${sh.header_row}: ` : `: ${sh.note}`}
                  {sh.mapping.map((m) => <span key={m.field} className="status" title={`matched '${m.synonym}' (${m.how})`}>{m.heading} → {m.field}</span>)}{" "}
                  {sh.unrecognised.length > 0 && <>Ignored: {sh.unrecognised.join(", ")}.</>}
                  {sh.missing.length > 0 && <span className="bad"> Missing: {sh.missing.join(", ")}.</span>}
                </div>
              ))}
            </div>
          )}

          <div className="cols">
            <div className="panel">
              <h3>Project limits</h3>
              <p className="small">A line's own NR band wins (upper value, INT-09). The project NC limit applies to lines without one.</p>
              <div className="form-grid">
                <label>Project max NC<input value={settings.nc} onChange={(e) => setSettings({ ...settings, nc: e.target.value })} /></label>
                <label>Max velocity (m/s)<input value={settings.v} onChange={(e) => setSettings({ ...settings, v: e.target.value })} /></label>
                <label>Max total pressure (Pa)<input value={settings.p} onChange={(e) => setSettings({ ...settings, p: e.target.value })} /></label>
              </div>
              <button onClick={saveSettings} disabled={!!busy}>Apply and re-check</button>
            </div>
            {unmapped.length > 0 && (
              <div className="panel">
                <h3>Outlet types not in sel_model_map (FR-1B-08)</h3>
                <table className="grid">
                  <thead><tr><th>Consultant type</th><th className="num">Lines</th><th>Beta model (override)</th></tr></thead>
                  <tbody>
                    {unmapped.map(([t, n]) => (
                      <tr key={t}>
                        <td>{t}</td><td className="num">{n}</td>
                        <td>
                          <select value={ovr[t.trim().toUpperCase().replace(/\s+/g, " ")] ?? ""}
                            onChange={(e) => setOvr({ ...ovr, [t.trim().toUpperCase().replace(/\s+/g, " ")]: e.target.value })}>
                            <option value="">(not mapped)</option>
                            {models.map((m) => <option key={m} value={m}>{m}</option>)}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <button onClick={saveSettings} disabled={!!busy}>Apply overrides and re-check</button>
              </div>
            )}
          </div>

          {s.acceptance && <AcceptancePanel a={s.acceptance} />}

          <div className="tabs">
            <button className={!fStatus ? "tab active" : "tab"} onClick={() => { setFStatus(""); setPage(0); }}>All ({s.summary.lines})</button>
            {Object.entries(s.summary.by_status).map(([k, v]) => (
              <button key={k} className={fStatus === k ? "tab active" : "tab"} onClick={() => { setFStatus(k); setPage(0); }}>{STATUS_LABEL[k]} ({v})</button>
            ))}
            <span className="sep">flag</span>
            <select value={fFlag} onChange={(e) => { setFFlag(e.target.value); setPage(0); }}>
              <option value="">any</option>
              {Object.entries(s.summary.by_flag).map(([k, v]) => <option key={k} value={k}>{k} ({v})</option>)}
            </select>
          </div>

          <div style={{ overflowX: "auto" }}>
          <table className="grid">
            <thead>
              <tr>
                <th>#</th><th>Level</th><th>Location</th><th>Type</th><th>Beta model</th><th className="num">Qty</th>
                <th className="num">L/s</th><th>Specified</th><th className="num">Max NC</th><th>At specified size</th><th>Status</th><th>Final size</th><th>Flags</th>
                {s.acceptance && <th>Beta (specimen)</th>}
              </tr>
            </thead>
            <tbody>
              {lines.slice(page * PAGE, (page + 1) * PAGE).map((l) => (
                <tr key={l.id} className={l.flags.some((f) => f.severity === "error") ? "warnrow" : ""} onClick={() => setSel(l.id)} style={{ cursor: "pointer" }}>
                  <td>{l.seq}</td><td>{l.level}</td><td className="small">{l.location}</td><td>{l.consultant_type}</td>
                  <td>{l.beta_model ?? <span className="bad">unmapped</span>}{l.mapping.startsWith("override") && <span className="small"> ({l.mapping})</span>}</td>
                  <td className="num">{fmt(l.qty)}</td><td className="num">{fmt(l.airflow_lps)}</td><td>{l.specified_size}</td>
                  <td className="num">{fmt(l.max_nc)}{l.limit_source === "project" && <span className="small"> (project)</span>}</td>
                  <td className="small">{l.check && <>NC {fmt(l.check.nc)} · {fmt(l.check.velocity_ms)} m/s · {fmt(l.check.total_pressure_pa)} Pa{" "}
                    {l.check.data_class && <Badge cls={l.check.data_class} title={l.check.basis ?? ""} />}</>}</td>
                  <td>
                    {l.status === "passes" && !l.final_size_verified
                      ? <span className="status st-error" title={l.status_text}>Passes, review</span>
                      : <span className={`status st-${l.status}`}>{STATUS_LABEL[l.status]}</span>}
                  </td>
                  <td>{l.final_size}{!l.final_size_verified && <span className="small"> (unverified)</span>}</td>
                  <td className="small">{Array.from(new Set(l.flags.map((f) => f.code))).map((c) => {
                    const f = l.flags.find((x) => x.code === c)!;
                    return <span key={c} className={`flag flag-${f.severity}`} title={f.text}>{c}</span>;
                  })}{l.corrected && <span className="flag flag-info" title={l.corrected.note ?? ""}>CORRECTED</span>}</td>
                  {s.acceptance && <td className="small">{l.beta?.beta_model} {l.beta?.final_size} NC {fmt(l.beta?.nc)} {l.beta?.meets_limit === false ? "over" : ""}</td>}
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          <p className="small">
            Showing {Math.min(lines.length, page * PAGE + 1)}–{Math.min(lines.length, (page + 1) * PAGE)} of {lines.length}.{" "}
            <button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
            <button disabled={(page + 1) * PAGE >= lines.length} onClick={() => setPage(page + 1)}>Next</button>
            {" "}Click a line to see its detail and correct it.
          </p>

          {selLine && <LineDetail key={selLine.id + JSON.stringify(selLine.corrected)} l={selLine} models={models} busy={!!busy}
            onSave={(body) => run("Re-checking the line…", () => api<Schedule>(`/api/uc1b/schedules/${s.id}/lines/${selLine.id}`, { method: "PUT", body: JSON.stringify(body) }))}
            onClose={() => setSel(null)} />}
        </>
      )}
    </div>
  );
}

function AcceptancePanel({ a }: { a: Acceptance }) {
  const o = a.over_limit;
  return (
    <div className="panel">
      <h3>BRD demo acceptance, measured on specimen 3</h3>
      <p className="small">{a.brd}</p>
      <table className="grid">
        <tbody>
          <tr>
            <td>Same model and size, on lines we could check</td>
            <td className={a.same_model_and_size_checked_pct >= 95 ? "ok-text" : "bad"}>
              <b>{a.same_model_and_size_checked} of {a.lines} ({a.same_model_and_size_checked_pct}%)</b> {a.same_model_and_size_checked_pct >= 95 ? "meets 95%" : "below 95%: not met"}
            </td>
          </tr>
          <tr>
            <td>Same model and size, counting unchecked lines kept as specified</td>
            <td>{a.same_model_and_size_any} of {a.lines} ({a.same_model_and_size_any_pct}%) <span className="small">{a.any_note} Not evidence.</span></td>
          </tr>
          <tr><td>Same model</td><td>{a.model.same} of {a.lines} <span className="small">{a.model.note}</span></td></tr>
          <tr><td>Pass/fail verdict on checked lines</td><td><b>{a.verdict.agree} of {a.verdict.checked}</b> agree with Beta's{a.verdict.disagreements.length > 0 && <span className="bad">; {a.verdict.disagreements.length} disagree</span>}</td></tr>
          <tr>
            <td>Lines Beta found over the limit</td>
            <td className={o.flagged === o.beta_total ? "ok-text" : "bad"}>
              <b>{o.flagged} of {o.beta_total} flagged</b>; {o.not_checked} not checked (no performance table); {o.missed.length} missed
              {o.flagged !== o.beta_total && " · not met"}
            </td>
          </tr>
          <tr><td>Beta's limit rule</td><td>{a.limit_rule.text}: {a.limit_rule.agree} of {a.limit_rule.lines_with_verdict} lines</td></tr>
          <tr><td>Time</td><td>{a.compute_seconds} s for the whole schedule (BRD: one level under a minute)</td></tr>
        </tbody>
      </table>
      <h4>By Beta model</h4>
      <table className="grid">
        <thead><tr><th>Model</th><th className="num">Lines</th><th className="num">Checked</th><th className="num">Verdict agrees</th><th className="num">Velocity within 0.05 m/s</th><th className="num">NC within 1</th><th>Why not checked</th></tr></thead>
        <tbody>
          {a.by_model.map((m) => (
            <tr key={m.model}>
              <td>{m.model}</td><td className="num">{m.lines}</td><td className="num">{m.checked}</td><td className="num">{m.verdict_agree}</td>
              <td className="num">{m.velocity_within_0_05}</td><td className="num">{m.nc_within_1}</td>
              <td className="small">{Object.entries(m.not_checked ?? {}).slice(0, 3).map(([k, v]) => <div key={k}>{v} × {k}</div>)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function LineDetail({ l, models, busy, onSave, onClose }: {
  l: Line; models: string[]; busy: boolean; onSave: (b: Record<string, unknown>) => void; onClose: () => void;
}) {
  const [f, setF] = useState({ beta_model: "", specified_size: l.specified_size ?? "", airflow_lps: fmt(l.airflow_lps), qty: fmt(l.qty), max_nc: fmt(l.max_nc), note: "" });
  const save = () => {
    const b: Record<string, unknown> = {};
    if (f.beta_model) b.beta_model = f.beta_model;
    if (f.specified_size !== (l.specified_size ?? "")) b.specified_size = f.specified_size;
    if (f.airflow_lps !== fmt(l.airflow_lps)) b.airflow_lps = Number(f.airflow_lps);
    if (f.qty !== fmt(l.qty)) b.qty = Number(f.qty);
    if (f.max_nc !== fmt(l.max_nc)) b.max_nc = Number(f.max_nc);
    if (f.note) b.note = f.note;
    onSave(b);
  };
  const vals = (c: Check | null, title: string) => c && (
    <div>
      <b>{title}: {c.size ?? "none"}</b>{c.data_row && c.data_row !== c.size && <span className="small"> (data row {c.data_row})</span>}
      {c.calculated && <div className="small">Airflow per metre {c.calculated.airflow_per_m} L/s/m = {c.calculated.basis} <span className="status">Calculated</span></div>}
      <div>NC {fmt(c.nc)} · velocity {fmt(c.velocity_ms)} m/s · total pressure {fmt(c.total_pressure_pa)} Pa {c.data_class && <Badge cls={c.data_class} />}</div>
      <div className="small">Basis: {c.basis}{c.how && ` · ${c.how}`}</div>
      {c.points_used?.length > 0 && <div className="small">Rows used: {c.points_used.map((p) => `${p.perf_id} (${p.airflow}, ${p.data_status})`).join(", ")}</div>}
    </div>
  );
  return (
    <div className="panel">
      <h3>Line {l.seq} {l.ref && <span className="small">({l.ref})</span>} <button onClick={onClose}>Close</button></h3>
      <p>{l.location} · {l.consultant_type} → {l.beta_model ?? "unmapped"} ({l.mapping}) · {l.qty ?? "?"} × {l.airflow_lps} L/s · {l.specified_size} · max NC {fmt(l.max_nc)}</p>
      <p><span className={`status st-${l.status}`}>{l.status_text}</span> Final size: <b>{l.final_size}</b>{!l.final_size_verified && " (unverified)"}</p>
      {l.flags.map((x, i) => <div key={i} className={x.severity === "error" ? "error" : x.severity === "warn" ? "notice" : "small"}><b>{x.code}</b>: {x.text}</div>)}
      <div className="cols">
        {vals(l.check, "At the specified size")}
        {vals(l.proposal, "Proposal")}
        {l.beta && (
          <div>
            <b>Beta's own selection (specimen 3)</b> <Badge cls="beta_data" />
            <div>{l.beta.beta_model} · final size {l.beta.final_size} · NC {fmt(l.beta.nc)} · velocity {fmt(l.beta.velocity_ms)} m/s · {fmt(l.beta.pressure_drop_pa)} Pa</div>
            <div className="small">Meets limit: {l.beta.meets_limit === null ? "no verdict" : l.beta.meets_limit ? "yes" : "no"}{l.beta.proposed_size && ` · Beta proposed ${l.beta.proposed_size}`}</div>
          </div>
        )}
      </div>
      {l.corrected && (
        <div className="notice">Corrected by {userLabel(l.corrected.by)} ({l.corrected.role}) at {l.corrected.at}{l.corrected.note && `: "${l.corrected.note}"`}.
          Was: {Object.entries(l.corrected.original).map(([k, v]) => `${k} ${String(v)}`).join(", ")}.</div>
      )}
      <h4>Correct this line (FR-1B-11)</h4>
      <div className="form-grid">
        <label>Beta model
          <select value={f.beta_model} onChange={(e) => setF({ ...f, beta_model: e.target.value })}>
            <option value="">(keep {l.beta_model ?? "unmapped"})</option>
            {models.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <label>Specified size<input value={f.specified_size} onChange={(e) => setF({ ...f, specified_size: e.target.value })} /></label>
        <label>Airflow (L/s)<input value={f.airflow_lps} onChange={(e) => setF({ ...f, airflow_lps: e.target.value })} /></label>
        <label>Qty<input value={f.qty} onChange={(e) => setF({ ...f, qty: e.target.value })} /></label>
        <label>Max NC<input value={f.max_nc} onChange={(e) => setF({ ...f, max_nc: e.target.value })} /></label>
        <label>Note (why)<input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
      </div>
      {l.proposal?.size && l.status === "underperforming" && (
        <button disabled={busy} onClick={() => onSave({ specified_size: l.proposal!.size, note: f.note || "accepted the proposed size" })}>Accept proposal {l.proposal.size}</button>
      )}
      <button disabled={busy} onClick={save}>Save correction and re-check</button>
    </div>
  );
}
