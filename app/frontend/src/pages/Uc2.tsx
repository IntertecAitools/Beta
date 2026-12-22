import { useEffect, useState } from "react";
import { api, download } from "../api";
import { Badge } from "../components/Badge";
import type { DrillDetail } from "../contracts";
import { FlagBadge, Resource, useFeature, useResource } from "../features";

type Col = { sch_column: string; description: string; item_code: string; mapping: string; spare_applies: string };
type Group = {
  line: number; floor_group: string; floors_in_group: number; values: Record<string, number>; source: string;
  class: string; ref: string; label?: string;
};
type Total = { base: number; spare: number; with_spare: number; spare_applies: string };
type RecRow = {
  item_code: string; sch_columns: string[]; mapping: string[]; scheduled_base: number; scheduled_with_spare: number;
  priced: number | null; priced_class: string | null; priced_source: string | null; difference: number | null;
  flagged: boolean; status_text: string; illustrative_base: number; explanation: string;
};
type Trace = { sch_column: string; floor_group: string; floors_in_group: number; qty: number; source: string; origin: string };
type Sch = {
  project: string; spare_pct: string; spare_rule: string; columns: Col[]; groups: Group[]; illustrative: Group[];
  totals: Record<string, Total>; presence: { columns: string[]; base: number; with_spare: number };
  trace: Trace[]; drill_limit: string;
  guards: { per_row_rounding: Record<string, number>; spare_on_all_rows: Record<string, number>; note: string };
  reconciliation: {
    priced_label: string; rows: RecRow[]; open_questions: string[];
    pc_comparison: { notes: string[]; rows: { basis: string; base: number; with_spare: number; costing_sheet_qty: number; difference_with_spare: number }[] };
  };
};

