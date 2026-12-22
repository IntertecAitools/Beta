import { readSaved, useSaved } from "../saved";
import { PRESENT } from "../present";
import { useEffect, useRef, useState } from "react";
import { Basis, basisBody, DEFAULT_BASIS, PricingBasis } from "../components/PricingBasis";
import { api } from "../api";
import { Badge } from "../components/Badge";
import { HvacPricing } from "./HvacPricing";

export type InLine = {
  item_code: string; qty: number | string; class?: string; label?: string; source?: string;
  customer_discount_pct?: string; special_price?: string; special_price_reason?: string;
};
export type PLine = {
  line_no: number; item_code: string; description: string; origin: string; qty: string; unit_rate: string;
  supplier_discount_pct: string; customs_pct: string; landed_unit_cost: string; line_cost: string; unit_price: string;
  line_value: string; stored_line_value: string; below_cost: boolean; line_margin_pct: string | null;
  special_price: string | null; special_price_reason: string | null; customer_discount_pct: string; price_source: string;
};
export type Totals = Record<string, string | boolean>;
export type CustomerPreview = {
  lines: { line_no: number; item_code: string; description: string; qty: string; unit_price: string; amount: string }[];
  tc_allowance: string; rounding_adjustment: string; rounding_label: string; total: string; vat: string;
  vat_enabled: boolean; grand_total: string; currency: string;
};
export type Priced = {
  lines: PLine[]; totals: Totals; warnings: string[]; below_cost_lines: number[]; zero_qty_lines: number[];
  customer_preview: CustomerPreview;
};
type Sp01 = Priced & { input_lines: InLine[]; sensitivity_note: string; regression_label: string; not_built: string[] };

