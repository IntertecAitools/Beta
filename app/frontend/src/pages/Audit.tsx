import { useEffect, useState } from "react";
import { api, AuditEvent } from "../api";
import { userLabel } from "../userLabel";

export function Audit() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [err, setErr] = useState("");
  const [loaded, setLoaded] = useState(false);
  const load = () => api<AuditEvent[]>("/api/audit").then(setEvents).catch((e) => setErr(String(e.message))).finally(() => setLoaded(true));
  useEffect(() => { load(); }, []);

  return (
    <div>
      <h1>Audit trail</h1>
      <p className="lead">Every action is logged with the demo user, role and time (UTC). <button onClick={load}>Refresh</button></p>
      {err && <div className="error">{err}</div>}
      {!loaded && <div className="state state-loading" role="status">Loading the audit trail...</div>}
      <table className="grid">
        <thead><tr><th>Time (UTC)</th><th>User</th><th>Role</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
        <tbody>
          {events.map((e) => (
            <tr key={e.id}>
              <td className="small">{e.ts}</td>
              <td>{userLabel(e.user_id)}</td>
              <td>{e.role}</td>
              <td><b>{e.action}</b></td>
              <td>{e.entity} {e.entity_id}</td>
              <td><code className="small">{JSON.stringify(e.detail)}</code></td>
            </tr>
          ))}
          {loaded && !err && events.length === 0 && <tr><td colSpan={6}>No events yet.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
