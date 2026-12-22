# Demo script (about 15 minutes, plus about 5 for UC4 and UC5 on demo-v2.1)

Every click below is replayed headless by `node tools/shots_cdp.mjs --demo`. That run checks the text each step must show and saves one screenshot per step in [docs/demo/](demo/), named by step number. If the live app fails on the day, show those screenshots in the same order.

**Before the audience arrives.** Run `scripts\restore_demo.ps1` (or Admin > Demo data > Reset demo data as the Demo administrator). Then start the app with `py run.py` (it serves http://127.0.0.1:8000). The home page must show Q-BI-0001, **Pending approval**, AED 348,423.53. Demo user: **Estimator**.

## Opening line (say it first)

> "This is a working proof on Beta's stand-in and synthetic data. Nothing you see is Beta-certified. The drawings are a fictional building, Saffron Heights, which the demo dataset calls PR0001. The schedule and the quotation are SP-01, Beta's sample tower. These are two different buildings and no file links them."

Do not call the Saffron Heights drawings "Beta's drawings".

## Steps

| # | Time | Screen and clicks | What it shows (number and source) | Screenshot |
|---|---|---|---|---|
| 1 | 1 min | **Overview** (home). | The lead line "A working proof on Beta's stand-in and synthetic data". Q-BI-0001 Pending approval, AED 348,423.53, with the note "AED (assumed; currency is an open BRD question)". The step cards each show their build status from `/api/features` (four on demo-v1; six on branch uc45, with UC4 and UC5). | [01-home](demo/01-home.png) |
| 2 | 3 min | **UC1A Take-off > Drawing upload and take-off**. Click **Use the stand-in set (SH-EL-LT-L07 + B01)**. | Both drawings show "Counted"; the legends are read from each drawing (13 and 11 rows). Section 4 gives counts per level and building totals, for example DL 87 + 1 = 88, HB 22, BT 89. Duplicates and symbols not in the legend are flagged. In Per level detail, every row says "matches" the **stand-in** answer key (25 of 25 rows). Source: `docs/beta/Beta_Stand_In_Pack/stand_in/drawings` (synthetic, labelled Stand-in). Optional: **Download Excel report**. | [02](demo/02-uc1a-stand-in-counted.png) |
| 3 | 2 min | **UC1B Selection > Single selection**. Click **Grilles and registers**, model **SAR**, airflow **200**, NC **30**, then **Select**. | Size **300x200**, basis **Interpolated**. This is reference run **SEL-REF-017** in `selection_reference_runs.csv` (Intertec's engine). The disclaimer stays on screen: "Not Beta-certified: verify against Beta's Selection Software before any customer submittal". | [03](demo/03-uc1b-single-SEL-REF-017.png) |
| 4 | 1 min | Same screen. Click **Ceiling diffusers**, model **4WSAD**, airflow **150**, NC **30**, then **Select**. | Size **300x150**, basis **Interpolated** (reference run **SEL-REF-047**). Same disclaimer. | [04](demo/04-uc1b-single-SEL-REF-047.png) |
| 5 | 2 min | **UC1B Selection > Schedule selection (Excel)**. Under "One level of specimen 3" pick **5th (257)**, then **Run level**. | Specimen 3 is Beta's own completed selections (`sel_selection_line.csv`, Beta data). Level 5th has **257 lines** and runs in about 1 s. The model and size are checked on **131 of 257** lines, and the verdict agrees with Beta's on all 131. The other 126 lines are "Not checked": they are SLD45, RLD45 and SADB lines with no performance table, and some SARB/SAG sizes are not in the data (OQ-M3b-3). Point at the "Not Beta-certified" banner. **Do not** use specimen 2 (it has no answers to compare against). | [05](demo/05-uc1b-schedule-level-5th.png) |
| 6 | 2 min | **UC2 Schedules > SCH floor schedule**. Scroll to "Reconciliation with the priced quantities". | Beta's SCH rows give 438 presence and stair detectors, **462** with the 5% spare. Beta's costing sheet prices **513** (BRD v1.1, UC2 demo story), and the row is **FLAGGED**. The 51 difference matches the basement and podium rows, which are labelled **ILLUSTRATIVE: not Beta data**. High-bay: 0 scheduled against **159** priced, also flagged. Whether spare applies to those rows is open (BRD Q4). | [06](demo/06-uc2-sch-462-vs-513.png) |
| 7 | 0.5 min | Same screen. Click a **Drill to rows** icon. | A side panel shows the SCH rows behind the number ("Drawings and rules"). | [07](demo/07-uc2-drill-to-rows.png) |
| 8 | 1.5 min | **UC3 Costing and approval > Costing and quotation**. | SP-01 priced at margin 15% plus T&C 40,000 gives **Total selling value 348,423.53**. Quantities carry their source: 513 and 159 are Beta data. The push buttons, frames, LCP and cable quantities are "**Demo default, source unverified**". Optionally move the margin slider: the total recalculates in milliseconds (test 2.2a: median about 10 ms, worst under 1 s over 20 runs). | [08](demo/08-uc3-costing-sp01.png) |
| 9 | 1 min | **Approval and export**. Q-BI-0001 is already selected. | Route: **GM Sales**, rule **AP-02** (AED 100,000 to 499,999), from `approval_matrix.csv` (stand-in). The rule reading is Intertec's interpretation (INT-01/02). "All fired rules" lists every rule that matched. | [09](demo/09-uc3-approval-pending-gm-sales.png) |
| 10 | 1 min | In the header, switch **Demo user** to **GM Sales**, then click **Approve**. | "Approved by demo-gm-sales at ...". The customer Excel and PDF buttons are now enabled (customer files show no cost, margin or approval detail). ERP shows its status only: write-back is not built. Click **Customer PDF** to download it. | [10](demo/10-uc3-approval-approved.png) |
| 11 | 0.5 min | **Overview**. | The summary shows "Latest submitted: Q-BI-0001 v1 (Approved)" and Approved 1. It says it is "the app's own summary of its quotations, not PRISM dashboard D3". | [11](demo/11-home-after-approval.png) |
| 12 | Q&A only | **Data and rules**. | Certification classes, provenance of every dataset, open questions. Keep it off the main path. Go here and to Build status only when asked (see [DEMO_QA.md](DEMO_QA.md)). | [12](demo/12-data-and-rules.png) |

## UC4 and UC5 (branch uc45, tag demo-v2.1; about 5 minutes)

Run these only on the `uc45` build. Say first:

> "UC4 and UC5 run on synthetic data from the demo dataset: invented partners, requests, users and ERP records. The portal is simulated, nothing is sent, and the assistant only answers its 20 approved questions."

| # | Time | Screen and clicks | What it shows, and what to say about it | Screenshot |
|---|---|---|---|---|
| 13 | 1.5 min | **UC4 Partner requests > Request triage**. Click **PRQ00282** in the list. | HVAC air outlets request from a synthetic partner. Three required fields are **Missing**: Airflow per outlet, Acoustic limit (NC/NR), Consultant name. **Completeness 70%**, and the dataset's own 70% is reproduced. The draft reply lists exactly those three fields. **Say it is circular:** the missing fields come from the dataset's own missing-field table, and the required list was derived from that same table, so "exactly the missing fields" shows nothing is lost or added, not that the list is Beta's. Point at "Attachments: not demonstrable". | [13](demo/13-uc4-request-missing-and-draft.png) |
| 14 | 0.5 min | Switch **Demo user** to **GM Sales**, open PRQ00282 again, click **Approve and send (simulated)**. | "Approved. Sending simulated: no email sent." The reply row shows who, role and time. | [14](demo/14-uc4-reply-approved.png) |
| 15 | 0.5 min | **Admin > Audit trail**. | `uc4_approve_reply` for PRQ00282, with user, role and time. | [15](demo/15-uc4-approval-audited.png) |
| 16 | 1.5 min | **UC5 ERP assistant > Approved question bank**. Ask as **U015 Finance user 1**, question **QB07** (receivables by ageing bucket), **Ask**. | Five buckets from `erp_invoice`, as of 30 Nov 2026. Under **Source**: the table, the filters and the SQL that ran. Below, "**As of 2026-12-07: a different answer**": the dataset README names 7 Dec as the ageing date, so both are shown (OQ-UC5-1). **Say it is circular:** the benchmark reference is Intertec's own script with the same interpretations, so 20 of 20 shows the query does what we wrote, not that it is what Beta means. | [16](demo/16-uc5-answer-tables-and-query.png) |
| 17 | 0.5 min | Ask as **U001 Sales user 1**, question **QB08** (margin on won lighting jobs). | "Refused before the query ran: can_see_margin is False for role Sales". It appears in "Refusals logged by this app". Which question needs which permission was derived from the simulated log; Beta must confirm. | [17](demo/17-uc5-out-of-role-refused.png) |
| 18 | 0.5 min | Ask as **U015**, question **QB06** (invoices over 90 days overdue), then **Thumbs up**. | Two invoices; "Recorded: up", stored and audited. | [18](demo/18-uc5-thumbs-up.png) |

Avoid QB01, QB11 and QB19 on the main path: they return no rows at 30 Nov (the screen says why). Do not open the Simulated history page as evidence of accuracy; it is generated usage.

## Why these UC1B picks (0.8)

All 80 reference runs went through `POST /api/uc1b/select`. 17 of them use a suspect performance row and show a red "Implausible" warning: SEL-REF-019 and 022 to 036 use PF-00360, and SEL-REF-039 uses PF-00361. SEL-REF-017 and SEL-REF-047 use none of PF-00360 to PF-00365.

On specimen 3, only levels 7TH (2 lines) and 9TH (6 lines) rest on those rows, so level 5th does not.

The warning behaviour is unchanged: a result that does use a suspect row still shows its red warning on screen and in exports (D-84).

## If something goes wrong

- **Wrong state** (an extra quotation, or Q-BI-0001 already approved): Admin > Demo data > Reset demo data as the Demo administrator, or stop the app and run `scripts\restore_demo.ps1`.
- **App will not start, or a screen errors:** open [docs/demo/](demo/) and walk through the screenshots in order.
- **Asked about something not built:** say so plainly; see [DEMO_QA.md](DEMO_QA.md) and [DEMO_ACCEPTANCE.md](DEMO_ACCEPTANCE.md).
