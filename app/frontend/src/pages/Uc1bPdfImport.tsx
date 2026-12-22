import { useEffect, useRef, useState } from "react";
import type { PdfImport } from "../contracts";
import { Resource, useFeature, useResource } from "../features";
import { FeatureButton, pct, useAction } from "./common";

/** UC1B PDF schedule import review (UC1B-SCHED-PDF): upload, then confirm what each column means. */
export function Uc1bPdfImport() {
  const f = useFeature("UC1B-SCHED-PDF");
  const list = useResource<PdfImport[]>("/api/uc1b/pdf-imports");
  const [sel, setSel] = useState<string | null>(null);
  const act = useAction();
  const input = useRef<HTMLInputElement>(null);

  const upload = async () => {
    const file = input.current?.files?.[0];
    if (!file) return;
    const fd = new FormData(); fd.append("file", file, file.name);
    const r = await act.run<PdfImport>("/api/uc1b/pdf-imports", "POST", fd);
    if (r) { setSel(r.id); list.reload(); }
  };

  return (
    <div>
      <h1>UC1B: PDF schedule import</h1>
      <p className="lead">
        A consultant's air outlet schedule as PDF. Columns are read from the text layer, or by OCR when there is none, and
        every column's meaning is confirmed here before any line is selected. Excel schedules use the Schedule selection screen.
      </p>
      <div className="panel">
        <input ref={input} type="file" accept=".pdf" disabled={!f.built} aria-label="PDF schedule" />{" "}
        <FeatureButton feature="UC1B-SCHED-PDF" className="primary" disabled={act.busy} onClick={upload}>Upload and read columns</FeatureButton>
        {act.view}
      </div>
      <h2>Imports</h2>
      <Resource state={list.state} what="PDF imports" empty="No PDF schedule imported yet.">
        {(rows) => (
          <table className="grid">
            <thead><tr><th>File</th><th>Pages</th><th>Read by</th><th>Status</th><th>Created</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} className={sel === r.id ? "chosenrow" : ""}>
                <td><a href="#uc1b-pdf-import" onClick={(e) => { e.preventDefault(); setSel(r.id); }}>{r.file_name}</a></td>
                <td>{r.pages}</td><td>{r.method}</td><td><span className="status">{r.status}</span></td><td className="small">{r.created_at}</td></tr>
            ))}</tbody>
          </table>
        )}
      </Resource>
      {sel && <ColumnReview id={sel} onDone={list.reload} />}
    </div>
  );
}

function ColumnReview({ id, onDone }: { id: string; onDone: () => void }) {
  const res = useResource<PdfImport>(`/api/uc1b/pdf-imports/${id}`);
  const [targets, setTargets] = useState<Record<number, string>>({});
  const act = useAction();
  useEffect(() => {
    if (res.state.status === "ok") setTargets(Object.fromEntries(res.state.data.columns.map((c) => [c.index, c.target ?? ""])));
  }, [res.state]);

  return (
    <>
      <h2>Column confirmation</h2>
      <Resource state={res.state} what="the import" empty="This import has no columns.">
        {(d) => (
          <>
            <p><span className="flag flag-warn">Extracted from PDF/OCR: verify</span> Headings below were read from {d.file_name} by {d.method}.</p>
            <table className="grid">
              <thead><tr><th>#</th><th>Heading found</th><th>Means</th><th className="num">Confidence</th><th>Confirmed</th></tr></thead>
              <tbody>{d.columns.map((c) => (
                <tr key={c.index}><td>{c.index + 1}</td><td>{c.heading_found}</td>
                  <td><select value={targets[c.index] ?? ""} onChange={(e) => setTargets({ ...targets, [c.index]: e.target.value })}>
                    <option value="">(ignore column)</option>{d.targets.map((t) => <option key={t}>{t}</option>)}</select></td>
                  <td className="num">{pct(c.confidence)}</td><td>{c.confirmed ? "yes" : "no"}</td></tr>
              ))}</tbody>
            </table>
            <FeatureButton feature="UC1B-SCHED-PDF" className="primary" disabled={act.busy}
              onClick={async () => {
                const body = { columns: Object.entries(targets).map(([index, target]) => ({ index: Number(index), target: target || null })) };
                if (await act.run(`/api/uc1b/pdf-imports/${id}/columns`, "POST", body, "Columns confirmed.")) { res.reload(); onDone(); }
              }}>Confirm columns</FeatureButton>
            {act.view}
            <h2>First rows as read</h2>
            <table className="grid compact"><tbody>{d.preview.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody></table>
          </>
        )}
      </Resource>
    </>
  );
}
