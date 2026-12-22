# Implementation and verification status

## Implemented in this build

| Area | Implemented | Boundaries |
|---|---|---|
| Project workspace | Project creation/listing, project-scoped records | Local single-user only |
| Document intake | PDF/DXF/DWG upload, extension allowlist, SHA-256, stored upload path | No malware scanning or content-signature validation |
| UC1A DXF | Read-only model-space entity, layer, block, text and geometry inventory; optional exact block/layer mapping suggestions | Mapping rules must be supplied and confirmed by Beta; all suggestions remain engineer-review required |
| UC1A PDF | Selectable text, page dimensions, optional Tesseract OCR on image-only pages | OCR depends on separately installed Tesseract; no drawing geometry extraction or automatic take-off |
| UC1A review | Manual take-off item creation and engineer approve/reject with audit event | Sensor redesign/placement recommendations not implemented |
| UC1B | CSV/XLSX catalogue import, deterministic constraint filtering, suggestion review | Linear interpolation between supplied curve points (no extrapolation); complete acoustic/throw calculations and Beta rule validation remain unimplemented |
| UC2 | CSV/XLSX schedule and ERP import, exact code matching, manual mapping, line spares, reconciliation, handoff gate | Normalized schedule review XLSX export only; no official Beta SCH workbook mapping/export; no automatic floor grouping unless included in imported schedule rows |
| UC3 | Schedule-linked costing lines, deterministic discount/customs arithmetic, margin/terms calculation, submit/approve/reject, customer-safe line-level CSV export | Approval matrix, official customer quotation template, currency and commercial policy not confirmed |
| Audit | Project-scoped events for major uploads/imports/reviews/handoffs/quotation events | Not immutable/WORM storage; no role-based identity |

## Verification performed in this build

- Backend JavaScript syntax check: passed (`node --check backend/src/server.js`).
- Backend unit tests: **15 passed** (`node --test` in `backend`).
- Python drawing/file tests: **11 passed** (`python -m unittest discover -s drawing-engine/tests -v`).
- SQLite schema execution: **16 tables created successfully** in an in-memory SQLite validation.
- Frontend TSX transpilation syntax check: passed using the installed TypeScript transpiler.
- Python modules compiled successfully.
- OCR test on a generated scanned PDF: passed using Tesseract.
- Exact DXF block/layer mapping tests: passed; mapped results remain `REVIEW_REQUIRED`.
- Customer-price allocation tests: passed; line totals reconcile to the selling price.
- UC1B performance-curve interpolation tests: passed; no extrapolation and missing metrics are rejected.

## Not verified here

The dependency installation attempt timed out. Therefore a full `npm install`, Vite production build, live Express+SQLite API integration test, browser test, and native `better-sqlite3` runtime test were **not completed in this environment**. DWG conversion was not runtime-tested because ODA File Converter is not installed here. Run the setup/build instructions on the target Windows machine before demo use.

## Beta confirmation required before claiming Beta-complete

1. Actual Beta drawing set, PDF/DWG/DXF formats, CAD block/layer/legend standards, approved device mapping and quantity rules. The mapping mechanism is present, but the included mapping example is intentionally empty.
2. Licensed DWG conversion approach and deployment rights; the adapter uses ODA File Converter when configured.
3. Sensor redesign/coverage rules and engineer acceptance workflow.
4. Beta air-outlet performance catalogue, units, product family applicability, technical limits and validated selection rules.
5. Official schedule workbook, floor/zone grouping, spares rules, exclusions and official UC2→UC3 handoff format.
6. Current ERP item master, rates and exact product mappings.
7. Currency, supplier discount, customs/tax treatment, margin basis, terms and approval matrix.
8. Customer quotation template and approved customer-disclosure fields.

## Explicitly out of scope

UC4, UC5, PRISM integration, AI/LLM/ML, cloud hosting, production identity/RBAC, MySQL migration, fully automated CAD symbol recognition, and automated sensor redesign.
