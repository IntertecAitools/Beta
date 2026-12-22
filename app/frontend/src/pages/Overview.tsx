import { PRESENT } from "../present";
// Home: one card per use case with its real build status, recent quotations and a summary from the app's own data.
// Nothing here is invented: statuses come from docs/feature_status.csv, figures from /api/uc3/quotes.
import { Meta, Project, Step } from "../api";
import { Badge } from "../components/Badge";
import { GROUP_ICONS, IconArrow, IconChart, IconClock } from "../components/Icons";
import { FlagBadge, Resource, useApp, useResource } from "../features";
import { ERP_GROUP, NAV } from "../nav";
import { fmt } from "./Uc3Costing";

type QuoteRow = {
  id: string; quote_no: string; version: number; status: string; created_at: string; label: string | null;
  submitted_total: string | null; approved_at: string | null;
};

const CARDS = [
  { group: "uc1a", uc: "UC1A", title: "Quantity take-off", main: "UC1A-DXF", tone: "uc1a" },
  { group: "uc1b", uc: "UC1B", title: "Air outlet selection", main: "UC1B-GRILLES", tone: "uc1b" },
  { group: "uc2", uc: "UC2", title: "Floor schedules", main: "UC2-SCH", tone: "uc2" },
  { group: "uc3", uc: "UC3", title: "Costing and approval", main: "UC3-COSTING", tone: "uc3" },
  { group: "uc4", uc: "UC4", title: "Partner request triage", main: "UC4-TRIAGE", tone: "uc4",
    text: PRESENT ? "Captures partner requests, lists the missing fields per scope, drafts the reply for a person to approve and routes complete requests to UC1, UC2 or UC3." : "Simulated portal on synthetic partner requests: lists the missing fields per scope, drafts the reply for a person to approve (sending simulated) and routes complete requests. Attachment reading is not demonstrable (no attachment files)." },
  { group: "uc5", uc: "UC5", title: "ERP assistant", main: "UC5-ASSISTANT", tone: "uc5",
    text: PRESENT ? "Answers ERP questions in plain English from Beta's data and documents: read-only queries, role rules before each query, a cited source for every fact, and every question logged." : "Approved question bank on the synthetic ERP: 20 read-only queries, role rules before each query, refusals logged, a benchmark against a reference computed by Intertec. Questions in your own words: chat with the data (Claude on Amazon Bedrock), every fact cited." },
];

