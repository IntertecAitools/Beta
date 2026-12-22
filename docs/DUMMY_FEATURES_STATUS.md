# Dummy-features run: status (branch `dummy-features`, from tag `demo-v2.1` = de69f85)

**No feature was built in this run, and nothing is tagged.** The run was given about 10 minutes. Each feature needs, by
the brief: tests first, backend, frontend, an independent check where a number is involved, four documents
updated, and then the full gate (backend and frontend suites, `tsc -b`, must_evidence, the verifier, demo_check on a
fresh clone, restore_demo). None fits in 10 minutes. Per the brief, an unfinished feature stays "not built" with
its 501 and its pill, so all seven screens are unchanged and every existing number is unchanged (this branch has
the same code as `demo-v2.1`).

Built on stand-in or derived data for: nothing in this run.

## What each feature needs, and what the data already says

| # | Feature | Status | What the files say | Estimate |
|---|---|---|---|---|
| F1 | Floor-grouping rules (FR-2-01) | Not built | `dsg_floor_schedule.csv` is **already grouped** by Beta (rows such as `4TH-6TH`, 3 floors, "Beta SCH tab (real)"). There are no per-floor counts for SP-01, so an editor can rename or merge groups but cannot regroup floors whose counts do not exist. Totals can only stay 462 / 513 if the groups are left as supplied. | 5 to 6 h |
| F2 | Related-item ratios (FR-3-03) | Not built | Ratios cannot be derived uniquely: 52 x 300 + 58 x 500 and 57 x 300 + 55 x 500 both give the 44,600 local total (OQ-M5-1). Only "quantity / driver" ratios from the demo defaults (55 / 55 / 52 / 58) could be shown, labelled "derived from demo quantities, not Beta's ratios (not supplied)", and as proposals only. | 4 h |
| F3 | Login, demo level (FR-1B-12) | Not built | Possible with `hashlib.scrypt` and the standard library only (no new package). Every route needs a session test; the demo-user switcher stays only in demo mode. | 4 to 5 h |
| F4 | UC1A to UC2 handoff | Not built | The stand-in drawings (Saffron Heights, PR0001) are a different building from SP-01; the draft must never feed the 462 / 513 reconciliation. | 3 h |
| F5 | Costing rules editor | Not built | Rules are data files today (`costing_settings.csv`, item master); versioning per quotation needs a schema change and a test that approved quotations never change. | 6 h |
| F6 | HVAC outlet schedule | Not built | Specimen 3 (1,974 lines, Beta data) is available; the 46.9% and over-limit figures must be shown exactly as the UC1B screens show them. | 6 to 8 h |
| F7 | PDF schedule import and verify queue | Not built | pypdf is installed (text layer only); OCR stays not built. A synthetic PDF would have to be generated and labelled "synthetic stand-in". | 8 h |

Total: about 36 to 40 hours. Before the Saturday 2026-12-19 15:00 IST cut-off, a realistic order is F3, F2 (proposals only), F4,
then F1 as a group editor; F5 to F7 would not fit.

## Gates

None was run in this run, because there is no code change to gate. demo-v2.1's own gate results stand (backend 384 passed,
2 xfailed; tsc clean; vitest 28; must_evidence 120 passed, 2 xfailed; verifier 89 checks, 87 VERIFIED, 2 known UC1B NOT MET;
demo_check 25 PASS on a fresh clone).

## Open questions this run would raise

- F1: are Beta's per-floor detector counts for SP-01 available? Without them FR-2-01 can only be a group editor.
- F2: Beta's related-item ratios (OQ-M5-1, BRD Q13).
- F3: Beta's identity provider (BRD question open); the login would be "local accounts, not Beta's identity system".


## Update 2026-12-18: F1 built (on Beta's demo SCH data)

- **F1 Floor-grouping rules (FR-2-01): BUILT-UNVALIDATED, FR-2-01 MET-DEMO.**
  - Built on stand-in or derived data: one rule per real row of `dsg_floor_schedule.csv` (typical, amenity, differing, roof, landscape, or excluded).
  - Default rules derived by Intertec, labelled on screen. Beta's own rules were not supplied.
  - Only the Estimator can edit. Each save is a new version, audited with user, role, time, before and after. Totals recalculate live.
  - Spare stays 5%, rounded up per column.
  - With the default rules: 462 vs 513 (gap 51) and 0 vs 159 are unchanged. Beta's SCH rows are never changed.
  - Tests: `test_f1_floor_rules.py`, 11 passed.
  - Full suite: backend 395 passed, 2 xfailed; tsc -b clean; vitest 28 passed.
  - Not demonstrable: grouping of single floors. The SCH is already grouped, and there are no per-floor counts.
- **F2 to F7: NOT BUILT yet.** The plan and data sources are unchanged (see above). Each uses the dummy dataset Beta supplied.
- **demo-v2.2: NOT TAGGED.** The gate was not run: no fresh-clone demo_check, no verifier run with F1, no restore_demo check.
