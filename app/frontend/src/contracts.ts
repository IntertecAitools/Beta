// Response shapes for endpoints that answer 501 "not built" today (app/backend/beta_demo/features.py STUBS).
// They are the contract a backend must meet so the screens work unchanged when its CSV flag changes.
// Every write is expected to be audited by the backend (audit_event), as all existing writes are.

/** POST /api/auth/login {username, password} -> the signed-in user; the session travels in an HttpOnly cookie. */
export type LoginIn = { username: string; password: string };

/** GET /api/admin/users; POST /api/admin/users {name, email, role}; PUT /api/admin/users/{id}/role {role}. */
export type AdminUser = { id: string; name: string; email: string; role: string; active: boolean; created_at: string };

/** GET|PUT /api/admin/integrations/{dwg|ocr} {adapter, path}; POST .../test -> IntegrationTest. */
export type Integration = {
  kind: "dwg" | "ocr"; adapter: string | null; path: string | null; configured: boolean;
  adapters: string[]; last_test: IntegrationTest | null;
};
export type IntegrationTest = { ok: boolean; at: string; message: string };

/** GET /api/admin/integrations/erp. Status only: the backend never returns credentials, tokens or secrets. */
export type ErpConnection = { connected: boolean; system: string | null; host: string | null; last_check: string | null; message: string };

/** GET /api/uc1a/files/{id}/text-layer (PDF drawings). */
export type TextLayer = { file_id: string; pages: number; pages_with_text: number; has_text_layer: boolean };

/** GET /api/uc1b/pdf-imports; POST (multipart "file"); GET /{id}; POST /{id}/columns {columns: [{index, target}]}. */
export type PdfImport = {
  id: string; file_name: string; created_at: string; pages: number; method: "text layer" | "OCR";
  status: "Columns unconfirmed" | "Columns confirmed";
  targets: string[];                     // the schedule fields a column can map to, from the backend
  columns: PdfColumn[]; preview: string[][];
};
export type PdfColumn = { index: number; heading_found: string; target: string | null; confidence: number; confirmed: boolean };

/** GET /api/verify-queue; POST /{id}/confirm {value}; POST /bulk-confirm {ids} (refused unless every item >= threshold). */
export type VerifyQueue = { threshold: number; items: VerifyItem[] };
export type VerifyItem = {
  id: string; source: "PDF" | "OCR"; document: string; page: number; field: string; value: string;
  confidence: number; status: "Unconfirmed" | "Confirmed" | "Edited"; by: string | null; at: string | null;
};

/** GET /api/uc2/drill/{column}: the drawings and rules behind an SCH total. */
export type DrillDetail = {
  column: string;
  drawings: { drawing_no: string; level: string; floor_group: string; count: number }[];
  rules: { rule_id: string; text: string; source: string }[];
};

/** GET|PUT /api/uc2/floor-rules. */
export type FloorRules = {
  version: number; updated_by: string | null; updated_at: string | null; rules: FloorRule[];
  kinds?: string[]; edit_roles?: string[]; source_label?: string; rollup?: FloorRollup;
};
export type FloorRollup = {
  groups: { group: string; kind: string; sch_rows: string[]; floors: number; values: Record<string, number> }[];
  totals: Record<string, { base: number; with_spare: number }>;
  presence: { columns: string[]; base: number; with_spare: number }; spare_pct: string;
  excluded: string[]; unassigned: string[];
  costing_sheet_pc: number | null; pc_gap: number | null; costing_sheet_hb: number | null; hb_gap: number | null; note: string;
};
export type FloorRule = { id: string; group: string; kind: string; floors: string; note: string };

/** GET /api/uc2/hvac-schedule; Excel at /api/uc2/hvac-schedule.xlsx. */
export type HvacSchedule = {
  project: string; columns: string[];
  rows: { floor_group: string; floors: number; values: Record<string, number>; source: string }[];
  totals: Record<string, number>;
};

/** GET /api/handoff/mappings; POST /api/handoff/mappings/{id}/confirm. Every mapping starts "Unconfirmed". */
export type HandoffMappings = {
  floor: Mapping[]; symbol_to_sch: Mapping[]; room_class: Mapping[]; sch_to_erp: Mapping[];
};
export type Mapping = { id: string; from: string; to: string; basis: string; status: "Unconfirmed" | "Confirmed"; by: string | null; at: string | null };

/** GET /api/uc3/costing-rules; GET /versions; POST {rules, comment} -> new version. */
export type CostingRules = { version: number; rules: CostingRule[] };
export type CostingRule = { key: string; label: string; value: string; unit: string; source: string };
export type RuleVersion = { version: number; at: string; by: string; comment: string };

/** GET|PUT /api/uc3/ratios. */
export type RatioTable = { version: number; rows: { item_code: string; description: string; per_detectors: number; ratio: string; source: string }[] };

/** GET /api/uc3/quotes/{id}/erp-status; POST /erp-retry. */
export type ErpPosting = { status: "Posted" | "Not posted" | "Failed"; erp_ref: string | null; at: string | null; message: string };
