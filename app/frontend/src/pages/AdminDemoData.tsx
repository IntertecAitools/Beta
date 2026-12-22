import { PRESENT } from "../present";
import { useState } from "react";
import { useApp } from "../features";
import { useAction } from "./common";

type ResetResult = { removed: Record<string, number>; quotations: number; seeded: string | null };

/** Admin > Demo data: put the demo back to its starting state (demo mode only, Administrator, audited). */
export function AdminDemoData() {
  const { meta, user } = useApp();
  const act = useAction();
  const [confirm, setConfirm] = useState(false);
  const [res, setRes] = useState<ResetResult | null>(null);
  const allowed = !!meta?.demo_mode && (user?.role === meta?.demo_admin_role || user?.role === "Platform admin");
  const why = !meta?.demo_mode ? "Demo mode is off (BETA_DEMO_MODE)" :
    !allowed ? `Only the ${meta?.demo_admin_role} demo user can reset demo data` : undefined;
  const reset = async () => {
    setConfirm(false);
    const r = await act.run<ResetResult>("/api/admin/reset-demo", "POST", undefined, PRESENT ? "Data reset." : "Demo data reset.");
    if (r) setRes(r);
  };
  return (
    <div>
      <h1>{PRESENT ? "Data reset" : "Demo data"}</h1>
      {PRESENT ? <p className="lead">After a reset the app holds one quotation: Q-BI-0001, SP-01 at 15% margin, AED 348,423.53, pending approval by GM Sales (AP-02).</p> : <p className="lead">
        A fresh demo starts with one quotation: SP-01 at 15% margin, 348,423.53, pending approval by GM Sales (AP-02),
        labelled as a regression of the demo's arithmetic (quantities partly demo defaults, source unverified).
      </p>}
      <div className="panel">
        <b>{PRESENT ? "Reset data" : "Reset demo data"}</b>
        <p className="small">
          Removes every quotation, upload, selection run and schedule made in the app, then creates the canonical quotation
          again. The audit trail is kept, and the reset is recorded in it.{!PRESENT && <> Demo mode only; the {meta?.demo_admin_role ?? "Administrator"} is
          a demo user, not a Beta role (who administers the real system is open, OQ-FE-1).</>}
        </p>
        {!confirm && <button className="danger" disabled={!allowed || act.busy} title={why} onClick={() => setConfirm(true)}>{PRESENT ? "Reset data" : "Reset demo data"}</button>}
        {confirm && (
          <div className="notice" role="alertdialog" aria-label="Confirm reset">
            Remove all quotations, uploads and selection runs made in the app? This cannot be undone.{" "}
            <button className="danger" onClick={reset}>Yes, reset</button> <button onClick={() => setConfirm(false)}>Cancel</button>
          </div>
        )}
        {why && !PRESENT && <p className="small">{why}.</p>}
        {why && PRESENT && <p className="small">Only the Administrator can reset the data.</p>}
        {act.view}
        {res && (
          <p className="small">
            Removed: {Object.entries(res.removed).map(([t, n]) => `${t} ${n}`).join(", ")}. Quotations now: {res.quotations}
            {res.seeded ? ` (${res.seeded}, canonical)` : ""}.
          </p>
        )}
      </div>
    </div>
  );
}
