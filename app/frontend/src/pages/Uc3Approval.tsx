import { readSaved } from "../saved";
import { refreshNotes, takeOpenRef } from "../components/Notifications";
import { useEffect, useState } from "react";
import { api, download, User } from "../api";
import { Badge } from "../components/Badge";
import type { ErpPosting } from "../contracts";
import { FlagBadge, useFeature, useResource } from "../features";
import { FeatureButton, useAction } from "./common";
import { fmt, pct, Priced } from "./Uc3Costing";
import { userLabel } from "../userLabel";
import { Basis, basisBody, basisFromInputs, basisLabel, DEFAULT_BASIS, PricingBasis, sameBasis } from "../components/PricingBasis";

type Step = { step: number; approver: string; rule_id: string; condition: string; target_hours: number; status: string; by: string | null; at: string | null; comment: string | null };
type Route = { approver: string; decided_by: string; fired: string[]; fired_detail: { rule_id: string; condition: string; approver: string }[]; route: Step[]; interpretation: string };
type Event = { id: number; ts: string; version: number; user_id: string; role: string; action: string; from_status: string | null; to_status: string | null; comment: string | null };
type Quote = {
  id: string; quote_no: string; version: number; parent_id: string | null; status: string; created_at: string; created_by: string;
  customer_id: string; label: string | null; submitted_total: string | null; approved_by: string | null; approved_at: string | null;
  route: Route | null; route_preview?: Route; customer: { customer_name: string; country: string; credit_limit_aed: string; payment_terms_days: string };
  view: Priced; events: Event[];
  inputs: { lines: object[]; margin_pct?: string | null; markup_pct?: string | null; pricing_basis?: string | null; tc_allowance?: string | null; vat_enabled?: boolean | null; quantity_sources?: object[] | null };
};
type Row = { id: string; quote_no: string; version: number; status: string; label: string | null; submitted_total: string | null };
type Scenario = { scenario_id: string; name: string; expected_route: string; label: string };

