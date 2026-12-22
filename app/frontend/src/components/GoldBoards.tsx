import { type PointerEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import { api } from "../api";

/** Beta dashboards D1 to D6, read from the gold views on Trino by the server (/api/prism/boards). */

export type Fmt = "aed" | "int" | "pct" | "hours" | "num1" | "days" | "sec" | "text" | "date";
type Cell = string | number | boolean | null;
export type BoardData = {
  key: string; title: string; summary: string; views: string[]; queried_at: string;
  tiles: { label: string; fmt: Fmt; footnote: string; icon: string; value: Cell }[];
  charts: { id: string; title: string; description: string; kind: "columns" | "bars" | "line"; fmt: Fmt; labels: Cell[]; series: { label: string; values: Cell[] }[] }[];
  table: { title: string; description: string; columns: { label: string; fmt: Fmt }[]; rows: Cell[][] };
};
type Listing = { boards: { key: string; title: string; summary: string; views: string[]; charts: number }[] };

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const dec1 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const num = (v: Cell) => (typeof v === "number" ? v : v == null ? 0 : Number(v) || 0);

/** Short form for tiles and charts; `full` for tables, where every digit is read. */
export function fmtValue(v: Cell, fmt: Fmt, full = false): string {
  if (v == null || v === "") return "—";
  const n = num(v);
  switch (fmt) {
    case "aed": return full ? whole.format(n) : `AED ${Math.abs(n) < 10000 ? whole.format(n) : compact.format(n)}`;
    case "int": return whole.format(n);
    case "pct": return `${(n * 100).toFixed(full || n >= 0.995 ? 1 : 0)}%`;
    case "hours": return `${dec1.format(n)} h`;
    case "days": return `${dec1.format(n)} d`;
    case "sec": return n >= 90 ? `${dec1.format(n / 60)} min` : `${whole.format(n)} s`;
    case "num1": return dec1.format(n);
    case "date": {
      const d = new Date(String(v).replace(" ", "T").replace(/\.\d+$/, ""));
      return isNaN(d.getTime()) ? String(v) : d.toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
    }
    default: return String(v);
  }
}

const monthTick = (v: Cell) => {
  const d = new Date(`${String(v).slice(0, 10)}T00:00:00Z`);
  return isNaN(d.getTime()) ? String(v) : d.toLocaleString("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" });
};
const SERIES = ["var(--c-series-1)", "var(--c-series-2)"];

/** Rounded, readable axis steps from zero to the largest value. */
function ticks(max: number, count = 4): number[] {
  if (max <= 0) return [0, 1];
  const raw = max / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let t = 0; t <= max + step * 0.001; t += step) out.push(t);
  if (out[out.length - 1] < max) out.push(out[out.length - 1] + step);
  return out;
}

function useWidth<T extends HTMLElement>(fallback = 560) {
  const ref = useRef<T>(null);
  const [w, setW] = useState(fallback);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (el.clientWidth) setW(el.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(240, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

type Chart = BoardData["charts"][0];
const H = 220, PAD = { top: 12, right: 12, bottom: 28, left: 52 };

function ColumnChart({ c }: { c: Chart }) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const vals = c.series[0].values.map(num);
  const yt = ticks(Math.max(...vals, 0));
  const top = yt[yt.length - 1] || 1;
  const iw = w - PAD.left - PAD.right, ih = H - PAD.top - PAD.bottom;
  const band = iw / Math.max(vals.length, 1);
  const bw = Math.min(56, band * 0.62);
  const y = (v: number) => PAD.top + ih - (v / top) * ih;
  return (
    <div ref={ref} className="gb-plot">
      <svg width={w} height={H} role="img" aria-label={`${c.title}: ${c.labels.map((l, i) => `${l} ${fmtValue(vals[i], c.fmt)}`).join(", ")}`}>
        {yt.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={w - PAD.right} y1={y(t)} y2={y(t)} className={t === 0 ? "gb-axis" : "gb-grid"} />
            <text x={PAD.left - 8} y={y(t) + 4} className="gb-tick" textAnchor="end">{fmtValue(t, c.fmt).replace("AED ", "")}</text>
          </g>
        ))}
        {vals.map((v, i) => {
          const x = PAD.left + band * i + (band - bw) / 2;
          const h = Math.max(1, (v / top) * ih);
          const r = Math.min(4, bw / 2, h);
          const yb = PAD.top + ih;
          return (
            <g key={i} onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}>
              <rect x={PAD.left + band * i} y={PAD.top} width={band} height={ih} fill="transparent" />
              <path d={`M${x},${yb} V${yb - h + r} Q${x},${yb - h} ${x + r},${yb - h} H${x + bw - r} Q${x + bw},${yb - h} ${x + bw},${yb - h + r} V${yb} Z`}
                fill={SERIES[0]} opacity={hover === null || hover === i ? 1 : 0.55} />
              <text x={PAD.left + band * i + band / 2} y={H - 8} className="gb-tick" textAnchor="middle">{String(c.labels[i])}</text>
            </g>
          );
        })}
      </svg>
      {hover !== null && (
        <div className="gb-tip" style={{ left: Math.min(w - 150, PAD.left + band * hover + band / 2), top: Math.max(0, y(vals[hover]) - 52) }}>
          <b>{String(c.labels[hover])}</b><span>{fmtValue(vals[hover], c.fmt)}</span>
        </div>
      )}
    </div>
  );
}