export function Overview({ steps, project, meta, go }: {
  steps: Step[]; project: Project | null; meta: Meta | null; go: (id: string) => void;
}) {
  const { features } = useApp();
  const quotes = useResource<QuoteRow[]>("/api/uc3/quotes");

  return (
    <div className="home">
      <section className="hero">
        <h1>Take-off, selection, schedules and costing</h1>
        {PRESENT ? <p className="lead">Design-to-quote for Beta Industrial: drawing take-off, HVAC selection, floor schedules, costing and approval, partner requests and the ERP assistant, on Beta's own data platform.</p> : <p className="lead">A working proof on Beta's stand-in and synthetic data. The UC1A drawings (Saffron Heights, fictional, PR0001 in the demo dataset)
          and the SP-01 schedule and quotation are different buildings and are not linked.</p>}
        {project && (
          <p className="lead">
            Project <b>{project.project_id}</b>: {project.project_name} <Badge cls={project.class} />
            <br /><span className="small">{project.role}</span>
          </p>
        )}
      </section>

      <section className="uc-cards">
        {CARDS.map((c) => {
          const group = [...NAV, ERP_GROUP].find((g) => g.id === c.group)!;
          const Icon = GROUP_ICONS[c.group];
          const first = group.items.find((i) => i.features.some((f) => features[f]?.status !== "NOT-BUILT")) ?? group.items[0];
          const summary = steps.find((s) => s.uc === c.uc)?.summary ?? ("text" in c ? c.text : "");
          const all = group.items.flatMap((i) => i.features);
          const notBuilt = all.filter((f) => features[f]?.status === "NOT-BUILT").length;
          const main = features[c.main];
          return (
            <article key={c.group} className={`uc-card tone-${c.tone}`}>
              <div className="uc-head">
                <span className="uc-icon"><Icon size={34} /></span>
                <div><div className="uc-code">{c.uc}</div><div className="uc-title">{c.title}</div></div>
              </div>
              <p className="uc-text">{summary}</p>
              <button className="uc-start" onClick={() => go(first.id)}>Start {c.uc} <IconArrow size={16} /></button>
              <div className="uc-status">
                {main ? <FlagBadge status={main.status} /> : <span className="small">Status loading...</span>}
                <span className="small">{main?.name}</span>
                {!PRESENT && notBuilt > 0 && <div className="small">{notBuilt} of {all.length} features in this area not built yet</div>}
              </div>
            </article>
          );
        })}
      </section>

      <section className="home-row">
        <div className="card">
          <div className="card-head">
            <h2><IconClock size={20} /> Recent quotations</h2>
            <a href="#uc3-approval" onClick={(e) => { e.preventDefault(); go("uc3-approval"); }}>View all <IconArrow size={14} /></a>
          </div>
          <Resource state={quotes.state} what="quotations" empty={<>No quotations yet. Create one on <a href="#uc3-costing">Costing and quotation</a> or from a demo scenario.</>}>
            {(rows) => (
              <table className="grid clean">
                <thead><tr><th>Quotation</th><th>Created (UTC)</th><th>Status</th><th className="num">Total (AED)</th><th /></tr></thead>
                <tbody>{rows.slice(0, 5).map((r) => (
                  <tr key={r.id}>
                    <td><b>{r.quote_no}</b> v{r.version}<div className="small">{r.label}</div></td>
                    <td className="small">{r.created_at.replace("T", " ").slice(0, 16)}</td>
                    <td><span className={`pill pill-${r.status.toLowerCase().replace(/\s+/g, "-")}`}>{r.status}</span></td>
                    <td className="num">{r.submitted_total ? fmt(r.submitted_total) : <span className="small">not submitted</span>}</td>
                    <td><button onClick={() => go("uc3-approval")}>View</button></td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </Resource>
        </div>

        <div className="card">
          <div className="card-head"><h2><IconChart size={20} /> Quotation summary</h2></div>
          <Resource state={quotes.state} what="the summary" empty="No quotations yet, so there is nothing to sum up.">
            {(rows) => {
              const latest = rows.find((r) => r.submitted_total);
              const count = (s: string) => rows.filter((r) => r.status === s).length;
              return (
                <>
                  <div className="big-figure">{latest ? `AED ${fmt(latest.submitted_total)}` : "-"}</div>
                  <div className="small center">{latest ? `Latest submitted: ${latest.quote_no} v${latest.version} (${latest.status})` : "No quotation submitted yet"}</div>
                  <div className="stats">
                    <div><b>{rows.length}</b><span>Quotations</span></div>
                    <div><b>{count("Approved")}</b><span>Approved</span></div>
                    <div><b>{count("Pending approval")}</b><span>Pending</span></div>
                  </div>
                  {!PRESENT && <p className="small">Totals are the demo's arithmetic on partly demo-default quantities; not a Beta offer.</p>}
                  <p className="small">This is the app's own summary of its quotations, not dashboard D3.</p>
                </>
              );
            }}
          </Resource>
        </div>
      </section>

      <p className="small">
        UC1A counts symbols; the SCH columns are by space type, which the BRD fills from approved sensor redesigns (UC1A step 2,
        not built here; Beta's approved typical floor is LAY00001). UC1B is the HVAC track and does not feed the SCH.
      </p>
      {meta && (
        <div className="card">
          <h2>Known limits</h2>
          <ul className="limits">{meta.known_limits.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