export function Uc3Approval() {
  const [me, setMe] = useState<User | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [sc, setSc] = useState<Scenario[]>([]);
  const [q, setQ] = useState<Quote | null>(null);
  const [comment, setComment] = useState("");
  const [err, setErr] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [basis, setBasis] = useState<Basis>(DEFAULT_BASIS);
  useEffect(() => { if (q) localStorage.setItem("beta-saved:approval-open", JSON.stringify(q.id)); }, [q?.id]);
  useEffect(() => { if (q) setBasis(basisFromInputs(q.inputs)); }, [q?.id, q?.inputs?.margin_pct, q?.inputs?.markup_pct, q?.inputs?.pricing_basis]);

  const refresh = (id?: string) => {
    api<Row[]>("/api/uc3/quotes").then((rs) => {
      setRows(rs);
      const kept = readSaved<string>("approval-open");
      const pick = id ?? (kept && rs.some((r) => r.id === kept) ? kept : rs.length ? rs[0].id : undefined);   // the one open before, else the latest
      if (pick && (id || !q)) api<Quote>(`/api/uc3/quotes/${pick}`).then(setQ).catch((e) => setErr(e.message));
    }).catch((e) => setErr(e.message)).finally(() => setLoaded(true));
  };
  useEffect(() => {
    api<User>("/api/me").then(setMe).catch(() => setMe(null));
    api<Scenario[]>("/api/uc3/scenarios").then(setSc).catch((e) => setErr(e.message));
    refresh(takeOpenRef("uc3-approval") ?? undefined);
    const onHash = () => { const r = takeOpenRef("uc3-approval"); if (r) refresh(r); };
    window.addEventListener("hashchange", onHash);
    const t = setInterval(() => api<User>("/api/me").then(setMe).catch(() => undefined), 1500);
    return () => { clearInterval(t); window.removeEventListener("hashchange", onHash); };
  }, []);

  const act = (path: string, body?: object) => {
    setErr("");
    api<Quote>(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) })
      .then((x) => { setQ(x); setComment(""); refresh(); refreshNotes(); }).catch((e) => setErr(e.message));
  };
  const reprice = () => {
    if (!q) return;
    setErr("");
    api<Quote>(`/api/uc3/quotes/${q.id}`, { method: "PUT", body: JSON.stringify({
      lines: q.inputs.lines, ...basisBody(basis), tc_allowance: q.inputs.tc_allowance ?? null,
      vat_enabled: q.inputs.vat_enabled ?? null, quantity_sources: q.inputs.quantity_sources ?? null }) })
      .then((x) => { setQ(x); refresh(); refreshNotes(); }).catch((e) => setErr(e.message));
  };
  const saved = basisFromInputs(q?.inputs);
  const route = q?.route ?? q?.route_preview ?? null;
  const pending = q?.route?.route.find((s) => s.status === "Pending");

  return (
    <div>
      <h1>UC3: Approval and export</h1>
      <p className="lead">Approval route from approval_matrix.csv <Badge cls="stand_in" />, decided by demo users in the required roles. Acting as <b>{me?.role ?? "-"}</b> (switch user in the header).</p>
      {err && <div className="error">{err}</div>}
      <div className="cols cols-stack" style={{ gridTemplateColumns: "minmax(300px, 1fr) minmax(560px, 2.2fr)" }}>
        <div className="panel">
          <b>Quotations</b>
          {!loaded && <div className="state state-loading" role="status">Loading quotations...</div>}
          {loaded && rows.length === 0 && <div className="state state-empty">No quotations yet.</div>}
          {rows.length > 0 && <table><thead><tr><th>No</th><th>v</th><th>Status</th><th className="num">Total (AED)</th></tr></thead><tbody>
            {rows.map((r) => (
              <tr key={r.id} className={q?.id === r.id ? "selrow" : undefined}>
                <td><a href="#uc3-approval" onClick={(e) => { e.preventDefault(); refresh(r.id); }}>{r.quote_no}</a><br /><span className="small">{r.label}</span></td>
                <td>{r.version}</td><td><span className="status">{r.status}</span></td><td className="num">{fmt(r.submitted_total)}</td></tr>))}
          </tbody></table>}
          <p className="small">Create a quotation on the Costing screen, or from a demo scenario:</p>
          <div className="groups">
            {sc.map((s) => (
              <button key={s.scenario_id} className="grp" title={s.label}
                onClick={() => act(`/api/uc3/quotes/from-scenario/${s.scenario_id}`)}>
                <b>{s.scenario_id}</b> {s.name}<br /><span className="small">expected: {s.expected_route}</span>
              </button>))}
          </div>
          <p className="small"><Badge cls="illustrative" /> S1-S9: expected by the earlier POC, assumption, not Beta data. Scenarios with a special price or customer discount need the Sales manager.</p>
        </div>

        {q && (
          <div className="panel">
            <b>{q.quote_no} version {q.version}</b> <span className="status">{q.status}</span>
            {q.parent_id && <span className="small"> (revision of an earlier version)</span>}
            <p className="small">{q.label}<br />Customer {q.customer_id} {q.customer.customer_name} ({q.customer.country}; credit {fmt(q.customer.credit_limit_aed)}; terms {q.customer.payment_terms_days} days) <Badge cls="synthetic" /></p>
            <p>Total selling value <b>{fmt(q.view.totals.total_selling_value as string)}</b>; margin {pct(q.view.totals.margin_pct as string)} (excl. T&C); cost {fmt(q.view.totals.total_cost as string)}</p>
            <p className="small">Priced by <b>{basisLabel(saved)}</b> (margin {saved.margin}%, markup {saved.markup}% kept)</p>
            {(q.status === "Draft" || q.status === "Pending approval") && (
              <div className="panel">
                <PricingBasis value={basis} onChange={setBasis} />{" "}
                <button onClick={reprice} disabled={sameBasis(basis, saved)}>Apply and re-price</button>
                {q.status === "Pending approval" && <p className="small">Re-pricing returns this quotation to Draft; submit it again for approval.</p>}
              </div>)}
            {q.view.warnings.map((w) => <div key={w} className="error">{w}</div>)}
            {route && (
              <>
                <b>{q.route ? "Approval route" : "Route if submitted now"}</b>: decided by {route.approver} ({route.decided_by})
                <table><thead><tr><th>Step</th><th>Role</th><th>Rule</th><th>Status</th><th>By / at</th><th>Comment</th></tr></thead><tbody>
                  {route.route.map((s) => <tr key={s.step}><td>{s.step}</td><td>{s.approver}</td><td title={s.condition}>{s.rule_id}</td>
                    <td>{s.status ?? "-"}</td><td className="small">{userLabel(s.by)} {s.at ?? ""}</td><td className="small">{s.comment ?? ""}</td></tr>)}
                </tbody></table>
                <p className="small"><b>All fired rules:</b> {route.fired_detail.map((f) => `${f.rule_id} (${f.condition} -> ${f.approver})`).join("; ")}</p>
                <p className="small">{route.interpretation}</p>
              </>)}
            <div className="panel">
              {q.status === "Draft" && <button onClick={() => act(`/api/uc3/quotes/${q.id}/submit`)}>Submit for approval</button>}
              {q.status === "Pending approval" && (
                <>
                  <span className="small">Waiting for: <b>{pending?.approver}</b> </span>
                  <input placeholder="comment (required to reject)" value={comment} onChange={(e) => setComment(e.target.value)} style={{ width: 260 }} />{" "}
                  <button onClick={() => act(`/api/uc3/quotes/${q.id}/decision`, { decision: "approve", comment })}>Approve</button>{" "}
                  <button onClick={() => act(`/api/uc3/quotes/${q.id}/decision`, { decision: "reject", comment })}>Reject</button>
                </>)}
              {q.status === "Rejected" && <button onClick={() => act(`/api/uc3/quotes/${q.id}/revise`)}>Revise (new version)</button>}
              {q.status === "Approved" && <span className="ok-text">Approved by {userLabel(q.approved_by)} at {q.approved_at}. </span>}
            </div>
            {q.status === "Approved" && <ErpStatus qid={q.id} />}
            <div>
              {(["customer.xlsx", "customer.pdf", "internal.xlsx", "internal.pdf"] as const).map((k) => (
                <button key={k} disabled={k.startsWith("customer") && q.status !== "Approved"}
                  onClick={() => download(`/api/uc3/quotes/${q.id}/${k}`, `${q.quote_no}_v${q.version}_${k}`).catch((e) => setErr(e.message))}>
                  {k.startsWith("customer") ? "Customer" : "Internal"} {k.endsWith("pdf") ? "PDF" : "Excel"}</button>))}
              <span className="small"> Customer files: after approval only; no cost, margin or approval detail.</span>
            </div>
            <b>Events</b>
            <table><thead><tr><th>Time</th><th>v</th><th>User</th><th>Role</th><th>Action</th><th>Status</th><th>Comment</th></tr></thead><tbody>
              {q.events.map((e) => <tr key={e.id}><td className="small">{e.ts}</td><td>{e.version}</td><td className="small">{userLabel(e.user_id)}</td><td>{e.role}</td>
                <td>{e.action}</td><td className="small">{e.from_status ?? "-"} &rarr; {e.to_status}</td><td className="small">{e.comment}</td></tr>)}
            </tbody></table>
          </div>)}
      </div>
    </div>
  );
}

