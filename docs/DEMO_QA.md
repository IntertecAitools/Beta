# Demo Q&A: honest answers

Use these when asked. Keep general status (open questions, NOT MET lines, build status) here and on the **Data and rules** and **Build status** pages, not on the main demo path. The per-result warnings stay on screen in every case: the red "Implausible" warning on suspect rows, and "Not Beta-certified: verify against Beta's Selection Software before any customer submittal".

## About the data

**Is this Beta's data?**
Partly, and every item says which. Each row carries one of these labels: Beta-certified, Beta data, Intertec-derived, Stand-in, Synthetic, Illustrative, Demo default. **Data and rules** lists every dataset with its source type per row. The drawings are **not** Beta's. They are Saffron Heights, a fictional building (PR0001 in the demo dataset), drawn as stand-ins with an answer key.

**Why do the drawings and the quotation not match?**
They are different buildings. The drawings are Saffron Heights (PR0001, fictional). The SCH and the quotation are SP-01, Beta's sample tower. No file links them, so UC1A counts are not fed into UC2 or UC3 (D-04, D-50, D-83).

**Is Saffron Heights a school or a residential building?**
The files disagree. `erp_project.csv` says PR0001 is a School, and the stand-in README calls level 07 a typical residential floor. This is open with Beta (OQ-BI-1). The app says neither.

**What currency?**
AED is assumed. The currency is an open BRD question (Q5), and every money total says so.

## UC1A take-off

**Does it count Beta's drawings correctly?**
Not proven yet. It matches the answer key on the two stand-in drawings (25 of 25 rows). To prove the BRD line we need two or three of Beta's complex drawings with Beta's own counts (DEMO_ACCEPTANCE 1A-a).

**Can I upload DWG?**
Not in this build. DWG needs a converter to DXF, either the licensed ODA File Converter or LibreDWG. An adapter is written on a separate branch (`r1-dwg-converter`), not in the demo build and not validated on Beta's files. DWG files are kept and reported as needing conversion.

**Can it count from PDF drawings?**
No: see "Not for this week" below. The stand-in PDFs have no text layer.

**Where is the sensor redesign (9 P + 2 C)?**
Not built. Beta's own answer for the sample floor is in the dataset: LAY00001 has 9 P + 2 C. The earlier POC derived 14 P + 2 C (as reported in the brief; that figure is not in the `legacy_poc/` files here). Redesign needs Beta's placement rules signed off.

## UC1B selection

**Does it give the same answer as our Selection Software?**
We have not compared it with your software yet. It reproduces the stand-in reference engine on all 80 reference runs, and that engine follows the method you described. It is labelled "Not Beta-certified" on every result and export. To prove it we need your test set and temporary access to the software.

**Why is the schedule match only 46.9% when the target is 95%?**
Performance tables are missing: SLD45, RLD45, SADB and RAD have none, and many SARB/SAG sizes are not in the data. Where we have the tables, our verdicts agree with Beta's on every checked line. Lines we cannot check are shown as "Not checked" with the reason. They are never guessed.

**Why are only 2 of the 53 over-limit lines flagged?**
51 of the 53 are on models with no performance table, so they are "not checked". None was missed among the lines we could check.

**What is the red "Implausible" warning?**
Six tested grille rows (PF-00360 to PF-00365, 189 to 212 L/s) show total pressure falling as airflow rises. Any result that uses them says so. This is open with Beta (OQ-M3-1). The demo's own picks avoid those rows, and the warning is left on for any result that uses them.

**How fast is it?**
One level of specimen 3 runs in about 1 s; the BRD target is under a minute.

## UC2 schedules

**Do the SCH totals equal Beta's?**
The presence and stair total is 462 with the 5% spare, which is Beta's figure in the BRD. Beta's per-column totals row is not in the files, so the other columns are computed but not compared.

**Where do the 51 and 159 come from?**
From basement and podium rows that are marked illustrative in the dataset itself. They close the gap to the costing sheet's 513 and 159. They are labelled ILLUSTRATIVE and kept out of the totals. Whether the 5% spare applies to them is BRD Q4.

**Can I see the HVAC outlet schedule?**
No: see "Not for this week".

## UC3 costing and approval

**Is 348,423.53 Beta's real price?**
It is the demo's arithmetic reproducing Beta's costing-sheet total. Four related-item quantities are demo defaults with an unverified source: push buttons, frames, LCP and cable. Two different splits give the same total, so the total does not prove the split. We need Beta's ratios (FR-3-03).

**Who approves what?**
The draft approval matrix (AP-01 to AP-08), read by Intertec. The rule ranking and the order of multi-step approvals are our interpretation, to confirm (INT-01, INT-02, BRD Q13).

**Does the approved quotation go to the ERP or to PRISM?**
No. ERP shows status only, and there is no write-back. The home summary is the app's own summary, not PRISM dashboard D3.

