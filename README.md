# Beta Industrial demo: take-off, selection, schedules and costing

## Project layout and deployment

- `app/frontend/`: the web app (React, TypeScript, Vite)
- `app/backend/`: the API server (Python, FastAPI) and its tests
- `deploy/`: Docker: `docker-compose.yml` for the whole platform, `backend/` and `frontend/` images, Trino and
  Superset settings. Start with `deploy/README.md`.
- `tools/`: data loader, dashboards, Odoo setup, secrets (`stack_env.py`)
- `docs/beta/`: Beta's dataset and documents

A local demo of Beta Industrial's use cases 1A, 1B, 2 and 3 (and, on branch `uc45`, constrained UC4 and UC5), a working proof on Beta's stand-in and synthetic
data: symbol take-off on two synthetic stand-in drawings, air outlet selection, the SCH floor schedule for SP-01,
and a costed SP-01 quotation routed by Intertec's reading of the draft approval matrix. The drawings and the
schedule/quotation are different buildings and are not linked.
It runs entirely from the files in `docs/beta/`: no PRISM IDP, no cloud, no paid services, no internet at runtime.

Every number on screen is computed from those files. Values that are not Beta-certified carry a badge:
Beta data, Intertec-derived, Stand-in, Synthetic, Illustrative, or "Demo default, source unverified".

## What this demo does not do

- **The drawings and the quotation are different buildings and are not linked.** UC1A counts the two stand-in
  drawings of Saffron Heights (SH-EL-LT-L07, B01). The UC2 schedule and the UC3 quotation are for SP-01, Beta's
  sample tower, built from `dsg_floor_schedule.csv` and the costing sheet. No file connects the two, so the UC1A
  counts never reach the schedule or the price.
- **There is no Saffron Heights path from UC1A to UC2 and UC3.** Counting a building, scheduling it and pricing it
  end to end was not built.
- **The BRD's UC1B acceptance is NOT MET.** On specimen 3, 46.9% of lines (925 of 1,974) get Beta's model and size
  (target 95%), and 2 of the 53 over-limit lines are flagged (target 53; none is wrongly passed, 51 cannot be checked).
  The cause is missing data: SLD45 and RLD45 (749 lines, 46 of the 53 over-limit lines), SADB and RAD have no
  performance table, and many SARB / SAG sizes are not in the grille data. Beta owes these tables (OQ-M3b-3).
  The 80/80 reference runs show agreement with Intertec's selection engine, not with Beta's Selection Software.
- **Approval routing is Intertec's reading of a draft matrix.** `approval_matrix.csv` is a draft, and how its rules
  combine (the highest value band decides, Finance first for terms or credit, Export sales first for export
  customers, the 500,000 boundary) is our interpretation (INT-01, INT-02, INT-13), still to be confirmed by Beta.
  Scenarios S1-S9 are what the earlier POC expected, not Beta data.

Full list of gaps by requirement: `docs/VERIFICATION_REPORT.md` ("Not demo-ready for") and "Known limits" below.

## Run it

Needs Windows 10/11, Python 3.12 (`py -3.12`) and Node.js 20+.

```powershell
.\scripts\setup.ps1     # once: venv, Python packages, frontend build
py run.py               # starts http://127.0.0.1:8000 and opens the browser
```

Options: `py run.py --port 8080 --no-browser`, `py run.py --rebuild` (rebuild the frontend first).
App state (SQLite: demo users, audit trail, runs) is kept in `app/state/`. A fresh state starts with one
canonical quotation: SP-01 at 15%, 348,423.53, pending approval by GM Sales (a regression of the demo's arithmetic;
quantities partly demo defaults, source unverified). To go back to that state, pick the **Demo administrator** user
and use Admin > Demo data > "Reset demo data" (demo mode only, audited; the audit trail is kept), or delete
`app/state/`. Tests and the verifier never write to `app/state/`.

Frontend development with hot reload: run `py run.py --no-browser` and, in a second terminal,
`npm run dev --prefix app/frontend`, then open http://localhost:5173.

## UC4 and UC5 (branch `uc45`, tag `demo-v2`)

Not merged into the frozen demo build. On `uc45`, and only there:
- **UC4 partner request triage (simulated portal).** On the 330 synthetic partner requests: missing fields per scope,
  completeness, a draft reply a person approves (sending simulated), routing to UC1 to UC3 by a demo rule, and the
  app's own metrics page (not PRISM dashboard D4). Required fields are derived by Intertec; Beta's list not supplied.
  Attachment reading is not demonstrable (no attachment files). English replies only.
