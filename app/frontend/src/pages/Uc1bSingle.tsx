import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import { Disclaimer } from "../components/Disclaimer";

type Field = { field: string; unit: string | null; allowed: string[]; note: string | null };
type Form = {
  inputs: Field[]; outputs: Field[]; patterns: string[]; duties: string[]; sizes: string[]; models_with_data: string[];
  velocity_basis: string[]; airflow_unit: string[];
};
type Group = { group: string; family: string; available: boolean; data_status: Record<string, number>; data_now: string | null; needed_from_beta: string | null };
type Screens = {
  product_groups: Group[]; forms: Record<string, Form>; project_fields: Field[]; customer_fields: Field[];
  method: { step: number; rule: string; detail: string }[];
};
type Value = { field: string; label: string; unit: string; value: number; basis: string; basis_full: string; data_class: string };
type SizeStep = { size: string; status: string; reason: string; basis: string | null; nc?: number; velocity_ms?: number; total_pressure_pa?: number };
type Result = {
  status: string; message?: string; run_id: string; model?: string;
  result: { size: string; meets_limits: boolean; basis: string } | null;
  values: Value[]; sizes: SizeStep[]; points_used: { perf_id: string; airflow: number; data_status: string; source: string }[];
  warnings: string[]; notes?: string[]; not_produced?: string[];
};
type RefRun = { case_id: string; purpose: string; family: string; airflow: number; max_nc: number | null; size_given: string | null;
  expected_size: string; got_size: string; expected_basis: string; got_basis: string; match: boolean; diffs: { field: string; expected: unknown; got: unknown }[] };
type DQ = { family: string; size: string; pattern: string; duty: string; column: string; from_perf_id: string; to_perf_id: string;
  airflow: number[]; values: number[]; data_status: string[]; source: string };

// Screen field name (selection_screens_fields.csv) -> request key
function keyFor(field: string): string | null {
  const f = field.toLowerCase();
  if (f === "model") return "model";
  if (f === "duty") return "duty";
  if (f === "deflection") return "deflection";
  if (f.startsWith("airflow")) return "airflow";
  if (f === "maximum nc") return "max_nc";
  if (f.startsWith("maximum") && f.includes("velocity")) return "max_velocity";
  if (f.startsWith("size") || f === "neck size") return "size";
  if (f === "width") return "width";
  if (f === "length") return "length";
  if (f === "required throw") return "required_throw";
  if (f === "available face size") return "face";
  return null;
}

const NUMERIC = new Set(["airflow", "max_nc", "max_velocity", "width", "length", "required_throw"]);