**Is there a login?**
No: see "Not for this week". The header switches demo users, and it says "no real authentication".

## UC4 partner request triage (branch uc45, synthetic)

**Is this connected to our portal or mailbox?** No. It is a simulated portal: the 330 synthetic requests in the dataset, plus a form to type a new one. Nothing is received from or sent to a partner.

**Where does the list of required fields come from?** Intertec derived it from the fields the dataset records as missing, per scope. Beta's list was not supplied. It is editable, and every change is audited.

**Does it read the attachments?** No. Not demonstrable: the dataset has an attachment count but no attachment files.

**Is the reply sent?** No. A person approves it (audited with name, role and time) and the sending is simulated. English only; Arabic and French are not built.

**Is this dashboard D4?** No. It is the app's own metrics page from the synthetic history.

## UC5 ERP assistant (branch uc45, synthetic)

**Can I ask it anything?** No. It answers the 20 questions of the approved question bank, each with a fixed read-only query. Typed text is matched to the closest bank question and you confirm it. Anything else gets "outside the approved question bank; free-text questions need a language model, which is not built".

**Who decides what a role can see?** ast_user gives each role's permissions. Which question needs which permission was derived from the simulated query log; Beta must confirm. Sales users see their own customers through a demo link to a sales rep.

**What is the history page?** 1,150 simulated questions from the dataset. It is not measured accuracy or speed of this app.

**Does it run on PRISM or Trino?** No. A local in-memory copy of the synthetic ERP files, read only.

**Why is the completeness score reproduced for 275 of 330 requests, not all?** The dataset scores every request on 10 fields (100 minus 10 per missing field). For Fans and ventilation and for Lighting control only 9 different fields were ever missing in the data, so our derived list for those two scopes has 9 fields. A request missing one field then scores 88.9% here against 90% in the dataset. That is 55 requests (21 Fans and ventilation, 34 Lighting control, all with at least one gap). We could have added a tenth field to force a match, but we would have had to invent it. Beta's real list settles it.

**Are the 20 answers correct?** We can show that they agree with a separate calculation, 20 of 20, at 30 Nov and also at 7 Dec. We cannot show that they are correct: the question bank has no expected answers (BRD Q6 is open), and both calculations follow the same interpretations, which are ours (INT-30 to INT-44). QB04's reading also differs from the win-rate view in the dataset's SQL (OQ-UC5-2). Three answers are empty at 30 Nov (QB01 because of the own-customer filter, QB11 and QB19 because of the data). Correct means matching Beta's expected answers for Beta's own 20 questions, and we need those from Beta.

**Is 0.37 ms the real response time?** No. 0.37 ms is the median time for the database query alone, inside the server, on a small synthetic data set in memory. Asked over HTTP, as the verifier does, the median is about 30 ms and the worst about 40 to 60 ms. The browser adds its own time on top. Either way it is far under the BRD's 5 seconds, but this is a single user on small data, not a load test, and not PRISM or Trino.

**Which date are the answers for?** 30 Nov 2026, the date of the stock snapshot and the end of the ERP history. The dataset README and its SQL views use 7 Dec 2026 for ageing. Where the answer changes (8 of 20 questions), the screen shows both (OQ-UC5-1).

## Not for this week

These are not in the Sunday build. Say so plainly.

| Item | State | What it takes |
|---|---|---|
| **Real login** (users, passwords or SSO, roles) | Not built. Demo users only; the header says "no real authentication" | An identity provider decision from Beta, then roles from the approval matrix (FR-1B-12) |
| **PDF drawing counting** | Not built. The stand-in PDFs have no text layer | Vector PDFs from Beta, or the DWG/DXF route |
| **OCR** (scanned drawings or schedules) | Not built. The "Extracted from PDF/OCR: verify" queue exists in its not-built state | An OCR engine choice and Beta's scanned samples |
| **HVAC outlet schedule** (UC2) | Not built. The screen exists in its not-built state | Beta's outlet schedule layout (D-07, FR-2-07) |
| **ERP write-back** | Out of scope by decision. Approval is simulated and ERP shows status only | ERP API access and Beta's go-ahead (FR-3-08) |
| **Costing-rules editor** | Not built. The rules are data files; the screen exists in its not-built state | Beta's costing rules and ratios confirmed (FR-3-02, FR-3-03, BRD Q13) |

## If asked "is it finished?" or "is it right?"

Say: "It is a working proof on stand-in and synthetic data. On the Sunday build (demo-v1) the independent verifier checks 74 figures against the files: 72 verified, and 2 are below the BRD bar for reasons we know (missing performance tables). On demo-v2.1 (with UC4 and UC5) it checks 89: 87 verified, the same 2 below the bar. The full status is in DEMO_ACCEPTANCE.md and on the Build status page."
