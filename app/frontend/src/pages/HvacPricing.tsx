import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import { fmt, Priced } from "./Uc3Costing";

type Sched = { id: string; name: string; lines: number };
type Res = {
  matched: { item_code: string; qty: string; price_source: string }[]; matched_lines: number; lines: number;
  unmatched: { level: string; ref: string; model: string; size: string; qty: string; reason: string }[];
  price_label: string; data_class: string; view: Priced | null; unverified_sizes: number; note: string;
};

/** FR-3-09 (Should): price a UC1B schedule's selections from the manufactured item list (synthetic prices). */
export function HvacPricing() {
  const [scheds, setScheds] = useState<Sched[]>([]);
  const [res, setRes] = useState<Res | null>(null);
  const [err, setErr] = useState("");
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    api<Sched[]>("/api/uc1b/schedules").then(setScheds).catch((e) => setErr(e.message)).finally(() => setLoaded(true));
  }, []);
  const reasons = res ? Object.entries(res.unmatched.reduce<Record<string, number>>((a, u) => {
    const k = u.reason.replace(/\(sizes:.*\)/, "(sizes listed)"); a[k] = (a[k] ?? 0) + 1; return a; }, {}))
    .sort((a, b) => b[1] - a[1]).slice(0, 8) : [];
  return (
    <div className="panel">
      <b>HVAC outlet pricing from a UC1B schedule (FR-3-09, Should)</b> <Badge cls="synthetic" title="manufactured item prices are synthetic" />
      {!loaded && <div className="state state-loading" role="status">Loading UC1B schedules...</div>}
      <p className="small">Exact Beta model + size match to the manufactured item list; anything else is listed with its reason, never guessed.</p>
      {scheds.length === 0 ? <p className="small">No UC1B schedule yet: run one on the UC1B schedule screen (specimen 3).</p> : (
        <select onChange={(e) => e.target.value && api<Res>(`/api/uc3/hvac-pricing/${e.target.value}`).then(setRes).catch((x) => setErr(x.message))} defaultValue="">
          <option value="">Pick a schedule...</option>
          {scheds.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.lines} lines)</option>)}
        </select>)}
      {err && <div className="error">{err}</div>}
      {res && (
        <div>
          <p>{res.price_label}. {res.data_class}. Lines priced: {res.matched_lines} of {res.lines}; not priced: {res.unmatched.length}; sizes unverified: {res.unverified_sizes}.</p>
          {res.view && <p>Price (no T&C): <b>{fmt(res.view.totals.price as string)}</b>; cost {fmt(res.view.totals.total_cost as string)} <Badge cls="synthetic" /></p>}
          <table><thead><tr><th>Item</th><th className="num">Qty</th></tr></thead><tbody>
            {res.matched.map((m) => <tr key={m.item_code}><td>{m.item_code}</td><td className="num">{m.qty}</td></tr>)}</tbody></table>
          <p className="small"><b>Why lines are not priced:</b></p>
          <ul className="small">{reasons.map(([r, n]) => <li key={r}>{n} x {r}</li>)}</ul>
          <p className="small">{res.note}</p>
        </div>)}
    </div>
  );
}
