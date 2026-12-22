PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL, customer TEXT, status TEXT NOT NULL DEFAULT 'ACTIVE', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), filename TEXT NOT NULL, stored_path TEXT NOT NULL, mime_type TEXT, sha256 TEXT NOT NULL, stage TEXT NOT NULL, uploaded_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drawing_items (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), document_id TEXT REFERENCES documents(id), source_ref TEXT, symbol_key TEXT, description TEXT, quantity REAL NOT NULL DEFAULT 0, unit TEXT, confidence REAL, review_status TEXT NOT NULL DEFAULT 'PENDING', reviewed_by TEXT, reviewed_at TEXT);
CREATE TABLE IF NOT EXISTS product_selections (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), drawing_item_id TEXT NOT NULL REFERENCES drawing_items(id), product_code TEXT, product_description TEXT, rule_ref TEXT, status TEXT NOT NULL DEFAULT 'PENDING', reviewed_by TEXT, reviewed_at TEXT);
CREATE TABLE IF NOT EXISTS schedule_lines (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), source_row INTEGER, source_drawing_item_id TEXT REFERENCES drawing_items(id), description TEXT NOT NULL, item_code TEXT, unit TEXT, quantity REAL NOT NULL DEFAULT 0, mapped_erp_code TEXT, mapping_status TEXT NOT NULL DEFAULT 'UNMATCHED', spares_quantity REAL NOT NULL DEFAULT 0, reconciled_quantity REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS handoffs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), from_stage TEXT NOT NULL, to_stage TEXT NOT NULL, version INTEGER NOT NULL, status TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL, approved_by TEXT, approved_at TEXT);
CREATE TABLE IF NOT EXISTS costing_lines (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), handoff_id TEXT NOT NULL REFERENCES handoffs(id), schedule_line_id TEXT REFERENCES schedule_lines(id), item_code TEXT NOT NULL, description TEXT, unit TEXT, quantity REAL NOT NULL, unit_rate REAL NOT NULL, supplier_discount_pct REAL NOT NULL DEFAULT 0, customs_pct REAL NOT NULL DEFAULT 0, line_cost REAL NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS idx_costing_handoff_schedule_line ON costing_lines(handoff_id, schedule_line_id) WHERE schedule_line_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS quotations (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), version INTEGER NOT NULL, status TEXT NOT NULL, subtotal_cost REAL NOT NULL, margin_pct REAL NOT NULL, selling_price REAL NOT NULL, terms_amount REAL NOT NULL DEFAULT 0, total_amount REAL NOT NULL, created_at TEXT NOT NULL, submitted_at TEXT, decided_by TEXT, decided_at TEXT, decision_note TEXT);
CREATE TABLE IF NOT EXISTS audit_log (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), actor TEXT NOT NULL, action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT, details_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id);
CREATE INDEX IF NOT EXISTS idx_drawing_items_project ON drawing_items(project_id);
CREATE INDEX IF NOT EXISTS idx_schedule_lines_project ON schedule_lines(project_id);
CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_log(project_id);

CREATE TABLE IF NOT EXISTS drawing_extractions (id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), project_id TEXT NOT NULL REFERENCES projects(id), source_sha256 TEXT NOT NULL, extractor_version TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_drawing_extractions_document ON drawing_extractions(document_id, created_at);

CREATE TABLE IF NOT EXISTS product_catalog (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), product_code TEXT NOT NULL,
 description TEXT NOT NULL, airflow_min REAL, airflow_max REAL, max_velocity REAL, nc_rating REAL,
 max_pressure_drop REAL, throw_min REAL, throw_max REAL, source_file TEXT, created_at TEXT NOT NULL,
 UNIQUE(project_id, product_code));

CREATE TABLE IF NOT EXISTS product_performance_points (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), product_code TEXT NOT NULL,
 airflow REAL NOT NULL, velocity REAL, nc_rating REAL, pressure_drop REAL, throw REAL,
 source_file TEXT, created_at TEXT NOT NULL,
 UNIQUE(project_id, product_code, airflow),
 FOREIGN KEY(project_id, product_code) REFERENCES product_catalog(project_id, product_code)
);
CREATE INDEX IF NOT EXISTS idx_performance_curve ON product_performance_points(project_id, product_code, airflow);

CREATE TABLE IF NOT EXISTS selection_requests (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), source_ref TEXT,
 description TEXT NOT NULL, airflow REAL NOT NULL, max_velocity REAL, max_nc REAL,
 max_pressure_drop REAL, min_throw REAL, max_throw REAL, status TEXT NOT NULL DEFAULT 'PENDING',
 created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS selection_results (
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES selection_requests(id), product_code TEXT NOT NULL,
 score REAL NOT NULL, reasons_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'SUGGESTED',
 reviewed_by TEXT, reviewed_at TEXT);
CREATE TABLE IF NOT EXISTS quotation_lines (
 id TEXT PRIMARY KEY, quotation_id TEXT NOT NULL REFERENCES quotations(id), item_code TEXT NOT NULL,
 description TEXT, quantity REAL NOT NULL, unit TEXT, unit_rate REAL NOT NULL, line_total REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_catalog_project ON product_catalog(project_id);
CREATE INDEX IF NOT EXISTS idx_selection_project ON selection_requests(project_id);
CREATE TABLE IF NOT EXISTS erp_items (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), code TEXT NOT NULL,
 description TEXT NOT NULL, unit TEXT, unit_rate REAL, source_file TEXT, created_at TEXT NOT NULL,
 UNIQUE(project_id,code));

