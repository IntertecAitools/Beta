# UI inventory (frontend pass, step 1)

Taken on 2026-12-18 at commit 5835bc2, before any frontend change. "Status" uses the flags the pass introduces in
`docs/feature_status.csv`:

- **BUILT**: the backend exists and a named test covers it (see `docs/MUST_TRACEABILITY.md`).
- **BUILT-UNVALIDATED**: the backend exists, but it was checked only on stand-in or demo data, or only partly.
- **NOT-BUILT**: there is no backend; any screen for it is UI and states only.

"Missing states" lists what the current page does not show. The states are:

- **loading**: an explicit "Loading..." while the first request runs;
- **empty**: a message when the request returns nothing;
- **error**: the API's message shown in the red error panel;
- **not built**: a banner and disabled actions.

The before screenshots are in `docs/screenshots/before/`, one per existing route.

## Existing pages

| Screen (route) | FRs | Status | Missing states |
|---|---|---|---|
| Overview (`#overview`) | none | BUILT (static, from `/api/steps`, `/api/meta`) | loading (blank until the shell loads), error (relies on the shell's) |
| UC1A Quantity take-off (`#uc1a`) | FR-1A-01..07, 10 | BUILT-UNVALIDATED (stand-in drawings; DXF only) | loading for `/limits` and the batch list; not-built state for DWG and PDF (they are refused per file, with no screen-level flag) |
| UC1B single selection (`#uc1b-single`) | FR-1B-01..06 | BUILT for grilles (80/80 reference runs); BUILT-UNVALIDATED for louvers and perforated (stand-in performance data) | none of the four; validation note per product group not shown |
| UC1B schedule (`#uc1b-schedule`) | FR-1B-07..11 | BUILT-UNVALIDATED (Excel import; PDF import NOT-BUILT) | not-built state for PDF import; validation note |
| HVAC pricing panel (inside UC3 Costing) | FR-3-01 for air outlets | BUILT-UNVALIDATED | loading |
| UC2 SCH floor schedule (`#uc2`) | FR-2-02..05, 07 | BUILT (SCH); drill-down partial; floor-group rules NOT-BUILT | empty (no project rows); not-built state for floor-grouping rules and for the floor/drawing/rule drill |
| UC3 Costing and quotation (`#uc3-costing`) | FR-3-01..05 | BUILT (SP-01 pricing); costing-rules editor and ratio table NOT-BUILT | empty; not-built state for the rules editor and ratio table |
| UC3 Approval and export (`#uc3-approval`) | FR-3-06, 09 | BUILT (simulated approval, FR-3-06 MET-DEMO) | loading; empty (an empty table header "No v Status Total" shows with no rows); ERP posting status (FR-3-08 out of scope) |
| Data & rules (`#data`) | none | BUILT | loading, empty |
| Audit trail (`#audit`) | FR-3-06 audit | BUILT | loading |

Shell (`App.tsx`):

- The navigation is a flat "Flow" list plus "Reference".
- There is no grouping by use case and no Admin group.
- There are no breadcrumbs, no single banner slot, no footer, and no role-aware navigation.
- There is no login page. The header holds a demo-user picker labelled "no real authentication".

## BRD-scope features without a screen

| Feature | FRs | Status | Missing states |
|---|---|---|---|
| Login | FR-1B-12 | NOT-BUILT (demo users only) | all |
| Admin > Users (create user, assign role) | FR-1B-12 | NOT-BUILT | all |
| Admin > Integrations: DWG converter, OCR engine, ERP connection status | FR-1A-01, FR-1B-07 (PDF), FR-3-08 | NOT-BUILT (ERP is out of scope: status only) | all |
| UC1A upload of DWG / PDF / DXF with per-file progress and text-layer or converter status | FR-1A-01, 02 | DXF BUILT-UNVALIDATED; DWG and PDF NOT-BUILT | per-file text-layer/converter status; DWG and PDF not-built state |
| UC1B PDF schedule import with a column-confirmation table | FR-1B-07 | NOT-BUILT | all |
| "Extracted from PDF/OCR: verify" confirmation queue | FR-1A-01, FR-1B-07 | NOT-BUILT | all |
| UC2 HVAC outlet schedule | FR-2-06, 07 | NOT-BUILT (D-07: out of scope until decided) | all |
| UC2 drill-down side panel on SCH totals (floors, drawings, rules) | FR-2-05 | BUILT-UNVALIDATED (drills to floor groups and file rows; not to drawings and rules) | side panel, rules level |
| UC2 floor-grouping rules editor | FR-2-01 | NOT-BUILT | all |
| UC3 costing rules editor with version history | FR-3-02 | NOT-BUILT (rules are read-only data files) | all |
| UC3 related-item ratio table editor | FR-3-03 | NOT-BUILT (demo defaults; Beta's ratios not supplied) | all |
| UC3 ERP posting status on approved quotations | FR-3-08 | NOT-BUILT, out of scope (no ERP write-back) | all |
| UC1A-to-UC2 handoff mappings (floor, symbol to SCH column, room classification, SCH column to ERP item) | FR-2-01, 02 | NOT-BUILT (the demo's mapping is fixed in code and data) | all |
| Build status page (`feature_status.csv` + MUST totals) | none | NOT-BUILT (this pass builds it) | all |
| UC1A drawing highlight / correction | FR-1A-08 (Should) | BUILT-UNVALIDATED (highlight in the SVG view) | none beyond UC1A's |
| UC1A later-phase items | FR-1A-09 (Should) | deferred by the BRD | not listed as a screen |
