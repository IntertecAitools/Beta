import { useEffect, useMemo, useState } from "react";
import { api, Meta, OpenQuestion, Rule, Source } from "../api";
import { Badge } from "../components/Badge";

export function DataRules({ meta }: { meta: Meta | null }) {
  const [sources, setSources] = useState<Source[]>([]);
  const [rules, setRules] = useState<Rule[]>([]);
  const [err, setErr] = useState("");
  const [area, setArea] = useState("All");
  const [oq, setOq] = useState<OpenQuestion[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([api<Source[]>("/api/sources"), api<Rule[]>("/api/rules")])
      .then(([s, r]) => { setSources(s); setRules(r); })
      .catch((e) => setErr(String(e.message))).finally(() => setLoaded(true));
    api<OpenQuestion[]>("/api/open-questions").then(setOq)
      .catch((e) => setErr(String(e.message)));
  }, []);

  const areas = useMemo(() => ["All", ...Array.from(new Set(rules.map((r) => r.area.split(" ")[0])))], [rules]);
  const shown = area === "All" ? rules : rules.filter((r) => r.area.startsWith(area));

  return (
    <div>
      <h1>Data &amp; rules</h1>
      <p className="lead">
        Every data source and rule the app uses, read from the files in <code>docs/beta</code>. Row counts are computed
        when this page loads.
      </p>
      {err && <div className="error">{err}</div>}
      {!loaded && <div className="state state-loading" role="status">Loading sources and rules...</div>}
      {loaded && !err && sources.length === 0 && <div className="state state-empty">No data sources found in docs/beta.</div>}

      {meta && (
        <div className="legend-box">
          {Object.entries(meta.cert_classes).map(([k, v]) => (
            <div key={k}><Badge cls={k} /> {v}</div>
          ))}
        </div>
      )}

      <h2>Open questions raised during the build</h2>
      <table className="grid">
        <thead><tr><th>Id</th><th>Area</th><th>Question</th><th>Current handling</th><th>Decision</th><th>Status</th></tr></thead>
        <tbody>
          {oq.map((q) => (
            <tr key={q.id}>
              <td><b>{q.id}</b></td><td>{q.area}</td><td>{q.question}</td><td className="small">{q.current_handling}</td>
              <td className="small">{q.decision || "Pending"}</td><td className="small">{q.status}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>Data sources and provenance</h2>
      <p className="small">Every dataset the app reads, from the source registry (<code>/api/sources</code>), with its source type per row. A test fails if a dataset is missing or has no source type.</p>
      <table className="grid">
        <thead>
          <tr><th>Source</th><th>Used by</th><th className="num">Rows</th><th>Source type (rows)</th><th>Location</th><th>Note</th></tr>
        </thead>
        <tbody>
          {sources.map((s) => (
            <tr key={s.id}>
              <td>{s.title}</td>
              <td>{s.used_by}</td>
              <td className="num">{s.rows.toLocaleString()}</td>
              <td>{s.breakdown.map((b) => (
                <div key={b.class}><Badge cls={b.class} title={b.label} /> {b.rows.toLocaleString()}</div>
              ))}</td>
              <td><code className="small">{s.location}</code></td>
              <td className="small">{s.note}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>Rules</h2>
      <div className="tabs">
        {areas.map((a) => (
          <button key={a} className={a === area ? "tab active" : "tab"} onClick={() => setArea(a)}>{a}</button>
        ))}
      </div>
      <table className="grid">
        <thead><tr><th>Id</th><th>Area</th><th>Rule</th><th>Class</th><th>Status</th><th>Source</th></tr></thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.id}>
              <td><b>{r.id}</b></td>
              <td>{r.area}</td>
              <td><div className="rule-title">{r.title}</div>{r.text}</td>
              <td><Badge cls={r.class} /></td>
              <td className="small">{r.status}</td>
              <td><code className="small">{r.source}</code></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
