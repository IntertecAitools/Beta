import type { HandoffMappings, Mapping } from "../contracts";
import { Resource, useResource } from "../features";
import { FeatureButton, useAction } from "./common";
import { userLabel } from "../userLabel";

const SECTIONS: { key: keyof HandoffMappings; title: string; from: string; to: string }[] = [
  { key: "floor", title: "Floors", from: "Drawing level (UC1A)", to: "SCH floor group" },
  { key: "symbol_to_sch", title: "Symbols to SCH columns", from: "Legend symbol (UC1A)", to: "SCH column" },
  { key: "room_class", title: "Room classification", from: "Room or area", to: "Classification" },
  { key: "sch_to_erp", title: "SCH columns to ERP items", from: "SCH column", to: "ERP item code" },
];

/** UC1A-to-UC2 handoff (HANDOFF): every mapping starts Unconfirmed and is confirmed by a person. */
export function Handoff() {
  const res = useResource<HandoffMappings>("/api/handoff/mappings",
    (d) => SECTIONS.every((s) => d[s.key].length === 0));
  const act = useAction();
  const confirm = async (m: Mapping) => { if (await act.run(`/api/handoff/mappings/${m.id}/confirm`, "POST", {}, "Confirmed.")) res.reload(); };
  const data = res.state.status === "ok" ? res.state.data : null;

  return (
    <div>
      <h1>UC1A to UC2 handoff</h1>
      <p className="lead">
        How take-off counts become SCH quantities. Each mapping starts <b>Unconfirmed</b>; UC2 uses only confirmed ones.
        In this build the UC1A drawings (stand-in) and the SCH (SP-01) are different buildings, so nothing is handed off (D-50).
      </p>
      <Resource state={res.state} what="the mappings" empty="No mappings proposed yet.">{() => null}</Resource>
      {act.view}
      {SECTIONS.map((s) => {
        const rows = data?.[s.key] ?? [];
        return (
          <div key={s.key}>
            <h2>{s.title}</h2>
            <table className="grid">
              <thead><tr><th>{s.from}</th><th>{s.to}</th><th>Basis</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {rows.map((m) => (
                  <tr key={m.id}><td>{m.from}</td><td>{m.to}</td><td className="small">{m.basis}</td>
                    <td><span className={`status ${m.status === "Confirmed" ? "status-done" : "status-unconfirmed"}`}>{m.status}</span>
                      {m.by && <span className="small"> {userLabel(m.by)}, {m.at}</span>}</td>
                    <td><FeatureButton feature="HANDOFF" disabled={act.busy || m.status === "Confirmed"} onClick={() => confirm(m)}>Confirm</FeatureButton></td></tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={5} className="small">No mappings.</td></tr>}
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}
