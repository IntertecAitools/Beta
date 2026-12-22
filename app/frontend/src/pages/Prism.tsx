import { useEffect, useState } from "react";
import { Resource, useResource } from "../features";
import { api } from "../api";
import { GoldBoards } from "../components/GoldBoards";

type Status = {
  trino_up: boolean; trino_url: string; services: { name: string; role: string; url: string | null }[];
  counts: Record<string, number>; layers: Record<string, string[]>;
};
type Report = {
  tables: { table: string; csv: number; bronze: number; silver: number | null; ok: boolean }[]; gold_views: string[];
  loaded_at?: string; seconds?: number; ingest?: { files: number; via: string; seconds?: number };
  spark?: { version: string; master: string; tables: number };
};
type Table = { table: string; rows_total: number; columns: string[]; rows: unknown[][] };

type Dash = { id: string; title: string; views: string[]; tables: { columns: string[]; rows: unknown[][] }[]; chart: [string, string] };

function Bars({ t, x, y }: { t: Dash["tables"][0]; x: string; y: string }) {
  const xi = t.columns.indexOf(x), yi = t.columns.indexOf(y);
  const vals = t.rows.map((r) => Number(r[yi]) || 0);
  const max = Math.max(...vals, 1);
  return (
    <div style={{ display: "flex", alignItems: "flex-end", gap: 3, height: 140, padding: "8px 0", overflowX: "auto" }}>
      {t.rows.map((r, i) => (
        <div key={i} title={`${r[xi]}: ${vals[i].toLocaleString("en-US")}`} style={{ display: "flex", flexDirection: "column", alignItems: "center", minWidth: 26 }}>
          <div style={{ height: Math.max(2, (vals[i] / max) * 110), width: 20, background: "var(--c-accent)", borderRadius: 2 }} />
          <div className="small" style={{ fontSize: 9, whiteSpace: "nowrap", writingMode: t.rows.length > 8 ? "vertical-rl" : undefined }}>{String(r[xi])}</div>
        </div>
      ))}
    </div>
  );
}

/** When the gold views cannot be read, the page shows the same KPIs computed by the server instead. */
function SimpleBoards({ on }: { on: () => void }) {
  useEffect(() => { on(); }, [on]);
  return null;
}

const FLOW = [
  ["Ingest", "NiFi lands files and source data unchanged in Ozone object storage: bronze."],
  ["Process", "Spark and Trino type and clean bronze into Iceberg tables: silver."],
  ["Serve", "Trino exposes the gold KPI views."],
  ["Visualise", "Superset builds dashboards D1 to D6 on the gold views."],
  ["Use", "The application carries UC1 to UC5 on the same data; the ERP assistant answers read-only."],
];

