import { useState } from "react";
import type { VerifyItem, VerifyQueue as Queue } from "../contracts";
import { Resource, useFeature, useResource } from "../features";
import { FeatureButton, pct, useAction } from "./common";
import { userLabel } from "../userLabel";

/** "Extracted from PDF/OCR: verify" (VERIFY-QUEUE): every value read from a PDF or by OCR waits here until a person
 *  confirms or edits it. Bulk confirm is allowed only when every chosen item is at or above the threshold. */
export function VerifyQueue() {
  const res = useResource<Queue>("/api/verify-queue", (q) => q.items.length === 0);
  return (
    <div>
      <h1><span className="flag flag-warn flag-big">Extracted from PDF/OCR: verify</span></h1>
      <p className="lead">
        Values read from PDF drawings and schedules, or by OCR, are not used until confirmed. Every confirmation and edit
        is written to the audit trail.
      </p>
      <Resource state={res.state} what="the verification queue" empty="Nothing to verify: no value has been extracted from a PDF or by OCR.">
        {(q) => <QueueTable q={q} reload={res.reload} />}
      </Resource>
      {res.state.status !== "ok" && <QueueTable q={{ threshold: 0, items: [] }} reload={res.reload} placeholder />}
    </div>
  );
}

function QueueTable({ q, reload, placeholder }: { q: Queue; reload: () => void; placeholder?: boolean }) {
  const f = useFeature("VERIFY-QUEUE");
  const act = useAction();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [edits, setEdits] = useState<Record<string, string>>({});
  const chosen = q.items.filter((i) => picked.has(i.id));
  const below = chosen.filter((i) => i.confidence < q.threshold);
  const bulkWhy = chosen.length === 0 ? "Choose items first"
    : below.length ? `${below.length} chosen item(s) below the ${pct(q.threshold)} threshold: confirm them one by one` : "";

  const confirm = async (it: VerifyItem) => {
    if (await act.run(`/api/verify-queue/${it.id}/confirm`, "POST", { value: edits[it.id] ?? it.value }, "Confirmed.")) reload();
  };
  const bulk = async () => {
    if (await act.run("/api/verify-queue/bulk-confirm", "POST", { ids: chosen.map((i) => i.id) }, `${chosen.length} confirmed.`)) { setPicked(new Set()); reload(); }
  };

  return (
    <div className="panel">
      <p>
        <b>Bulk-confirm threshold: {placeholder ? "set by the backend" : pct(q.threshold)} confidence.</b>{" "}
        <span className="small">Bulk confirm works only when every chosen item is at or above it.</span>
      </p>
      <table className="grid">
        <thead><tr><th></th><th>Source</th><th>Document / page</th><th>Field</th><th>Value</th><th className="num">Confidence</th><th>Status</th><th></th></tr></thead>
        <tbody>
          {q.items.map((it) => {
            const low = it.confidence < q.threshold;
            return (
              <tr key={it.id} className={low ? "warnrow" : ""}>
                <td><input type="checkbox" aria-label={`Choose ${it.field}`} checked={picked.has(it.id)} disabled={!f.built}
                  onChange={(e) => { const n = new Set(picked); if (e.target.checked) n.add(it.id); else n.delete(it.id); setPicked(n); }} /></td>
                <td><span className="flag flag-warn">Extracted from {it.source}: verify</span></td>
                <td className="small">{it.document}, p. {it.page}</td><td>{it.field}</td>
                <td><input value={edits[it.id] ?? it.value} disabled={!f.built} onChange={(e) => setEdits({ ...edits, [it.id]: e.target.value })} /></td>
                <td className="num">{pct(it.confidence)}{low && <span className="bad"> below threshold</span>}</td>
                <td>{it.status}{it.by && <span className="small"> by {userLabel(it.by)}</span>}</td>
                <td><FeatureButton feature="VERIFY-QUEUE" disabled={act.busy} onClick={() => confirm(it)}>
                  {edits[it.id] !== undefined && edits[it.id] !== it.value ? "Save edit" : "Confirm"}</FeatureButton></td>
              </tr>
            );
          })}
          {q.items.length === 0 && <tr><td colSpan={8} className="small">No items.</td></tr>}
        </tbody>
      </table>
      <p>
        <FeatureButton feature="VERIFY-QUEUE" className="primary" disabled={act.busy || !!bulkWhy} title={bulkWhy} onClick={bulk}>
          Confirm {chosen.length || ""} chosen</FeatureButton>{" "}
        {bulkWhy && f.built && <span className="small">{bulkWhy}.</span>}
      </p>
      {act.view}
    </div>
  );
}