function LineChart({ c }: { c: Chart }) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const series = c.series.map((s) => s.values.map(num));
  const n = c.labels.length;
  const yt = ticks(Math.max(0, ...series.flat()));
  const top = yt[yt.length - 1] || 1;
  const iw = w - PAD.left - PAD.right, ih = H - PAD.top - PAD.bottom;
  const x = (i: number) => PAD.left + (n <= 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (v: number) => PAD.top + ih - (v / top) * ih;
  const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(iw / 70))));
  const path = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const move = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const i = Math.round(((e.clientX - box.left - PAD.left) / iw) * (n - 1));
    setHover(Math.min(n - 1, Math.max(0, i)));
  };
  return (
    <div ref={ref} className="gb-plot">
      <svg width={w} height={H} role="img" onPointerMove={move} onPointerLeave={() => setHover(null)}
        aria-label={`${c.title}, ${c.series.map((s) => s.label).join(" and ")} by month from ${monthTick(c.labels[0])} to ${monthTick(c.labels[n - 1])}`}>
        {yt.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={w - PAD.right} y1={y(t)} y2={y(t)} className={t === 0 ? "gb-axis" : "gb-grid"} />
            <text x={PAD.left - 8} y={y(t) + 4} className="gb-tick" textAnchor="end">{fmtValue(t, c.fmt).replace("AED ", "")}</text>
          </g>
        ))}
        {c.labels.map((l, i) => (i % every === 0 ? <text key={i} x={x(i)} y={H - 8} className="gb-tick" textAnchor="middle">{monthTick(l)}</text> : null))}
        {series[0] && <path d={`${path(series[0])} L${x(n - 1)},${y(0)} L${x(0)},${y(0)} Z`} className="gb-area" />}
        {series.map((vals, s) => <path key={s} d={path(vals)} fill="none" stroke={SERIES[s]} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />)}
        {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + ih} className="gb-cross" />}
        {hover !== null && series.map((vals, s) => <circle key={s} cx={x(hover)} cy={y(vals[hover])} r={4} fill={SERIES[s]} className="gb-dot" />)}
      </svg>
      {hover !== null && (
        <div className="gb-tip" style={{ left: Math.min(w - 170, x(hover) + 10), top: 8 }}>
          <b>{new Date(`${String(c.labels[hover]).slice(0, 10)}T00:00:00Z`).toLocaleString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" })}</b>
          {c.series.map((s, i) => <span key={s.label}><i className="gb-key" style={{ background: SERIES[i] }} />{s.label} {fmtValue(series[i][hover], c.fmt)}</span>)}
        </div>
      )}
    </div>
  );
}

function BarList({ c }: { c: Chart }) {
  const vals = c.series[0].values.map(num);
  const max = Math.max(1, ...vals);
  return (
    <ol className="gb-bars" role="img" aria-label={`${c.title}: ${c.labels.map((l, i) => `${l} ${fmtValue(vals[i], c.fmt)}`).join(", ")}`}>
      {c.labels.map((l, i) => (
        <li key={i} title={`${l}: ${fmtValue(vals[i], c.fmt, true)}`}>
          <div className="gb-bar-row"><span className="gb-rank">{i + 1}</span><span className="gb-bar-label">{String(l)}</span><span className="gb-bar-value">{fmtValue(vals[i], c.fmt)}</span></div>
          <div className="gb-bar-track"><div className="gb-bar-fill" style={{ width: `${Math.max(1.5, (vals[i] / max) * 100)}%` }} /></div>
        </li>
      ))}
    </ol>
  );
}

