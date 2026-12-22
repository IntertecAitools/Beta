# Beta Industrial POC — Functional Specification

## Scope and technology

The local POC covers UC1A, UC1B, UC2 and UC3. It uses React + TypeScript + Vite, Node.js + Express, SQLite, and Python utilities (ezdxf, PyMuPDF, openpyxl). There is no Streamlit, AI/LLM/ML, PRISM, NiFi, Spark, Trino, Odoo or cloud dependency. UC4 and UC5 are excluded.

## Workflow

### UC1A — drawing take-off
1. Create/select a project and upload a PDF, DXF or DWG.
2. Record SHA-256 and document metadata.
3. DXF: inventory model-space entities, layers, block inserts, text and selected geometry; optional exact block/layer mapping rules generate provisional candidates.
4. PDF: extract selectable text and page dimensions; image-only pages use optional Tesseract OCR.
5. DWG: optional ODA File Converter adapter converts to temporary DXF for inventory.
6. Engineer confirms take-off quantities and approves/rejects each item.

The extraction output is not a device classification. OCR and mapped block counts are evidence/candidates only. Do not infer quantities from block counts without Beta-confirmed mapping and engineering review. Drawing overlays and sensor redesign are not implemented.

### UC1B — air-outlet product selection
1. Import the approved project product catalogue.
2. Enter an air-outlet request with airflow and optional technical constraints.
3. Filter catalogue records using the provided values. A missing required catalogue metric cannot pass a supplied constraint.
4. Engineer reviews and approves/rejects each suggested product.

The current filter is deterministic and conservative. Optional airflow/performance curve points are linearly interpolated only between supplied points; the engine does not extrapolate. This is not a full acoustics calculation or certified HVAC selection. Catalogue units and technical definitions must be confirmed.

### UC2 — schedule processing
1. Import project ERP item master and schedule as CSV or XLSX (first worksheet).
2. Match exact item codes to the imported ERP master. Exact matches are marked approved; unmatched rows require manual mapping to an item that exists in that project's ERP master.
3. Calculate line-level spares as `ceil(quantity × spares_pct / 100)`. Missing `spares_pct` defaults to 0% to avoid silently applying an unconfirmed Beta rule.
4. Reconcile quantity = base quantity + spares.
5. Create UC2→UC3 handoff only when schedule rows exist and all mappings are approved.

The imported schedule rows should already carry the correct floor/zone grouping. A normalized Schedule Review XLSX can be exported; it is not the official Beta SCH workbook. The official Beta SCH workbook template and floor roll-up rules are not validated in this POC.

### UC3 — costing and quotation
1. Costing requires an approved UC2→UC3 handoff.
2. Costing lines use reconciled quantities and unit rates from the imported ERP master or estimator input.
3. Cost calculation: apply supplier discount to extended unit cost, then customs percentage. Both default to 0% unless explicitly provided.
4. Quotation uses margin on selling-price basis: `selling_price = subtotal_cost / (1 - margin_pct/100)`, then adds terms amount.
5. Draft can be submitted and approved/rejected. Rejected quotations remain in history; a new quotation is a new version.
6. Customer CSV export is blocked until approved and includes line-level customer values plus terms and quotation total; it does not disclose supplier cost, discount, customs or margin.

The approval matrix and customer quotation template are not yet implemented/validated. The UI's prefilled 15% margin is an editable illustrative assumption, not an approved Beta policy.

## Data integrity and audit

- Project-scoped data, source file hash, extraction version, reviewer, decision time, handoff version and quotation version are persisted.
- Unknown or incomplete technical records must not be treated as passing a constraint.
- Exact item-code matching only; no description fuzzy match is auto-approved.
- A handoff is blocked while mappings remain unresolved.
- Customer exports exclude internal costing fields.

## Pending Beta validation

Actual drawings and symbol legends; DWG conversion/licensing; sensor redesign rules; product catalogue and technical selection rules; ERP item master; schedule format and spares policy; currency and current rates; discount/customs/tax basis; margin/terms; approval matrix; official SCH and quotation templates.

## Earlier Beta reference figures

The previously discussed lighting rates and UC3 acceptance calculations are regression/reference values only. They are not loaded as defaults or represented as currently approved commercial configuration. Confirm against the current Beta source workbook before use.
