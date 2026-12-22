import { PRESENT } from "../present";
import { useEffect, useState } from "react";
import type { FloorRollup, FloorRule, FloorRules } from "../contracts";
import { Resource, useFeature, useResource } from "../features";
import { FeatureButton, useAction } from "./common";

// The floor kinds BRD FR-2-01 names.
const KINDS = ["typical", "amenity", "differing", "roof", "landscape", "excluded"];

type Sch = { groups: { floor_group: string; floors_in_group: number; ref: string }[] };

/** UC2 floor-grouping rules editor (UC2-FLOOR-RULES). Beta's SCH groups are shown read-only for reference. */
export function Uc2FloorRules() {
  const f = useFeature("UC2-FLOOR-RULES");
  const res = useResource<FloorRules>("/api/uc2/floor-rules?project=SP-01", (d) => d.rules.length === 0);
  const sch = useResource<Sch>("/api/uc2/sch?project=SP-01");
  const act = useAction();
  const [rules, setRules] = useState<FloorRule[]>([]);
  useEffect(() => { if (res.state.status === "ok") setRules(res.state.data.rules); }, [res.state]);

  const set = (i: number, k: keyof FloorRule, v: string) => setRules(rules.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const version = res.state.status === "ok" ? res.state.data : null;

  return (
    <div>
      <h1>UC2: floor-grouping rules</h1>
      <p className="lead">Rules that group floors as Beta does (typical, amenity, differing, roof, landscape), editable (FR-2-01).</p>

      <Resource state={res.state} what="floor-grouping rules" empty="No rules yet. Add the first rule below.">
        {() => (<>
          {version?.source_label && !PRESENT && <p className="notice">{version.source_label}</p>}
          <p className="small">Version {version?.version}, last changed by {version?.updated_by ?? "-"} at {version?.updated_at ?? "-"}.
            {version?.edit_roles && <> Edited by: {version.edit_roles.join(", ")}.</>} Each row of Beta's SCH counts in one group, or is excluded.</p>
        </>)}
      </Resource>
      <table className="grid">
        <thead><tr><th>Group</th><th>Kind</th><th>Floors</th><th>Note</th></tr></thead>
        <tbody>
          {rules.map((r, i) => (
            <tr key={r.id || i}>
              <td><input value={r.group} disabled={!f.built} onChange={(e) => set(i, "group", e.target.value)} /></td>
              <td><select value={r.kind} disabled={!f.built} onChange={(e) => set(i, "kind", e.target.value)}>
                {KINDS.map((k) => <option key={k}>{k}</option>)}</select></td>
              <td><input value={r.floors} disabled={!f.built} placeholder="e.g. L05-L20" onChange={(e) => set(i, "floors", e.target.value)} /></td>
              <td><input value={r.note} disabled={!f.built} onChange={(e) => set(i, "note", e.target.value)} /></td>
            </tr>
          ))}
          {rules.length === 0 && <tr><td colSpan={4} className="small">No rules.</td></tr>}
        </tbody>
      </table>
      <p>
        <FeatureButton feature="UC2-FLOOR-RULES" onClick={() => setRules([...rules, { id: "", group: "", kind: "typical", floors: "", note: "" }])}>
          Add rule</FeatureButton>{" "}
        <FeatureButton feature="UC2-FLOOR-RULES" className="primary" disabled={act.busy}
          onClick={async () => { if (await act.run("/api/uc2/floor-rules?project=SP-01", "PUT", { rules }, "Saved as a new version.")) res.reload(); }}>
          Save rules</FeatureButton>
      </p>
      {act.view}

      {version?.rollup && <Rollup r={version.rollup} />}

      <h2>Floor groups as given in Beta's SCH (read-only)</h2>
      <Resource state={sch.state} what="the SCH" empty="The SCH has no floor groups.">
        {(d) => (
          <table className="grid compact">
            <thead><tr><th>Floor group</th><th className="num">Floors</th><th>Source</th></tr></thead>
            <tbody>{d.groups.map((g) => <tr key={g.floor_group}><td>{g.floor_group}</td><td className="num">{g.floors_in_group}</td><td className="small">{g.ref}</td></tr>)}</tbody>
          </table>
        )}
      </Resource>
    </div>
  );
}

/** The SCH roll-up under the saved rules: spare 5% rounded up per column, compared with the costing sheet. */
function Rollup({ r }: { r: FloorRollup }) {
  const cols = Object.keys(r.totals);
  return (
    <div>
      <h2>Roll-up under the saved rules</h2>
      {r.unassigned.length > 0 && <div className="error">Not in any rule, so not counted: {r.unassigned.join(", ")}.</div>}
      {r.excluded.length > 0 && <p className="notice">Excluded by a rule: {r.excluded.join(", ")}.</p>}
      <table className="grid compact">
        <thead><tr><th>Group</th><th>SCH rows</th><th className="num">Floors</th>{cols.map((c) => <th key={c} className="num">{c}</th>)}</tr></thead>
        <tbody>
          {r.groups.map((g) => (
            <tr key={g.group}><td>{g.group}</td><td className="small">{g.sch_rows.join(", ")}</td><td className="num">{g.floors}</td>
              {cols.map((c) => <td key={c} className="num">{g.values[c]}</td>)}</tr>))}
          <tr className="totalrow"><td>Total</td><td /><td />{cols.map((c) => <td key={c} className="num">{r.totals[c].base}</td>)}</tr>
          <tr className="totalrow"><td>With spare ({Number(r.spare_pct) * 100}%, rounded up per column)</td><td /><td />
            {cols.map((c) => <td key={c} className="num">{r.totals[c].with_spare}</td>)}</tr>
        </tbody>
      </table>
      <p>Presence and stair detectors (P+C) with spare: <b>{r.presence.with_spare}</b> vs costing sheet <b>{r.costing_sheet_pc ?? "-"}</b>
        {r.pc_gap !== null && <> (gap {r.pc_gap})</>}; high-bay gap {r.hb_gap ?? "-"} of {r.costing_sheet_hb ?? "-"}. <span className="small">{r.note}</span></p>
    </div>
  );
}
