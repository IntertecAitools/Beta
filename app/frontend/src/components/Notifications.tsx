import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";

/** The bell in the top bar: what waits for this user's decision, and the decisions on what they sent. */

export type Note = {
  id: number; created_at: string; kind: string; ref: string; title: string; body: string; link: string;
  from_name: string | null; from_role: string | null; read_at: string | null;
};
type Notes = { unread: number; rows: Note[] };

/** A page opened from a notification reads which record to show (once). */
export function takeOpenRef(link: string): string | null {
  const key = `beta-open:${link}`;
  const v = sessionStorage.getItem(key);
  if (v) sessionStorage.removeItem(key);
  return v;
}

export function refreshNotes() { window.dispatchEvent(new Event("beta-notes")); }

const KIND: Record<string, { label: string; cls: string }> = {
  approval_request: { label: "Review", cls: "nt-review" },
  reply_review: { label: "Review", cls: "nt-review" },
  approved: { label: "Approved", cls: "nt-ok" },
  rejected: { label: "Rejected", cls: "nt-bad" },
};

export function ago(iso: string, now = Date.now()): string {
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

export function NotificationBell({ userId }: { userId: string }) {
  const [data, setData] = useState<Notes>({ unread: 0, rows: [] });
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const load = useCallback(() => { api<Notes>("/api/notifications").then(setData).catch(() => undefined); }, []);

  useEffect(() => {
    load();
    const t = window.setInterval(load, 5000);
    window.addEventListener("beta-notes", load);
    return () => { window.clearInterval(t); window.removeEventListener("beta-notes", load); };
  }, [load, userId]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const pick = async (n: Note) => {
    setOpen(false);
    if (!n.read_at) api<Notes>(`/api/notifications/${n.id}/read`, { method: "POST" }).then(setData).catch(() => undefined);
    sessionStorage.setItem(`beta-open:${n.link}`, n.ref);
    if (window.location.hash === `#${n.link}`) window.dispatchEvent(new HashChangeEvent("hashchange"));
    else window.location.hash = n.link;
  };

  return (
    <div className="nt" ref={box}>
      <button type="button" className="nt-bell" onClick={() => setOpen((o) => !o)}
        aria-label={data.unread ? `Notifications, ${data.unread} unread` : "Notifications"} aria-expanded={open}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {data.unread > 0 && <span className="nt-count">{data.unread > 9 ? "9+" : data.unread}</span>}
      </button>
      {open && (
        <div className="nt-panel" role="dialog" aria-label="Notifications">
          <div className="nt-head">
            <b>Notifications</b>
            {data.unread > 0 && <button type="button" className="nt-link"
              onClick={() => api<Notes>("/api/notifications/read-all", { method: "POST" }).then(setData).catch(() => undefined)}>Mark all read</button>}
          </div>
          {data.rows.length === 0 ? <p className="nt-empty">Nothing waiting for you.</p> : (
            <ul className="nt-list">
              {data.rows.map((n) => {
                const k = KIND[n.kind] ?? { label: "Update", cls: "nt-review" };
                return (
                  <li key={n.id}>
                    <button type="button" className={`nt-item ${n.read_at ? "" : "unread"}`} onClick={() => pick(n)}>
                      <span className={`nt-tag ${k.cls}`}>{k.label}</span>
                      <span className="nt-text">
                        <b>{n.title}</b>
                        <span>{n.body}</span>
                        <span className="nt-meta">{n.from_role ? `From ${n.from_role} · ` : ""}{ago(n.created_at)}</span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