/** ERP posting status of an approved quotation (UC3-ERP-POSTING, FR-3-08): posted to Odoo on final approval. */
function ErpStatus({ qid }: { qid: string }) {
  const f = useFeature("UC3-ERP-POSTING");
  const res = useResource<ErpPosting>(`/api/uc3/quotes/${qid}/erp-status`);
  const act = useAction();
  const s = res.state;
  return (
    <div className="panel">
      <b>ERP posting</b> <FlagBadge status={f.status} />{" "}
      {s.status === "loading" && <span className="small">Loading...</span>}
      {s.status === "notbuilt" && <span className="small">Not built yet: posting status unknown, no ERP write-back in this demo.</span>}
      {s.status === "error" && <span className="bad small">Could not load the posting status: {s.message}</span>}
      {s.status === "ok" && (
        <span><span className={`status ${s.data.status === "Posted" ? "status-done" : s.data.status === "Failed" ? "status-failed" : ""}`}>{s.data.status}</span>
          {s.data.erp_ref && <> ERP ref {s.data.erp_ref}</>} {s.data.at && <span className="small">at {s.data.at}</span>}
          <span className="small"> {s.data.message}</span></span>
      )}{" "}
      <FeatureButton feature="UC3-ERP-POSTING" disabled={act.busy || (s.status === "ok" && s.data.status === "Posted")}
        onClick={async () => { if (await act.run(`/api/uc3/quotes/${qid}/erp-retry`, "POST")) res.reload(); }}>Retry posting</FeatureButton>
      {act.view}
    </div>
  );
}
