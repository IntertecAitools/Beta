// Pricing: margin on price (price = cost / (1 - margin)) and markup on cost (price = cost x (1 + markup)) are kept
// as two separate values, each with its own slider and its own number box. The one changed last prices the quote.
export type BasisMode = "margin" | "markup";
export type Basis = { mode: BasisMode; margin: number; markup: number };

export const DEFAULT_BASIS: Basis = { mode: "margin", margin: 15, markup: 20 };

const LIMITS: Record<BasisMode, { min: number; max: number; slider: number }> = {
  margin: { min: 0, max: 95, slider: 60 },     // margin must stay below 100%
  markup: { min: 0, max: 500, slider: 200 },
};

const frac = (pct: number) => String(Math.round(pct * 100) / 10000);
const pctOf = (v: string | null | undefined) => (v === null || v === undefined || v === "" ? null : Math.round(Number(v) * 10000) / 100);

export const basisBody = (b: Basis) => ({ pricing_basis: b.mode, margin_pct: frac(b.margin), markup_pct: frac(b.markup) });

export function basisFromInputs(inputs: { margin_pct?: string | null; markup_pct?: string | null; pricing_basis?: string | null } | undefined): Basis {
  const margin = pctOf(inputs?.margin_pct) ?? DEFAULT_BASIS.margin;
  const markup = pctOf(inputs?.markup_pct) ?? DEFAULT_BASIS.markup;
  const mode: BasisMode = inputs?.pricing_basis === "markup" || inputs?.pricing_basis === "margin"
    ? inputs.pricing_basis : (inputs?.markup_pct ? "markup" : "margin");
  return { mode, margin, markup };
}

export const sameBasis = (a: Basis, b: Basis) => a.mode === b.mode && a.margin === b.margin && a.markup === b.markup;

export const basisLabel = (b: Basis) =>
  b.mode === "markup" ? `markup on cost ${b.markup}%` : `margin on price ${b.margin}%`;

function Row({ kind, value, active, onValue }: { kind: BasisMode; value: number; active: boolean; onValue: (v: number) => void }) {
  const lim = LIMITS[kind];
  const set = (raw: string) => {
    const v = Number(raw);
    if (raw.trim() === "" || Number.isNaN(v)) return;
    onValue(Math.min(lim.max, Math.max(lim.min, Math.round(v * 100) / 100)));
  };
  return (
    <div className={`basis-row${active ? " basis-active" : ""}`}>
      <span className="basis-name">{kind === "margin" ? "Margin on price" : "Markup on cost"}</span>
      <input type="range" min={lim.min} max={lim.slider} step={0.5} value={Math.min(value, lim.slider)}
        aria-label={`${kind} slider`} onChange={(e) => set(e.target.value)} />
      <span className="basis-num">
        <input type="number" min={lim.min} max={lim.max} step={0.1} value={value} aria-label={`${kind} percent`}
          onChange={(e) => set(e.target.value)} />%
      </span>
      <span className="small">{kind === "margin" ? "price = cost / (1 - margin)" : "price = cost x (1 + markup)"}</span>
    </div>
  );
}

export function PricingBasis({ value, onChange }: { value: Basis; onChange: (b: Basis) => void }) {
  return (
    <div className="pricing-basis">
      <Row kind="margin" value={value.margin} active={value.mode === "margin"} onValue={(v) => onChange({ ...value, mode: "margin", margin: v })} />
      <Row kind="markup" value={value.markup} active={value.mode === "markup"} onValue={(v) => onChange({ ...value, mode: "markup", markup: v })} />
      <span className="small">Priced by {value.mode === "margin" ? "margin" : "markup"}: the value changed last is used.</span>
    </div>
  );
}
