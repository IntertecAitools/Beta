# Decisions and open questions

Every assumption the build makes, with its basis and who must confirm it. Rules marked
"Intertec interpretation" are also listed in `app/backend/beta_demo/demo_inputs/interpretations.csv`
and shown on the Data & rules page.

## Decisions taken with the product owner (plan review, 18 Dec 2026)

| # | Decision | Basis | Status |
|---|---|---|---|
| D-01 (Q1) | Related-item quantities for SP-01: brightness sensor 2, 4G push button 55, 1G frame 55, LCP enclosure 52, cable 58. Labelled "Demo default, source unverified". Tests that reproduce 348,423.53 and 331,288.89 are a **regression of the demo's arithmetic, not proof of Beta's ratios**. | Product owner, from the earlier demo. The quantities are not in any file in `docs/beta`; they exactly close the 60,717.50 cost gap left by 513 P+C and 159 HB. | Confirm against Beta's BOQ.xls |
| D-02 (Q2) | Priced P+C quantity 513 = 462 (real SCH rows, 5% spare per column) + 51 (illustrative basement/podium rows, no spare); HB 159 (illustrative rows, no spare). UC2 shows 462 scheduled vs 513 priced and flags the gap (FR-2-04). | Applying spare to every row gives 515 / 167, which does not match the costing sheet. | Intertec interpretation (INT-03); BRD Q4 open |
| D-03 (Q3) | Approval routing: AP-01..AP-06 select one value-band approver, the highest of Sales manager < GM Sales < Managing Director. AP-07 adds Finance manager as an extra required approval. AP-08 adds Export sales manager as step 1, before the value-band approver. All fired rules shown; every required step must approve; one rejection rejects. AP-01's margin floor = 12% (AP-04). | `approval_matrix.csv` does not rank Finance manager or Export sales manager on the ladder; `costing_fields.csv` says "highest rule that fires decides the approver", which cannot cover AP-07/AP-08. | Intertec interpretation (INT-01, INT-02), to confirm with Beta |
| D-04 (Q4) | Two demo projects. SP-01 (Beta's sample tower) runs end to end first (M1-M7). The Saffron Heights stand-in path from UC1A counts into UC2/UC3 is built only after M6 and labelled illustrative. | The stand-in drawings and the SCH/costing sample are different buildings; no file links them. The drawings are project PR0001 (fictional, synthetic) in the demo dataset; the SCH and quotation are SP-01. See D-83. | Agreed |
| D-05 (Q5) | `light_sensor` = LC-BRT-TMP; detector types P and C = LC-PD360-8M. | Item description "type P+C"; generator mapping. | To confirm with Beta (INT-04, INT-05) |
| D-06 (Q6) | New app in `app/`; the earlier POC moved untouched to `legacy_poc/` after a baseline commit. | Earlier POC had the defects listed in the brief. | Done |
| D-07 (Q7) | UC1B schedule mode stays in scope as M3b (FR-1B-07, 08, 09, 11) from Excel using `sel_outlet_schedule` and `sel_model_map`. Deferred with a visible message: PDF schedule import, FR-1B-10 if needed. Out of scope: UC1A step 2 redesign (LAY00001 shown read-only), HVAC outlet schedule FR-2-06, resumable chunked uploads. | Product owner | Agreed |

## Defaults (approved in the plan)

| # | Default | Basis |
|---|---|---|
| D-10 | DXF uses the DWG per-file limit (50 MB). | `upload_limits_proposal.csv` has no DXF row (INT-07) |
| D-11 | DWG goes through a pluggable `DrawingConverter`; the default adapter reports "conversion step not configured". An ODA File Converter adapter is enabled only by configuring its path. Nothing is faked. | BRD: licensed DWG library required |
| D-12 | Approval thresholds use total selling value before VAT; VAT shown separately. | `costing_fields.csv` (INT-06) |
| D-13 | The counter is extended, not rewritten. Windows-path fix: drawing names from `os.path.basename`. | Brief |
| D-14 | Selection engine wrapped unchanged. Rejection reasons per size come from the same `at()` function. Untested sizes show "no data for this size" (step 4's untested-size scaling is not in the reference engine). Basis labels keep the engine's suffix, e.g. "Interpolated (Derived)". | `selection_engine.py`; 80/80 reference runs reproduced before the build |
| D-16 | Upload limits: 1 MB = 1,048,576 bytes. An "upload session" is one demo user's uploads since the app started (no real login). Files over a per-file limit or of an unsupported type are rejected one by one with a message; exceeding the file count, set size or session size rejects the whole upload (HTTP 413). | `upload_limits_proposal.csv` gives MB without a definition and has no session definition |
| D-17 | UC1A: every symbol found is selected by default; the user narrows the selection (FR-1A-05). The selection is stored per upload batch and audited. Building totals include legend symbols with a count of 0 (e.g. BL). | BRD 1A demo story; answer key includes BL = 0 |
| D-18 | Stand-in drawings are recognised by SHA-256 against `docs/beta/.../drawings`; only those get the answer-key comparison column (FR-1A-10). Uploaded drawings with no answer key show none. | Answer key exists only for the stand-ins |
| D-19 | Resumable 8 MB chunked transfer (upload_limits_proposal.csv "Transfer method") is not built (Q7 cut). Processing runs in the background with progress per file. | Q7 |
| D-20 | UC1B: the engine selects by family, pattern and duty; a model only needs to be covered by a curve (`models_covered`). Where `models_covered` names a duty (4WSAD supply, 4WRAD return) the model sets the duty. Return duty and models without a table (SADB, RAD, linear slot diffusers, flow bar) give "no selection" with the reason, never supply data. | FR-1B-03: supply and return keep separate sheets; only supply sheets exist |
| D-21 | Linear grilles: airflow per metre = airflow / length; louvers: airflow per m2 = airflow / face area. Both shown as "Calculated", because the data is tabulated per metre and per m2 of face. | `combined_performance_data.csv` airflow_unit |
| D-22 | Ceiling-diffuser "Required throw" is captured but not used (the method checks NC, velocity, pressure). Screen outputs the engine and data do not produce are listed on the result (louvers: face area needed, free area). | `selection_method.csv`, `selection_screens_fields.csv` |
| D-23 | Value labels: "Beta-certified" only for a value read straight from a tested row. A value interpolated, extrapolated or estimated from tested rows is "From certified points". Any Derived point makes it "Intertec-derived"; any Stand-in point makes it "Stand-in" (weakest point decides). | Brief: mark every non-certified number |
| D-24 | Implausible values (any negative output) carry a warning; the numbers and the chosen size are left exactly as the reference engine gives them. A data-quality check lists every curve step where velocity or total pressure falls as airflow rises. | Brief: reproduce the 80 runs, never tune to hide a mismatch |
| D-25 | Schedule mode reads Excel only; PDF import shows a visible "deferred" message (HTTP 415). Columns are recognised from `demo_inputs/schedule_column_synonyms.csv` (exact heading first, then whole-word match, longest synonym wins); the heading row is the row in the first 20 with the most recognised columns; a sheet without a level column uses the sheet name. | Q7 (FR-1B-07 Must; PDF import deferred) |
| D-26 | Which table checks which Beta model comes from `demo_inputs/schedule_model_coverage.csv`, following `performance_families.csv`: SADB and RAD are not checked even though the 4WSAD table reproduces many of Beta's SADB values, because the file says their tables are still needed. SLRB16 / SLG16 / SARB use listed tables as interpretations (INT-08). | File wins over the evidence (OQ-M3b-1, OQ-M3b-2) |
| D-27 | NC limit per line = upper value of its NR band (INT-09); a project limit fills lines without one. A passing size is kept; only a failing line gets a proposal (INT-10). Linear grilles: shortest length at the same width, 50 mm steps up to 4 x. Review flag above 2 x the highest tested airflow (INT-11). | Specimen 3: Beta's verdict = NC <= upper NR on 1,957 of 1,957 lines; Beta never downsizes a passing line |
| D-28 | Lines resting on a suspect row or a negative value keep the engine's verdict, but their final size is "unverified" and the status says "engineer review required". | OQ-M3-1 option 1 |
| D-29 | The BRD schedule-mode acceptance is measured on specimen 3 and shown on the acceptance panel. Two tests assert it and are marked `xfail(strict=True)`: they show in every run, and turn into failures the day the missing tables make them pass. The "same model" figure is circular (`sel_model_map` was learned from specimen 3) and is labelled so. | Brief: report mismatches, never tune to hide them |
| D-15 | SP-01 has no customer; the reference quotation uses a domestic UAE customer with standard terms, switchable to trigger AP-07/AP-08. | `erp_project.csv` (SP-01 mep_customer_id empty) |

## Corrections to the brief (the files win)

| # | Brief said | Files say |
|---|---|---|
| C-01 | 262,160 is the total before the 40,000 allowance | 262,160 is **total cost**: 262,160 / 0.85 = 308,423.53; + 40,000 = 348,423.53. 262,160 / 0.90 = 291,288.89; + 40,000 = 331,288.89 |
| C-02 | AP-01: under 100k -> Sales manager | AP-01 also requires "margin at or above the floor" |
| C-03 | UC1A counts feed the SCH | The SCH columns are per space type; the BRD fills them from approved sensor redesigns (UC1A step 2). UC1B feeds the HVAC outlet schedule and HVAC pricing (Should), not the SCH |

## Environment notes

| # | Note |
|---|---|
| E-01 | Python 3.12 venv (3.14 lacks wheels for some packages). |
| E-02 | Vite 6 is used: Vite 8's Rolldown native binary is blocked on this machine by a Windows Application Control policy; Vite 6's esbuild and Rollup binaries are allowed. |
| E-03 | `.gitattributes` keeps `docs/beta/**` byte-exact (global `core.autocrlf=true` would rewrite DXF/CSV line endings). |

## Open questions raised during the build

| # | Question | Evidence | Status |
|---|---|---|---|
| OQ-M3-1 | Six steps in the **Tested** grille data have total pressure falling as airflow rises, all from 189 to 212 L/s (sizes 500x200, 600x200, 750x150 / 450x250, at 0 and 45 deg; source Performance Data-Grilles.pdf p2), for example 500x200 0 deg: 3.42 -> 1.81 Pa. Extrapolating from them gives negative pressure: 17 of the 80 reference runs contain a negative output, and the size search accepts undersized grilles (800 L/s, NC 25 -> 500x200 with "NC 15" and -39.35 Pa while every smaller size is above NC 70). Check the 212 L/s column against the PDF; decide whether the engine should reject sizes whose extrapolated values are implausible. | `/api/uc1b/data-quality`, developer view | **Decided 18 Dec 2026, option 1:** engine and 80 runs unchanged; red "Implausible" warning on every affected result, naming the suspect rows PF-00360 to PF-00365 ("possible data-entry error; verify against the catalogue PDF"), carried per line in schedule mode. Developer view and README state the runs show fidelity to Intertec's engine, not correctness against Beta's software; 17 contain a negative pressure. Open with Beta: verify the 212 L/s column. Specimen 3 supports a data error: on 600x200 at 321 L/s Beta's sheet gives 12.2 Pa, the extrapolation -4.39 Pa. |
| OQ-M3b-1 | Can the 4WSAD supply table serve SADB? On specimen 3 it reproduces Beta's SADB velocity on most lines, but `performance_families.csv` lists SADB tables as still needed. | Acceptance panel, "by Beta model" | Open with Beta; SADB not checked meanwhile |
| OQ-M3b-2 | Do SLRB16 / SLG16 use the 0 deg, 12 mm linear grille table? (Is "16" a blade spacing?) On specimen 3 our velocity is within 0.05 m/s of Beta's on 901 of the 903 lines we could check, and the verdict agrees on all 903. SARB on the SAR / SAG table: verdict agrees on 16 of 16, velocity does not (Beta's grille area basis differs). | Acceptance panel | Open with Beta; used as INT-08 meanwhile |
| OQ-M3b-3 | BRD schedule acceptance (95% same model and size; all 53 over-limit lines flagged) cannot be met with the data in hand: SLD45 and RLD45 (749 lines, 46 of the 53 over-limit lines), SADB and RAD have no table; many SARB / SAG sizes (e.g. 150x150) are not in the grille data. Measured: 46.9% (925 of 1,974) same model and size on checked lines; 8 lines resting on suspect rows count as unverified; 2 of 53 flagged; 0 missed. | Acceptance panel; xfail tests | Open with Beta (performance tables) |
| OQ-M4-1 | Does the 5% spare apply to high-bay detectors and to the basement / podium rows? The rows that would close the 51 (P+C) and 159 (high-bay) gaps are illustrative in the dataset (BRD Q4). | UC2 reconciliation, open-questions panel | Open with Beta (INT-12) |
| OQ-M5-1 | Which quantities of push buttons, frames, LCP enclosures and cable follow from the detector counts (FR-3-03)? 52 x 300 + 58 x 500 and 57 x 300 + 55 x 500 both give the 44,600 local total, so the sheet does not identify the split. | UC3 costing, sensitivity note | Open with Beta; demo defaults 55 / 55 / 52 / 58 meanwhile |
| OQ-M7-1 | How is a linear grille (sold per metre) quantified from a schedule line (length per outlet)? | UC3 HVAC pricing | Open with Beta; not priced meanwhile |
| OQ-UC5-1 | Which reference date should the UC5 answers use? The app uses 30 Nov 2026 (erp_stock_on_hand snapshot_date; the generator's ERP history ends then). The dataset README says "reference date for ageing 7 December 2026" and sql/prism_gold_views.sql uses DATE '2026-12-07' in ar_ageing and quote_pipeline_open. The data also has rows after 30 Nov (sales orders to 6 Dec, quotations to 2 Dec, decisions to 6 Dec, drawings 1 Dec). On 7 Dec eight answers change: QB04, QB05, QB06, QB07, QB11, QB13, QB16, QB17. | UC5 answers, benchmark | Not switched silently: answers stay as of 30 Nov; every date-dependent answer is also run as of 7 Dec and shown beside it where it differs; the benchmark compares both dates with the reference (20/20 each). |
| OQ-UC5-2 | QB04 (win rate by division this year) names gold.quote_kpis_monthly. That view is defined in the dataset's sql/prism_gold_views.sql: win_rate = won / (won + lost + expired), grouped by quote month. The app counts Won against Lost by decision date and leaves Expired out (INT-34), giving e.g. HVAC 33.8% where the view's reading gives 27.7% (quotes dated 2026, all statuses). Which reading does Beta want? | UC5 QB04 | Unchanged (INT-34); the on-screen note now names the view and the difference. Earlier notes said the gold tables were not in the dataset; that was wrong: their SQL is, the tables are not. |
| OQ-DEMO-1 | Saffron Heights is PR0001 in the demo dataset, project type **School** (`erp_project.csv`), but the stand-in README calls its L07 a "typical residential floor". Which is right? | D-83 | Open with Beta; the app says neither "school" nor "residential" for the drawings |

## Open questions for Beta (carried from the BRD and the build)

- BRD Q2: coverage rules and the meaning of detector type C (source of the "2 C" in the SCH).
- BRD Q4: are the extra 51 P+C and 159 HB in the costing sheet for the basement and podiums?
- BRD Q5: currency (AED assumed) and exchange rates for imported items.
- BRD Q9: upload limits; no DXF limit given.
- BRD Q13: costing fields and approval rules, including the ranking of Finance manager and Export sales manager (D-03).
- Related-item ratios (FR-3-03) and the source of the D-01 quantities.

## Reuse of the earlier POC (decision of 18 Dec 2026, second session)

The product owner's earlier build is a read-only reference at `C:\Users\Admin\Downloads\uc3_data`
(branch `poc-complete`, HEAD `f3415b4`). It is not Beta data and not a source of truth. Only the files
ported, plus their tests, are copied to `docs/reference/uc3_data_sources/` (see its README).

`git status` and `git diff --stat` in the earlier build before porting (18 Dec 2026):

```
On branch poc-complete
Changes not staged for commit:
	modified:   api/main.py
	modified:   frontend/web/screens/uc2.js
	modified:   tests/test_acceptance_sheet.py
	modified:   tests/test_verify_labels.py
	modified:   tests/test_verify_refusals.py
	modified:   uc1/export_uc2.py
Untracked files:
	tests/test_stage10_fixes.py
 api/main.py                    | 106 +++++++++++++++++++++++++++++------------
 frontend/web/screens/uc2.js    |   2 +
 tests/test_acceptance_sheet.py |  69 +++++++++++++++++++++++++--
 tests/test_verify_labels.py    |   4 +-
 tests/test_verify_refusals.py  |   8 ++--
 uc1/export_uc2.py              |   8 ++++
 6 files changed, 157 insertions(+), 40 deletions(-)
```

None of the ported files or their tests is in that list (`git status --porcelain` on them prints nothing),
so every port is attributed to **HEAD f3415b4** alone, not to "HEAD plus working tree".

| # | Port | Source (uc3_data@f3415b4) | Changes | Milestone |
|---|---|---|---|---|
| P-01 | `apply_spare` | `uc2/schedule.py` | unchanged | M4 |
| P-02 | `_is_real` (as `is_real`), `column_totals_with_spare`, `reference_pc_comparison` (inside `Uc2Service.reconcile`) | `uc2/reconciliation.py` | data via the repository; the P+C item and columns come from `demo_inputs/sch_columns.csv`; no DuckDB quote reader | M4 |
| P-03 | SCH workbook layout (SCH with TOTAL / SPARE / TOTAL WITH SPARE, Traceability, Reconciliation, Status) | `uc2/sch_export.py` `workbook()` | our schedule object; illustrative rows listed below the totals; no Exceptions sheet (SP-01 has no mapping exceptions); no CLI or handoff register | M4 |

Ported tests (each shown failing before the port and passing after, `docs/MILESTONE_REPORTS.md`):
`test_ported_*` in `app/backend/tests/test_m4_uc2.py`.

## M4 decisions (UC2)

| # | Decision | Basis |
|---|---|---|
| D-30 | SCH = `dsg_floor_schedule.csv` rows of SP-01. Real rows are those with `is_synthetic` exactly `False`, read as text (a blank or typo is not real). Spare = ceil(column total x 1.05) once per column on the real rows; the illustrative rows are listed, labelled and never given or denied spare. | BRD FR-2-03; decision Q2 (D-02) |
| D-31 | 513 and 159 are **Beta figures**, not demo defaults: the BRD quotes them as the costing sheet's priced quantities ("462 ... scheduled against 513 priced, plus 159 high-bay"). They sit in `demo_inputs/costing_reference_quantities.csv` with the BRD quotation. LC-BRT-TMP 2 stays a demo default, and equals the SCH light_sensor column with spare (1 -> 2). | BRD v1.1, use case 2 and 1A demo stories |
| D-32 | High-bay detectors are priced as LC-HB360-10M (INT-12). Whether spare applies to high-bay and to basement/podium rows is shown as open (BRD Q4). | Item master description |
| D-33 | FR-2-05 drill-down is partial: each total drills to floor groups and file lines; the SCH rows do not name their drawings. FR-2-01 (editable grouping rules) is not built: the groups are Beta's own rows. FR-2-06/FR-2-07 HVAC outlet schedule stays out of scope (D-07), so only the SCH is exported. | `dsg_drawing.csv` has two SP-01 drawings, typical floor 7th only |
| D-34 | FastAPI `/docs`, `/redoc` and `/openapi.json` are switched off (Swagger UI and ReDoc load from a CDN; earlier POC defect V9); the frontend catch-all also returns 404 for them. A test scans the built frontend, its sources and API responses for external URLs; XML namespace identifiers (`http://www.w3.org/...`) and React's error-text links are allow-listed because nothing fetches them. | No internet at runtime |
| D-35 | Excel exports carry plain numbers. The counter in `docs/beta/counter` writes BUILDING TOTAL as `=SUM(...)`; it stays byte-exact, and `xlsx_values.replace_sum_formulas` replaces each formula with its number after the report is built. Any other formula is an error. | Decision 15 |
| D-36 | Automation found running on 18 Dec 2026: two `chrome-devtools-mcp --autoConnect` servers started by the Antigravity IDE language server (04:59 and 05:01), which attach to the user's own Chrome profile, and this Claude Code session's Playwright MCP server (headed by default). No Playwright browser was open. The M3b file chooser and the two unrequested `outlet_selection_*.xlsx/.pdf` downloads came from one of these driving a visible browser; which one cannot be proven after the fact. They are not stopped (not started by this build). From M4 on, browser checks use headless Edge with a throwaway profile (`--headless=new --user-data-dir=<temp>`), never the Playwright MCP window or the user's profile. | Process list, parent processes |
| D-37 | The dev server binds to 127.0.0.1 (`run.py --host` default); verified with `Get-NetTCPConnection` (LocalAddress 127.0.0.1) and by a test that rejects `0.0.0.0` in run.py, scripts and vite config. | Brief |

## M5 ports and decisions (UC3 costing)

| # | Port | Source (uc3_data@f3415b4) | Changes |
|---|---|---|---|
| P-04 | `pricing.py`: validation (all errors together), Decimal pricing, below-cost flags, `rounded_lines` | `pricing.py` | discount/customs per item from `erp_item_master.csv` (F2); settings from `costing_settings.csv`; special-price reason required (F5); optional `markup` for what-if; `customer_lines()` added (V5); `rounding_differences` replaced by `customer_lines` |
| P-05 | `alternative_splits`, `sensitivity_note` | `rules.py` | read `demo_quantity_defaults.csv` (52/58); `rule_value`/`with_rule`/`rules.csv` not ported (F2) |
| P-06 | `what_if`, `apply_scenario` | `whatif.py` | supplier-discount override on a copy of the item master (imported items that carry a discount; frames at 0% and local purchase keep theirs); markup scenario added |

Ported tests: `test_ported_*` in `test_m5_pricing.py` (from test_total.py, test_validation.py, test_rules.py).
Not carried over: `test_rule_precedence` and `test_margin_from_file_changes_total` (both test rules.csv,
which F2 drops; replaced by `test_discount_and_customs_come_from_item_master` and `test_settings_cite_costing_fields`),
`test_invalid_customs` with text "five" (the item master is numeric; a non-number fails at load).

| # | Decision | Basis |
|---|---|---|
| D-38 | SP-01 quotation quantities: P+C 513 and HB 159 are derived from the UC2 schedule (real rows with spare + illustrative rows without spare, INT-03) and the code checks that they equal the BRD's costing-sheet figures; BRT 2 = SCH light_sensor with spare (INT-04); PB 55, FR 55, LCP 52, cable 58 are demo defaults, source unverified. | D-01, D-31 |
| D-39 | **Rounding totals (V5), computed independently:** full precision 348,423.53; unit prices rounded to 2 dp first: **348,422.12** (difference 1.41) with LCP/cable 52/58. The earlier POC's 348,422.10 (difference 1.43) is correct only for its 57/55 split. The customer document prints 2-dp unit prices, amount = qty x printed price, and a visible "Rounding adjustment" of 1.41 so the printed total is 348,423.53 (INT-14). | Hand calculation in plain Decimal, outside the app; test `test_both_rounding_totals_recorded` |
| D-40 | Markup: the BRD demo agenda lists "markup, margin and special-pricing what-if", so markup exists as a **what-if scenario only** (price = cost x (1 + markup)); markup on quotation lines stays "not built" (F5). This deviates from "Markup % shows as not built" because the file wins; flagged in the report. | BRD v1.1 demo agenda, step 3 |
| D-41 | FR-3-03 (related items from Beta's ratios) is an explicit gap: no file holds the ratios; related-item quantities are demo defaults and the screen says so. | BRD FR-3-03 (Must) |
| D-42 | Leak tests read every xlsx part as XML text and attribute values (element names such as `<pageMargins>` are file structure, not content) and every PDF stream fully decoded with pypdf (ReportLab writes ASCII85 + Flate). A control test proves the same scan finds cost and margin in the internal files. | Decision 11 / brief |
| D-43 | Line margin and approval: VAT is off by default and excluded from the approval value; overall margin for routing = 1 - total cost / (total selling value - T&C) (F3). | costing_fields.csv |

## M6 ports and decisions (approval, audit, exports)

| # | Port | Source (uc3_data@f3415b4) | Changes |
|---|---|---|---|
| P-07 | `ApprovalRules.evaluate`, `metrics` | `approval.py` | matrix read from `docs/beta` through the repository; `approval_limits.csv` and `approver_roles.csv` copied unchanged to `demo_inputs/` as Intertec's translation (INT-01/02); routing margin excl. T&C (F3); fired-rule conditions returned for display; error when no value-band rule fires |

Ported tests: `test_ported_*` in `test_m6_approval.py` (from test_approval.py and test_validation.py).
Scenarios S1-S9 (`demo_inputs/demo_scenarios.csv`, `demo_scenario_lines.csv`) are extra tests labelled
"expected by the earlier POC, assumption, not Beta data"; LCP/cable changed to 52/58 (S3: 104/116).

| # | Decision | Basis |
|---|---|---|
| D-44 | `approval_limits.csv` is tested against the matrix text: amounts appear as written ("AED 100,000"), fractions as percentages ("12%", "8%", "10%"); 0/1 comparisons encode yes/no conditions and are checked by their words. **Two readings are recorded, not hidden:** AP-01's 12% floor is written only in AP-04 (INT-02), and AP-02's "to 499,999" is held as "< 500,000" (F6, INT-13). `approver_roles.csv` holds no thresholds: its ranks are the order of the matrix's value bands, which the test checks. | Decision 12 |
| D-45 | Workflow roles: quotations are created, edited, submitted and revised by the Estimator or the Sales manager; a special price or customer discount only by the Sales manager (costing_fields.csv "editable_by"). The submitter cannot approve. The current step's role must act (anyone else 403; no header or an unknown user 401; a typed name is not a user). | costing_fields.csv; brief |
| D-46 | Approving re-prices the stored inputs with the current item master and settings and refuses (409) if the total selling value differs from the value at submission; the refusal is logged. A quotation is approved once (409 afterwards). Rejection needs a comment and rejects the whole quotation. "Revise" copies a rejected quotation into a new Draft with the same number and version + 1; the old version stays Rejected. | Brief |
| D-47 | Each event stores quotation id, version, time (UTC), user, role, action, from-status, to-status and comment; each is also written to the global audit trail. Status values follow costing_fields.csv (Draft, Pending approval, Approved, Rejected); "Sent" is not built (no ERP / e-mail, FR-3-08 out of scope). | costing_fields.csv |
| D-48 | Customer Excel/PDF are produced only after approval (409 before); internal files at any status and include the route, all fired rules, the audit events and the quantity sources. Validity 30 days (costing_fields.csv default); project shown as "SP-01, Beta's sample tower". | costing_fields.csv |
| D-49 | SP-01 has no customer (D-15); new SP-01 quotations default to C0001 (UAE, synthetic), switchable through the scenarios (C0002 export, C0006 250,000 credit limit). | erp_project.csv, erp_customer.csv |

## M7 ports and decisions (end to end, FR-3-09)

| # | Port | Source (uc3_data@f3415b4) | Changes |
|---|---|---|---|
| P-08 | `price_outlet_rows` | `hvac_pricing.py` | reads M3b schedule lines (`rows_from_schedule`) instead of the earlier outlet table; exact (model, size, EA) match to `erp_item_master.csv` manufactured items; prices through the M5 `price_quote` with T&C 0; every output carries "SYNTHETIC price" |

Ported tests: 3 of the 4 tests in test_stage5_hvac_pricing.py (`test_ported_*` in `test_m7_end_to_end.py`); the
fourth tested the earlier Streamlit page and was not ported.

| # | Decision | Basis |
|---|---|---|
| D-50 | The end-to-end flow joins two buildings: the UC1A drawings are the Saffron Heights stand-in, the SCH and quotation are SP-01 (Beta's sample tower). The drawings belong to PR0001, a fictional synthetic project in the demo dataset, which has no SCH or costing rows (D-83). No file links the drawings to SP-01, so UC1A counts are reported and exported but do not feed the SCH. The Saffron Heights UC1A-to-UC2-to-UC3 path is **not built** (cut for time). | D-04, C-03; brief: "If cut, say so" |
| D-51 | UC2 reconciliation can compare the SCH with a saved quotation (`/api/uc2/sch?quote_id=`): priced quantity = sum of the quotation's lines per item, labelled with its number, version and status. Without `quote_id` it compares with the BRD's 513 / 159. | FR-2-04 |
| D-52 | HVAC pricing (FR-3-09, Should) prices only exact model + size matches sold per EA. Linear grilles (SLG16, SLRB16: per m) are not priced because no quantity conversion is defined; combined codes ("SARB / SAG") and models without a manufactured item are listed with the reason. Lines with an unverified size are priced as given and counted. Specimen 3: 666 of 1,974 lines priced (27 items), 1,308 listed. | erp_item_master.csv unit of measure; synthetic prices (STAND-IN pack) |

## M8 decisions (verification)

| # | Decision | Basis |
|---|---|---|
| D-53 | The verifier talks to the app only over HTTP (it starts `run.py` as a separate process with a temporary state folder) and reads only `docs/beta`, plus the constants the product owner fixed in writing (demo-default quantities, margins, T&C, expected totals, S1-S9 routes), each named in the script. | Deadline brief, M8 |
| D-54 | Upload limits: a single file over the per-file limit or of an unsupported type is rejected per file with a message while the rest of the set uploads; set, file-count and session limits refuse the whole upload with 413. The verifier checks both. | FR-1A-03 ("a clear message"); upload_limits_proposal.csv |
| D-55 | Status words in the verification report: VERIFIED only where the verifier recomputed the figure; MET where an app test covers it; partly met FRs carry both words with the cause. | Deadline brief |

## Close-out decisions (before the demo)

| # | Decision | Basis |
|---|---|---|
| D-56 | pandas pinned to 2.3.3 (was 3.1.2, which broke the project constraint "no pandas 3.x": Application Control blocks its DLLs on the demo machine). pandas stays: the repository layer, UC1A, UC1B and Beta's `selection_engine.py` use it. numpy unchanged (2.5.5). Venv recreated with `scripts\setup.ps1`; `test_pandas_is_below_3` guards the pin. | Product owner, close-out item 1 |
| D-57 | The M3b file chooser and downloads (D-36 revisited with the app's audit trail): they happened in the headed Playwright window this session opened, between my tool calls; not from a test or script of ours. Cause between "a person clicking that window" and "another automation (Antigravity's chrome-devtools-mcp --autoConnect)" not determined. Headless browsers only since M4. | Close-out 4; audit_event rows 6, 11, 12 |
| D-58 | The verifier now sends all 80 reference runs through `POST /api/uc1b/select`: linear grilles with length 1,000 mm, louvers with a 1,000 x 1,000 mm face, perforated grilles with model PAG, so the per-metre / per-m2 airflow equals the reference airflow. | Close-out 4 |
| D-59 | **Where the verifier's 1,000 mm length and 1,000 x 1,000 mm face come from: nowhere in the files; they are a unit choice of mine.** `selection_reference_runs.csv` has no length or face column: its airflow is already per metre (linear grilles, "300 L/s per metre") or per m2 of face (louvers, "L/s per m2 of face"). The screens (`selection_screens_fields.csv`) ask for total airflow plus length (linear) or available face size (louvers), and the app divides. Probe (close-out 9): outputs depend only on airflow / length or airflow / face area. SEL-REF-064 gives 102 mm wide, Interpolated, 2.95 m/s, 14.19 Pa, NC 24.37 for 1,000 mm / 300 L/s, 2,000 / 600, 500 / 150 and 3,000 / 900 alike; 2,000 mm / 300 L/s (150 L/s/m) gives 1.48 m/s, 6.46 Pa, NC 16.69; 500 mm / 300 L/s (600 L/s/m) gives Extrapolated, 5.87 m/s. SEL-REF-069 (STL 900 L/s/m2) is identical for faces 1000x1000, 2000x1000, 500x500 and 1500x800 at 900 L/s/m2, and changes when the ratio changes (450 L/s/m2: Estimated, 0.45 m/s; 3,600: Extrapolated, 3.6 m/s). So 1,000 mm and 1 m2 only make the screen airflow equal the file's per-unit airflow; any length or face with the same ratio verifies the same. | Close-out 9 |
| D-60 | Over-limit upload message gives exact bytes: "File too large: 52,428,801 bytes (50.00 MB). The limit for .dxf files is 50 MB = 52,428,800 bytes; this file is 1 byte over (...)", instead of "50.0 MB ... limit 50 MB". | Close-out 9 |

## Frontend pass decisions

| # | Decision | Basis |
|---|---|---|
| D-61 | `docs/feature_status.csv` (feature_id, name, status, validated_on, note) is the only place a screen's build state is set. `/api/features` serves it; the shell shows "Not built yet" (NOT-BUILT) or the note (BUILT-UNVALIDATED) in one banner slot per screen. Flags follow `docs/MUST_TRACEABILITY.md`: MET gives BUILT; MET-DEMO and PARTIAL give BUILT-UNVALIDATED; NOT MET and out of scope give NOT-BUILT. `validated_on` is the date the BUILT feature's evidence tests last passed; it is empty for the other two statuses. | Frontend brief |
| D-62 | Each NOT-BUILT screen already calls its endpoint, which answers 501 "Not built yet: <name> (<id>)". `features.PROBES` lists the endpoints per feature. `test_flags_agree_with_the_endpoints` fails in two cases: a BUILT or BUILT-UNVALIDATED feature answers 501, or a NOT-BUILT feature stops answering 501. Building a backend therefore means changing the stub and the CSV flag together. The stubs require a demo user (401 without one) and are registered before the domain routers, so that `/quotes/{qid}/erp-status` is not taken by `/quotes/{qid}/{kind}`. | Frontend brief |
| D-63 | `BETA_DEMO_MODE` (default on) shows the demo-user picker. Login is NOT-BUILT, so turning it off leaves only the not-built sign-in screen. | Frontend brief: "keep the demo-user picker when DEMO_MODE is on" |
| D-64 | Role-aware navigation hides nothing: a screen whose actions the current role cannot take is tagged "view only". This applies to Costing for non-preparers, from `/api/meta` `preparer_roles`, the same list the backend's 403 uses. Admin screens are tagged for everyone: no admin role exists in `approval_matrix.csv`, so who administers users and integrations is open (OQ-FE-1). | quotes.PREPARERS; approval_matrix.csv |
| D-65 | The response shapes of every not-built endpoint are written down in `app/frontend/src/contracts.ts`, and the screens render those shapes. A backend built later must return them. Three rules stay with the backend: bulk confirm is refused unless every item is at or above the threshold; every confirmation is audited; the ERP status never carries secrets. The UI applies the same rules (button disabled; no secret field in the type). | Frontend brief |
| D-66 | Screens render only once the shell knows the current user. Before this, a page's first request could go out without X-Demo-User and get 401 instead of 501. Switching user does not remount a screen, so the approval screen keeps the open quotation. | Found in the step 3 screenshots |
| D-67 | Where a not-built screen has real data nearby, that data is shown and labelled: the costing settings in force (read-only files), Beta's SCH floor groups, and UC1A's converter status. Nothing else is filled in. Room classification and the mapping lists start empty. | "no mock data presented as real" |
| D-68 | Theme: `docs/brand/` does not exist, so no Beta logo, colour or font is used or guessed. The neutral theme has one accent (#2b66a5), a neutral dark header (#24303c) and system fonts only. Every colour is a CSS variable in `app/frontend/src/theme.css`. `test_fe_theme.py` fails in three cases: a text pair below WCAG AA 4.5:1, a hex colour outside `theme.css`, or a page loading anything from another host. Status and data-class colours carry meaning; they are not branding. Disabled buttons are drawn at 50% opacity, which WCAG exempts. | Frontend brief, step 4 |
| D-69 | The UC1B disclaimer "Not Beta-certified: verify against Beta's Selection Software before any customer submittal." did not exist word for word. The exports said "NOT Beta-certified, not checked by Beta's Selection Software". It is now added, without changing the existing text: above every UC1B result (single and schedule), as the first note of the Excel export, and as a heading in the PDF export. A test checks both exports. | Frontend brief, step 4 |
| D-70 | The quantity badge read "Demo default, unverified", an abbreviation. It now uses the backend's own wording, "Demo default, source unverified" (`sources.CERT`). | Frontend brief, step 4 |
| D-71 | Look and layout follow the user's dashboard mockup (2026-12-18): a dark navy sidebar with group icons and an API status footer, a white top bar with a user avatar, a home page with one coloured card per use case, Recent quotations and a Quotation summary. This supersedes D-68's single accent: each use case has its own colour (UC1A blue, UC1B green, UC2 purple, UC3 orange darkened to #b93f0b so white text passes AA). These are interface colours, not Beta brand colours. Left out of the mockup: the "B" logo and the building photo (`docs/brand/` is empty; D-68); the invented projects, $ totals, "100% success rate" and "~12 min avg time" (no such data; the home page shows the real quotations in AED instead); "John Doe" (the current demo user is shown); the notification bell, Projects and Reports (no backend); the "Ready" pills (each card shows the feature's real flag from `feature_status.csv`). | User request with mockup, 2026-12-18 |

## Part 0 checks (19 Dec 2026 brief)

| # | Decision | Basis |
|---|---|---|
| D-72 | **Q-DEMO-0001 at 656,847.06 on the home screenshot was made by my screenshot tool**, not by setup, a test or you: `tools/shots_cdp.mjs` created scenario S3 ("Large tower (two blocks)": twice the SP-01 quantities, 1,026 / 318 / 4 / 110 / 110 / 104 / 116; cost 524,320; 524,320 / 0.85 + 40,000 = 656,847.06) in its own temporary state and submitted it; its route is the Managing Director (AP-03, 500,000 or more). Your `app/state` database holds no quotation table at all. From now on a fresh state (setup, then the first `py run.py`) holds ONE canonical quotation: SP-01 at 15%, 348,423.53, created and submitted by the demo Estimator through the normal service calls, so it is pending approval by GM Sales (AP-02), labelled "Canonical demo quotation: SP-01 at 15% margin; regression of the demo's arithmetic; quantities partly demo defaults, source unverified". It is seeded only when the state has no quotation and demo mode is on (`BETA_SEED_DEMO`, default on). The screenshot tool now uses this seed instead of S3. | Part 0.1 |
| D-73 | Tests never touch `app/state`: `conftest.py` points `BETA_STATE_DIR` at a throwaway folder and switches seeding off before the app is imported, so even `create_app()` without a state folder cannot write to the demo's database (`test_default_app_in_tests_does_not_touch_the_demo_database`). The verifier already used a temporary state; it now also checks the fresh seed and that `app/state/beta_demo.sqlite` is byte-identical before and after its run. | Part 0.1 |
| D-74 | **Reset demo data** (`POST /api/admin/reset-demo`, Admin > Demo data): demo mode only, by a new demo user "Demo administrator", audited. It deletes quotations, quotation events, uploads, selection runs and schedules and the files under `state/uploads` and `state/reports`, then seeds the canonical quotation again. The audit trail is kept. The Demo administrator is not a Beta role and is not in `approval_matrix.csv`; it can neither prepare nor approve. Who administers the real system stays open (OQ-FE-1). | Part 0.1: "admin, demo mode only, audited" |
| D-75 | `features.MUST_LINKS` states how each feature relates to the Must rows: **covers** (status follows the weakest row: all MET gives BUILT, any MET-DEMO or PARTIAL gives BUILT-UNVALIDATED, any NOT MET or OUT OF SCOPE gives NOT-BUILT), **gap** (the unbuilt part of a row: must be NOT-BUILT, and the row must not be MET or MET-DEMO), or **none** with a reason (DEMO-USERS, HANDOFF, HVAC-PRICING, AUDIT, BUILD-STATUS, DEMO-RESET). `test_feature_status_csv_agrees_with_must_traceability` fails on any disagreement; two mutation tests show it does. AUDIT stays BUILT as the platform's audit trail; FR-3-06's audit part is covered by UC3-APPROVAL (BUILT-UNVALIDATED). | Part 0.2 |
| D-76 | Every money total on screen carries "AED (assumed; currency is an open BRD question)": home (recent quotations, summary), costing (internal totals, customer view, what-if), approval (list, quotation), HVAC pricing. A test finds every screen that formats money and fails if one lacks the note. Exports are unchanged (not asked). | Part 0.6; BRD Q5 |
| D-83 | **What the files say about Saffron Heights (0.9).** `make_drawings.py` calls it "PR0001 in the demo dataset". `erp_project.csv` has PR0001 = Saffron Heights, project type **School**, 11 floors, 1 basement, 4 podiums, Dubai, consultant "Consultant E", customer C0024, stage Tender, `is_sample_pack` False, `is_synthetic` True. `dsg_drawing.csv` has 6 PR0001 rows (DWG-0095 to DWG-0100, file names `PR0001-EL-TYP-0095.dwg` etc., not the stand-in's `SH-EL-LT-*` names). `erp_quotation_header.csv` has 4 synthetic PR0001 quotations (Q2602-0235, Q2603-0262, Q2605-0295, Q2608-0369). `dsg_floor_schedule.csv` has **no** PR0001 rows. `_manifest.csv`: "SP-01 to SP-07 are the projects in Beta's sample packs; PR* projects are fictional". The stand-in README never names PR0001 and calls L07 a "typical residential floor", which disagrees with PR0001's type School. Files win: the app calls the drawings "Saffron Heights (fictional, PR0001 in the demo dataset)", never Beta's drawings; they still do not feed the SP-01 SCH or quotation. The School vs residential mismatch is an open question (OQ-DEMO-1). | make_drawings.py, erp_project.csv, dsg_drawing.csv, erp_quotation_header.csv, dsg_floor_schedule.csv, _manifest.csv, stand-in README |
| D-84 | **Demo UC1B picks avoid the suspect rows (0.8); the warnings are unchanged.** Sent all 80 reference runs through `POST /api/uc1b/select`: 17 use a suspect row (SEL-REF-019, 022 to 036 use PF-00360; SEL-REF-039 uses PF-00361); 63 do not. Specimen 3 by level: only 7TH (2 of 200 lines) and 9TH (6 of 194) rest on PF-00360 to PF-00365. The demo uses SEL-REF-017, SEL-REF-047 and specimen 3 level 5th (see docs/DEMO_SCRIPT.md). A result that does use a suspect row still shows its red warning; every result and export keeps "Not Beta-certified". | brief S2, 0.8 |

## Demo freeze decisions (Sunday brief)

| # | Decision | Basis |
|---|---|---|
| D-85 | **Pre-demo check and backups.** `scripts\demo_check.ps1` runs setup, then `tools\demo_check.py`. That script starts the app on 127.0.0.1 in a throwaway state folder, so `app/state` is never touched, and speaks only HTTP. It also runs the demo steps in headless Edge (`shots_cdp.mjs --demo`, every request recorded over CDP) and the verifier, and prints PASS or FAIL per item. `scripts\backup_demo.ps1` builds the canonical demo state into `demo_backup\` (not in git; the database is never committed). `restore_demo.ps1` refuses while the app runs, keeps the old state as `app\state.before-restore-<time>` and copies the backup in. | brief 1.2, 1.3; "Never copy ... databases" (no database is committed) |
| D-86 | **Source registry covers every dataset the app reads.** Added `drawing` (dsg_drawing: DWG-0001 to 0005 Beta data, the rest synthetic, per `_manifest.csv`), `salesrep` (synthetic placeholder names, per `_manifest.csv`) and the stand-in drawings folder (stand-in). Both tables are loaded by the repository but read by no screen. The counter (`docs/beta/counter`), `selection_engine.py` and the BRD are code or documents, not datasets, so they are not classified; the counter's authorship is not stated in any file. `registry_gaps()` and `test_p3_provenance.py` fail if a dataset is missing or has no source type. | brief 3.2; _manifest.csv |
| D-87 | The home summary says "This is the app's own summary of its quotations, not PRISM dashboard D3". The BRD's UC3 line asks for dashboard D3, which is PRISM and out of scope, so that clause is PARTIAL (DEMO_ACCEPTANCE 3-c). | brief 2.2(c); BRD para 334 |
| D-88 | **The earlier POC's 14 P + 2 C** for the sample floor is quoted from the brief. I did not find that figure in the `legacy_poc/` files here. Beta's own answer, 9 P + 2 C, is LAY00001 in `dsg_layout_proposal.csv` (`sample_pack_result`, not synthetic). | brief 2.1 |
| D-89 | **UC4 and UC5 are built on branch `uc45`, tagged `demo-v2`, and not merged into the frozen demo build (`demo-v1` on `main`).** Both run in a constrained mode on the synthetic tables only: partner_portal (ptl_partner, ptl_request, ptl_request_missing_field), erp_assistant (ast_user, ast_question_bank, ast_query_log) and adam_erp, all read through the repository and labelled Synthetic on every screen. | UC4/UC5 brief |
| D-90 | **UC4 required fields per scope are derived by Intertec** from the distinct `missing_field` values observed per scope in `ptl_request_missing_field` (`uc4_required_fields.csv`: HVAC air outlets 10, Mixed 10, Fans and ventilation 9, Lighting control 9). Labelled "Derived by Intertec from the observed missing fields; Beta's list not supplied". Editable in the app; every save is audited and kept in the state folder; reset restores the file. The list was **not** tuned to reproduce `completeness_pct`: the dataset scores every scope on 10 fields (100 - 10 x missing), so 55 requests (Fans and ventilation 21, Lighting control 34, those with a gap) do not reproduce. The check over all 330 is circular for the missing set (list and set come from the same table) and says so. | brief UC4.2, UC4.3 |
| D-91 | **UC4 routing and owner are a demo rule** (`uc4_routing.csv`, INT-22/23): HVAC air outlets to UC1B, Lighting control and Mixed to UC1A, Fans and ventilation to UC3; owner = the most frequent `handled_by` for the scope in `ptl_request` (ties alphabetical). The route records a hand-off and opens the screen; it does not create a UC1 to UC3 job. Only complete requests are routed. | brief UC4.5 |
| D-92 | **UC4 reply**: English only; lists exactly the missing fields; a person approves it (user, role, time audited); sending is simulated ("Sent (simulated: no email sent)"). Arabic and French (FR-4-07, Could) are not built. Attachments (FR-4-02) are not demonstrable: no attachment files in the dataset; the extract endpoint answers 501. | brief UC4.4, UC4.7 |
| D-93 | **UC5 answers only the 20 bank questions**, each with a parameterised read-only query written from its `logic` column, run on an in-memory SQLite copy of the CSVs with `PRAGMA query_only = ON`. The as-of date is 2026-11-30 (the stock snapshot; INT-30). Every reading of the logic is an INT row (INT-30 to INT-44). `gold.quote_kpis_monthly` and `gold.ar_ageing` are not supplied as tables: QB04 and QB07 compute them from erp_quotation_header and erp_invoice and say so. **Correction (D-97):** their SQL is in the dataset (`sql/prism_gold_views.sql`); the first notes said they were not in the dataset. Free text is matched to the closest bank question by word overlap and must be confirmed; anything else answers "outside the approved question bank; free-text questions need a language model, which is not built". No external model. | brief UC5.1, UC5.2 |
| D-94 | **UC5 role rules** come from `ast_user` (role, can_see_margin, can_see_all_customers). Which question needs which permission (`uc5_access_rules.csv`: QB04, QB08 need can_see_margin; QB05, QB06, QB07 need can_see_all_customers) is derived by Intertec from the simulated `ast_query_log`: all 55 logged refusals fit and no user-question pair is both refused and answered (INT-33). Rules run before the query; every refusal is logged (who, role, question, rule, time) and audited. "Own customers only" uses a demo link Sales user N to SR0N (`uc5_user_salesrep.csv`, INT-31), because ast_user has no sales-rep column. | brief UC5.4 |
| D-95 | **UC5 benchmark reference** is `tools/uc5_reference.py`: standard library, raw CSVs, nothing imported from the app, the same interpretations. Labelled "Reference computed by Intertec, not Beta's expected answers (BRD Q6 open)". Agreement is partly circular: both sides apply Intertec's interpretations. QB01, QB11 and QB19 are empty at the as-of date in both, which tests the filters but not the arithmetic. Re-run by `tools/uc5_benchmark.py` or `POST /api/uc5/benchmark`; no nightly schedule. The 1,150 rows of `ast_query_log` are shown only on the "Simulated history" page, never as measured accuracy. | brief UC5.5, UC5.6 |
| D-96 | **Must rows now 41** (FR-4-01 to 06, FR-5-01 to 04 added): MET 8, MET-DEMO 10, PARTIAL 18, NOT MET 4, OUT OF SCOPE 1. The verifier's traceability check reads FR-1A to FR-5. FR-5-05 (chart, Should) is a simple bar chart on QB20; FR-5-06 (feedback, Should) is stored and audited; FR-5-07 (Arabic, Could) is not built. The "Next phase" cards the brief mentions did not exist in the app; UC4 and UC5 were only named as out of scope in MUST_TRACEABILITY. Two home cards were added instead. | brief COMMON |
| D-97 | **UC5 dates and empty answers (demo-v2.1 brief).** The as-of date stays 30 Nov 2026 (INT-30) and is not switched to the dataset README's 7 Dec 2026 without Beta (OQ-UC5-1). Each date-dependent answer is also run as of 7 Dec; where the rows differ, both are on screen. The reference script takes the date as an argument; the benchmark and the verifier compare both dates. An empty answer shows "No rows at this date", the WHERE clause and parameters used, and the reason from a read-only check: QB01 is empty because of the own-customer filter (4 qualifying quotations, none for SR01), QB11 and QB19 because of the data (earliest in-transit ETA 4 Dec; oldest Sent quotation 24 Sep). QB19's 90-day lower bound (INT-43) changes nothing: the bank's logic and the dataset's quote_pipeline_open view also give no rows. The QB04/QB07 notes now name `sql/prism_gold_views.sql`; QB04 differs from that view (OQ-UC5-2). | brief items 2, 3; dataset README; sql/prism_gold_views.sql |
