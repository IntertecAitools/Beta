import { useSaved } from "../saved";
import { RequestQuotes } from "../components/TakeoffSchedule";
import { takeOpenRef, refreshNotes } from "../components/Notifications";
import { PRESENT } from "../present";
// UC4 partner request triage screens (simulated portal, synthetic partner-portal data).
import { useEffect, useState } from "react";
import { Badge } from "../components/Badge";
import { Resource, useResource } from "../features";
import { FeatureButton, useAction } from "./common";
import { userLabel } from "../userLabel";

type Req = {
  request_id: string; partner_id: string; partner_name: string | null; received_at: string; channel: string; country: string;
  scope: string; attachments: number; fields_missing_count: number; completeness_pct: number | null; status: string; origin: string;
};
type ReqList = { rows: Req[]; total: number; label: string; scopes: string[]; statuses: string[] };
type Reply = { id: number; approved_by: string; approved_role: string; approved_at: string; status: string; text: string };
type Route = { id: number; use_case: string; screen: string; owner: string; rule: string; routed_by: string; routed_at: string };
type Triage = {
  request_id: string; origin: string; partner_id: string; partner: { partner_name?: string; country?: string; tier?: string };
  received_at: string; channel: string; country: string; scope: string; attachments: number; status: string;
  handled_by: string | null; missing_source: string; required: string[]; missing: string[]; present: string[];
  missing_not_in_required_list: string[]; completeness_pct: number | null; complete: boolean;
  dataset: { fields_missing_count: number; completeness_pct: number; first_response_hours: number | null;
    info_request_cycles: number; days_to_quote: number | null } | null;
  reproduction: { reproduced: boolean; app_pct: number; dataset_pct: number; reason: string } | null;
  draft_reply: { needed: boolean; text: string; fields: string[]; language?: string }; reply_note: string; replies: Reply[];
  route_proposal: { use_case: string; screen: string; owner: string; rule: string; label: string } | null; routes: Route[];
  attachments_note: string; label: string; config_label: string; triage_ms: number;
};
type Partner = { partner_id: string; partner_name: string; country: string };
type Config = { rows: { scope: string; field: string; times_missing_in_ptl_request_missing_field?: string; source?: string }[];
  required: Record<string, string[]>; label: string; edited: boolean };
type Check = { requests: number; missing_set_equals_rows: number; count_equals_rows: number; completeness_reproduced: number;
  not_reproduced: Record<string, { count: number; required_fields: number; reason: string; requests: string[] }>; note: string };
type Block = { requests: number; incomplete_on_arrival: number; median_first_reply_hours: number | null;
  mean_info_cycles: number | null; median_days_to_quote: number | null; days_to_quote_blank: number };
type Metrics = { overall: Block & { incomplete_share_pct: number }; by_scope: Record<string, Block>;
  by_month: (Block & { month: string })[]; info_cycles_distribution: Record<string, number>;
  most_missing_fields: { field: string; times: number }[]; label: string; data_label: string; brd_story: string };

export const UC4_SYNTH = "Synthetic partner-portal data (ptl_partner, ptl_request, ptl_request_missing_field). Simulated portal: nothing is received from or sent to a partner.";

function SynthNote() {
  return PRESENT ? null : <p className="small"><Badge cls="synthetic" /> {UC4_SYNTH}</p>;
}

