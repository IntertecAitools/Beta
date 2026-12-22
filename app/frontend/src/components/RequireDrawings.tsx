import { ReactNode, useEffect, useState } from "react";
import { api } from "../api";

type Status = { has_drawings: boolean; counted_batches: number; latest_batch: string | null };

/** Screens built from drawings stay empty until a drawing has been uploaded and counted. */
export function RequireDrawings({ title, children }: { title: string; children: ReactNode }) {
  const [s, setS] = useState<Status | null>(null);
  useEffect(() => { api<Status>("/api/takeoff/status").then(setS).catch(() => setS({ has_drawings: true, counted_batches: 0, latest_batch: null })); }, []);
  if (!s) return <div className="state state-loading" role="status">Loading...</div>;
  if (s.has_drawings) return <>{children}</>;
  return (
    <div>
      <h1>{title}</h1>
      <div className="state state-empty">
        <p><b>No drawings uploaded yet.</b></p>
        <p>This screen is built from your drawings. Upload them on Drawing take-off (DXF, or PDF read by AI and checked
          by you); the floor schedule, costing and quotations then follow from their counts.</p>
        <p><a className="button primary" href="#uc1a">Upload drawings</a></p>
      </div>
    </div>
  );
}