/** PRISM IDP: the data platform under the application (NiFi, Ozone, Spark, Iceberg, Trino, Superset). */
export function Prism() {
  const st = useResource<Status>("/api/prism/status");
  const rep = useResource<Report>("/api/prism/load-report");
  const [simple, setSimple] = useState(false);
  const dash = useResource<{ source: string; live: boolean; dashboards: Dash[] }>(simple ? "/api/prism/dashboards" : null);
  const [view, setView] = useState<Table | null>(null);
  const [err, setErr] = useState("");
  const open = async (layer: string, name: string) => {
    setErr("");
    try { setView(await api<Table>(`/api/prism/tables/${layer}/${name}?limit=15`)); } catch (e) { setErr(String((e as Error).message)); }
  };
  return (
    <div>
      <h1>Data platform</h1>
      <p className="lead">Master data and governance under the Design-to-Quote application: bronze, silver and gold layers on Ozone, Iceberg and Trino.</p>
      <div className="groups">
        {FLOW.map(([k, t], i) => <div key={k} className="panel"><b>{i + 1}. {k}</b><p className="small">{t}</p></div>)}
      </div>
      <h2>Dashboards: gold KPIs (D1 to D6)</h2>
      <p className="small">Read live from the gold views on Trino; the same six are published in Superset
        (<a href="http://127.0.0.1:8088/dashboard/list/" target="_blank" rel="noreferrer">open Superset</a>).</p>
      <GoldBoards fallback={<SimpleBoards on={() => setSimple(true)} />} />
      {simple && <Resource state={dash.state} what="the dashboards" empty={null}>
        {(dd) => (
          <div>
            <p className="small">Source: <b>{dd.source}</b>.{dd.live && <> Medians and rates are as the gold views compute them
              (approx_percentile; rates to one decimal).</>} The same views feed the Superset dashboards
              (<a href="http://127.0.0.1:8088/dashboard/list/" target="_blank" rel="noreferrer">open Superset</a>).</p>
            {dd.dashboards.map((d) => (
              <div key={d.id} className="panel" style={{ marginBottom: 12 }}>
                <b>{d.title}</b> <span className="small">gold view {d.views.join(", ")}: {d.chart[1].replace(/_/g, " ")} by {d.chart[0].replace(/_/g, " ")}</span>
                <Bars t={d.tables[0]} x={d.chart[0]} y={d.chart[1]} />
                <div style={{ overflowX: "auto", maxHeight: 260 }}>
                  <table className="grid compact">
                    <thead><tr>{d.tables[0].columns.map((c) => <th key={c}>{c.replace(/_/g, " ")}</th>)}</tr></thead>
                    <tbody>{d.tables[0].rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : undefined}>{v === null ? "" : typeof v === "number" ? v.toLocaleString("en-US") : String(v)}</td>)}</tr>)}</tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </Resource>}
      <Resource state={st.state} what="the data platform status" empty={null}>
        {(d) => (
          <>
            <h2>Services</h2>
            <table className="grid compact">
              <thead><tr><th>Service</th><th>Role</th><th>Console</th></tr></thead>
              <tbody>{d.services.map((s) => <tr key={s.name}><td><b>{s.name}</b></td><td>{s.role}</td>
                <td>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.url}</a> : "-"}</td></tr>)}</tbody>
            </table>
            {d.trino_up && <h2>Layers</h2>}
            {d.trino_up && <><p>Bronze <b>{d.counts.bronze}</b> tables, silver <b>{d.counts.silver}</b> tables, gold <b>{d.counts.gold}</b> views.</p>
            <div className="cols">
              {(["bronze", "silver", "gold"] as const).map((l) => (
                <div key={l} className="panel"><b>{l}</b>
                  <ul className="small">{d.layers[l].map((n) => <li key={n}><a href="#prism" onClick={(e) => { e.preventDefault(); open(l, n); }}>{n}</a></li>)}</ul>
                </div>))}
            </div></>}
          </>
        )}
      </Resource>
      {err && <div className="error">{err}</div>}
      {view && (
        <div>
          <h2>{view.table} ({view.rows_total.toLocaleString("en-US")} rows, read live through Trino)</h2>
          <div style={{ overflowX: "auto" }}>
            <table className="grid compact">
              <thead><tr>{view.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{view.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v === null ? "" : String(v)}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </div>
      )}
      <Resource state={rep.state} what="the load report" empty={null}>
        {(r) => (<>
          <h2>Load reconciliation: file = bronze = silver</h2>
          {r.loaded_at && <p className="small">Loaded {r.loaded_at} in {r.seconds} s.
            {r.ingest && <> Ingest: {r.ingest.files} files to bronze by {r.ingest.via}.</>}
            {r.spark && <> Transform: Spark {r.spark.version}, {r.spark.tables} tables.</>}
            {" "}Gold: {r.gold_views.length} views.</p>}
          <table className="grid compact">
            <thead><tr><th>Table</th><th className="num">Source file rows</th><th className="num">Bronze rows</th><th className="num">Silver rows</th><th>Check</th></tr></thead>
            <tbody>{r.tables.map((t) => <tr key={t.table}><td>{t.table}</td><td className="num">{t.csv}</td><td className="num">{t.bronze}</td>
              <td className="num">{t.silver ?? "-"}</td><td>{t.ok ? "Matched" : "Mismatch"}</td></tr>)}</tbody>
          </table></>
        )}
      </Resource>
    </div>
  );
}
