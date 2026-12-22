// UC5 ERP assistant screens: the approved question bank only, on the synthetic ERP. No language model.
import { useState } from "react";
import { Badge } from "../components/Badge";
import { Resource, useResource } from "../features";
import { FeatureButton, useAction } from "./common";
import { userLabel } from "../userLabel";

type AstUser = { user_id: string; role: string; display_name: string; can_see_margin: string; can_see_all_customers: string };
type Interp = { id: string; area: string; rule: string; basis: string; status: string };
type BankQ = { question_id: string; primary_role: string; question: string; main_table: string; logic: string;
  needs: string | null; customer_scoped: string; rule_basis: string; derived: string | null; interpretations: Interp[]; chart: unknown };
type Bank = { questions: BankQ[]; as_of: string; label: string; bench_label: string; users: AstUser[];
  user_salesrep: { user_id: string; salesrep_id: string; rule: string }[] };
type Cell = string | number | null;
type Answer = {
  status: "answered" | "refused" | "confirm" | "outside_bank"; message?: string; rule?: string; question_id?: string; question?: string;
  match?: { match: string | null; score: number; candidates: { question_id: string; question: string; score: number }[]; note: string };
  columns?: string[]; rows?: Record<string, Cell>[]; row_count?: number; sql?: string; params?: Record<string, Cell>;
  tables?: string[]; filters?: string[]; interpretations?: Interp[]; derived?: string | null; query_ms?: number; total_ms?: number;
  ask_id?: number; read_only?: string; as_of?: string; source?: string; prism_sql?: string | null;
  alt?: { as_of: string; columns: string[]; rows: Record<string, Cell>[]; row_count: number; params: Record<string, Cell> } | null;
  alt_note?: string | null;
  empty?: { message: string; where: string; params: Record<string, Cell>; filters: string[]; reason: string | null } | null;
};
type Log = { refusals: { id: number; at: string; app_user: string; ast_user: string; ast_role: string; question_id: string; rule: string }[] };
type Bench = { results: { question_id: string; question: string; asked_as: string; passed: boolean; detail: string; rows: number;
  reference_rows: number; ms: number }[]; passed: number; total: number; median_ms: number; worst_ms: number; brd_target: string;
  label: string; as_of: string; reference: string; empty: string[]; empty_note: string; ran_at: string;
  alt_as_of: string; alt_passed: number; alt_source: string; alt_differs: string[] };
type History = { label: string; rows: number; first: string; last: string; scenarios: string[];
  by_question: { question_id: string; asked: number; answered: number; blocked: number }[];
  simulated_latency_ms: { median: number; worst: number }; simulated_feedback: Record<string, number> };

export const UC5_SYNTH = "Synthetic ERP (adam_erp) and assistant tables (ast_user, ast_question_bank). Approved question bank: 20 questions. Questions in your own words: UC5 > Chat with the data.";

function interpText(i: Interp) { return `${i.id} (${i.status}): ${i.rule}`; }

