// Thin API client. Every request names the current demo user in X-Demo-User.

export type User = { id: string; name: string; role: string; can_approve: boolean };
export type Breakdown = { class: string; label: string; rows: number };
export type Source = {
  id: string; title: string; used_by: string; location: string; rows: number; note: string; breakdown: Breakdown[];
};
export type Rule = { id: string; area: string; title: string; text: string; source: string; class: string; status: string };
export type Step = { id: string; uc: string; title: string; milestone: string; summary: string; built: boolean };
export type Project = {
  project_id: string; project_name: string; floors: number; basements: number; podiums: number; role: string; class: string;
};
export type OpenQuestion = { id: string; area: string; question: string; current_handling: string; decision: string; status: string };
export type Meta = {
  cert_classes: Record<string, string>; known_limits: string[]; demo_mode: boolean; preparer_roles: string[]; pricing_role: string; demo_admin_role: string;
};
export type FeatureStatus = "BUILT" | "BUILT-UNVALIDATED" | "NOT-BUILT";
/** One row of docs/feature_status.csv, served by /api/features. */
export type Feature = { feature_id: string; name: string; status: FeatureStatus; validated_on: string; note: string };
export type AuditEvent = {
  id: number; ts: string; user_id: string | null; role: string | null; action: string; entity: string; entity_id: string;
  detail: Record<string, unknown>;
};

const USER_KEY = "beta-demo-user";
export const getUserId = () => localStorage.getItem(USER_KEY);
export const setUserId = (id: string) => localStorage.setItem(USER_KEY, id);

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
  /** 501 is how the backend says "this feature is not built yet" (docs/feature_status.csv). */
  get notBuilt() { return this.status === 501; }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const uid = getUserId();
  if (uid) headers.set("X-Demo-User", uid);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const r = await fetch(path, { ...init, headers });
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* not json */ }
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

/** Download a file from an endpoint that needs the demo-user header. */
export async function download(path: string, filename: string) {
  const headers = new Headers();
  const uid = getUserId();
  if (uid) headers.set("X-Demo-User", uid);
  const r = await fetch(path, { headers });
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail; } catch { /* not json */ }
    throw new ApiError(r.status, msg);
  }
  const url = URL.createObjectURL(await r.blob());
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