export function Uc1bSingle() {
  const [screens, setScreens] = useState<Screens | null>(null);
  const [group, setGroup] = useState("Grilles and registers");
  const [vals, setVals] = useState<Record<string, string>>({});
  const [project, setProject] = useState<Record<string, string>>({});
  const [customer, setCustomer] = useState<Record<string, string>>({});
  const [res, setRes] = useState<Result | null>(null);
  const [tab, setTab] = useState<"select" | "dev">("select");
  const [ref, setRef] = useState<{ total: number; matched: number; runs: RefRun[]; note: string; with_negative_output: string[]; suspect_rows: string[] } | null>(null);
  const [dq, setDq] = useState<DQ[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => { api<Screens>("/api/uc1b/screens").then(setScreens).catch((e) => setErr(e.message)); }, []);
  useEffect(() => {
    if (tab === "dev" && !ref) {
      api<typeof ref>("/api/uc1b/reference-runs").then(setRef).catch((e) => setErr(e.message));
      api<DQ[]>("/api/uc1b/data-quality").then(setDq).catch((e) => setErr(e.message));
    }
  }, [tab, ref]);

  const form = screens?.forms[group];
  useEffect(() => {
    if (!form) return;
    const v: Record<string, string> = {};
    for (const f of form.inputs) {
      const k = keyFor(f.field);
      if (!k) continue;
      if ((k === "model" || k === "duty" || k === "deflection") && f.allowed.length) v[k] = f.allowed[0];
    }
    setVals(v); setRes(null);
  }, [group, form]);

  const set = (k: string, v: string) => setVals((o) => ({ ...o, [k]: v }));

  const run = async () => {
    setErr("");
    const body: Record<string, unknown> = { group, project, customer };
    for (const [k, v] of Object.entries(vals)) {
      if (v === "" || v === undefined) continue;
      body[k] = NUMERIC.has(k) ? Number(v) : v;
    }
    if (vals.face_w) body.face_width = Number(vals.face_w);
    if (vals.face_h) body.face_height = Number(vals.face_h);
    delete body.face_w; delete body.face_h;
    try { setRes(await api<Result>("/api/uc1b/select", { method: "POST", body: JSON.stringify(body) })); }
    catch (e) { setErr((e as Error).message); }
  };

  const sizeOptions = useMemo(() => {
    if (!form) return [];
    if (group === "Linear grilles") return form.sizes.map((s) => s.replace(" mm wide", ""));
    return form.sizes;
  }, [form, group]);

  if (!screens) return <div>{err ? <div className="error">{err}</div> : "Loading…"}</div>;

  const renderInput = (f: Field) => {
    const k = keyFor(f.field);
    if (!k) return null;
    const label = <span>{f.field}{f.unit ? ` (${f.unit})` : ""}</span>;
    if (k === "face") {
      return (
        <label key={f.field}>{label}
          <span className="pair">
            <input placeholder="width mm" value={vals.face_w ?? ""} onChange={(e) => set("face_w", e.target.value)} />
            ×
            <input placeholder="height mm" value={vals.face_h ?? ""} onChange={(e) => set("face_h", e.target.value)} />
          </span>
        </label>
      );
    }
    if (k === "model" || k === "duty" || k === "deflection") {
      return (
        <label key={f.field}>{label}
          <select value={vals[k] ?? ""} onChange={(e) => set(k, e.target.value)}>
            {f.allowed.map((a) => (
              <option key={a} value={a}>
                {a}{k === "model" && !form!.models_with_data.includes(a) ? " (no data yet)" : ""}
                {k === "duty" && !form!.duties.includes(a) ? " (no data yet)" : ""}
              </option>
            ))}
          </select>
        </label>
      );
    }
    if (k === "size" || k === "width") {
      return (
        <label key={f.field}>{label}
          <select value={vals[k] ?? ""} onChange={(e) => set(k, e.target.value)}>
            <option value="">{k === "width" ? "choose…" : "let the tool choose"}</option>
            {sizeOptions.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
      );
    }
    return (
      <label key={f.field}>{label}
        <input type="number" step="any" value={vals[k] ?? ""} placeholder={f.allowed[0] ?? ""} onChange={(e) => set(k, e.target.value)} />
      </label>
    );
  };

  return (
    <div>
      <h1>UC1B: Air outlet selection (single)</h1>
      <p className="lead">
        Beta's method: nearest tested point, linear interpolation per output, linear extrapolation above the tested range,
        engineering-ratio scaling below it, and the smallest size that meets every limit. Calculations are done by the
        reference engine <code>selection_engine.py</code>, unchanged.
      </p>
      <div className="tabs">
        <button className={tab === "select" ? "tab active" : "tab"} onClick={() => setTab("select")}>Selection</button>
        <button className={tab === "dev" ? "tab active" : "tab"} onClick={() => setTab("dev")}>Developer / test view</button>
      </div>
      {err && <div className="error">{err}</div>}

      {tab === "select" && (
        <>
          <details className="panel">
            <summary><b>1–2. Project and customer details</b> <span className="small">(screens 1 and 2; saved with the selection)</span></summary>
            <div className="form-grid">
              {screens.project_fields.map((f) => (
                <label key={f.field}>{f.field}<input value={project[f.field] ?? ""} onChange={(e) => setProject({ ...project, [f.field]: e.target.value })} /></label>
              ))}
              {screens.customer_fields.map((f) => (
                <label key={f.field}>{f.field}<input value={customer[f.field] ?? ""} onChange={(e) => setCustomer({ ...customer, [f.field]: e.target.value })} /></label>
              ))}
            </div>
          </details>

          <h2>3. Product group</h2>
          <div className="groups">
            {screens.product_groups.map((g) => (
              <button key={g.group} disabled={!g.available} className={g.group === group ? "grp active" : "grp"}
                title={g.available ? `Data: ${Object.entries(g.data_status).map(([k, v]) => `${v} ${k}`).join(", ")}` : `No data. Needed from Beta: ${g.needed_from_beta ?? "product and data"}`}
                onClick={() => setGroup(g.group)}>
                {g.group}
                <div className="small">
                  {g.available ? Object.keys(g.data_status).map((s) => <Badge key={s} cls={s === "Tested" ? "beta_certified" : s === "Derived" ? "intertec_derived" : "stand_in"} />) : "no data yet"}
                </div>
              </button>
            ))}
          </div>

          {form && (
            <>
              <h2>4. Selection: {group}</h2>
              <div className="panel">
                <div className="form-grid">{form.inputs.map(renderInput)}</div>
                <button className="primary" onClick={run} disabled={!vals.airflow}>Select</button>
                <span className="small"> Data unit: airflow {form.airflow_unit.join(", ")}; velocity basis {form.velocity_basis.join(", ")}.</span>
              </div>
            </>
          )}

          {res && res.status === "no_data" && <div className="notice"><b>No selection.</b> {res.message}</div>}
          {res && res.status === "ok" && res.result && (
            <>
              <h2>Result</h2>
              <Disclaimer />
              <div className={`result-head ${res.result.meets_limits ? "ok" : "fail"}`}>
                <div className="big">{res.result.size}</div>
                <div>
                  {res.model} · {res.result.meets_limits ? "meets all limits" : "does NOT meet the limits"}
                  <div className="small">Basis: {res.result.basis}</div>
                </div>
              </div>
              {res.warnings.map((w) => <div key={w} className="error">{w}</div>)}
              {res.notes?.map((n) => <div key={n} className="notice">{n}</div>)}
              <table className="grid">
                <thead><tr><th>Output</th><th className="num">Value</th><th>Unit</th><th>Basis</th><th>Data</th></tr></thead>
                <tbody>
                  {res.values.map((v) => (
                    <tr key={v.field} className={v.value < 0 ? "warnrow" : ""}>
                      <td>{v.label}</td><td className="num"><b>{v.value}</b></td><td>{v.unit}</td>
                      <td title={v.basis_full}>{v.basis}</td>
                      <td>{v.data_class === "calculated" ? <span className="small">{v.basis_full}</span> : <Badge cls={v.data_class} />}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {res.not_produced && res.not_produced.length > 0 && (
                <p className="small">Not produced by the reference engine and data for this group: {res.not_produced.join(", ")}.</p>
              )}
              <p className="small">
                Points used: {res.points_used.map((p) => `${p.perf_id} at ${p.airflow} (${p.data_status})`).join("; ")}
                {res.points_used[0] && <> · source {res.points_used[0].source}</>}
              </p>

              <h2>Sizes tried, smallest first</h2>
              <table className="grid">
                <thead><tr><th>Size</th><th>Status</th><th>Reason</th><th>Basis</th><th className="num">NC</th><th className="num">Velocity</th><th className="num">Pressure</th></tr></thead>
                <tbody>
                  {res.sizes.map((s) => (
                    <tr key={s.size} className={s.status === "chosen" || s.status === "checked" ? "chosenrow" : ""}>
                      <td><b>{s.size}</b></td><td>{s.status}</td><td className="small">{s.reason}</td>
                      <td className="small">{s.basis}</td><td className="num">{s.nc ?? ""}</td>
                      <td className="num">{s.velocity_ms ?? ""}</td><td className="num">{s.total_pressure_pa ?? ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </>
      )}

      {tab === "dev" && (
        <>
          <h2>Reference runs</h2>
          {ref ? (
            <>
              <p className={ref.matched === ref.total ? "ok-text" : "bad"}>
                <b>{ref.matched} of {ref.total}</b> reference selections reproduced exactly (size, meets limits, basis, every output).
              </p>
              <div className="notice">
                <b>What 80/80 means.</b> {ref.note} <Badge cls="stand_in" />
                <div className="small">Runs with a negative pressure ({ref.with_negative_output.length}): {ref.with_negative_output.join(", ")}. They are kept exactly as computed, not excluded or rewritten.</div>
              </div>
              <table className="grid">
                <thead><tr><th>Case</th><th>Purpose</th><th>Family</th><th className="num">Airflow</th><th className="num">Max NC</th><th>Size given</th><th>Expected</th><th>Got</th><th>Basis</th><th>Match</th></tr></thead>
                <tbody>
                  {ref.runs.map((r) => (
                    <tr key={r.case_id} className={r.match && !ref.with_negative_output.includes(r.case_id) ? "" : "warnrow"}>
                      <td>{r.case_id}</td><td className="small">{r.purpose}</td><td>{r.family}</td><td className="num">{r.airflow}</td>
                      <td className="num">{r.max_nc ?? ""}</td><td>{r.size_given ?? ""}</td><td>{r.expected_size}</td><td>{r.got_size}</td>
                      <td className="small">{r.got_basis}</td>
                      <td>{r.match ? "yes" : <b className="bad">{r.diffs.map((d) => `${d.field}: ${String(d.expected)} → ${String(d.got)}`).join("; ")}</b>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : "Running the 80 reference selections…"}

          <h2>Data-quality check: curves where a value falls as airflow rises</h2>
          {ref && ref.suspect_rows.length > 0 && (
            <div className="error">
              <b>Suspect rows (OQ-M3-1): {ref.suspect_rows.join(", ")}.</b> Possible data-entry error; verify against the
              catalogue PDF. These are Beta's Tested rows at the top airflow point; every result that uses one carries a red
              "Implausible" warning. Product-owner decision: keep the engine and the reference runs unchanged until Beta checks them.
            </div>
          )}
          <p className="small">
            Velocity and total pressure should rise with airflow. These steps in the performance data do not; extrapolating
            from them gives implausible (even negative) values. Numbers are shown as they are; nothing is corrected.
          </p>
          <table className="grid">
            <thead><tr><th>Family</th><th>Size</th><th>Pattern</th><th>Column</th><th>Airflow</th><th>Values</th><th>Rows</th><th>Status</th><th>Source</th></tr></thead>
            <tbody>
              {dq.map((d) => (
                <tr key={d.to_perf_id + d.column} className={ref?.suspect_rows.includes(d.to_perf_id) ? "warnrow" : ""}>
                  <td>{d.family}</td><td>{d.size}</td><td>{d.pattern}</td><td>{d.column}</td>
                  <td>{d.airflow.join(" → ")}</td><td><b>{d.values.join(" → ")}</b></td>
                  <td>{d.from_perf_id} → {d.to_perf_id}</td><td>{d.data_status.join(", ")}</td><td className="small">{d.source}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2>Method (selection_method.csv)</h2>
          <ol>{screens.method.map((m) => <li key={m.step}><b>{m.rule}.</b> {m.detail}</li>)}</ol>
        </>
      )}
    </div>
  );
}
