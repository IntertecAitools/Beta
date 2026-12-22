import { useEffect, useState } from "react";
import { api } from "../api";
import { refreshNotes } from "./Notifications";

/** Uploaded drawings drive the rest: the take-off's floor schedule, priced as a quotation (optionally for a partner
 *  request). Used on Drawing take-off (one batch) and on Floor schedules (pick a batch). */
type Line = { item_code: string; qty: number; symbols: string[] };
export type TakeoffSched = {
  batch_id: string; drawings: string[]; rows: { level: string; drawing_no: string; counts: Record<string, number> }[];
  symbols: string[]; totals: Record<string, number>; spare_pct: string; with_spare: Record<string, number>;
  lines: Line[]; unpriced: string[]; mapping_note: string;
};
type Linked = { id: string; quote_no: string; version: number; status: string; total_selling_value: string; partner_request_id: string | null };
type Req = { request_id: string; partner_name: string | null; scope: string };

const fmt = (x: string | number) => Number(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function TakeoffSchedule({ batchId }: { batchId: string }) {
  const [s, setS] = useState<TakeoffSched | null>(null);
  const [err, setErr] = useState("");
  const [reqs, setReqs] = useState<Req[]>([]);
  const [rid, setRid] = useState("");
  const [linked, setLinked] = useState<Linked[]>([]);
  const [busy, setBusy] = useState(false);

  const load = () => {
    setErr("");
    api<TakeoffSched>(`/api/takeoff/batches/${batchId}/schedule`).then(setS).catch((e) => { setS(null); setErr(e.message); });
    api<Linked[]>(`/api/takeoff/quotes?batch_id=${batchId}`).then(setLinked).catch(() => setLinked([]));
  };
  useEffect(load, [batchId]);
  useEffect(() => { api<{ rows: Req[] }>("/api/uc4/requests").then((d) => setReqs(d.rows)).catch(() => setReqs([])); }, []);

  const quote = () => {
    setBusy(true); setErr("");
    api<{ id: string; quote_no: string }>(`/api/takeoff/batches/${batchId}/quote`, {
      method: "POST", body: JSON.stringify(rid ? { partner_request_id: rid } : {}),
    }).then((q) => {
      sessionStorage.setItem("beta-open:uc3-approval", q.id);
      refreshNotes();
      window.location.hash = "uc3-approval";
    }).catch((e) => setErr(e.message)).finally(() => setBusy(false));
  };

  if (err && !s) return <div className="panel"><b>Floor schedule from these drawings</b><p className="small">{err}</p></div>;
  if (!s) return <div className="panel small">Building the floor schedule...</div>;
  return (
    <div className="panel">
      <b>Floor schedule from these drawings</b>
      <p className="small">Drawings {s.drawings.join(", ")}. Counts per floor from the take-off; spare {Number(s.spare_pct)}% as in the costing settings.</p>
      <div style={{ overflowX: "auto" }}>
        <table className="grid compact">
          <thead><tr><th>Floor</th><th>Drawing</th>{s.symbols.map((x) => <th key={x} className="num">{x}</th>)}</tr></thead>
          <tbody>
            {s.rows.map((r) => (
              <tr key={r.level + r.drawing_no}><td>{r.level}</td><td>{r.drawing_no}</td>
                {s.symbols.map((x) => <td key={x} className="num">{r.counts[x] ?? 0}</td>)}</tr>))}
            <tr><td colSpan={2}><b>Total</b></td>{s.symbols.map((x) => <td key={x} className="num"><b>{s.totals[x]}</b></td>)}</tr>
            <tr><td colSpan={2}>With spare</td>{s.symbols.map((x) => <td key={x} className="num">{s.with_spare[x]}</td>)}</tr>
          </tbody>
        </table>
      </div>

      <b>Items to price</b>
      <table className="grid compact">
        <thead><tr><th>Item</th><th className="num">Qty</th><th>From</th></tr></thead>
        <tbody>{s.lines.map((l) => <tr key={l.item_code}><td>{l.item_code}</td><td className="num">{l.qty}</td><td className="small">{l.symbols.join("; ")}</td></tr>)}</tbody>
      </table>
      {s.unpriced.length > 0 && <p className="small">No item in the price list for: {s.unpriced.join(", ")} (shown in the schedule, not priced).</p>}
      <p className="small">{s.mapping_note}</p>

      <div className="form-grid">
        <label>For partner request (optional){" "}
          <select value={rid} onChange={(e) => setRid(e.target.value)}>
            <option value="">None</option>
            {reqs.map((r) => <option key={r.request_id} value={r.request_id}>{r.request_id} {r.partner_name ?? ""} ({r.scope})</option>)}
          </select>
        </label>
      </div>
      <button className="primary" disabled={busy || !s.lines.length} onClick={quote}>Create quotation from these drawings</button>
      {err && <span className="small"> {err}</span>}

      {linked.length > 0 && (
        <>
          <p><b>Quotations from these drawings</b></p>
          <table className="grid compact">
            <thead><tr><th>Quotation</th><th>Status</th><th>Partner request</th><th className="num">Selling value (AED)</th></tr></thead>
            <tbody>{linked.map((q) => (
              <tr key={q.id}><td><a href="#uc3-approval" onClick={() => sessionStorage.setItem("beta-open:uc3-approval", q.id)}>{q.quote_no} v{q.version}</a></td>
                <td>{q.status}</td><td>{q.partner_request_id ?? "-"}</td><td className="num">{fmt(q.total_selling_value)}</td></tr>))}
            </tbody>
          </table>
        </>)}
    </div>
  );
}

/** Floor schedules > "Schedule from drawings": pick an uploaded take-off. */
export function TakeoffSchedulePage() {
  const [batches, setBatches] = useState<{ id: string; created_at: string; files: string[]; done: number }[]>([]);
  const [bid, setBid] = useState("");
  useEffect(() => {
    api<typeof batches>("/api/uc1a/batches").then((b) => {
      const counted = b.filter((x) => x.done > 0);
      setBatches(counted);
      if (counted.length) setBid(counted[0].id);
    }).catch(() => setBatches([]));
  }, []);
  return (
    <div>
      <h1>Floor schedule from drawings</h1>
      <p className="lead">The floor schedule built from uploaded drawings: device counts per floor, totals with spare, and the items
        they price. Create the quotation from here; it can be for a partner request.</p>
      {batches.length === 0 && <div className="panel">No counted drawings yet. Upload DXF drawings on Drawing take-off first.</div>}
      {batches.length > 0 && (
        <div className="panel">
          <label>Uploaded drawings{" "}
            <select value={bid} onChange={(e) => setBid(e.target.value)}>
              {batches.map((b) => <option key={b.id} value={b.id}>{b.files.join(", ")} ({b.created_at.slice(0, 16).replace("T", " ")})</option>)}
            </select>
          </label>
        </div>)}
      {bid && <TakeoffSchedule batchId={bid} />}
    </div>
  );
}

/** Partner requests > triage: the quotations made for this request. */
export function RequestQuotes({ requestId }: { requestId: string }) {
  const [rows, setRows] = useState<Linked[] | null>(null);
  useEffect(() => { api<Linked[]>(`/api/takeoff/quotes?partner_request_id=${encodeURIComponent(requestId)}`).then(setRows).catch(() => setRows([])); }, [requestId]);
  if (!rows) return null;
  return (
    <div className="panel">
      <b>Quotations for this request</b>
      {rows.length === 0 ? <p className="small">None yet. Create one from the request's drawings on Floor schedules, Floor schedule from drawings.</p> : (
        <table className="grid compact">
          <thead><tr><th>Quotation</th><th>Status</th><th className="num">Selling value (AED)</th></tr></thead>
          <tbody>{rows.map((q) => (
            <tr key={q.id}><td><a href="#uc3-approval" onClick={() => sessionStorage.setItem("beta-open:uc3-approval", q.id)}>{q.quote_no} v{q.version}</a></td>
              <td>{q.status}</td><td className="num">{fmt(q.total_selling_value)}</td></tr>))}</tbody>
        </table>)}
    </div>
  );
}
