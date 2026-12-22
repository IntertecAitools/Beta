import { useEffect, useState } from "react";
import type { ErpConnection, Integration, IntegrationTest } from "../contracts";
import { FlagBadge, Resource, useFeature, useResource } from "../features";
import { FeatureButton, useAction } from "./common";

type Limits = { converter: string };

/** Admin > Integrations: DWG converter (INT-DWG), OCR engine (INT-OCR), ERP connection status (INT-ERP). */
export function AdminIntegrations() {
  const limits = useResource<Limits>("/api/uc1a/limits");
  return (
    <div>
      <h1>Admin: integrations</h1>
      <p className="lead">External tools the demo would hand work to. Nothing here is configured in this build.</p>
      <div className="cols">
        <Adapter kind="dwg" feature="INT-DWG" title="DWG converter" testLabel="Test converter"
          current={limits.state.status === "ok" ? `UC1A reports the converter as: ${limits.state.data.converter}` : null} />
        <Adapter kind="ocr" feature="INT-OCR" title="OCR engine" testLabel="Test OCR engine" current={null} />
        <Erp />
      </div>
    </div>
  );
}

function Adapter({ kind, feature, title, testLabel, current }: {
  kind: "dwg" | "ocr"; feature: string; title: string; testLabel: string; current: string | null;
}) {
  const f = useFeature(feature);
  const res = useResource<Integration>(`/api/admin/integrations/${kind}`);
  const act = useAction();
  const [adapter, setAdapter] = useState("");
  const [path, setPath] = useState("");
  const [test, setTest] = useState<IntegrationTest | null>(null);
  useEffect(() => {
    if (res.state.status === "ok") { setAdapter(res.state.data.adapter ?? ""); setPath(res.state.data.path ?? ""); setTest(res.state.data.last_test); }
  }, [res.state]);
  const adapters = res.state.status === "ok" ? res.state.data.adapters : [];

  return (
    <div className="panel">
      <b>{title}</b> <FlagBadge status={f.status} />
      {current && <p className="small">{current}</p>}
      <Resource state={res.state} what={title} empty="Not configured.">
        {(d) => <p className="small">{d.configured ? `Configured: ${d.adapter} at ${d.path}` : "Not configured."}</p>}
      </Resource>
      <div className="form-grid">
        <label>Adapter<select value={adapter} disabled={!f.built} onChange={(e) => setAdapter(e.target.value)}>
          <option value="">Choose an adapter</option>{adapters.map((a) => <option key={a}>{a}</option>)}</select></label>
        <label>Path<input value={path} disabled={!f.built} placeholder="Path to the executable or service"
          onChange={(e) => setPath(e.target.value)} /></label>
      </div>
      <FeatureButton feature={feature} disabled={act.busy || !adapter || !path}
        onClick={async () => { if (await act.run(`/api/admin/integrations/${kind}`, "PUT", { adapter, path }, "Saved.")) res.reload(); }}>
        Save</FeatureButton>
      <FeatureButton feature={feature} disabled={act.busy}
        onClick={async () => setTest(await act.run<IntegrationTest>(`/api/admin/integrations/${kind}/test`, "POST"))}>
        {testLabel}</FeatureButton>
      {test && <div className={test.ok ? "ok-box" : "error"}>{test.ok ? "Test passed" : "Test failed"} at {test.at}: {test.message}</div>}
      {act.view}
    </div>
  );
}

/** ERP connection: status only. The contract has no field for credentials, so none can be shown. */
function Erp() {
  const f = useFeature("INT-ERP");
  const res = useResource<ErpConnection>("/api/admin/integrations/erp");
  return (
    <div className="panel">
      <b>ERP connection</b> <FlagBadge status={f.status} />
      <p className="small">Status only. Credentials and tokens are never displayed. An approved quotation is posted to Odoo as a sales order (FR-3-08).</p>
      <Resource state={res.state} what="ERP status" empty="No ERP connection recorded.">
        {(d) => (
          <table className="grid compact"><tbody>
            <tr><th>Connected</th><td>{d.connected ? "yes" : "no"}</td></tr>
            <tr><th>System</th><td>{d.system ?? "-"}</td></tr>
            <tr><th>Host</th><td>{d.host ?? "-"}</td></tr>
            <tr><th>Last check</th><td>{d.last_check ?? "-"}</td></tr>
            <tr><th>Message</th><td>{d.message}</td></tr>
          </tbody></table>
        )}
      </Resource>
    </div>
  );
}