/** UC5-ASSISTANT: ask a bank question as an assistant user; the role rules run before the query. */
export function Uc5Ask() {
  const bank = useResource<Bank>("/api/uc5/bank");
  const log = useResource<Log>("/api/uc5/log");
  const act = useAction();
  const [user, setUser] = useState("U001");
  const [qid, setQid] = useState("");
  const [text, setText] = useState("");
  const [ans, setAns] = useState<Answer | null>(null);
  const [voted, setVoted] = useState<string | null>(null);

  const ask = async (body: { question_id?: string; text?: string }) => {
    setVoted(null);
    const r = await act.run<Answer>("/api/uc5/ask", "POST", { ast_user_id: user, ...body });
    if (r) { setAns(r); log.reload(); }
  };

  return (
    <div>
      <h1>UC5: ERP assistant (approved question bank)</h1>
      <p className="lead">Ask one of the 20 approved questions as an assistant user. The user's role rules are checked before the
        query runs; a refused question names the rule and is logged. Every answer shows its tables, filters and query.</p>
      <p className="small"><Badge cls="synthetic" /> {UC5_SYNTH}</p>
      <Resource state={bank.state} what="the question bank" empty="Nothing to show.">
        {(b) => {
          const u = b.users.find((x) => x.user_id === user);
          const rep = b.user_salesrep.find((x) => x.user_id === user);
          return (
            <div>
              <p className="small">Answers are as of {b.as_of} (the ERP snapshot date). Question bank: Intertec's draft <Badge cls="stand_in" />.</p>
              <div className="form-grid">
                <label>Ask as <select value={user} onChange={(e) => setUser(e.target.value)}>
                  {b.users.map((x) => <option key={x.user_id} value={x.user_id}>{x.user_id} {x.display_name} ({x.role})</option>)}
                </select></label>
                <label>Bank question <select value={qid} onChange={(e) => setQid(e.target.value)}>
                  <option value="">Choose...</option>
                  {b.questions.map((q) => <option key={q.question_id} value={q.question_id}>{q.question_id} {q.question}</option>)}
                </select></label>
              </div>
              {u && <p className="small">{u.role}: can_see_margin {u.can_see_margin}, can_see_all_customers {u.can_see_all_customers}
                {u.can_see_all_customers !== "True" && (rep?.salesrep_id ? `; own customers = sales rep ${rep.salesrep_id} (${rep.rule})` : "; no linked sales rep")}
                {" "}(ast_user.csv, synthetic).</p>}
              <FeatureButton feature="UC5-ASSISTANT" className="primary" disabled={act.busy || !qid} onClick={() => ask({ question_id: qid })}>Ask</FeatureButton>
              <div className="row">
                <label className="grow">Or type a question (matched to the closest bank question; you confirm)
                  <input value={text} onChange={(e) => setText(e.target.value)} /></label>
                <FeatureButton feature="UC5-ASSISTANT" disabled={act.busy || !text.trim()} onClick={() => ask({ text })}>Match</FeatureButton>
              </div>
            </div>
          );
        }}
      </Resource>
      {act.view}
      {ans && <AnswerView a={ans} voted={voted} onConfirm={(id) => { setQid(id); ask({ question_id: id, text }); }}
        onVote={async (v) => { if (ans.ask_id && await act.run(`/api/uc5/answers/${ans.ask_id}/feedback`, "POST", { vote: v }, "Feedback recorded and audited.")) setVoted(v); }} />}

      <h2>Refusals logged by this app</h2>
      <Resource state={log.state} what="the refusal log" empty="Nothing to show.">
        {(l) => l.refusals.length === 0 ? <p className="small">No refusal yet.</p> : (
          <table className="grid"><thead><tr><th>At</th><th>App user</th><th>Assistant user</th><th>Role</th><th>Question</th><th>Rule</th></tr></thead>
            <tbody>{l.refusals.map((r) => <tr key={r.id}><td>{r.at}</td><td>{userLabel(r.app_user)}</td><td>{r.ast_user}</td><td>{r.ast_role}</td>
              <td>{r.question_id}</td><td className="small">{r.rule}</td></tr>)}</tbody></table>
        )}
      </Resource>
    </div>
  );
}

