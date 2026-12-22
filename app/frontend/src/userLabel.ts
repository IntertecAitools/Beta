// Show a person by name (the role name), never by the internal login id such as "demo-gm-sales".
import type { User } from "./api";

let known: Record<string, string> = {};

/** Called by App once /api/users has loaded. */
export function rememberUsers(users: User[]) {
  known = Object.fromEntries(users.map((u) => [u.id, u.name || u.role]));
}

/** "demo-gm-sales" -> "GM Sales" (from the user list); unknown ids lose the prefix and read as words. */
export function userLabel(id: string | null | undefined): string {
  if (!id) return "";
  if (known[id]) return known[id];
  if (id === "system") return "System";
  if (!/^demo-/i.test(id)) return id;
  const words = id.replace(/^demo-/i, "").split("-").filter(Boolean);
  return words.map((w, i) => (w.length <= 2 ? w.toUpperCase() : i === 0 ? w[0].toUpperCase() + w.slice(1) : w)).join(" ");
}
