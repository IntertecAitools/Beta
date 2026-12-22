import { useEffect, useState } from "react";
import { Badge } from "../components/Badge";
import type { CostingRules, RuleVersion } from "../contracts";
import { Resource, useFeature, useResource } from "../features";
import { FeatureButton, useAction } from "./common";
import { userLabel } from "../userLabel";

type Settings = { rows: { setting: string; value: string; class: string; costing_field: string; source: string }[] };

/** UC3 costing rules editor with version history (UC3-RULES). The values in force today are read-only data files. */
export function Uc3Rules() {
  const f = useFeature("UC3-RULES");
  const res = useResource<CostingRules>("/api/uc3/costing-rules", (d) => d.rules.length === 0);
  const versions = useResource<RuleVersion[]>("/api/uc3/costing-rules/versions");
  const current = useResource<Settings>("/api/uc3/settings");
  const act = useAction();
  const [vals, setVals] = useState<Record<string, string>>({});
  const [comment, setComment] = useState("");
  useEffect(() => { if (res.state.status === "ok") setVals(Object.fromEntries(res.state.data.rules.map((r) => [r.key, r.value]))); }, [res.state]);

  return (
    <div>
      <h1>UC3: costing rules</h1>
      <p className="lead">Discount by brand, customs %, margin, T&C and rounding as editable data with versions (FR-3-02).</p>

      <h2>Editable rules</h2>
      <Resource state={res.state} what="costing rules" empty="No editable rules yet.">
        {(d) => (
          <table className="grid">
            <thead><tr><th>Rule</th><th>Value</th><th>Unit</th><th>Source</th></tr></thead>
            <tbody>{d.rules.map((r) => (
              <tr key={r.key}><td>{r.label}</td>
                <td><input value={vals[r.key] ?? ""} disabled={!f.built} onChange={(e) => setVals({ ...vals, [r.key]: e.target.value })} /></td>
                <td>{r.unit}</td><td className="small">{r.source}</td></tr>
            ))}</tbody>
          </table>
        )}
      </Resource>
      <div className="panel">
        <label className="small">Reason for the change (kept with the version){" "}
          <input value={comment} disabled={!f.built} style={{ width: 360 }} onChange={(e) => setComment(e.target.value)} /></label>{" "}
        <FeatureButton feature="UC3-RULES" className="primary" disabled={act.busy || !comment}
          onClick={async () => {
            const body = { comment, rules: Object.entries(vals).map(([key, value]) => ({ key, value })) };
            if (await act.run("/api/uc3/costing-rules", "POST", body, "Saved as a new version.")) { res.reload(); versions.reload(); setComment(""); }
          }}>Save as new version</FeatureButton>
        {act.view}
      </div>

      <h2>Version history</h2>
      <Resource state={versions.state} what="the version history" empty="No versions yet.">
        {(rows) => (
          <table className="grid compact">
            <thead><tr><th>Version</th><th>At</th><th>By</th><th>Reason</th></tr></thead>
            <tbody>{rows.map((v) => <tr key={v.version}><td>{v.version}</td><td>{v.at}</td><td>{userLabel(v.by)}</td><td>{v.comment}</td></tr>)}</tbody>
          </table>
        )}
      </Resource>

      <h2>Values in force today (read-only data files)</h2>
      <Resource state={current.state} what="the current settings" empty="No settings.">
        {(d) => (
          <table className="grid compact">
            <thead><tr><th>Setting</th><th>Value</th><th>Costing field</th><th>Source</th></tr></thead>
            <tbody>{d.rows.map((r) => <tr key={r.setting}><td>{r.setting}</td><td>{r.value} <Badge cls={r.class} /></td>
              <td>{r.costing_field}</td><td className="small">{r.source}</td></tr>)}</tbody>
          </table>
        )}
      </Resource>
    </div>
  );
}