export const fmt = (x: string | number | undefined | null) =>
  x === undefined || x === null || x === "" ? "-" : Number(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const pct = (x: string | number | null | undefined) => (x === null || x === undefined ? "-" : `${(Number(x) * 100).toFixed(2)}%`);

export function payloadLines(lines: InLine[]) {
  return lines.map((l) => ({
    item_code: l.item_code, qty: l.qty,
    ...(l.customer_discount_pct ? { customer_discount_pct: String(Number(l.customer_discount_pct) / 100) } : {}),
    ...(l.special_price ? { special_price: l.special_price, special_price_reason: l.special_price_reason ?? "" } : {}),
  }));
}

export function Uc3Costing() {
  const [base, setBase] = useState<Sp01 | null>(null);
  const [lines, setLines] = useSaved<InLine[]>("costing-lines", []);
  const [basis, setBasis] = useSaved<Basis>("costing-basis", DEFAULT_BASIS);
  const margin = basis.margin;
  const [tc, setTc] = useSaved("costing-tc", "40000");
  const [vat, setVat] = useSaved("costing-vat", false);
  const [priced, setPriced] = useState<Priced | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [ms, setMs] = useState<number | null>(null);
  const [wi, setWi] = useState({ margin: "", discount: "", swap: false, markup: "" });
  const [wiRes, setWiRes] = useState<{ base: Priced; scenario: Priced; delta: Record<string, string>; label: string } | null>(null);
  const [saved, setSaved] = useState("");
  const seq = useRef(0);
  const [loadErr, setLoadErr] = useState("");

  const [takeoffs, setTakeoffs] = useState<{ id: string; files: string[]; done: number }[]>([]);
  const [source, setSource] = useSaved("costing-source", "");     // the uploaded drawings the quantities come from
  const fromTakeoff = (bid: string) => {
    setSource(bid);
    api<{ lines: { item_code: string; qty: number; symbols: string[] }[]; drawings: string[] }>(`/api/takeoff/batches/${bid}/schedule`)
      .then((s) => {
        const ls: InLine[] = s.lines.map((l) => ({ item_code: l.item_code, qty: l.qty,
          source: `Drawings ${s.drawings.join(", ")}: ${l.symbols.join("; ")}` }));
        setLines(ls); reprice(ls, basis, tc, vat);
      }).catch((e) => setErrors([e.message]));
  };
  useEffect(() => {
    const keptSource = readSaved<string>("costing-source");
    const keptLines = readSaved<InLine[]>("costing-lines") ?? [];
    api<Sp01>("/api/uc3/sp01").then((s) => { setBase(s); if (!keptLines.length) { setLines(s.input_lines); setPriced(s); } })
      .catch((e) => setLoadErr(e.message));
    api<{ id: string; files: string[]; done: number }[]>("/api/uc1a/batches").then((bs) => {
      const counted = bs.filter((b) => b.done > 0);
      setTakeoffs(counted);
      if (keptSource && keptLines.length && counted.some((b) => b.id === keptSource)) {
        reprice(keptLines, basis, tc, vat);          // the work in progress from before the refresh
      } else if (counted.length) fromTakeoff(counted[0].id);
    }).catch(() => setTakeoffs([]));
  }, []);

  const reprice = (ls: InLine[], b: Basis, t: string, v: boolean) => {
    const my = ++seq.current;
    const t0 = performance.now();
    api<Priced>("/api/uc3/price", {
      method: "POST", body: JSON.stringify({ lines: payloadLines(ls), ...basisBody(b), tc_allowance: t, vat_enabled: v }),
    }).then((p) => { if (my === seq.current) { setPriced(p); setErrors([]); setMs(Math.round(performance.now() - t0)); } })
      .catch((e) => {
        if (my !== seq.current) return;
        try { setErrors(JSON.parse(e.message).errors); } catch { setErrors([e.message]); }
      });
  };
  const edit = (i: number, k: keyof InLine, v: string) => {
    const ls = lines.map((l, j) => (j === i ? { ...l, [k]: v } : l));
    setLines(ls); reprice(ls, basis, tc, vat);
  };
  const runWhatIf = () => {
    api<typeof wiRes>("/api/uc3/whatif", {
      method: "POST", body: JSON.stringify({
        lines: payloadLines(lines), ...(basis.mode === "margin" ? { margin_pct: String(margin / 100) } : {}), tc_allowance: tc,
        ...(wi.margin ? { scenario_margin_pct: String(Number(wi.margin) / 100) } : {}),
        ...(wi.discount ? { supplier_discount_pct: String(Number(wi.discount) / 100) } : {}),
        ...(wi.swap ? { swaps: { "LC-PD360-8M": "LC-ESY-PD360" } } : {}),
        ...(wi.markup ? { markup_pct: String(Number(wi.markup) / 100) } : {}),
      }),
    }).then(setWiRes).catch((e) => setErrors([e.message]));
  };
  const save = () => {
    api<{ id: string; quote_no: string }>("/api/uc3/quotes", {
      method: "POST", body: JSON.stringify({
        lines: payloadLines(lines), ...basisBody(basis), tc_allowance: tc, vat_enabled: vat,
        quantity_sources: lines,
      }),
    }).then((q) => { setSaved(`Saved as ${q.quote_no}. Open "Approval and export" to submit it.`); window.location.hash = "uc3-approval"; })
      .catch((e) => setErrors([e.message]));
  };

  if (loadErr) return (
    <div>
      <h1>UC3: Costing and quotation</h1>
      <div className="error"><b>SP-01 cannot be priced.</b> {loadErr}</div>
    </div>
  );
  if (!base || !priced) return <div>Loading...</div>;
  const t = priced.totals;
  const regression = !source && basis.mode === "margin" && (margin === 15 || margin === 10);

  return (
    <div>
      <h1>UC3: Costing and quotation</h1>
      <p className="lead">SP-01 priced from the item master with the costing settings (from the stand-in costing_fields.csv; FR-3-01, 02, 04, 05). Price by margin on price (price = cost / (1 - margin)) or by markup on cost (price = cost x (1 + markup)); the choice is saved with the quotation. T&C allowance added after.</p>
      {regression && !PRESENT && <div className="notice small"><b>Label:</b> {base.regression_label}</div>}
      {!PRESENT && <div className="notice small"><b>Split sensitivity:</b> {base.sensitivity_note}</div>}

      {takeoffs.length > 0 && (
        <div className="panel">
          <label>Quantities from the drawings{" "}
            <select value={source} onChange={(e) => fromTakeoff(e.target.value)}>
              {takeoffs.map((b) => <option key={b.id} value={b.id}>{b.files.join(", ")}</option>)}
            </select>
          </label>
        </div>)}
      <div className="panel">
        <PricingBasis value={basis} onChange={(b) => { setBasis(b); reprice(lines, b, tc, vat); }} />
        <label>T&C allowance <input value={tc} style={{ width: 90 }} onChange={(e) => { setTc(e.target.value); reprice(lines, basis, e.target.value, vat); }} /></label>
        <span className="sep">|</span>
        <label><input type="checkbox" checked={vat} onChange={(e) => { setVat(e.target.checked); reprice(lines, basis, tc, e.target.checked); }} /> VAT 5% (excluded from the approval value)</label>
        {ms !== null && <span className="small sep">recalculated in {ms} ms</span>}
      </div>
      {errors.length > 0 && <div className="error"><b>Invalid input (all problems):</b><ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
      {priced.warnings.map((w) => <div key={w} className="error">{w}</div>)}

      <div style={{ overflowX: "auto" }}>
        <table>
          <thead><tr><th>Item</th><th className="num">Qty</th><th>Quantity source</th><th className="num">Unit rate</th><th className="num">Suppl. disc.</th>
            <th className="num">Customs</th><th className="num">Landed cost</th><th className="num">Line cost</th><th className="num">Cust. disc. %</th>
            <th>Special price + reason</th><th className="num">Unit price</th><th className="num">Line value</th><th className="num">Line margin</th></tr></thead>
          <tbody>
            {lines.map((l, i) => {
              const p = priced.lines.find((x) => x.line_no === i + 1);
              return (
                <tr key={i} className={p?.below_cost ? "dangerrow" : undefined}>
                  <td>{l.item_code}<br /><span className="small">{p?.description}</span></td>
                  <td className="num"><input value={l.qty} style={{ width: 60 }} onChange={(e) => edit(i, "qty", e.target.value)} /></td>
                  <td className="small" style={{ maxWidth: 260 }}>{l.class && <Badge cls={l.class} title={l.source} />} {l.label}</td>
                  <td className="num">{fmt(p?.unit_rate)} {p && <Badge cls={p.price_source === "Beta costing sheet" ? "beta_data" : "synthetic"} />}</td>
                  <td className="num">{pct(p?.supplier_discount_pct)}</td><td className="num">{pct(p?.customs_pct)}</td>
                  <td className="num">{fmt(p?.landed_unit_cost)}</td><td className="num">{fmt(p?.line_cost)}</td>
                  <td className="num"><input value={l.customer_discount_pct ?? ""} placeholder="0" style={{ width: 45 }} onChange={(e) => edit(i, "customer_discount_pct", e.target.value)} /></td>
                  <td><input value={l.special_price ?? ""} placeholder="price" style={{ width: 60 }} onChange={(e) => edit(i, "special_price", e.target.value)} />{" "}
                    <input value={l.special_price_reason ?? ""} placeholder="reason (required)" style={{ width: 120 }} onChange={(e) => edit(i, "special_price_reason", e.target.value)} /></td>
                  <td className="num">{fmt(p?.unit_price)}</td><td className="num">{fmt(p?.stored_line_value)}</td>
                  <td className="num">{pct(p?.line_margin_pct)} {p?.below_cost && <span className="flag flag-error">BELOW COST</span>}</td>
                </tr>);
            })}
          </tbody>
        </table>
      </div>

      <div className="cols">
        <div className="panel">
          <b>Totals (internal)</b>
          <table><tbody>
            {([["Imported after discount", "imported_after_discount"], ["Imported with customs", "imported_with_customs"], ["Local purchase", "local_cost"],
              ["Total cost", "total_cost"], ["Price (lines)", "price"], ["T&C allowance", "tc_allowance"], ["Total selling value", "total_selling_value"],
              ["VAT", "vat"], ["Grand total", "grand_total"]] as const).map(([l, k]) => (
              <tr key={k}><td>{l}</td><td className="num" style={k === "total_selling_value" ? { fontWeight: 700 } : undefined}>{fmt(t[k] as string)}</td></tr>))}
            <tr><td>Overall margin (1 - cost / (selling - T&C))</td><td className="num">{pct(t.margin_pct as string)}</td></tr>
          </tbody></table>
          <p className="small">Approval uses the total selling value before VAT (INT-06).</p>
          <button onClick={save}>Save as quotation (draft)</button> {saved && <span className="small">{saved}</span>}
        </div>
        <div className="panel">
          <b>Customer view (preview)</b>
          <table><thead><tr><th>Item</th><th className="num">Qty</th><th className="num">Unit price</th><th className="num">Amount</th></tr></thead><tbody>
            {priced.customer_preview.lines.map((l) => <tr key={l.line_no}><td>{l.item_code}</td><td className="num">{l.qty}</td><td className="num">{fmt(l.unit_price)}</td><td className="num">{fmt(l.amount)}</td></tr>)}
            <tr><td>T&C allowance</td><td /><td /><td className="num">{fmt(priced.customer_preview.tc_allowance)}</td></tr>
            <tr><td>{priced.customer_preview.rounding_label}</td><td /><td /><td className="num">{fmt(priced.customer_preview.rounding_adjustment)}</td></tr>
            <tr><td><b>Total</b></td><td /><td /><td className="num"><b>{fmt(priced.customer_preview.total)}</b></td></tr>
          </tbody></table>
          <p className="small">Unit prices printed to 2 decimals; amount = quantity x printed unit price; the rounding adjustment brings the printed total to the full-precision total (INT-14). It is not cost or margin.</p>
        </div>
      </div>

      <div className="panel">
        <b>What-if (FR-3-05): nothing is saved</b>
        <div className="form-grid">
          <label>Scenario margin % <input value={wi.margin} onChange={(e) => setWi({ ...wi, margin: e.target.value })} /></label>
          <label>Supplier discount % (discounted imported items) <input value={wi.discount} onChange={(e) => setWi({ ...wi, discount: e.target.value })} /></label>
          <label><input type="checkbox" checked={wi.swap} onChange={(e) => setWi({ ...wi, swap: e.target.checked })} /> Swap detector brand: Schneider LC-PD360-8M to ESYLUX LC-ESY-PD360 <Badge cls="synthetic" /></label>
          <label>Markup % instead of margin (scenario only) <input value={wi.markup} onChange={(e) => setWi({ ...wi, markup: e.target.value })} /></label>
        </div>
        <button onClick={runWhatIf}>Run what-if</button>
        {wiRes && (
          <table><thead><tr><th /><th className="num">Base</th><th className="num">Scenario</th><th className="num">Change</th></tr></thead><tbody>
            {["total_cost", "price", "total_selling_value", "grand_total"].map((k) => (
              <tr key={k}><td>{k}</td><td className="num">{fmt(wiRes.base.totals[k] as string)}</td><td className="num">{fmt(wiRes.scenario.totals[k] as string)}</td><td className="num">{fmt(wiRes.delta[k])}</td></tr>))}
            <tr><td>margin</td><td className="num">{pct(wiRes.base.totals.margin_pct as string)}</td><td className="num">{pct(wiRes.scenario.totals.margin_pct as string)}</td><td className="num">{pct(wiRes.delta.margin_pct)}</td></tr>
          </tbody></table>)}
        {wiRes && <p className="small">{wiRes.label}</p>}
      </div>
      <HvacPricing />
      <div className="panel small"><b>Not built</b><ul>{base.not_built.map((n) => <li key={n}>{n}</li>)}</ul></div>
    </div>
  );
}