function ChartCard({ c }: { c: Chart }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <section className="gb-card">
      <header className="gb-card-head">
        <div><h3>{c.title}</h3><p className="small">{c.description}</p></div>
        <div className="gb-toggle" role="group" aria-label={`${c.title} view`}>
          {(["chart", "table"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} className={view === v ? "on" : ""} onClick={() => setView(v)}>{v === "chart" ? "Chart" : "Table"}</button>
          ))}
        </div>
      </header>
      {c.series.length > 1 && (
        <ul className="gb-legend" aria-label={`${c.title} legend`}>
          {c.series.map((s, i) => <li key={s.label}><i className="gb-key" style={{ background: SERIES[i] }} />{s.label}</li>)}
        </ul>
      )}
      {view === "table" ? (
        <div className="gb-table-wrap">
          <table className="grid compact" aria-label={c.title}>
            <thead><tr><th>{c.kind === "line" ? "Month" : "Category"}</th>{c.series.map((s) => <th key={s.label} className="num">{s.label === c.title ? "Value" : s.label}</th>)}</tr></thead>
            <tbody>{c.labels.map((l, i) => <tr key={i}><td>{c.kind === "line" ? monthTick(l) : String(l)}</td>{c.series.map((s) => <td key={s.label} className="num">{fmtValue(s.values[i], c.fmt, true)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : c.kind === "line" ? <LineChart c={c} /> : c.kind === "columns" ? <ColumnChart c={c} /> : <BarList c={c} />}
    </section>
  );
}

/** One dashboard: KPI tiles, its charts and the detail table. */
export function Board({ data }: { data: BoardData }) {
  const right = (f: Fmt) => f !== "text" && f !== "date";
  return (
    <div className="gb-board">
      <div className="gb-board-head">
        <div>
          <h3 className="gb-title"><span className="gb-key-chip">{data.key}</span>{data.title}</h3>
          <p className="small">{data.summary}</p>
          <p className="small gb-source">Live from {data.views.map((v) => <code key={v}>beta_gold.{v}</code>)} · read on Trino {fmtValue(data.queried_at, "date")}</p>
        </div>
      </div>
      <div className="gb-tiles">
        {data.tiles.map((t) => (
          <div key={t.label} className="gb-tile">
            <div className="gb-tile-label">{t.label}</div>
            <div className="gb-tile-value">{fmtValue(t.value, t.fmt)}</div>
            <div className="small">{t.footnote}</div>
          </div>
        ))}
      </div>
      <div className="gb-charts">{data.charts.map((c) => <ChartCard key={c.id} c={c} />)}</div>
      {!NO_TABLE.has(data.key) && <section className="gb-card">
        <header className="gb-card-head"><div><h3>{data.table.title}</h3><p className="small">{data.table.description} · {data.table.rows.length} rows</p></div></header>
        <div className="gb-table-wrap tall">
          <table className="grid compact" aria-label={data.table.title}>
            <thead><tr>{data.table.columns.map((c) => <th key={c.label} className={right(c.fmt) ? "num" : undefined}>{c.label}</th>)}</tr></thead>
            <tbody>{data.table.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={right(data.table.columns[j].fmt) ? "num" : undefined}>{fmtValue(v, data.table.columns[j].fmt, true)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </section>}
    </div>
  );
}

/** The D1 to D6 picker and the open dashboard. `fallback` is shown if the gold views cannot be read. */
/** Boards shown without their detail table (product owner's choice: D1 reads from its tiles and charts). */
const NO_TABLE = new Set(["D1"]);

/** The gold views name use cases "1A Sensor layout", "3 Costing and quotation": show the name without the code. */
const CODE = /^(?:UC)?\d[AB]?\s+(?=[A-Z])/;
export function plainNames(d: BoardData): BoardData {
  const strip = (v: unknown) => (typeof v === "string" ? v.replace(CODE, "") : v);
  return {
    ...d,
    charts: d.charts.map((c) => ({ ...c, labels: c.labels.map((l) => String(strip(l))) })),
    table: d.table && { ...d.table, rows: d.table.rows.map((r) => r.map(strip) as typeof r) },
  };
}

export function GoldBoards({ fallback }: { fallback: React.ReactNode }) {
  const [list, setList] = useState<Listing["boards"] | null>(null);
  const [key, setKey] = useState("D1");
  const [boards, setBoards] = useState<Record<string, BoardData>>({});
  const [failed, setFailed] = useState(false);
  useEffect(() => { api<Listing>("/api/prism/boards").then((d) => setList(d.boards)).catch(() => setFailed(true)); }, []);
  useEffect(() => {
    if (!list || boards[key]) return;
    let live = true;
    // Trino can be slow on a small machine: two more tries, a few seconds apart, before the simpler view.
    const read = (tries: number): Promise<void> => api<BoardData>(`/api/prism/boards/${key}`)
      .then((d) => { if (live) setBoards((b) => ({ ...b, [key]: plainNames(d) })); })
      .catch(() => (tries > 0 && live ? new Promise<void>((r) => setTimeout(r, 4000)).then(() => read(tries - 1)) : live ? setFailed(true) : undefined));
    void read(2);
    return () => { live = false; };
  }, [list, key, boards]);
  if (failed) return <>{fallback}</>;
  if (!list) return <div className="state state-loading" role="status">Loading the dashboards...</div>;
  const open = boards[key];
  return (
    <div>
      <div className="gb-tabs" role="tablist" aria-label="Dashboards">
        {list.map((b) => (
          <button key={b.key} role="tab" type="button" aria-selected={b.key === key} className={b.key === key ? "on" : ""} onClick={() => setKey(b.key)}>
            <span className="gb-key-chip">{b.key}</span>{b.title}
          </button>
        ))}
      </div>
      {open ? <Board data={open} /> : <div className="state state-loading" role="status">Reading {key} from the gold views...</div>}
    </div>
  );
}