function AnswerView({ a, voted, onConfirm, onVote }: { a: Answer; voted: string | null; onConfirm: (id: string) => void; onVote: (v: string) => void }) {
  if (a.status === "outside_bank") return <div className="warn-box" role="status">{a.message}</div>;
  if (a.status === "confirm" && a.match?.match) {
    const c = a.match.candidates[0];
    return (
      <div className="card">
        <p>Closest bank question: <b>{c.question_id} {c.question}</b> (word overlap {a.match.score}).</p>
        <p className="small">{a.match.note}</p>
        <button className="primary" onClick={() => onConfirm(a.match!.match!)}>Yes, run {c.question_id}</button>
      </div>
    );
  }
  if (a.status === "refused") return <div className="error" role="alert">{a.question_id}: {a.message}</div>;
  return (
    <div className="card">
      <h2>{a.question_id}: {a.question}</h2>
      <p className="small"><Badge cls="synthetic" /> {a.row_count} row(s); query {a.query_ms} ms, total {a.total_ms} ms; as of {a.as_of}. {a.read_only}.</p>
      {a.source === "prism" && <p className="small"><span className="status status-done">Data platform</span> Answered live from the silver tables through Trino, read-only.</p>}
      {a.rows && a.rows.length > 0 ? (
        <div className="scroll-box">
          <table className="grid"><thead><tr>{a.columns!.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{a.rows.map((r, i) => <tr key={i}>{a.columns!.map((c) => <td key={c} className={typeof r[c] === "number" ? "num" : ""}>{r[c] ?? ""}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : a.empty ? (
        <div className="notice" role="status">
          <b>{a.empty.message}</b>
          <div className="small">Filters used: <code>{a.empty.where}</code>{Object.keys(a.empty.params).length > 0 && <> with {JSON.stringify(a.empty.params)}</>}</div>
          {a.empty.filters.map((f) => <div key={f} className="small">{f}</div>)}
          {a.empty.reason && <div className="small">Why: {a.empty.reason}</div>}
        </div>
      ) : null}
      {a.question_id === "QB20" && a.rows && <SeriesChart rows={a.rows} />}
      {a.alt ? (
        <div className="warn-box">
          <b>As of {a.alt.as_of}: a different answer.</b> <span className="small">{a.alt_note}</span>
          {a.alt.rows.length > 0 ? (
            <div className="scroll-box">
              <table className="grid"><thead><tr>{a.alt.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>{a.alt.rows.map((r, i) => <tr key={i}>{a.alt!.columns.map((c) => <td key={c} className={typeof r[c] === "number" ? "num" : ""}>{r[c] ?? ""}</td>)}</tr>)}</tbody>
              </table>
            </div>
          ) : <p>No rows at this date ({a.alt.as_of}).</p>}
        </div>
      ) : a.alt_note ? <p className="small">{a.alt_note}</p> : null}
      <h3>Source</h3>
      <p>Tables: {a.tables!.join(", ")}</p>
      <p>Filters: {a.filters!.length ? a.filters!.join("; ") : "none beyond the query"}</p>
      {a.derived && <p className="warn-box">{a.derived}</p>}
      <pre className="draft">{a.prism_sql ?? a.sql}</pre>
      <p className="small">Parameters: {JSON.stringify(a.params)}</p>
      {a.interpretations!.length > 0 && <ul className="small">{a.interpretations!.map((i) => <li key={i.id}>{interpText(i)}</li>)}</ul>}
      <div className="row">
        <span>Was this answer useful?</span>
        <FeatureButton feature="UC5-ASSISTANT" disabled={!!voted} onClick={() => onVote("up")}>Thumbs up</FeatureButton>
        <FeatureButton feature="UC5-ASSISTANT" disabled={!!voted} onClick={() => onVote("down")}>Thumbs down</FeatureButton>
        {voted && <span className="small">Recorded: {voted}</span>}
      </div>
    </div>
  );
}

/** FR-5-05 (Should): order intake by month as a simple inline bar chart, one bar per scope. */
function SeriesChart({ rows }: { rows: Record<string, Cell>[] }) {
  const months = [...new Set(rows.map((r) => String(r.month)))].sort();
  const scopes = [...new Set(rows.map((r) => String(r.scope)))].sort();
  const val = (m: string, s: string) => Number(rows.find((r) => r.month === m && r.scope === s)?.order_value_aed ?? 0);
  const max = Math.max(1, ...rows.map((r) => Number(r.order_value_aed)));
  const w = 18, h = 160, gap = 6;
  const tones = ["var(--c-uc1b)", "var(--c-uc1a)"];
  return (
    <figure className="chart">
      <svg width={months.length * (scopes.length * w + gap) + 40} height={h + 40} role="img" aria-label="Order intake by month">
        {months.map((m, i) => scopes.map((s, j) => {
          const v = val(m, s), bh = (v / max) * h, x = 30 + i * (scopes.length * w + gap) + j * w;
          return <rect key={m + s} x={x} y={h - bh + 5} width={w - 2} height={bh} fill={tones[j % 2]}><title>{`${m} ${s}: AED ${v.toLocaleString()}`}</title></rect>;
        }))}
        {months.map((m, i) => i % 3 === 0 && <text key={m} x={30 + i * (scopes.length * w + gap)} y={h + 22} fontSize="10">{m}</text>)}
      </svg>
      <figcaption className="small">{scopes.map((s, j) => <span key={s} style={{ color: tones[j % 2] }}>{"\u25A0"} {s} </span>)} Order value (AED) by month; synthetic.</figcaption>
    </figure>
  );
}

/** UC5-BENCHMARK (FR-5-04): ask all 20 questions as their role and compare with the independent reference. */
export function Uc5Benchmark() {
  const act = useAction();
  const [b, setB] = useState<Bench | null>(null);
  return (
    <div>
      <h1>UC5: benchmark of the 20 bank questions</h1>
      <p className="lead">Asks every bank question as the first assistant user of its role and compares the rows with a reference
        computed separately (plain Python over the raw CSVs, nothing imported from the app). Run here, or with
        tools/uc5_benchmark.py; there is no nightly schedule.</p>
      <p className="warn-box"><Badge cls="intertec_derived" /> Reference computed by Intertec, not Beta's expected answers (BRD Q6 open).</p>
      <FeatureButton feature="UC5-BENCHMARK" className="primary" disabled={act.busy}
        onClick={async () => { const r = await act.run<Bench>("/api/uc5/benchmark", "POST"); if (r) setB(r); }}>Run the benchmark</FeatureButton>
      {act.view}
      {b && (
        <div>
          <div className="kpis">
            <div className="kpi"><div className="kpi-v">{b.passed} / {b.total}</div><div className="kpi-l">equal to the reference</div></div>
            <div className="kpi"><div className="kpi-v">{b.median_ms} ms</div><div className="kpi-l">median answer (BRD: under 5 s)</div></div>
            <div className="kpi"><div className="kpi-v">{b.worst_ms} ms</div><div className="kpi-l">worst answer</div></div>
          </div>
          <p className="small">{b.label}. As of {b.as_of}; run at {b.ran_at}. Reference: {b.reference}.</p>
          <p className="warn-box">Also run as of {b.alt_as_of} ({b.alt_source}): {b.alt_passed} / {b.total} equal to the reference on that date.
            Answers that change with the date: {b.alt_differs.join(", ")}.</p>
          {b.empty.length > 0 && <p className="warn-box">Empty answers: {b.empty.join(", ")}. {b.empty_note}</p>}
          <table className="grid">
            <thead><tr><th>Question</th><th>Asked as</th><th className="num">Rows</th><th className="num">Reference rows</th><th>Result</th><th className="num">ms</th></tr></thead>
            <tbody>{b.results.map((r) => (
              <tr key={r.question_id}><td>{r.question_id} {r.question}</td><td>{r.asked_as}</td><td className="num">{r.rows}</td>
                <td className="num">{r.reference_rows}</td><td className={r.passed ? "" : "bad"}>{r.passed ? "Equal" : "Different"}: {r.detail}</td>
                <td className="num">{r.ms}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/** UC5-HISTORY: the 1,150 rows of ast_query_log, shown only as a simulated history. */
export function Uc5History() {
  const h = useResource<History>("/api/uc5/history");
  return (
    <div>
      <h1>UC5: simulated history</h1>
      <Resource state={h.state} what="the simulated history" empty="Nothing to show.">
        {(d) => (
          <div>
            <p className="warn-box"><Badge cls="synthetic" /> {d.label}.</p>
            <p>{d.rows} simulated questions from {d.first} to {d.last} (scenario {d.scenarios.join(", ")}). Simulated latency:
              median {d.simulated_latency_ms.median} ms, worst {d.simulated_latency_ms.worst} ms. Simulated feedback:{" "}
              {Object.entries(d.simulated_feedback).map(([k, v]) => `${k || "none"} ${v}`).join(", ")}.</p>
            <table className="grid"><thead><tr><th>Question</th><th className="num">Asked</th><th className="num">Answered</th><th className="num">Blocked by an access rule</th></tr></thead>
              <tbody>{d.by_question.map((q) => <tr key={q.question_id}><td>{q.question_id}</td><td className="num">{q.asked}</td>
                <td className="num">{q.answered}</td><td className="num">{q.blocked}</td></tr>)}</tbody></table>
          </div>
        )}
      </Resource>
    </div>
  );
}
