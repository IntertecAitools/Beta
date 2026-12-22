import { useEffect, useState } from "react";
import type { RatioTable } from "../contracts";
import { Resource, useFeature, useResource } from "../features";
import { FeatureButton, useAction } from "./common";

/** UC3 related-item ratio table (UC3-RATIOS): push buttons, frames, LCP enclosures and cable per detector count. */
export function Uc3Ratios() {
  const f = useFeature("UC3-RATIOS");
  const res = useResource<RatioTable>("/api/uc3/ratios", (d) => d.rows.length === 0);
  const act = useAction();
  const [ratios, setRatios] = useState<Record<string, string>>({});
  useEffect(() => { if (res.state.status === "ok") setRatios(Object.fromEntries(res.state.data.rows.map((r) => [r.item_code, r.ratio]))); }, [res.state]);

  return (
    <div>
      <h1>UC3: related-item ratios</h1>
      <p className="lead">
        Beta's ratios that work out push buttons, frames, LCP enclosures and cable from the detector count (FR-3-03). Until
        they exist, SP-01's related-item quantities are demo defaults, source unverified.
      </p>
      <Resource state={res.state} what="the ratio table" empty="No ratios entered yet.">
        {(d) => (
          <table className="grid">
            <thead><tr><th>Item</th><th>Description</th><th className="num">Per detectors</th><th>Ratio</th><th>Source</th></tr></thead>
            <tbody>{d.rows.map((r) => (
              <tr key={r.item_code}><td>{r.item_code}</td><td>{r.description}</td><td className="num">{r.per_detectors}</td>
                <td><input value={ratios[r.item_code] ?? ""} disabled={!f.built} onChange={(e) => setRatios({ ...ratios, [r.item_code]: e.target.value })} /></td>
                <td className="small">{r.source}</td></tr>
            ))}</tbody>
          </table>
        )}
      </Resource>
      <FeatureButton feature="UC3-RATIOS" className="primary" disabled={act.busy}
        onClick={async () => { if (await act.run("/api/uc3/ratios", "PUT", { ratios }, "Saved.")) res.reload(); }}>Save ratios</FeatureButton>
      {act.view}
    </div>
  );
}
