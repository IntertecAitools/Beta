// Navigation, grouped by use case. `features` are the docs/feature_status.csv rows a screen depends on: the shell's
// banner slot shows "Not built yet" for NOT-BUILT ones and the validation note for BUILT-UNVALIDATED ones.
// `actRoles` mirrors the backend's role rules for actions on the screen; the backend still answers 403.
import { Meta, User } from "./api";

export type NavItem = {
  id: string; title: string; features: string[];
  /** Who can act here; others see the screen as view only. Undefined means every demo user. */
  actRoles?: (meta: Meta) => string[];
  /** Shown when no role can act yet. */
  roleNote?: string;
};
export type NavGroup = { id: string; title: string; items: NavItem[] };

const ADMIN_NOTE = "No admin role is defined in approval_matrix.csv (OQ-FE-1)";

export const NAV: NavGroup[] = [
  { id: "home", title: "", items: [
    { id: "overview", title: "Overview", features: [] },
    { id: "prism", title: "Insights", features: [] },
    { id: "verify-queue", title: "Extracted from PDF/OCR: verify", features: ["VERIFY-QUEUE"] },
  ] },
  { id: "uc1a", title: "Drawing take-off", items: [
    { id: "uc1a", title: "Drawing upload and take-off", features: ["UC1A-DXF", "UC1A-DWG", "UC1A-PDF"] },
  ] },
  { id: "uc1b", title: "HVAC selection", items: [
    { id: "uc1b-single", title: "Single selection", features: ["UC1B-GRILLES", "UC1B-OTHERS"] },
    { id: "uc1b-schedule", title: "Schedule selection (Excel)", features: ["UC1B-SCHED-XLSX"] },
    { id: "uc1b-pdf-import", title: "PDF schedule import", features: ["UC1B-SCHED-PDF"] },
  ] },
  { id: "uc2", title: "Floor schedules", items: [
    { id: "handoff", title: "Take-off to schedule handoff", features: ["HANDOFF"] },
    { id: "uc2-takeoff", title: "Floor schedule from drawings", features: [] },
    { id: "uc2", title: "SCH floor schedule", features: ["UC2-SCH", "UC2-DRILL", "UC2-DRILL-RULES"] },
    { id: "uc2-floor-rules", title: "Floor-grouping rules", features: ["UC2-FLOOR-RULES"] },
    { id: "uc2-hvac", title: "HVAC outlet schedule", features: ["UC2-HVAC"] },
  ] },
  { id: "uc3", title: "Costing and quotes", items: [
    { id: "uc3-costing", title: "Costing and quotation", features: ["UC3-COSTING", "HVAC-PRICING"],
      actRoles: (m) => m.preparer_roles },
    { id: "uc3-rules", title: "Costing rules", features: ["UC3-RULES"] },
    { id: "uc3-ratios", title: "Related-item ratios", features: ["UC3-RATIOS"] },
    { id: "uc3-approval", title: "Approval and export", features: ["UC3-APPROVAL", "UC3-ERP-POSTING"] },
  ] },
  { id: "uc4", title: "Partner requests", items: [
    { id: "uc4-triage", title: "Request triage (simulated portal)", features: ["UC4-TRIAGE", "UC4-ATTACHMENTS"] },
    { id: "uc4-fields", title: "Required fields per scope", features: ["UC4-TRIAGE"] },
    { id: "uc4-metrics", title: "Request metrics", features: ["UC4-METRICS"] },
  ] },
  { id: "admin", title: "Admin", items: [
    { id: "admin-users", title: "Users", features: ["ADMIN-USERS"], actRoles: () => [], roleNote: ADMIN_NOTE },
    { id: "admin-integrations", title: "Integrations", features: ["INT-DWG", "INT-OCR", "INT-ERP"],
      actRoles: () => [], roleNote: ADMIN_NOTE },
    { id: "build-status", title: "Build status", features: ["BUILD-STATUS"] },
    { id: "admin-demo-data", title: "Demo data", features: ["DEMO-RESET"], actRoles: (m) => [m.demo_admin_role] },
    { id: "data", title: "Data and rules", features: [] },
    { id: "audit", title: "Audit trail", features: ["AUDIT"] },
  ] },
];

/** Routes reachable without a nav entry. */
// ERP assistant pages: not in the menu (the floating ERP assistant is on every screen), still reachable by link,
// and still a card on the Home page.
export const ERP_GROUP: NavGroup = { id: "uc5", title: "ERP assistant", items: [
  { id: "uc5-chat", title: "Chat with the data", features: ["UC5-FREE-TEXT"] },
  { id: "uc5-ask", title: "Approved question bank", features: ["UC5-ASSISTANT"] },
  { id: "uc5-benchmark", title: "Benchmark", features: ["UC5-BENCHMARK"] },
  { id: "uc5-history", title: "Simulated history", features: ["UC5-HISTORY"] },
] };
export const HIDDEN: NavItem[] = [{ id: "login", title: "Sign in", features: ["AUTH-LOGIN", "DEMO-USERS"] }, ...ERP_GROUP.items];

export function findRoute(id: string): { group: NavGroup | null; item: NavItem } | null {
  for (const g of NAV) for (const it of g.items) if (it.id === id) return { group: g.id === "home" ? null : g, item: it };
  const h = HIDDEN.find((x) => x.id === id);
  return h ? { group: null, item: h } : null;
}

/** "view only" when the user's role cannot act on the screen; null when it can. */
export function viewOnly(item: NavItem, user: User | null, meta: Meta | null): string | null {
  if (!item.actRoles || !meta || !user) return null;
  const roles = item.actRoles(meta);
  if (roles.includes(user.role) || user.role === "Platform admin") return null;
  if (roles.length === 0) return item.roleNote ?? "No role can act here yet";
  return `View only: actions need ${roles.join(" or ")} (the server answers 403 otherwise)`;
}
