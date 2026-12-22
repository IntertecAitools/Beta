import { readSaved } from "../saved";
import { TakeoffSchedule } from "../components/TakeoffSchedule";
import { PRESENT } from "../present";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, download } from "../api";
import { Badge } from "../components/Badge";
import { FlagBadge, useFeature, useResource } from "../features";
import type { TextLayer } from "../contracts";

type LegendRow = { code: string; description: string; block: string };
type FileView = {
  id: string; name: string; size_mb: number; status: string; progress: number; message: string;
  ai_counts?: { symbol: string; description: string; count: number; note: string }[] | null;
  source_class: string | null; drawing_no: string | null; level: string | null; legend_layer: string | null;
  legend: LegendRow[]; legend_found?: boolean; legend_rows?: number; swatches_skipped?: number;
};
type Sym = { symbol: string; description: string; in_legend_on: string[]; not_in_legend_on: string[]; selected: boolean };
type Row = {
  file_id: string; drawing_no: string; level: string; symbol: string; description: string; in_legend: boolean;
  plan_inserts: number; duplicates: number; count: number; flag: string; answer_key_match: boolean | null;
};
type Total = { symbol: string; description: string; per_drawing: Record<string, number>; total: number; flags: string[] };
type Batch = {
  id: string; created_at: string; files: FileView[]; processing: boolean; symbols: Sym[]; selection: string[] | null;
  levels: { file_id: string; drawing_no: string; level: string }[]; per_level: Row[]; building_totals: Total[];
};
type BatchItem = { id: string; created_at: string; files: string[]; done: number };
type Limits = {
  per_file_mb: Record<string, number>; max_files_per_set: number; max_set_mb: number; max_session_mb: number;
  source: string; notes: string[]; accepted: string[]; converter: string;
};

const STATUS_LABEL: Record<string, string> = {
  queued: "Queued", processing: "Processing", done: "Counted", failed: "Failed", rejected: "Rejected",
  unsupported: "Not supported", needs_conversion: "Needs conversion", needs_review: "Check counts",
};

