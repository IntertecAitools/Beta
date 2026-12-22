import { useSaved } from "../saved";
// UC5 chat with the data: questions in plain English, answered by Claude on Amazon Bedrock from Beta data and
// Beta's documents. Every fact carries a citation [S1]; clicking it opens the source (query and rows, or passage).
import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { Resource, useResource } from "../features";
import { FeatureButton, useAction } from "./common";

type ChatStatus = { configured: boolean; model: string | null; region: string | null; documents: number; passages: number; tables: number; views: number };
type BankUsers = { users: { user_id: string; role: string; display_name: string; can_see_margin: string; can_see_all_customers: string }[] };
export type ChatSource = {
  id: string; kind: "data" | "document"; title: string;
  sql?: string; engine?: string; tables?: string[]; filters?: string[]; columns?: string[]; rows?: unknown[][]; row_count?: number;
  file?: string; section?: string; text?: string;
};
export type ChatReply = {
  id: number; answer: string; sources: ChatSource[]; cited: string[]; model: string | null; ms: number; failed: boolean;
  steps: { tool: string; input: Record<string, unknown>; outcome: string; detail: string | null }[];
  checked: { figures: number; unsupported: string[] };
};
type Turn = { role: "user"; text: string } | { role: "assistant"; reply: ChatReply };

const SUGGESTIONS = [
  "Which invoices are more than 90 days overdue, and what is the total?",
  "Which of my customers has the most open quotations?",
  "How many KNX presence detectors are in stock, and how many weeks of cover is that?",
  "How is the AR ageing dashboard calculated?",
  "What does use case 4 do for partner requests?",
];

/** Inline text: **bold**, `code` and [S1] / [S1, S2] citation chips. */
function inline(text: string, onCite: (id: string) => void, cited: Set<string>): ReactNode[] {
  const out: ReactNode[] = [];
  const rx = /(\*\*[^*]+\*\*|`[^`]+`|\[S\d+(?:\s*,\s*S\d+)*\])/g;
  let last = 0, m: RegExpExecArray | null, k = 0;
  while ((m = rx.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith("**")) out.push(<b key={k++}>{t.slice(2, -2)}</b>);
    else if (t.startsWith("`")) out.push(<code key={k++}>{t.slice(1, -1)}</code>);
    else for (const id of t.slice(1, -1).split(/\s*,\s*/)) {
      out.push(<button key={k++} type="button" className={`cite${cited.has(id) ? "" : " cite-missing"}`} onClick={() => onCite(id)}
        title={`Show source ${id}`}>{id}</button>);
    }
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

/** The small Markdown the model writes: paragraphs, bullet lists and pipe tables. */
export function Answer({ text, onCite, cited }: { text: string; onCite: (id: string) => void; cited: Set<string> }) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  for (let i = 0; i < lines.length;) {
    const l = lines[i];
    if (l.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      const [head, ...body] = rows;
      blocks.push(<table key={i} className="grid compact"><thead><tr>{head.map((h, j) => <th key={j}>{inline(h, onCite, cited)}</th>)}</tr></thead>
        <tbody>{body.map((r, j) => <tr key={j}>{r.map((c, n) => <td key={n} className={/^-?[\d,.]+$/.test(c) ? "num" : ""}>{inline(c, onCite, cited)}</td>)}</tr>)}</tbody></table>);
    } else if (/^\s*[-*] /.test(l)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*] /.test(lines[i])) items.push(lines[i++].replace(/^\s*[-*] /, ""));
      blocks.push(<ul key={i}>{items.map((t, j) => <li key={j}>{inline(t, onCite, cited)}</li>)}</ul>);
    } else if (/^#{1,4} /.test(l)) {
      blocks.push(<h3 key={i}>{inline(l.replace(/^#+ /, ""), onCite, cited)}</h3>); i++;
    } else if (l.trim()) {
      blocks.push(<p key={i}>{inline(l, onCite, cited)}</p>); i++;
    } else i++;
  }
  return <div className="chat-answer">{blocks}</div>;
}

function SourceCard({ s, open }: { s: ChatSource; open: boolean }) {
  return (
    <details className="panel source-card" open={open} id={`src-${s.id}`}>
      <summary><span className="cite">{s.id}</span> <b>{s.kind === "data" ? "Data" : "Document"}</b>: {s.title}
        {s.kind === "data" && <span className="small"> ({s.row_count} rows, {s.engine})</span>}
        {s.kind === "document" && <span className="small"> ({s.section})</span>}</summary>
      {s.kind === "data" ? (<>
        <p className="small">Tables: {(s.tables ?? []).join(", ") || "-"}{(s.filters ?? []).length > 0 && <> · Filters: {s.filters!.join("; ")}</>}</p>
        {s.sql && <pre className="sql">{s.sql}</pre>}
        {(s.rows ?? []).length > 0 && <div className="scroll"><table className="grid compact">
          <thead><tr>{s.columns!.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{s.rows!.slice(0, 25).map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>{v === null ? "" : String(v)}</td>)}</tr>)}</tbody>
        </table>{(s.row_count ?? 0) > 25 && <p className="small">First 25 of {s.row_count} rows.</p>}</div>}
      </>) : (<>
        <p className="small">{s.file}</p>
        <blockquote className="excerpt">{s.text}</blockquote>
      </>)}
    </details>
  );
}