export function Uc2() {
  const [spare, setSpare] = useState("5");
  const [sch, setSch] = useState<Sch | null>(null);
  const [drill, setDrill] = useState<string | null>(null);
  const [err, setErr] = useState("");

  const load = (pct: string) => {
    const v = Number(pct) / 100;
    if (Number.isNaN(v)) return;
    api<Sch>(`/api/uc2/sch?project=SP-01&spare_pct=${v}`).then((s) => { setSch(s); setErr(""); })
      .catch((e) => setErr(e.message));
  };
  useEffect(() => load("5"), []);

  if (!sch) return <div>{err ? <div className="error">{err}</div> : "Loading..."}</div>;
  const cols = sch.columns.map((c) => c.sch_column);
  if (sch.groups.length === 0) return <div className="state state-empty">The SCH for {sch.project} has no floor groups.</div>;

  return (
    <div>
      <h1>UC2: SCH floor schedule</h1>
      <p className="lead">
        Beta's sample tower {sch.project}: real SCH rows <Badge cls="beta_data" /> rolled up per column, spare once per
        column total, reconciled with the priced quantities (FR-2-02 to FR-2-05, FR-2-07).
      </p>
      {err && <div className="error">{err}</div>}
      <div className="panel">
        <label>Spare % (BRD FR-2-03 default 5){" "}
          <input type="number" min={0} max={100} step={1} value={spare} style={{ width: 70 }}
            onChange={(e) => { setSpare(e.target.value); load(e.target.value); }} />
        </label>
        <span className="sep">|</span><span className="small">{sch.spare_rule}</span>
        <span className="sep">|</span>
        <button onClick={() => download(`/api/uc2/sch.xlsx?project=SP-01&spare_pct=${Number(spare) / 100}`, `SCH_${sch.project}.xlsx`)
          .catch((e) => setErr(e.message))}>Export SCH to Excel</button>
      </div>

      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr><th>Floor group</th><th className="num">Floors</th>
              {sch.columns.map((c) => <th key={c.sch_column} className="num" title={c.description}>{c.sch_column}<br /><span className="small">{c.item_code}</span></th>)}
              <th>Source</th></tr>
          </thead>
          <tbody>
            {sch.groups.map((g) => (
              <tr key={g.line}><td>{g.floor_group}</td><td className="num">{g.floors_in_group}</td>
                {cols.map((c) => <td key={c} className="num">{g.values[c]}</td>)}
                <td className="small">{g.ref} <Badge cls="beta_data" /></td></tr>
            ))}
            {([["TOTAL", "base"], ["SPARE", "spare"], ["TOTAL WITH SPARE", "with_spare"]] as const).map(([label, key]) => (
              <tr key={label} className="sumrow"><td>{label}</td><td />
                {cols.map((c) => (
                  <td key={c} className="num">
                    <a href="#uc2" onClick={(e) => { e.preventDefault(); setDrill(c); }} title="Drill to rows">{sch.totals[c][key]}</a>
                  </td>
                ))}<td className="small">real rows only</td></tr>
            ))}
            <tr><td colSpan={2 + cols.length + 1} className="small">ILLUSTRATIVE rows below: not Beta data, excluded from totals and spare</td></tr>
            {sch.illustrative.map((g) => (
              <tr key={g.line} className="illustrow"><td>{g.floor_group}</td><td className="num">{g.floors_in_group}</td>
                {cols.map((c) => <td key={c} className="num">{g.values[c]}</td>)}
                <td className="small">{g.ref} <Badge cls="illustrative" title={g.label} /></td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p><b>Presence and stair detectors (P+C) with spare: {sch.presence.with_spare}</b> ({sch.presence.base} before spare).</p>
      <div className="notice small">
        {sch.guards.note} Rounding per floor group would give{" "}
        {["corridor_lobby_P", "stair_C", "garbage_P"].map((c) => sch.guards.per_row_rounding[c]).join(" / ")}; spare on all rows
        would give {sch.presence.columns.map((c) => sch.guards.spare_on_all_rows[c]).join(" / ")}.
      </div>

      {drill && <DrillPanel column={drill} sch={sch} total={sch.totals[drill]} onClose={() => setDrill(null)} />}

      <h2>Reconciliation with the priced quantities (FR-2-04)</h2>
      <p className="small">Priced quantities: {sch.reconciliation.priced_label}</p>
      <table>
        <thead><tr><th>Item</th><th>SCH columns</th><th className="num">Scheduled</th><th className="num">With spare</th>
          <th className="num">Priced</th><th className="num">Difference</th><th>Status</th><th className="num">Illustrative rows</th><th>Explanation</th></tr></thead>
        <tbody>
          {sch.reconciliation.rows.map((r) => (
            <tr key={r.item_code} className={r.flagged ? "warnrow" : undefined}>
              <td>{r.item_code}<br /><span className="small">{r.mapping.join(", ")}</span></td>
              <td className="small">{r.sch_columns.join(", ")}</td>
              <td className="num">{r.scheduled_base}</td><td className="num">{r.scheduled_with_spare}</td>
              <td className="num">{r.priced ?? "-"} {r.priced_class && <Badge cls={r.priced_class} title={r.priced_source ?? ""} />}</td>
              <td className="num">{r.difference ?? "-"}</td>
              <td>{r.flagged ? <span className="flag flag-warn">FLAGGED</span> : <span className="flag flag-info">OK</span>} {r.status_text}</td>
              <td className="num">{r.illustrative_base} <Badge cls="illustrative" /></td>
              <td className="small">{r.explanation}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="panel small">
        <b>P+C detectors, side by side</b>
        <ul>{sch.reconciliation.pc_comparison.rows.map((r) => (
          <li key={r.basis}>{r.basis}: {r.base} base, {r.with_spare} with spare; priced {r.costing_sheet_qty}; difference {r.difference_with_spare}</li>
        ))}</ul>
        {sch.reconciliation.pc_comparison.notes.map((n) => <p key={n}>{n}</p>)}
        <b>Open questions</b>
        <ul>{sch.reconciliation.open_questions.map((q) => <li key={q}>{q}</li>)}</ul>
      </div>
    </div>
  );
}

/** Side panel behind an SCH total: floors (UC2-DRILL, from the SCH rows), then drawings and rules (UC2-DRILL-RULES). */
function DrillPanel({ column, sch, total, onClose }: { column: string; sch: Sch; total: Total; onClose: () => void }) {
  const floors = useFeature("UC2-DRILL");
  const deeper = useFeature("UC2-DRILL-RULES");
  const detail = useResource<DrillDetail>(`/api/uc2/drill/${encodeURIComponent(column)}?project=SP-01`,
    (d) => d.drawings.length === 0 && d.rules.length === 0);
  const rows = sch.trace.filter((t) => t.sch_column === column);
  return (
    <aside className="sidepanel" role="dialog" aria-label={`Drill-down for ${column}`}>
      <div className="sidepanel-head">
        <b>{column}</b>: total {total.base}, spare {total.spare}, with spare {total.with_spare}
        <button onClick={onClose} aria-label="Close drill-down">Close</button>
      </div>
      <h2>Floors <FlagBadge status={floors.status} /></h2>
      {rows.length === 0 ? <div className="state state-empty">No floor rows feed this column.</div> : (
        <table className="grid compact"><thead><tr><th>Floor group</th><th className="num">Floors</th><th className="num">Qty</th><th>Source</th><th>Origin</th></tr></thead>
          <tbody>{rows.map((t) => (
            <tr key={t.source}><td>{t.floor_group}</td><td className="num">{t.floors_in_group}</td><td className="num">{t.qty}</td><td className="small">{t.source}</td><td className="small">{t.origin}</td></tr>
          ))}</tbody></table>
      )}
      <p className="small">{sch.drill_limit}</p>
      <h2>Drawings and rules <FlagBadge status={deeper.status} /></h2>
      <Resource state={detail.state} what="drawings and rules" empty="No drawings or rules recorded for this column.">
        {(d) => (
          <>
            <table className="grid compact"><thead><tr><th>Drawing</th><th>Level</th><th>Floor group</th><th className="num">Count</th></tr></thead>
              <tbody>{d.drawings.map((x) => <tr key={x.drawing_no}><td>{x.drawing_no}</td><td>{x.level}</td><td>{x.floor_group}</td><td className="num">{x.count}</td></tr>)}</tbody></table>
            <ul className="small">{d.rules.map((r) => <li key={r.rule_id}><b>{r.rule_id}</b> {r.text} ({r.source})</li>)}</ul>
          </>
        )}
      </Resource>
    </aside>
  );
}