export function Uc1a() {
  const [limits, setLimits] = useState<Limits | null>(null);
  const [batches, setBatches] = useState<BatchItem[]>([]);
  const [batch, setBatch] = useState<Batch | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [viewFile, setViewFile] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [chosen, setChosen] = useState<File[]>([]);
  const [err, setErr] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const loadBatch = useCallback(async (id: string) => {
    const b = await api<Batch>(`/api/uc1a/batches/${id}`);
    setBatch(b);
    localStorage.setItem("beta-saved:uc1a-open", JSON.stringify(id));
    setPicked(new Set(b.symbols.filter((s) => s.selected).map((s) => s.symbol)));
    return b;
  }, []);

  useEffect(() => {
    api<Limits>("/api/uc1a/limits").then(setLimits).catch((e) => setErr(e.message));
    api<BatchItem[]>("/api/uc1a/batches").then((l) => {
      setBatches(l);
      const kept = readSaved<string>("uc1a-open");
      if (l.length) loadBatch(kept && l.some((x) => x.id === kept) ? kept : l[0].id);
    }).catch((e) => setErr(e.message)).finally(() => setLoaded(true));
  }, [loadBatch]);

  // Poll while files are still processing in the background.
  useEffect(() => {
    if (!batch?.processing) return;
    const t = setTimeout(() => loadBatch(batch.id).catch((e) => setErr(e.message)), 700);
    return () => clearTimeout(t);
  }, [batch, loadBatch]);

  useEffect(() => {
    if (batch && !batch.levels.find((l) => l.file_id === viewFile)) setViewFile(batch.levels[0]?.file_id ?? "");
  }, [batch, viewFile]);

  const afterUpload = async (b: Batch) => {
    setBatch(b);
    setPicked(new Set(b.symbols.map((s) => s.symbol)));
    setBatches(await api<BatchItem[]>("/api/uc1a/batches"));
  };

  const upload = async () => {
    const files = fileInput.current?.files;
    if (!files || files.length === 0) { setErr("Choose one or more drawing files first."); return; }
    const fd = new FormData();
    Array.from(files).forEach((f) => fd.append("files", f, f.name));
    setBusy(true); setErr("");
    try { await afterUpload(await api<Batch>("/api/uc1a/batches", { method: "POST", body: fd })); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); setChosen([]); if (fileInput.current) fileInput.current.value = ""; }
  };

  const standIn = async () => {
    setBusy(true); setErr("");
    try { await afterUpload(await api<Batch>("/api/uc1a/batches/stand-in", { method: "POST" })); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); }
  };

  const applySelection = async () => {
    if (!batch) return;
    try {
      const b = await api<Batch>(`/api/uc1a/batches/${batch.id}/selection`, {
        method: "PUT", body: JSON.stringify({ symbols: Array.from(picked) }),
      });
      setBatch(b);
    } catch (e) { setErr((e as Error).message); }
  };

  const toggle = (s: string) => {
    const n = new Set(picked);
    if (n.has(s)) n.delete(s); else n.add(s);
    setPicked(n);
  };

  const dirty = useMemo(() => {
    if (!batch) return false;
    const cur = batch.symbols.filter((s) => s.selected).map((s) => s.symbol).sort().join(",");
    return cur !== Array.from(picked).sort().join(",");
  }, [batch, picked]);

  const selectedCodes = batch ? batch.symbols.filter((s) => s.selected).map((s) => s.symbol) : [];
  const hasStandIn = batch?.files.some((f) => f.source_class === "stand_in");

  return (
    <div>
      <h1>UC1A: Quantity take-off</h1>
      <p className="lead">
        Upload a building's drawing set (one drawing per level). Each drawing's own legend is read, you choose the
        symbols to count, and the counts per level and per building export to Excel. Counting is done by the
        legend-based counter in <code>docs/beta/counter</code>.
      </p>

      <div className="notice caveat">
        <b>Input formats.</b> DXF is read directly. <b>PDF is not supported</b>: the stand-in PDFs have no text layer,
        so legends and symbols cannot be read from them. <b>DWG needs a conversion step</b> to DXF with a licensed
        library; that step is pluggable and is <b>{limits?.converter ?? "not configured"}</b> here, so DWG files are
        reported, not read.
      </div>

      <h2>1. Upload</h2>
      <div className="panel">
        <input ref={fileInput} type="file" multiple accept=".dxf,.dwg,.pdf" aria-label="Drawing files (DWG, PDF, DXF)"
          onChange={(e) => setChosen(Array.from(e.target.files ?? []))} />
        <button disabled={busy} onClick={upload}>Upload and count</button>
        <span className="sep">or</span>
        <button disabled={busy} onClick={standIn}>{PRESENT ? "Load drawings SH-EL-LT-L07 + B01" : "Use the stand-in set (SH-EL-LT-L07 + B01)"}</button>
        {chosen.length > 0 && (
          <table className="grid compact" style={{ marginTop: 8 }}>
            <thead><tr><th>Chosen file</th><th className="num">MB</th><th>Type</th><th>Text layer / converter</th></tr></thead>
            <tbody>{chosen.map((f) => (
              <tr key={f.name}><td>{f.name}</td><td className="num">{(f.size / 1048576).toFixed(2)}</td>
                <td>{ext(f.name).toUpperCase().slice(1) || "?"}</td><td><RouteCell name={f.name} converter={limits?.converter} /></td></tr>
            ))}</tbody>
          </table>
        )}
        {!limits && !err && <div className="state state-loading" role="status">Loading upload limits...</div>}
        {limits && (
          <div className="small" style={{ marginTop: 8 }}>
            Limits <Badge cls="stand_in" title={limits.source} />: DWG/DXF {limits.per_file_mb[".dxf"]} MB, PDF{" "}
            {limits.per_file_mb[".pdf"]} MB per file; {limits.max_files_per_set} files and {limits.max_set_mb} MB per
            building set; {limits.max_session_mb} MB per session. {limits.notes.join(" ")}
          </div>
        )}
      </div>
      {err && <div className="error">{err}</div>}

      {loaded && batches.length === 0 && !batch && (
        <div className="state state-empty">No drawing set uploaded yet. Upload DWG, PDF or DXF files, or use the stand-in set.</div>
      )}
      {batches.length > 1 && (
        <label className="small">Upload batch{" "}
          <select value={batch?.id ?? ""} onChange={(e) => loadBatch(e.target.value)}>
            {batches.map((b) => <option key={b.id} value={b.id}>{b.created_at} · {b.files.join(", ")}</option>)}
          </select>
        </label>
      )}

      {batch && batch.files.filter((f) => f.status === "needs_review").map((f) => (
        <AiReview key={f.id} batchId={batch.id} file={f} onDone={(b) => setBatch(b)} />))}
      {batch && (
        <>
          <table className="grid">
            <thead><tr><th>File</th><th className="num">MB</th><th>Status</th><th>Text layer / converter</th><th>Drawing</th><th>Level</th><th>Legend</th><th>Message</th></tr></thead>
            <tbody>
              {batch.files.map((f) => (
                <tr key={f.id}>
                  <td>{f.name} {f.source_class === "stand_in" && <Badge cls="stand_in" title="Synthetic stand-in drawing with answer key" />}</td>
                  <td className="num">{f.size_mb.toFixed(2)}</td>
                  <td>
                    <span className={`status status-${f.status}`}>{STATUS_LABEL[f.status] ?? f.status}</span>
                    {(f.status === "queued" || f.status === "processing") && (
                      <div className="bar"><div style={{ width: `${f.progress}%` }} /></div>
                    )}
                  </td>
                  <td><RouteCell name={f.name} fileId={f.id} converter={limits?.converter} /></td>
                  <td>{f.drawing_no}</td>
                  <td>{f.level}</td>
                  <td>{f.status === "done" ? (f.legend_found ? `${f.legend_rows} rows (layer ${f.legend_layer})` : "NOT FOUND") : ""}</td>
                  <td className="small">{f.message}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {batch.symbols.length > 0 && (
            <>
              <h2>2. Legends read from the drawings</h2>
              <div className="cols">
                {batch.files.filter((f) => f.status === "done").map((f) => (
                  <div key={f.id} className="panel">
                    <b>{f.drawing_no}</b> · {f.level}
                    <table className="grid compact">
                      <thead><tr><th>Code</th><th>Description</th></tr></thead>
                      <tbody>
                        {f.legend.map((l) => <tr key={l.code}><td><b>{l.code}</b></td><td>{l.description}</td></tr>)}
                      </tbody>
                    </table>
                    <div className="small">{f.swatches_skipped} legend swatches ignored when counting.</div>
                  </div>
                ))}
              </div>

              <h2>3. Symbols to count</h2>
              <div className="panel">
                <div className="sym-grid">
                  {batch.symbols.map((s) => (
                    <label key={s.symbol} className={s.not_in_legend_on.length ? "sym warn" : "sym"}>
                      <input type="checkbox" checked={picked.has(s.symbol)} onChange={() => toggle(s.symbol)} />
                      <b>{s.symbol}</b> {s.description}
                      {s.not_in_legend_on.length > 0 && <span className="small"> · not in legend on {s.not_in_legend_on.join(", ")}</span>}
                    </label>
                  ))}
                </div>
                <button onClick={() => setPicked(new Set(batch.symbols.map((s) => s.symbol)))}>All</button>{" "}
                <button onClick={() => setPicked(new Set())}>None</button>{" "}
                <button className="primary" disabled={!dirty} onClick={applySelection}>Apply selection</button>
              </div>

              <h2>4. Counts per level and building totals</h2>
              <table className="grid">
                <thead>
                  <tr>
                    <th>Symbol</th><th>Description</th>
                    {batch.levels.map((l) => <th key={l.file_id} className="num">{l.level}<div className="small">{l.drawing_no}</div></th>)}
                    <th className="num">Building total</th><th>Flags</th>
                  </tr>
                </thead>
                <tbody>
                  {batch.building_totals.map((t) => (
                    <tr key={t.symbol} className={t.flags.length ? "warnrow" : ""}>
                      <td><b>{t.symbol}</b></td><td>{t.description}</td>
                      {batch.levels.map((l) => <td key={l.file_id} className="num">{t.per_drawing[l.drawing_no] ?? 0}</td>)}
                      <td className="num"><b>{t.total}</b></td>
                      <td className="small">{t.flags.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                <button className="primary" disabled={!selectedCodes.length}
                  onClick={() => download(`/api/uc1a/batches/${batch.id}/report.xlsx`, `UC1A_symbol_counts_${batch.id}.xlsx`).catch((e) => setErr(e.message))}>
                  Download Excel report
                </button>
                <span className="small"> Sheets: building totals, per level detail, symbol locations, read log.</span>
              </p>
              <TakeoffSchedule batchId={batch.id} />

              <h2>Per level detail</h2>
              <table className="grid">
                <thead>
                  <tr>
                    <th>Drawing</th><th>Level</th><th>Symbol</th><th>In legend</th><th className="num">Inserts on plan</th>
                    <th className="num">Duplicates ignored</th><th className="num">Counted</th><th>Flag</th>
                    {hasStandIn && <th>Answer key <Badge cls="stand_in" /></th>}
                  </tr>
                </thead>
                <tbody>
                  {batch.per_level.map((r) => (
                    <tr key={r.file_id + r.symbol} className={r.flag ? "warnrow" : ""}>
                      <td>{r.drawing_no}</td><td>{r.level}</td><td><b>{r.symbol}</b></td>
                      <td>{r.in_legend ? "Yes" : <b>NO</b>}</td>
                      <td className="num">{r.plan_inserts}</td><td className="num">{r.duplicates}</td>
                      <td className="num"><b>{r.count}</b></td><td className="small">{r.flag}</td>
                      {hasStandIn && <td>{r.answer_key_match === null ? "" : r.answer_key_match ? "matches" : <b className="bad">differs</b>}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>

              <h2>Check on the drawing</h2>
              <p className="small">
                Every counted symbol of the selection is circled in blue; stacked duplicates that were ignored are
                marked with a red dashed ring. Legend swatches are grey and never counted.
              </p>
              <select value={viewFile} onChange={(e) => setViewFile(e.target.value)}>
                {batch.levels.map((l) => <option key={l.file_id} value={l.file_id}>{l.drawing_no} · {l.level}</option>)}
              </select>
              {viewFile && selectedCodes.length > 0 && (
                <div className="drawing">
                  <img alt="drawing with counted symbols highlighted"
                    src={`/api/uc1a/batches/${batch.id}/files/${viewFile}/view.svg?symbols=${encodeURIComponent(selectedCodes.join(","))}`} />
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}

const ext = (name: string) => { const i = name.lastIndexOf("."); return i < 0 ? "" : name.slice(i).toLowerCase(); };

/** Per-file route: DXF is read directly; DWG needs the converter (INT-DWG); PDF needs a text-layer check (UC1A-PDF). */
function RouteCell({ name, fileId, converter }: { name: string; fileId?: string; converter?: string }) {
  const e = ext(name);
  const dwg = useFeature("UC1A-DWG");
  if (e === ".dxf") return <span className="small">Read directly, no conversion</span>;
  if (e === ".dwg") return <span className="small"><FlagBadge status={dwg.status} /> Converter: {converter ?? "not configured"}</span>;
  if (e === ".pdf") return fileId ? <TextLayerCell fileId={fileId} /> : <span className="small"><FlagBadge status="NOT-BUILT" /> Text-layer check after upload</span>;
  return <span className="small">Not a drawing type (DWG, PDF, DXF)</span>;
}

/** GET /api/uc1a/files/{id}/text-layer; 501 until UC1A-PDF is built. */
function TextLayerCell({ fileId }: { fileId: string }) {
  const { state } = useResource<TextLayer>(`/api/uc1a/files/${fileId}/text-layer`);
  if (state.status === "loading") return <span className="small">Checking text layer...</span>;
  if (state.status === "notbuilt") return <span className="small"><FlagBadge status="NOT-BUILT" /> Text-layer check</span>;
  if (state.status === "error") return <span className="small bad">Text-layer check failed: {state.message}</span>;
  const d = state.data;
  return <span className="small">{d.has_text_layer ? `Text layer on ${d.pages_with_text} of ${d.pages} pages` : "No text layer: needs OCR"}</span>;
}

/** A PDF drawing read by AI vision: a person checks (and may correct) the counts before they are used. */
function AiReview({ batchId, file, onDone }: { batchId: string; file: FileView; onDone: (b: Batch) => void }) {
  const [counts, setCounts] = useState<Record<string, string>>(
    () => Object.fromEntries((file.ai_counts ?? []).map((c) => [c.symbol, String(c.count)])));
  const [dno, setDno] = useState(file.drawing_no ?? "");
  const [lvl, setLvl] = useState(file.level ?? "");
  const [err, setErr] = useState("");
  const confirm = () => {
    const bad = Object.values(counts).some((v) => !/^\d+$/.test(v.trim()));
    if (bad) { setErr("Every count must be a whole number."); return; }
    api<Batch>(`/api/uc1a/batches/${batchId}/files/${file.id}/confirm`, { method: "POST", body: JSON.stringify({
      drawing_no: dno, level: lvl, counts: Object.fromEntries(Object.entries(counts).map(([k, v]) => [k, Number(v)])) }) })
      .then(onDone).catch((e) => setErr(e.message));
  };
  return (
    <div className="panel">
      <b>Check the counts read from {file.name}</b>
      <p className="small">This PDF was read by AI vision. Check each count against the drawing, correct any that are wrong, then
        confirm. The floor schedule and quotation use these counts only after they are confirmed.</p>
      <div className="form-grid">
        <label>Drawing <input value={dno} onChange={(e) => setDno(e.target.value)} /></label>
        <label>Level <input value={lvl} onChange={(e) => setLvl(e.target.value)} /></label>
      </div>
      <table className="grid compact">
        <thead><tr><th>Symbol</th><th>Description</th><th className="num">Count</th><th>Reader's note</th></tr></thead>
        <tbody>{(file.ai_counts ?? []).map((c) => (
          <tr key={c.symbol}><td><b>{c.symbol}</b></td><td>{c.description}</td>
            <td className="num"><input style={{ width: 80 }} inputMode="numeric" aria-label={`${c.symbol} count`} value={counts[c.symbol] ?? ""}
              onChange={(e) => setCounts({ ...counts, [c.symbol]: e.target.value })} /></td>
            <td className="small">{c.note}</td></tr>))}</tbody>
      </table>
      <button className="primary" onClick={confirm}>Confirm counts</button>{err && <span className="small bad"> {err}</span>}
    </div>
  );
}
