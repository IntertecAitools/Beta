import { download } from "../api";
import type { HvacSchedule } from "../contracts";
import { Resource, useResource } from "../features";
import { FeatureButton, useAction } from "./common";

/** UC2 HVAC outlet schedule (UC2-HVAC): outlets per floor group, the second schedule FR-2-07 exports. */
export function Uc2Hvac() {
  const res = useResource<HvacSchedule>("/api/uc2/hvac-schedule?project=SP-01", (d) => d.rows.length === 0);
  const act = useAction();
  return (
    <div>
      <h1>UC2: HVAC outlet schedule</h1>
      <p className="lead">Air outlets per floor group, from the UC1B selections, in Beta's layout, with an Excel export (FR-2-06, FR-2-07).</p>
      <div className="panel">
        <FeatureButton feature="UC2-HVAC" disabled={act.busy}
          onClick={() => download("/api/uc2/hvac-schedule.xlsx?project=SP-01", "HVAC_outlets_SP-01.xlsx").catch(() => undefined)}>
          Export HVAC schedule to Excel</FeatureButton>
      </div>
      <Resource state={res.state} what="the HVAC outlet schedule" empty="No air outlets scheduled yet. Upload or enter the HVAC schedule on HVAC selection first.">
        {(d) => (
          <table className="grid">
            <thead><tr><th>Floor group</th><th className="num">Floors</th>{d.columns.map((c) => <th key={c} className="num">{c}</th>)}<th>Source</th></tr></thead>
            <tbody>
              {d.rows.map((r) => (
                <tr key={r.floor_group}><td>{r.floor_group}</td><td className="num">{r.floors}</td>
                  {d.columns.map((c) => <td key={c} className="num">{r.values[c] ?? ""}</td>)}<td className="small">{r.source}</td></tr>
              ))}
              <tr className="totalrow"><td>TOTAL</td><td />{d.columns.map((c) => <td key={c} className="num">{d.totals[c]}</td>)}<td /></tr>
            </tbody>
          </table>
        )}
      </Resource>
    </div>
  );
}