function ReplyView({ r }: { r: ChatReply }) {
  const [focus, setFocus] = useState<string | null>(null);
  const cited = new Set(r.sources.map((s) => s.id));
  const onCite = (id: string) => { setFocus(id); setTimeout(() => document.getElementById(`src-${id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 0); };
  const shown = r.sources.filter((s) => r.cited.includes(s.id));
  const rest = r.sources.filter((s) => !r.cited.includes(s.id));
  return (
    <div className="chat-bubble assistant">
      <Answer text={r.answer} onCite={onCite} cited={cited} />
      {!r.failed && <p className="small check">
        {r.checked.unsupported.length === 0
          ? <><span className="status status-done">Checked</span> {r.checked.figures} figure{r.checked.figures === 1 ? "" : "s"} found in the cited sources.</>
          : <><span className="status status-failed">Check</span> Not found in a cited source: {r.checked.unsupported.join(", ")}.</>}
        {" "}{r.model} · {(r.ms / 1000).toFixed(1)} s</p>}
      {shown.length > 0 && <div className="sources"><b>Sources</b>{shown.map((s) => <SourceCard key={s.id} s={s} open={focus === s.id} />)}</div>}
      {(r.steps.length > 0 || rest.length > 0) && <details className="small"><summary>How it was answered ({r.steps.length} step{r.steps.length === 1 ? "" : "s"})</summary>
        <ol>{r.steps.map((s, i) => <li key={i}>{s.tool.replace(/_/g, " ")}: {String(s.input.purpose ?? s.input.question_id ?? s.input.query ?? "")}
          {s.outcome !== "ok" && <> · {s.outcome}: {s.detail}</>}</li>)}</ol>
        {rest.map((s) => <SourceCard key={s.id} s={s} open={focus === s.id} />)}
      </details>}
    </div>
  );
}

/** UC5-FREE-TEXT: chat with Beta's data and documents. */
/** The chat page; `compact` is the floating assistant's panel (no page title or status line). */
export function Uc5Chat({ compact = false }: { compact?: boolean }) {
  const status = useResource<ChatStatus>("/api/uc5/chat/status");
  const bank = useResource<BankUsers>("/api/uc5/bank");
  const act = useAction();
  const [user, setUser] = useState("U015");
  const [text, setText] = useState("");
  const [turns, setTurns] = useSaved<Turn[]>("chat-turns", []);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [turns, act.busy]);

  const send = async (q: string) => {
    const question = q.trim();
    if (!question || act.busy) return;
    const history = turns.map((t) => t.role === "user" ? { role: "user", text: t.text } : { role: "assistant", text: t.reply.answer });
    setTurns((t) => [...t, { role: "user", text: question }]);
    setText("");
    const r = await act.run<ChatReply>("/api/uc5/chat", "POST", { ast_user_id: user, question, history });
    if (r) setTurns((t) => [...t, { role: "assistant", reply: r }]);
  };

  return (
    <div>
      {!compact && <><h1>UC5: chat with the data</h1>
      <p className="lead">Ask in plain English. The assistant looks up the answer in Beta's data (read-only, through Trino) and
        in Beta's documents, and cites a source for every fact. The role rules of the person asking are applied by the server
        before any query runs.</p></>}
      {!compact && <Resource state={status.state} what="the assistant status" empty={null}>
        {(s) => <p className="small"><span className={`status ${s.configured ? "status-done" : ""}`}>{s.configured ? "Connected" : "Waiting for settings"}</span>{" "}
          {s.configured ? <>Claude on Amazon Bedrock ({s.model}, {s.region})</> : <>Add the Bedrock settings to .env (AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, BEDROCK_MODEL_ID)</>}
          {" "}· {s.tables} silver tables, {s.views} gold views, {s.passages} passages from {s.documents} documents.</p>}
      </Resource>}
      <Resource state={bank.state} what="the assistant users" empty={null}>
        {(b) => {
          const u = b.users.find((x) => x.user_id === user);
          return <div className="row">
            <label>Ask as <select value={user} onChange={(e) => { setUser(e.target.value); setTurns([]); }}>
              {b.users.map((x) => <option key={x.user_id} value={x.user_id}>{x.display_name} ({x.role})</option>)}
            </select></label>
            {u && <span className="small">Sees margin: {u.can_see_margin === "True" ? "yes" : "no"} · Customers: {u.can_see_all_customers === "True" ? "all" : "own only"}</span>}
          </div>;
        }}
      </Resource>
      <div className="chat">
        {turns.length === 0 && <div className="suggestions">{SUGGESTIONS.map((q) =>
          <button key={q} type="button" className="chip" onClick={() => send(q)} disabled={act.busy}>{q}</button>)}</div>}
        {turns.map((t, i) => <Fragment key={i}>{t.role === "user"
          ? <div className="chat-bubble user">{t.text}</div>
          : <ReplyView r={t.reply} />}</Fragment>)}
        {act.busy && <div className="chat-bubble assistant small">Looking it up in the data and documents...</div>}
        {act.view}
        <div ref={end} />
      </div>
      <form className="row chat-input" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <input className="grow" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask about quotations, invoices, stock, partners, designs..." aria-label="Question" />
        <FeatureButton feature="UC5-FREE-TEXT" className="primary" type="submit" disabled={act.busy || !text.trim()}>Ask</FeatureButton>
        {turns.length > 0 && <button type="button" onClick={() => setTurns([])} disabled={act.busy}>New chat</button>}
      </form>
    </div>
  );
}