/** UC4-TRIAGE: pick a request (or fill the simulated portal form), see what is missing, approve the reply, route it. */
export function Uc4Triage() {
  const [scope, setScope] = useState("");
  const [complete, setComplete] = useState("");
  const q = new URLSearchParams({ ...(scope && { scope }), ...(complete && { complete }) }).toString();
  const list = useResource<ReqList>(`/api/uc4/requests${q ? `?${q}` : ""}`, (d) => d.rows.length === 0);
  const [rid, setRid] = useSaved<string | null>("uc4-open", null);
  useEffect(() => { const r = takeOpenRef("uc4-triage"); if (r) setRid(r); }, []);
  const tri = useResource<Triage>(rid ? `/api/uc4/requests/${rid}` : null);
  const act = useAction();
  const [reason, setReason] = useState("");
  useEffect(() => {   // a notification opened while this page is already showing
    const on = () => { const r = takeOpenRef("uc4-triage"); if (r) setRid(r); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  return (
    <div>
      <h1>UC4: partner request triage (simulated portal)</h1>
      <p className="lead">
        Pick one of the 330 requests, or fill a new request on the simulated portal form. The app lists what is missing
        for the request's scope, scores completeness, drafts the reply for a person to approve (sending is simulated) and
        routes complete requests to UC1 to UC3.
      </p>
      <SynthNote />
      <div className="warn-box caveat" role="note">
        Attachments (FR-4-02): not demonstrable: no attachment files in the dataset (ptl_request holds an attachment count
        only). Nothing is extracted from attachments.
      </div>

      <div className="two-col">
        <section>
          <h2>Requests</h2>
          <div className="row">
            <label>Scope <select value={scope} onChange={(e) => setScope(e.target.value)}>
              <option value="">All</option>
              {list.state.status === "ok" && list.state.data.scopes.map((s) => <option key={s}>{s}</option>)}
            </select></label>
            <label>Complete on arrival <select value={complete} onChange={(e) => setComplete(e.target.value)}>
              <option value="">All</option><option value="yes">Complete</option><option value="no">Missing fields</option>
            </select></label>
          </div>
          <Resource state={list.state} what="the requests" empty="No request matches the filter.">
            {(d) => (
              <div className="scroll-box">
                <p className="small">{d.total} requests</p>
                <table className="grid">
                  <thead><tr><th>Request</th><th>Partner</th><th>Scope</th><th className="num">Missing</th><th>Status</th></tr></thead>
                  <tbody>{d.rows.map((r) => (
                    <tr key={r.request_id} className={r.request_id === rid ? "selected" : ""}>
                      <td><button className="link" onClick={() => setRid(r.request_id)}>{r.request_id}</button></td>
                      <td>{r.partner_name ?? r.partner_id}</td><td>{r.scope}</td>
                      <td className="num">{r.fields_missing_count}</td><td className="small">{r.status}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </Resource>
          <NewRequestForm onCreated={(id) => { list.reload(); setRid(id); }} />
        </section>

        <section>
          <h2>Triage</h2>
          {!rid && <p className="small">Pick a request on the left.</p>}
          {rid && (
            <Resource state={tri.state} what="the triage" empty="Nothing to show.">
              {(t) => (
                <div>
                  <p><b>{t.request_id}</b> ({t.origin}) from <b>{t.partner.partner_name ?? t.partner_id}</b>, {t.country},
                    {" "}{t.channel}, received {t.received_at}. Scope: <b>{t.scope}</b>. Attachments: {t.attachments} (count only).
                    {" "}<Badge cls="synthetic" /></p>
                  <p className="small">Triage took {t.triage_ms} ms on the server.</p>
                  <RequestQuotes requestId={t.request_id} />
                  <table className="grid">
                    <thead><tr><th>Required field ({t.scope})</th><th>On arrival</th></tr></thead>
                    <tbody>{t.required.map((f) => (
                      <tr key={f}><td>{f}</td><td>{t.missing.includes(f) ? <b className="bad">Missing</b> : "Present"}</td></tr>
                    ))}</tbody>
                  </table>
                  <p className="small">Required list: {t.config_label} <Badge cls="intertec_derived" />. Missing fields read from: {t.missing_source}.</p>
                  {t.missing_not_in_required_list.length > 0 && (
                    <div className="warn-box">Missing but not on the edited required list: {t.missing_not_in_required_list.join(", ")}</div>
                  )}
                  <p>Completeness: <b>{t.completeness_pct ?? "n/a"}%</b> ({t.present.length} of {t.required.length} required fields present)</p>
                  {t.reproduction && (
                    <p className={t.reproduction.reproduced ? "small" : "warn-box"}>
                      Dataset completeness_pct {t.reproduction.dataset_pct}%:{" "}
                      {t.reproduction.reproduced ? "reproduced." : `not reproduced. ${t.reproduction.reason}`}
                    </p>
                  )}
                  {t.dataset && (
                    <p className="small">Dataset history: first reply {t.dataset.first_response_hours ?? "n/a"} h, {t.dataset.info_request_cycles} information
                      cycle(s), {t.dataset.days_to_quote ?? "no"} days to quotation, status {t.status}, handled by {t.handled_by}.</p>
                  )}

                  <h3>Draft reply</h3>
                  {t.draft_reply.needed ? (
                    <>
                      <pre className="draft">{t.draft_reply.text}</pre>
                      <p className="small">{t.reply_note}</p>
                      <FeatureButton feature="UC4-TRIAGE" className="primary" disabled={act.busy}
                        onClick={async () => { if (await act.run(`/api/uc4/requests/${t.request_id}/reply/approve`, "POST", undefined,
                          "Approved. Sending simulated: no email sent.")) { tri.reload(); refreshNotes(); } }}>Approve and send (simulated)</FeatureButton>
                      <div className="row decline-row">
                        <input className="grow" value={reason} onChange={(e) => setReason(e.target.value)}
                          placeholder="Reason, if you decline the reply" aria-label="Reason for declining" />
                        <button type="button" className="danger" disabled={act.busy || !reason.trim()}
                          onClick={async () => { if (await act.run(`/api/uc4/requests/${t.request_id}/reply/decline`, "POST", { comment: reason },
                            "Declined. The partner desk is told why.")) { setReason(""); tri.reload(); refreshNotes(); } }}>Decline</button>
                      </div>
                    </>
                  ) : <p>Nothing is missing: no reply needed.</p>}
                  {t.replies.length > 0 && (
                    <table className="grid"><thead><tr><th>Approved by</th><th>Role</th><th>At</th><th>Status</th></tr></thead>
                      <tbody>{t.replies.map((r) => <tr key={r.id}><td>{userLabel(r.approved_by)}</td><td>{r.approved_role}</td><td>{r.approved_at}</td><td>{r.status}</td></tr>)}</tbody>
                    </table>
                  )}

                  <h3>Routing</h3>
                  {t.route_proposal ? (
                    <>
                      <p>Route to <b>{t.route_proposal.use_case}</b> ({t.route_proposal.screen}), owner <b>{t.route_proposal.owner}</b>.
                        {" "}<span className="small">{t.route_proposal.rule}</span> <Badge cls="stand_in" title="demo rule" /></p>
                      <FeatureButton feature="UC4-TRIAGE" disabled={act.busy}
                        onClick={async () => { if (await act.run(`/api/uc4/requests/${t.request_id}/route`, "POST", undefined, "Routed.")) tri.reload(); }}>
                        Route request</FeatureButton>
                    </>
                  ) : <p className="small">Only complete requests are routed.</p>}
                  {t.routes.map((r) => <p key={r.id} className="small">Routed to {r.use_case}, owner {r.owner}, by {r.routed_by} at {r.routed_at}.</p>)}
                  {act.view}
                  <p className="small">{t.attachments_note}</p>
                </div>
              )}
            </Resource>
          )}
        </section>
      </div>
    </div>
  );
}

function NewRequestForm({ onCreated }: { onCreated: (id: string) => void }) {
  const partners = useResource<{ rows: Partner[] }>("/api/uc4/partners");
  const cfg = useResource<Config>("/api/uc4/required-fields");
  const act = useAction();
  const [f, setF] = useState({ partner_id: "", country: "", scope: "", channel: "Portal", attachments: 0 });
  const [provided, setProvided] = useState<string[]>([]);
  const fields = cfg.state.status === "ok" && f.scope ? cfg.state.data.required[f.scope] ?? [] : [];
  return (
    <details className="card">
      <summary>New request on the simulated portal form</summary>
      <p className="small">A test request typed here; no real portal, mailbox or webhook. Tick the fields the partner supplied.</p>
      <div className="form-grid">
        <label>Partner <select value={f.partner_id} onChange={(e) => {
          const p = partners.state.status === "ok" ? partners.state.data.rows.find((x) => x.partner_id === e.target.value) : undefined;
          setF({ ...f, partner_id: e.target.value, country: p?.country ?? f.country });
        }}>
          <option value="">Choose...</option>
          {partners.state.status === "ok" && partners.state.data.rows.map((p) => <option key={p.partner_id} value={p.partner_id}>{p.partner_name}</option>)}
        </select></label>
        <label>Country <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} /></label>
        <label>Scope <select value={f.scope} onChange={(e) => { setF({ ...f, scope: e.target.value }); setProvided([]); }}>
          <option value="">Choose...</option>
          {cfg.state.status === "ok" && Object.keys(cfg.state.data.required).map((s) => <option key={s}>{s}</option>)}
        </select></label>
        <label>Channel <select value={f.channel} onChange={(e) => setF({ ...f, channel: e.target.value })}>
          <option>Portal</option><option>Email</option></select></label>
        <label>Attachments (count) <input type="number" min={0} value={f.attachments}
          onChange={(e) => setF({ ...f, attachments: Number(e.target.value) })} /></label>
      </div>
      {fields.map((x) => (
        <label key={x} className="check"><input type="checkbox" checked={provided.includes(x)}
          onChange={(e) => setProvided(e.target.checked ? [...provided, x] : provided.filter((y) => y !== x))} /> {x}</label>
      ))}
      <FeatureButton feature="UC4-TRIAGE" className="primary" disabled={act.busy || !f.partner_id || !f.scope}
        onClick={async () => {
          const r = await act.run<Triage>("/api/uc4/requests", "POST", { ...f, provided }, "Request added.");
          if (r) onCreated(r.request_id);
        }}>Submit to the simulated portal</FeatureButton>
      {act.view}
    </details>
  );
}

/** UC4-TRIAGE (FR-4-03): the editable required-field list, and the check of the missing fields against the dataset. */
export function Uc4Fields() {
  const cfg = useResource<Config>("/api/uc4/required-fields");
  const chk = useResource<Check>("/api/uc4/completeness-check");
  const act = useAction();
  const [text, setText] = useState<Record<string, string> | null>(null);
  const [comment, setComment] = useState("");
  return (
    <div>
      <h1>UC4: required fields per scope</h1>
      <p className="lead">The list each request is checked against (FR-4-03). One field per line; saving is audited.</p>
      <SynthNote />
      <Resource state={cfg.state} what="the required fields" empty="Nothing to show.">
        {(d) => {
          const cur = text ?? Object.fromEntries(Object.entries(d.required).map(([s, fs]) => [s, fs.join("\n")]));
          return (
            <div>
              <p><Badge cls="intertec_derived" /> {d.label}{d.edited ? " (edited in this demo; reset restores the file)" : ""}</p>
              <div className="two-col">
                {Object.keys(cur).map((s) => (
                  <label key={s} className="block">{s} ({cur[s].split("\n").filter(Boolean).length} fields)
                    <textarea rows={11} value={cur[s]} onChange={(e) => setText({ ...cur, [s]: e.target.value })} /></label>
                ))}
              </div>
              <label>Reason for the change <input value={comment} onChange={(e) => setComment(e.target.value)} /></label>
              <FeatureButton feature="UC4-TRIAGE" className="primary" disabled={act.busy || !text}
                onClick={async () => {
                  const rows = Object.entries(cur).flatMap(([scope, v]) => v.split("\n").map((x) => x.trim()).filter(Boolean).map((field) => ({ scope, field })));
                  if (await act.run("/api/uc4/required-fields", "PUT", { rows, comment }, "Saved and audited.")) { setText(null); cfg.reload(); chk.reload(); }
                }}>Save the list</FeatureButton>
              {act.view}
            </div>
          );
        }}
      </Resource>
      <h2>Check against the dataset (all 330 requests)</h2>
      <Resource state={chk.state} what="the check" empty="Nothing to show.">
        {(c) => (
          <div>
            <ul>
              <li>Missing-field set equals the ptl_request_missing_field rows: <b>{c.missing_set_equals_rows} of {c.requests}</b></li>
              <li>fields_missing_count equals those rows: <b>{c.count_equals_rows} of {c.requests}</b></li>
              <li>completeness_pct reproduced: <b>{c.completeness_reproduced} of {c.requests}</b></li>
            </ul>
            {Object.entries(c.not_reproduced).map(([s, v]) => (
              <div key={s} className="warn-box"><b>{s}: {v.count} not reproduced.</b> {v.reason}
                <div className="small">{v.requests.join(", ")}</div></div>
            ))}
            <p className="small">{c.note}</p>
          </div>
        )}
      </Resource>
    </div>
  );
}

/** UC4-METRICS (FR-4-06): first reply time, information cycles, days to quotation, from the synthetic history. */
export function Uc4Metrics() {
  const m = useResource<Metrics>("/api/uc4/metrics");
  const fmt = (x: number | null) => (x === null ? "n/a" : String(x));
  return (
    <div>
      <h1>UC4: request metrics</h1>
      <Resource state={m.state} what="the metrics" empty="Nothing to show.">
        {(d) => (
          <div>
            <p className="lead">{d.label}.</p>
            <p className="small"><Badge cls="synthetic" /> {d.data_label}</p>
            <div className="kpis">
              <div className="kpi"><div className="kpi-v">{d.overall.requests}</div><div className="kpi-l">requests</div></div>
              <div className="kpi"><div className="kpi-v">{d.overall.incomplete_share_pct}%</div><div className="kpi-l">incomplete on arrival</div></div>
              <div className="kpi"><div className="kpi-v">{fmt(d.overall.median_first_reply_hours)} h</div><div className="kpi-l">median first reply</div></div>
              <div className="kpi"><div className="kpi-v">{fmt(d.overall.mean_info_cycles)}</div><div className="kpi-l">mean information cycles</div></div>
              <div className="kpi"><div className="kpi-v">{fmt(d.overall.median_days_to_quote)}</div><div className="kpi-l">median days to quotation</div></div>
            </div>
            <p className="small">For comparison, {d.brd_story}.</p>
            <h2>By scope</h2>
            <table className="grid">
              <thead><tr><th>Scope</th><th className="num">Requests</th><th className="num">Incomplete</th><th className="num">Median first reply (h)</th>
                <th className="num">Mean cycles</th><th className="num">Median days to quote</th><th className="num">Not quoted</th></tr></thead>
              <tbody>{Object.entries(d.by_scope).map(([s, b]) => (
                <tr key={s}><td>{s}</td><td className="num">{b.requests}</td><td className="num">{b.incomplete_on_arrival}</td>
                  <td className="num">{fmt(b.median_first_reply_hours)}</td><td className="num">{fmt(b.mean_info_cycles)}</td>
                  <td className="num">{fmt(b.median_days_to_quote)}</td><td className="num">{b.days_to_quote_blank}</td></tr>
              ))}</tbody>
            </table>
            <h2>Information cycles</h2>
            <p>{Object.entries(d.info_cycles_distribution).map(([k, v]) => `${k} cycle(s): ${v}`).join("; ")}</p>
            <h2>Most often missing</h2>
            <table className="grid"><thead><tr><th>Field</th><th className="num">Times missing</th></tr></thead>
              <tbody>{d.most_missing_fields.map((x) => <tr key={x.field}><td>{x.field}</td><td className="num">{x.times}</td></tr>)}</tbody>
            </table>
            <h2>By month received</h2>
            <table className="grid">
              <thead><tr><th>Month</th><th className="num">Requests</th><th className="num">Incomplete</th><th className="num">Median first reply (h)</th>
                <th className="num">Median days to quote</th></tr></thead>
              <tbody>{d.by_month.map((b) => (
                <tr key={b.month}><td>{b.month}</td><td className="num">{b.requests}</td><td className="num">{b.incomplete_on_arrival}</td>
                  <td className="num">{fmt(b.median_first_reply_hours)}</td><td className="num">{fmt(b.median_days_to_quote)}</td></tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </Resource>
    </div>
  );
}
