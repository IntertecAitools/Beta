import { useState } from "react";
import { Feature } from "../api";
import { FlagBadge, Resource, useResource } from "../features";

type BuildStatusData = {
  features: Feature[]; counts: Record<string, number>;
  must: { source: string; total: number; by_status: Record<string, number> };
};

/** Build status: docs/feature_status.csv and the Must totals of docs/MUST_TRACEABILITY.md, as the backend reads them. */
export function BuildStatus() {
  const res = useResource<BuildStatusData>("/api/build-status", (d) => d.features.length === 0);
  const [only, setOnly] = useState("");
  return (
    <div>
      <h1>Build status</h1>
      <p className="lead">Read from <code>docs/feature_status.csv</code>, the one place a feature's status is set, and <code>docs/MUST_TRACEABILITY.md</code>.</p>
      <Resource state={res.state} what="the build status" empty="docs/feature_status.csv has no rows.">
        {(d) => (
          <>
            <div className="cols">
              <div className="panel">
                <b>Features ({d.features.length})</b>
                <table className="grid compact"><tbody>
                  {Object.entries(d.counts).map(([s, n]) => <tr key={s}><td><FlagBadge status={s} /></td><td className="num">{n}</td></tr>)}
                </tbody></table>
              </div>
              <div className="panel">
                <b>Must requirements ({d.must.total})</b> <span className="small">from {d.must.source}</span>
                <table className="grid compact"><tbody>
                  {Object.entries(d.must.by_status).map(([s, n]) => <tr key={s}><td>{s}</td><td className="num">{n}</td></tr>)}
                </tbody></table>
              </div>
            </div>
            <div className="tabs">
              {["", "BUILT", "BUILT-UNVALIDATED", "NOT-BUILT"].map((s) => (
                <button key={s} className={`tab ${only === s ? "active" : ""}`} onClick={() => setOnly(s)}>{s ? <FlagBadge status={s} /> : "All"}</button>
              ))}
            </div>
            <table className="grid">
              <thead><tr><th>Feature</th><th>Name</th><th>Status</th><th>Validated on</th><th>Note</th></tr></thead>
              <tbody>{d.features.filter((f) => !only || f.status === only).map((f) => (
                <tr key={f.feature_id}><td><code>{f.feature_id}</code></td><td>{f.name}</td><td><FlagBadge status={f.status} /></td>
                  <td>{f.validated_on || "-"}</td><td className="small">{f.note}</td></tr>
              ))}</tbody>
            </table>
          </>
        )}
      </Resource>
    </div>
  );
}