- **UC5 ERP assistant (approved question bank).** The 20 bank questions only, as read-only queries on the synthetic
  ERP; role rules before each query; refusals logged; tables, filters and query shown; thumbs feedback; a benchmark
  against `tools/uc5_reference.py` ("Reference computed by Intertec, not Beta's expected answers (BRD Q6 open)").
  No language model, no Trino. Re-run: `.venv\Scripts\python.exe -I tools\uc5_benchmark.py --base-url http://127.0.0.1:8000`.

Tag `demo-v2.1` adds: the 7 Dec 2026 answer beside the 30 Nov one where they differ (OQ-UC5-1), a reason on every empty answer, demo steps 13 to 18 for UC4 and UC5 in `scripts\demo_check.ps1`, and the UC4/UC5 part of `docs/DEMO_SCRIPT.md` (D-97, OQ-UC5-2).

Decisions D-89 to D-97; acceptance lines in `docs/DEMO_ACCEPTANCE.md`; Must rows FR-4 and FR-5 in `docs/MUST_TRACEABILITY.md`.

## The demo (Sunday)

**Frozen build: tag `demo-v1` = commit `be0f4fff9e33b2a428163919785411fa53073e80`.** Run the demo from the tag (`git checkout demo-v1`). Commits after it on `main` are documentation only; this README note is one of them.

All of these passed on that commit:
- Backend: 352 passed, 2 xfailed.
- `tsc -b`: clean.
- vitest: 22 passed.
- Verifier: 74 checks, 72 VERIFIED, 2 NOT MET (UC1B acceptance 1 and 2).
- must_evidence: 97 passed, 2 xfailed.
- `scripts\demo_check.ps1` on a fresh clone in an empty folder: setup PASS, 25 PASS, 0 FAIL.

Rules for the frozen build:
- No feature changes after the tag.
- A bug fix needs the full suite, `tsc -b`, the verifier and `demo_check` passing again, then a new tag (`demo-v2`).
- Optional work (a larger synthetic drawing set, the DWG converter adapter on branch `r1-dwg-converter`) goes on a branch, never into the frozen build.

`npm audit` reports 3 vulnerabilities, all in the test runner (vitest, @vitest/mocker, tinypool), not in the served app: `npm audit --omit=dev` finds 0. The fix is vitest 5, a breaking upgrade, left until after the demo.

- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md): about 15 minutes, with exact clicks, numbers and their sources. It opens with "this is a working proof on Beta's stand-in and synthetic data".
- [docs/demo/](docs/demo/): fallback screenshots of every step, in order (`node tools\shots_cdp.mjs --demo` retakes them and fails if a step's expected text is missing).
- [docs/DEMO_ACCEPTANCE.md](docs/DEMO_ACCEPTANCE.md): every BRD demo acceptance clause for UC1A to UC3, with status, proof, and what to say.
- [docs/DEMO_QA.md](docs/DEMO_QA.md): honest answers to likely questions, including the "not for this week" list.
- [docs/REAL_DATA_SWAP_PLAN.md](docs/REAL_DATA_SWAP_PLAN.md): what each Beta file replaces, where it plugs in, and what it unlocks.

Before the demo:

```powershell
.\scripts\demo_check.ps1             # setup, then PASS/FAIL per item (about 5 minutes); -SkipSetup to skip setup
.\scripts\backup_demo.ps1            # canonical demo state into demo_backup\ (not in git)
.\scripts\restore_demo.ps1           # app stopped: puts demo_backup\ back in app\state (old state kept aside)
py run.py                             # http://127.0.0.1:8000
```

`demo_check` starts its own server on 127.0.0.1:8799 with a temporary state, so `app\state` is not touched. It checks:
- the page and the API;
- the seeded 348,423.53;
- the labels in the UI and the exports;
- that the server listens on 127.0.0.1 only;
- that the demo steps, clicked in headless Edge, request nothing outside 127.0.0.1;
- the independent verifier.

It rewrites `docs/verification_results.json`.

**Demo machine needs:**
- Windows 10 or 11.
- Python 3.12 (`py -3.12`).
- Node.js 20 or later; 22 or later for `shots_cdp.mjs`, which uses the built-in WebSocket.
- Microsoft Edge, used headless only by the checks and screenshots.
- Free ports: 8000 (the app), and for the checks 8791, 8797 and 8799.
- Internet only for `setup.ps1` (pip and npm); the app itself makes no external requests.

## Test it

```powershell
.\scripts\test.ps1      # pytest (includes the original docs/beta/counter tests) + frontend type-check
```

Frontend component tests (vitest in jsdom; no browser, no network):

```powershell
cd app\frontend; npm test
```

## Build status and unbuilt screens

`docs/feature_status.csv` (feature_id, name, status, validated_on, note) is the only place a feature's status is set:
BUILT, BUILT-UNVALIDATED or NOT-BUILT. The app serves it at `/api/features`; the Admin > Build status screen shows it
with the Must totals from `docs/MUST_TRACEABILITY.md`. A NOT-BUILT screen shows "Not built yet", disabled actions
and no data; its endpoints answer 501 (`app/backend/beta_demo/features.py`), with the response shapes fixed in
`app/frontend/src/contracts.ts`. To build one: replace its stub with the real route and change its CSV flag; the
test `test_flags_agree_with_the_endpoints` fails if the two disagree. The screen needs no change.

Screenshots (headless Edge, own server on 127.0.0.1, throwaway profile and state):
`node tools\shots_cdp.mjs` writes every page and the label states to `docs/screenshots/after/`;
`tools\screenshots.ps1` is the plain per-route version used for `docs/screenshots/before/`.

The theme is neutral (no `docs/brand/` folder exists): tokens in `app/frontend/src/theme.css`, checked for WCAG AA
contrast by `test_fe_theme.py`.

## Verify it independently

```
.venv\Scripts\python.exe -I tools\verify_independent.py
```

It starts its own server on 127.0.0.1:8791 with a temporary state folder, recomputes from `docs/beta` without
importing the app, and compares over HTTP. Results: `docs/VERIFICATION_REPORT.md`, `docs/verification_results.json`.

`tools\mutation_check.py` breaks three things on purpose (spare per line, the AP-03 route, a margin in the customer
Excel), shows that the end-to-end test or the verifier fails each time, and restores the files with git.

## Layout

| Path | Contents |
|---|---|
| `docs/beta/` | Beta's source material and stand-ins, unchanged (byte-exact via `.gitattributes`) |
| `docs/beta/counter/` | The legend-based symbol counter and its tests (reused, not rewritten) |
| `app/backend/beta_demo/` | FastAPI app: `repository.py` (all data access), `sources.py`, `rules.py`, `users.py`, `db.py`, `api.py` |
| `app/backend/beta_demo/demo_inputs/` | App-owned inputs: demo quantity defaults, interpretations, SCH column map, costing settings, approval limits and roles, scenarios S1-S9 |
| `docs/reference/uc3_data_sources/` | Read-only copies of the files ported from the product owner's earlier POC (commit f3415b4) |
| `docs/MILESTONE_REPORTS.md` | Reports for M4 to M8 |
| `app/backend/tests/` | Test suite, one file per milestone |
| `app/frontend/` | React + Vite + TypeScript web app |
| `legacy_poc/` | The earlier POC, superseded, kept for reference |
| `DECISIONS.md` | Every assumption, correction and open question |

Data access goes only through `DataRepository` (`LocalFileRepository` reads the CSV files). A PRISM IDP
repository could replace it later; that connection is not built.

## Demo users

One per approver role in `approval_matrix.csv` (Sales manager, GM Sales, Managing Director, Finance manager,
Export sales manager) plus an Estimator who prepares quotations. Switch user from the header. There is no
real authentication; approval actions check the role of the selected demo user, never a typed name.

## Milestones

| | Scope | Status |
|---|---|---|
| M1 | App shell, step navigator, data layer, demo users, Data & rules page, audit trail | Done |
| M2 | UC1A take-off on the existing counter: limits, background processing, legends, symbol choice, per-level and building totals, Excel, drawing check view, PDF/DWG messages | Done |
| M3 | UC1B single selection: form from the screens CSV, labelled values, sizes tried with reasons, 80/80 reference runs, data-quality check | Done |
| M3b | UC1B schedule mode: Excel import with column recognition, sel_model_map mapping with overrides, check and smallest passing size per line, schedule errors, engineer corrections, Excel and PDF export, BRD acceptance measured on specimen 3 | Done (BRD acceptance not met: missing tables, see below) |
| M4 | UC2 SCH floor schedule: spare per column, reconciliation 462 vs 513 and 0 vs 159, drill-down, Excel; /docs off; plain-number Excel | Done |
| M5 | UC3 costing: item-master pricing, 348,423.53 / 331,288.89 (regression), what-if, special-price reason, customer rounding, leak-tested customer files | Done |
| M6 | Approval workflow (AP-01..08, S1-S9), 403s, re-price on approval, versions, audit trail, customer and internal Excel and PDF | Done |
| M7 | End to end through the API (drawing upload to approved quotation and exports), UC2 reconciliation against a saved quotation, FR-3-09 HVAC pricing (synthetic prices), README demo script | Done (Saffron Heights UC1A-to-UC2 path not built) |
| M8 | Independent verification (`tools/verify_independent.py`, `docs/VERIFICATION_REPORT.md`): 66 checks VERIFIED, 2 NOT MET (BRD UC1B acceptance) | Done |

## Known limits

- All take-off testing uses two synthetic stand-in drawings (SH-EL-LT-L07, SH-EL-LT-B01); Beta's real DWGs are unavailable.
- The stand-in PDFs have no text layer (verified: no extractable text); PDF take-off is not supported.
- DWG needs a conversion step to DXF with a licensed library; it is a pluggable step, not configured here.
- What detector "type C" means, and where the "2 C" in the SCH come from, is open BRD question Q2.
- The 10 m high-bay scenario from earlier demos was never validated with Beta engineers; it is not an engineering recommendation.
- Related-item quantities for SP-01 are demo defaults, source unverified (DECISIONS.md D-01).
- UC1B: the 80 reference runs were computed by `selection_engine.py` (Intertec's engine, following the method Beta described). 80/80 shows fidelity to that engine, **not** correctness against Beta's Selection Software. 17 of the 80 contain a negative pressure; none is excluded or rewritten.
- UC1B: six Tested grille rows, PF-00360 to PF-00365 (the 212 L/s points of 500x200, 750x150 / 450x250 and 600x200 at 0 and 45 deg), look like data-entry errors; verify against the catalogue PDF (OQ-M3-1). Every result that uses one is flagged "Implausible", per line in schedule mode. On specimen 3, Beta's own sheet gives 12.2 Pa where the extrapolation gives -4.39 Pa.
- UC1B schedule mode: SLD45, RLD45, SADB and RAD have no performance table, so their lines are "not checked" and keep the consultant's size, unverified. Measured on specimen 3 (1,974 lines): pass/fail agrees with Beta's on every line we could check (935 of 935), but same model and size on checked lines is 46.9% (925 of 1,974) against the BRD's 95%, and 2 of the 53 over-limit lines are flagged (the other 51 have no table). The two BRD acceptance tests are marked as expected failures until Beta sends the tables (OQ-M3b-3).
- UC1B schedule mode: SLRB16 / SLG16 are checked on the 12 mm linear grille table and SARB on the SAR / SAG table as Intertec interpretations (INT-08, OQ-M3b-2). Specimen 2's consultant types are mostly not in `sel_model_map` and need overrides; it has no NR column.
- UC1B schedule mode: PDF schedule import is deferred (visible message); Excel only. Schedule error checks (FR-1B-10) are partial: unreadable fields and airflow above 2 x the tested range.
- UC2: the SCH rows of SP-01 come from `dsg_floor_schedule.csv`; the UC1A stand-in drawings are a different building (Saffron Heights), so UC1A counts do not feed the SCH. The Saffron Heights UC1A-to-UC2 path is not built.
- UC2: the basement/podium rows that close the 51 and 159 gaps are illustrative (BRD Q4); whether spare applies to them and to high-bay detectors is open. FR-2-01 editable grouping rules and the FR-2-06/07 HVAC outlet schedule are not built; FR-2-05 drill-down stops at floor groups (no drawings named in the SCH).
- UC3: 348,423.53 and 331,288.89 are a regression of the demo's arithmetic: push buttons, frames, LCP and cable are demo defaults, source unverified (FR-3-03 ratios not available). 52 x 300 + 58 x 500 and 57 x 300 + 55 x 500 both give the 44,600 local total.
- UC3: approval rules are Intertec's reading of the draft matrix (INT-01, INT-02, INT-13); markup exists only as a what-if; ERP write-back (FR-3-08) and the "Sent" status are not built; currency AED is assumed (BRD Q5).
- UC3 HVAC pricing (FR-3-09): manufactured item prices are synthetic; linear grilles are sold per metre and are not priced (no quantity conversion).
- FastAPI's interactive API docs (/docs, /redoc) are switched off because they load from a CDN.
