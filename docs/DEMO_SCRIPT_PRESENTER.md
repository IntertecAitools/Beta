# Presenter script: Beta Industrial, Design-to-Quote

**The data journey: how one piece of work moves through the application, step by step, and how PRISM supports every step. Where to click and what to say, in simple English.**

| | |
|---|---|
| **For** | Beta Industrial |
| **By** | Intertec Systems |
| **No slides** | The whole demo runs in the browser: the application at **http://127.0.0.1:8000** and the PRISM portal at **http://127.0.0.1:8090**. Do not open any slide. |
| **Who** | **Vasanth**: Parts 1, 5, 6, 7, 8, 9, 10 and 11. **Bhandhavya**: Parts 2, 3 and 4 (Partner requests, Drawing take-off, HVAC selection). One handover each way. |
| **Length** | 45 minutes with everything. The 20-minute version uses only the parts marked **[20 min]**. |
| **Data** | Beta's own dataset (Beta_PRISM_Demo_Dataset_1). Partner, customer and ERP names in it are invented. |
| **Checked** | Every figure in this script was checked against the running application and PRISM on 19 December 2026. |
| **Files** | Folder `C:\Users\Admin\Downloads\Beta_Presentation_Pack`: this script, and every file you upload (see "Files to upload"). |

*Presenter's copy. Internal. Do not send this document to Beta.*

---

## The story in one minute (read this first)

We follow **one piece of work** from the moment it arrives to the moment it is in the ERP. At every step, show two things:

1. **What comes in, and what goes out to the next step.**
2. **How PRISM helps at that step.**

```
 Partner request ──route──> Drawing take-off ─┐
        │                   HVAC selection ───┤
        │                                     v
        │                              Floor schedules (quantities per floor, 5% spare)
        │                                     │
        │                                     v
        │                              Costing (price, margin) ──> Quotation
        │                                                              │
        │                                                   Approval (by the matrix)
        │                                                              │
        │                                                              v
        │                                                     ERP (Odoo sales quotation)
        v
 ERP assistant and Insights read PRISM: the same data, one source of truth
```

**What PRISM is, in a few words per part**

| PRISM part | What it does, in simple words |
|---|---|
| **NiFi** | Picks up Beta's files and brings them in. |
| **Ozone (bronze)** | Keeps every file exactly as it came: 45 files. |
| **Spark (silver)** | Cleans them into proper tables: 32 tables. |
| **Trino (gold)** | Serves the tables, plus 10 ready-made KPI views. |
| **Superset and Insights** | Show the KPI views as six dashboards, D1 to D6. |

**How PRISM helps each step** (say this in your own words when you reach the step)

| Step | Beta data it uses (PRISM silver table) | What PRISM gives back (gold view, dashboard) |
|---|---|---|
| Partner requests | Request history, partners, missing fields (`ptl_request`, `ptl_partner`, `ptl_request_missing_field`) | Request KPIs per month, **D4** |
| Drawing take-off | Drawings, detected devices, spaces (`dsg_drawing`, `dsg_detected_device`, `dsg_space`) | Design accuracy, **D2** |
| HVAC selection | Performance tables, model map, Beta's selections (`ref_perf_*`, `sel_model_map`, `sel_selection_line`) | Selection compliance, **D2** |
| Floor schedules | Floor schedule (`dsg_floor_schedule`) | (feeds costing) |
| Costing and quotes | Item master, quotations, customers (`erp_item_master`, `erp_quotation_header/line`, `erp_customer`) | Quotation KPIs and open pipeline, **D1** and **D3** |
| ERP assistant | Invoices, stock, sales orders (`erp_invoice`, `erp_stock_on_hand`, `erp_sales_order`) | Receivables, stock, assistant use, **D5** |
| The platform itself | Pipeline runs (`ops_pipeline_run`) | Platform health, **D6** |

**GOOD TO KNOW, for you only (so you never say more than is true)**

- The work areas use the same Beta files that PRISM holds. The **ERP assistant**, **Insights** and the **four figures on the landing page** read PRISM **live** through Trino.
- The work you do in the app (quotations, approvals, replies, the audit trail) is saved in the application's own database. Sending these results back into PRISM is part of the full rollout. Say it like that if asked.
- The two drawings in the take-off are of another building, not the tower SP-01. So today the SP-01 floor schedule comes from Beta's floor schedule file, not from the take-off. Connecting take-off counts straight into the schedule, with a person confirming each mapping, is in the full rollout.

---

## Where things are on the screen (the app)

- **Left side**: the menu. Each work area has a small grey heading (for example **Drawing take-off**) with its pages under it. Click a page name to open it.
- **Top right**, from left to right: the **bell** (notifications, with a red number when something waits for you), the **moon or sun button** (dark or light look), the **User** box (who you are working as), your role, and **Sign out**.
- **Bottom right corner**: the round blue **chat button**. It opens the ERP assistant on any page.

**Five rules for a calm demo**

1. **Say "Beta's data".** Every number comes from the dataset Beta gave us.
2. **Always say where the data goes next.** That is the story of this demo.
3. **Say what you will click, then click it.** People must find the place on the screen first.
4. **Do not name a price for the solution.** Say: "The prices are in our commercial offer. Today we look at the solution."
5. **If you do not know an answer**, say: "I want to give you a correct answer, so I will check it and send it to you." Write the question down.

---

## The whole demo on one page

| Start | What you show | Who | Min. | 20 min |
|---|---|---|---|---|
| 00:00 | **Part 1 Landing page, sign in, Overview: the journey and PRISM** | Vasanth | 5 | 2 |
| 05:00 | **Part 2 Partner requests: the work arrives** | Bhandhavya | 6 | 3 |
| 11:00 | **Part 3 Drawing take-off: counts per floor** | Bhandhavya | 4 | 2 |
| 15:00 | **Part 4 HVAC selection: products per line** | Bhandhavya | 5 | 2 |
| 20:00 | **Part 5 Floor schedules: quantities per floor** | Vasanth | 4 | 1 |
| 24:00 | **Part 6 Costing: from quantities to a price** | Vasanth | 5 | 2 |
| 29:00 | **Part 7 Approval and the ERP** | Vasanth | 5 | 3 |
| 34:00 | **Part 8 ERP assistant: ask PRISM in plain English** | Vasanth | 3 | 1 |
| 37:00 | **Part 9 Insights: the dashboards D1 to D6** | Vasanth | 3 | 2 |
| 40:00 | **Part 10 The PRISM portal: where the data lives** | Vasanth | 4 | 1 |
| 44:00 | **Part 11 Close** | Vasanth | 1 | 1 |

**Handing over.** One laptop, one mouse. Vasanth gives the mouse to Bhandhavya after Part 1. Bhandhavya gives it back after Part 4.

---

## Before you present

**One hour before**

- [ ] Docker Desktop is running. The PRISM containers are up (`idp-nifi`, `idp-ozone-*`, `idp-spark-*`, `idp-trino`, `idp-superset`) and Odoo (`beta-odoo`, `beta-odoo-db`). Check: `docker ps`.
- [ ] Start the app. In a terminal: `cd C:\Users\Admin\Downloads\beta-industrial-poc-complete\beta-industrial-poc` then `.venv\Scripts\python.exe run.py`. Leave the window open. Check: http://127.0.0.1:8000/api/health shows `"status":"ok"`.
- [ ] Odoo: open http://127.0.0.1:8069 and sign in as admin (password in `.env`, ODOO_ADMIN_PASSWORD; never show it). Click **Sales** and leave the tab open.
- [ ] The PRISM portal. First terminal: `cd C:\Users\Admin\Downloads\Intertec-IDP\Intertec-IDP\backend` then `.venv\Scripts\python.exe -B -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8001` (skip it if http://127.0.0.1:8001/healthz already shows `ok`). Second terminal, in the app folder: `node tools\prism_portal_server.mjs`. Open http://127.0.0.1:8090/app/sql and sign in with Superset's admin account. Click **Lakehouse** and **Studio** once each and wait until the figures show (about a minute the first time).
- [ ] NiFi: open https://localhost:8443/nifi (write `localhost`, not 127.0.0.1) and sign in as `admin`. To see the password, in a private terminal: `docker exec idp-nifi printenv SINGLE_USER_CREDENTIALS_PASSWORD`. Never on the shared screen.
- [ ] Ozone Recon: open http://127.0.0.1:9888.
- [ ] Sign-in: the username is **admin**. The password is the admin password you set with `tools\set_admin_password.py` (it is not written in this script). Both presenters must know it.
- [ ] The internet works (the chat uses Amazon Bedrock). In the app, **ERP assistant > Chat with the data** shows **Connected**.

**Ten minutes before: put everything back**

- [ ] Open the app, click **Sign in to the platform →**, type **admin** and the password, click **Sign in →**. You are the **Platform admin**. In the menu, click **Admin > Data reset**, then click **Reset data**. This removes every rehearsal.
- [ ] The **bell** now shows a red **2**: the quotation and the partner reply wait for GM Sales. Do not open them.
- [ ] Click **Overview**. Under **Recent quotations** you must see **Q-BI-0001**, **Pending approval**, **AED 348,423.53**.
- [ ] Click **Insights**, then each button **D1** to **D6** once, so all six dashboards are loaded.
- [ ] Choose the look: the **sun button** gives the light look (better for a projector), the **moon button** the dark look.
- [ ] Click **Sign out**. You see the landing page. **The demo starts on this page.**
- [ ] Open the folder `Beta_Presentation_Pack` once, so the upload window opens there.
- [ ] Browser full screen (F11), zoom 100%. Mail, chat and notifications off. In Teams, share the whole screen.

**Browser tabs, left to right:** 1 the app, 2 Odoo, 3 NiFi, 4 Ozone Recon, 5 the PRISM portal.

**The roles**

| Role (the **User** box) | Who this is | Used in |
|---|---|---|
| **Platform admin** | You sign in as this (username **admin**). It can do what every role can do. It cannot approve a quotation it submitted itself. | Part 1 |
| **Estimator** | Prepares take-offs, selections, schedules and quotations; runs the partner desk | Parts 2 to 7 |
| **GM Sales** | Approves quotations of AED 100,000 to 499,999, and approves partner replies | Parts 2 and 7 |
| Finance user 1, Sales user 1 | Users of the ERP assistant | Part 8 |

---

# PART 1 Landing page, sign in, Overview: the journey and PRISM (5 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** One application for the whole journey, from the partner's request to the ERP, on one data platform, PRISM.

### 1.1 Opening and the landing page (1½ min) [20 min: 1]

| Where to click | What you say |
|---|---|
| The browser shows the landing page. | "Good morning, and thank you for your time. I am Vasanth, from Intertec, with my colleague Bhandhavya. Today we follow one piece of work through Beta's Design-to-Quote application: from the moment a request comes in, to the approved quotation in the ERP. And at every step we show how the data platform, PRISM, supports it." |
| Point at the four figures under the buttons: **768.1 h**, **AED 59.5M**, **28%**, **10**. | "These four figures are already PRISM at work. They are read live from PRISM's gold layer: 768 engineering hours saved by AI so far, 59.5 million dirhams quoted, a 28% win rate, and partners in 10 countries." |
| Scroll down a little. Point at the six boxes. Scroll back up. | "And these are the six steps of the journey." |

### 1.2 Sign in (½ min) [20 min: ½]

| Where to click | What you say |
|---|---|
| Click **Sign in to the platform →**. Type **admin** in **Username**, the password in **Password**. Click **Sign in →**. | "I sign in as the platform admin. In the full rollout this is your company sign-in." |
| Point at the **User** box at the top right. | "We will switch roles during the demo: the estimator who prepares the work, and GM Sales who approves it. The server checks the role on every action." |

### 1.3 The Overview: the journey and PRISM under it (3 min) [20 min: ½]

| Where to click | What you say |
|---|---|
| Point at the title **Engineering intelligence. Smarter decisions.** and the six boxes. | "This is the Overview. Six work areas, one application." |
| Scroll down to **How the platform works**. Move the mouse slowly from **1 Upload drawings** to **6 ERP assist**. | "This is the journey. Drawings are uploaded and counted. HVAC products are selected. The counts become quantities per floor. The quantities are priced into a quotation. Partner requests start the work. And the ERP assistant answers questions about all of it. What comes out of one step goes into the next one." |
| Point at the box **PRISM data platform** under the steps. Read the line **NiFi → Ozone → Spark → Iceberg → Trino**. | "And under every step is PRISM. NiFi brings Beta's files in. Ozone keeps them exactly as they came: that is bronze. Spark cleans them into tables: silver. Trino serves them, with ready KPI views on top: gold. Every step of the journey uses this same data, so everybody works from one version of the truth." |
| Scroll to **Recent quotations**. Point at **Q-BI-0001**, **Pending approval**, **AED 348,423.53**. | "At the end of the journey there is a quotation. Here is one for the tower SP-01, waiting for approval. We will see how it got here, and then approve it." |
| Point at the **bell** with the red **2**. | "And the bell: two things are waiting for a decision. They come up in the journey." |

**HANDOVER, VASANTH SAYS:** "Every job starts with a request. Bhandhavya will show you how a request comes in, and where it goes next." *(Give the mouse to Bhandhavya.)*

---

# PART 2 Partner requests: the work arrives (6 min)

**WHO:** Bhandhavya

**WHAT BETA SHOULD REMEMBER:** Every request is checked at once. If something is missing, the partner gets one clear reply. If it is complete, it is sent to the right step and the right person.

**DATA IN:** a request from a partner, with its scope and its fields. **DATA OUT:** a reply to the partner, or a route to the next step (Drawing take-off, HVAC selection or Costing).

**HOW PRISM HELPS:** Beta's request history (330 requests, the partners, the missing fields) is in PRISM silver. The app uses it to know which fields each scope needs and who usually handles each scope. PRISM's gold view turns the history into the KPIs on dashboard **D4**.

### 2.1 An incomplete request: find what is missing (3 min) [20 min: 2]

| Where to click | What you say |
|---|---|
| Top right: in the **User** box pick **Estimator**. Menu: under **Partner requests**, click **Request triage**. | "Thank you, Vasanth. This is the partner desk. 330 requests from Beta's history." |
| Click **PRQ00282** in the list. | "A request for HVAC air outlets from a partner in Kenya. The app checks it against the fields this scope needs." |
| Point at the three **Missing** fields. | "Three things are missing: the airflow per outlet, the noise limit, and the consultant's name. 70% complete. Without the airflow, nobody can select an outlet: the next step would be stuck." |
| Scroll down to **Draft reply**. | "So the app writes the reply for us. It asks for exactly those three things, nothing else. A person must approve it before it goes out." |
| Top right: in the **User** box pick **GM Sales**. Click the **bell**. Point at **Reply to PRQ00282 is waiting for your review**. Click it. | "GM Sales sees it in the bell. One click, and the reply is open." |
| Click **Approve and send (simulated)**. | "Approved, with name, role and time." |
| *(Optional)* Type a reason in the box under the button, for example *Ask for the drawings too*, and click **Decline**. | "If the reviewer does not agree, they decline and say why." |
| Top right: pick **Estimator**. Click the **bell**. Point at **Reply to PRQ00282 was approved by GM Sales**. | "And the partner desk is told at once who reviewed it and what they decided." |

### 2.2 A complete request: send it to the next step (2 min) [20 min: 1]

| Where to click | What you say |
|---|---|
| In the list, click **PRQ00003** (third row: Partner BHR-01, Lighting control, 0 missing). | "Now a complete one: lighting control, from a partner in Bahrain. All 9 required fields are there: 100%. Nothing to ask." |
| Scroll down to **Routing**. Point at **Route to Drawing take-off, owner Sales Rep 06**. | "So where does it go? The app proposes the next step: lighting control starts with the drawing take-off, then the floor schedule, then costing. And the owner is Sales Rep 06, because in Beta's history that is the person who handles this scope most often: 19 of 58 requests." |
| Click **Route request**. | "Routed. The work moves to the next step, with my name and the time in the audit trail." |
| *(Say, do not click)* | "An HVAC request goes to HVAC selection instead. A fans request goes straight to costing. The rule comes from the scope." |

### 2.3 The figures (1 min) [20 min: 0]

| Where to click | What you say |
|---|---|
| Menu: under **Partner requests**, click **Request metrics**. | "And the figures behind the desk: how many requests arrive incomplete, how fast we reply, and the days to quotation. The same history in PRISM gives dashboard D4: almost half of all requests, 48%, arrive incomplete. That is why this check matters." |

**GOOD TO KNOW:** No email leaves the laptop. Say "In the full rollout the reply goes out by email from the shared mailbox." The **Route request** button shows only on complete requests.

**NEXT, SAY:** "PRQ00003 went to the drawing take-off. So let us go there."

---

# PART 3 Drawing take-off: counts per floor (4 min)

**WHO:** Bhandhavya

**WHAT BETA SHOULD REMEMBER:** Upload a drawing, and the counts per symbol and per floor come back in seconds, checked by a person.

**DATA IN:** the electrical drawings (DXF) of a building. **DATA OUT:** counts per symbol, per floor and per building. They are exactly the numbers the floor schedule needs in the next step.

**HOW PRISM HELPS:** Beta's drawings, detected devices and spaces are in PRISM silver. The gold view `design_accuracy` measures how good the AI's counts are against the engineers' counts, on dashboard **D2**.

| Where to click | What you say |
|---|---|
| Menu: under **Drawing take-off**, click **Drawing upload and take-off**. | "The engineer uploads the electrical drawings here." |
| Click **Choose files**. Open `Beta_Presentation_Pack`, then `01_UC1A_drawings`. Select both files (click one, hold Ctrl, click the other). Click **Open**, then upload. (Short way: click **Load drawings SH-EL-LT-L07 + B01**.) | "Two drawings, one per level." |
| Wait until both show **Counted**. | "Counted. The app read the legend on each drawing itself: 13 symbols on one, 11 on the other." |
| Scroll down to the counts per level. | "Here is what goes to the next step: each symbol, counted per floor, with a building total. For example 88 downlights and 22 high-bay detectors." |
| Point at **Per level detail**. | "We checked every count against the answer key of these drawings: 25 of 25 rows match." |
| Click **Download Excel report**. | "The same counts go to Excel." |
| *(Say)* | "In the next step, these counts per floor become the floor schedule: one row per floor group, one column per detector type. Vasanth will show that schedule." |

**GOOD TO KNOW:** The two drawings are of another building, not SP-01. Do not call them SP-01 drawings. DWG needs a conversion step: "DWG conversion comes with the full rollout".

**IF THEY ASK:** *Do these counts go straight into the schedule today?* "The format is the same. Today the tower's schedule comes from Beta's schedule file, because these two drawings are of another building. Linking the take-off directly, with a person confirming each mapping, is in the full rollout."

**NEXT, SAY:** "Lighting is one half of a building. The other half is HVAC: an HVAC request goes here."

---

# PART 4 HVAC selection: products per line (5 min)

**WHO:** Bhandhavya

**WHAT BETA SHOULD REMEMBER:** The app picks the smallest size that passes every limit, from Beta's own performance tables, and its result goes straight on to costing.

**DATA IN:** the consultant's schedule: outlet type, airflow, noise limit, per line. **DATA OUT:** a Beta model and size for every line. In Part 6 Vasanth prices this same selection.

**HOW PRISM HELPS:** Beta's performance tables and the model map are in PRISM silver. The gold view `selection_compliance` shows how many selections stay within the velocity and pressure limits: **96.5%** on dashboard **D2**.

### 4.1 One selection (1½ min) [20 min: 1]

| Where to click | What you say |
|---|---|
| Menu: under **HVAC selection**, click **Single selection**. | "First one line, the way a consultant asks for it." |
| Click **Grilles and registers**. Choose model **SAR**. Type airflow **200** and NC **30**. Click **Select**. | "A supply grille, 200 litres per second, noise limit NC 30." |
| Point at **300x200** and the word **Interpolated**. | "Size 300 by 200, and it says how it got there: interpolated between two tested points in Beta's tables. Every value says Tested, Interpolated, Extrapolated or Estimated." |

### 4.2 A whole schedule, ready for costing (3½ min) [20 min: 1]

| Where to click | What you say |
|---|---|
| Menu: under **HVAC selection**, click **Schedule selection (Excel)**. | "In real life it is a schedule with hundreds of lines." |
| Under **One level of specimen 3**, pick **5th (257)**. Click **Run level**. | "A real schedule from Beta: the 5th floor, 257 lines." |
| Point at the result and the time. | "About one second. Where Beta's tables exist, the app agrees with Beta's own answer: 131 of 131." |
| Point at the flagged lines. | "Lines over the limits are flagged. Lines whose model has no table in the dataset are marked for the engineer." |
| Click **Choose file**. Open `Beta_Presentation_Pack`, pick `02_UC1B_HVAC_schedule_level_5th.xlsx`, click **Open**. | "The way it comes from a consultant: Excel. 257 lines, selected in about a second." |
| Click **Choose file** again. Pick `03_UC1B_HVAC_schedule_level_5th.pdf`. | "Or a PDF: the app reads the table and runs the same selection." |
| *(Say)* | "This selection is now saved. It is not the end: Vasanth will pick it up in costing and price it. That is the data moving on." |

**GOOD TO KNOW:** Use level **5th**. If they ask about the full schedule: 46.9% match Beta's model and size today, because four models (SLD45, RLD45, SADB, RAD) have no performance table in the dataset. Say: "With those four tables from Beta, this number goes up."

**HANDOVER, BHANDHAVYA SAYS:** "We have counts per floor and a selected HVAC schedule. Vasanth will turn them into quantities and a price." *(Give the mouse to Vasanth.)*

---

# PART 5 Floor schedules: quantities per floor (4 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** Counts become quantities per floor group with 5% spare, and every difference with the costing is shown, not hidden.

**DATA IN:** counts per floor and per detector type. **DATA OUT:** quantities with spare, per item code. They go into costing in the next step.

**HOW PRISM HELPS:** Beta's floor schedule for the tower SP-01 is in PRISM silver (`dsg_floor_schedule`). Every row on this screen shows the line of Beta's file it came from.

| Where to click | What you say |
|---|---|
| Menu: under **Floor schedules**, click **SCH floor schedule**. | "Thank you, Bhandhavya. This is the SCH for the tower SP-01: one row per floor group, one column per detector type. The **Source** column shows the exact line of Beta's file behind each row." |
| Point at **TOTAL**, **SPARE** and **TOTAL WITH SPARE** at the bottom. | "Each column gets 5% spare, rounded up. Presence and stair detectors: 438, and 462 with the spare." |
| Point at the light sensor column: **TOTAL WITH SPARE 2**. | "And one light sensor plus spare: 2. Remember this 2. We will see it again in costing." |
| Scroll down to **Reconciliation with the priced quantities**. | "Now the check in the other direction: the schedule against what costing prices. Costing prices 513 presence detectors. The schedule has 462. A difference of 51, flagged. High-bay detectors: 159 priced, none scheduled. Also flagged." |
| Point at the **BASEMENT** and **PODIUM** rows. | "The 51 and the 159 match the basement and podium rows. That is a question for Beta. The app shows it; a person decides." |

**IF THEY ASK:** *Can you change how floors are grouped?* "Yes: **Floor schedules > Floor-grouping rules**. Every change is saved as a new version with name and time." (Only if there is time: set **ROOF** to **excluded**, click **Save rules**, the total becomes 456; then set it back to **roof** and save.)

**NEXT, SAY:** "The quantities go into costing."

---

# PART 6 Costing: from quantities to a price (5 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** The quantities from the schedule and the selection from HVAC are priced with Beta's rules. The total is 348,423.53, the same as Beta's costing sheet.

**DATA IN:** quantities from the floor schedule, the HVAC selection from Part 4, and the item master with its rates. **DATA OUT:** a priced quotation, ready for approval.

**HOW PRISM HELPS:** the item master, the quotations and the customers are in PRISM silver. Gold turns all of Beta's quotations into the KPIs on **D1** (AED 59.5M quoted, 28% win rate) and **D3** (AED 4.1M open pipeline).

### 6.1 Lighting: the floor schedule priced (3 min) [20 min: 2]

| Where to click | What you say |
|---|---|
| Menu: under **Costing and quotes**, click **Costing and quotation**. | "This is costing for the tower SP-01." |
| Point at the column **Quantity source**. Point at the **LC-BRT-TMP** row: **SCH light_sensor column with spare**. | "Look at where each quantity comes from. The light sensor: quantity 2, taken from the floor schedule with its spare. That is the 2 we just saw. The data moved from one step to the next." |
| Point at the **LC-PD360-8M** and **LC-HB360-10M** rows: 513 and 159. | "And the detectors: 513 and 159, the quantities from Beta's costing sheet. The same numbers the floor schedule flagged a minute ago." |
| Point at the discount and customs columns. | "Beta's rules: 50% supplier discount on imported items, but not on frames; 5% customs on imported items." |
| Point at **Total selling value 348,423.53**. | "At 15% margin, plus the 40,000 terms-and-conditions allowance: 348,423 dirhams and 53 fils. That is Beta's figure." |
| Drag the margin slider to **10%**, then back to **15%**. | "Change the margin and everything follows: 331,288.89 at 10%. Back to 15." |

### 6.2 HVAC: Bhandhavya's selection priced (2 min) [20 min: 0]

| Where to click | What you say |
|---|---|
| Scroll to the bottom, to **HVAC outlet pricing from a HVAC selection schedule**. In **Pick a schedule...**, choose **Specimen 3: Beta's completed selections, level 5th (257 lines)**. | "Now the HVAC side. This is the 5th-floor selection Bhandhavya ran a few minutes ago. I pick it here." |
| Point at the list of items and quantities. | "Every selected model and size is matched to an item in the item list, and the quantities are added up. 79 of the 257 lines are priced, and costing has a price for them." |
| Point at **Why lines are not priced**. | "And the app tells us why the other lines are not priced: two models are sold per metre, and the conversion from pieces to metres is not defined yet. It never guesses: it lists them." |

**GOOD TO KNOW:** The outlet prices in the dataset are not Beta's price list. Do not read the HVAC amount aloud; talk about the matching. If asked: "With Beta's outlet price list and the per-metre rule, these lines are priced too."

**NEXT, SAY:** "The quotation is ready. Now: who must approve it?"

---

# PART 7 Approval and the ERP (5 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** The right person approves, from a notification, and the approved quotation goes into the ERP by itself, once.

**DATA IN:** the quotation, its value and its margin. **DATA OUT:** a decision with name and time, and a sales quotation in the ERP.

**HOW PRISM HELPS:** Beta's approval matrix and customer list are part of the data PRISM brought in. Approved quotations become sales data, and sales data is what the ERP assistant and dashboards read from PRISM.

| Where to click | What you say |
|---|---|
| Menu: under **Costing and quotes**, click **Approval and export**. **Q-BI-0001** is selected. | "The quotation was submitted by the estimator. The app reads Beta's approval matrix: 348,000 is in the band 100,000 to 499,999, rule AP-02, so it goes to GM Sales." |
| Point at **All fired rules**. | "Every rule that matched is listed, so nobody has to guess why." |
| Top right: in the **User** box pick **GM Sales**. Click the **bell**. Point at **Q-BI-0001 v1 is waiting for your approval**, **From Estimator**. | "GM Sales does not look for work. The bell says: a quotation from the estimator is waiting, with the amount and the rule." |
| Click that line. | "One click, and I am on it." |
| Click **Approve**. | "Approved, with my name and the time." |
| Point at **ERP posting**: **Posted, ERP ref S00001**. | "And now the data leaves the application: it is in the ERP, Odoo, as sales quotation S00001. It is posted once only; approving again never makes a second order." |
| Switch to the **Odoo** tab. Click **Sales**, then **S00001**. | "Here it is in Odoo: customer Zarqa Vale, reference Q-BI-0001 v1, nine lines, AED 348,423.53. The same total, nobody typed it again." |
| Switch back to the app. In the **User** box pick **Estimator**. Click the **bell**. Point at **Q-BI-0001 v1 was approved by GM Sales**. | "And the estimator who sent it gets the answer at once." |
| Click **Customer PDF**. | "The customer PDF shows no cost, no margin and no approval detail: only what the customer should see." |

**GOOD TO KNOW:** Only the customer view goes to Odoo. The Odoo login is in `.env`; never show it. A rejection always needs a reason (type it in the comment box, then **Reject**).

**IF THEY ASK:** *Is this Beta's Odoo?* "This is an Odoo 18 on this laptop. Pointing it at Beta's ERP is a change of settings."

**NEXT, SAY:** "The data is now in the ERP. How do people ask questions about it? With the assistant."

---

# PART 8 ERP assistant: ask PRISM in plain English (3 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** Ask in plain English from any page; the answer comes from PRISM, with a source for every figure; the role rules always apply.

**DATA IN:** a question. **DATA OUT:** an answer with its sources.

**HOW PRISM HELPS:** this is PRISM working live. The assistant finds the right silver table, runs a read-only query on Trino, and checks every figure before it answers.

| Where to click | What you say |
|---|---|
| Click the round blue **chat button** at the bottom right. | "From any page, one click." |
| In **Ask as**, pick **Finance user 1 (Finance)**. Click **Which invoices are more than 90 days overdue, and what is the total?** | "A finance user asks. It takes about 15 seconds." *(While it works: "It is reading the invoice table in PRISM right now, read-only.")* |
| Point at the answer: two invoices, **AED 88,650.12**. Click the source chip **S1**. | "Two invoices, 88,650 dirhams and 12 fils. And here is the source: the query and the rows behind it, from PRISM." |
| In **Ask as**, pick **Sales user 1**. Type *What margin did we make on our quotations?* Click **Ask**. | "A sales user asks for the margin: refused. Sales may not see margin. The server makes this rule, before any data is read." |
| Click **✕**. | "Remember 88,650. You will see it twice more." |

**GOOD TO KNOW:** The chat uses Claude on Amazon Bedrock: the laptop needs internet for this part. If it takes more than 30 seconds, close it and use **ERP assistant > Approved question bank**: user **U015 Finance user 1**, question **QB07**, **Ask**.

**NEXT, SAY:** "The assistant answers one question. The dashboards show the whole picture."

---

# PART 9 Insights: the dashboards D1 to D6 (3 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** Six dashboards, one per audience, read live from PRISM gold, on the same data as every step we just saw.

| Where to click | What you say |
|---|---|
| Menu: click **Insights** (under **Overview**). **D1** is open. Point at **768.1 h**, **329**, **AED 59.5M**, **AED 17M**, **28%**. | "Insights: six dashboards read live from PRISM's gold views. D1 is for management: hours saved by AI, AI runs, value quoted, value won, win rate. The same figures as the landing page." |
| Click **D2**. Point at **Selections within limits 96.5%**. | "D2 is for the design team: the quality of the take-off and the HVAC selection. 96.5% of selections are within the limits." |
| Click **D3 Sales pipeline**. Point at **AED 4.1M** and **27**. | "D3 is sales: 4.1 million open, across 27 quotations. This is where approved quotations show up." |
| Click **D4 Partner requests**. Point at **330**, **10** countries, **48%** incomplete on arrival. | "D4: the partner desk Bhandhavya showed. 330 requests, 10 countries, 48% arrive incomplete." |
| Click **D5**. Point at **Over 90 days AED 88.7K**. | "D5 is finance: over 90 days, 88,650 dirhams. The same figure the assistant gave. One source, the same answer." |
| Click **D6 Platform health**. Point at **8** jobs, **208** runs, **97.5%**. | "And D6 watches PRISM itself: 8 ingest and processing jobs, 208 runs, 97.5% successful." |
| On any chart, move the mouse over a point, then click **Table**, then **Chart**. | "Every chart shows its figures on hover, and every chart can be read as a table." |

**NEXT, SAY:** "Now let me open PRISM itself and show you where this data lives."

---

# PART 10 The PRISM portal: where the data lives (4 min)

**WHO:** Vasanth

**WHAT BETA SHOULD REMEMBER:** You can follow every figure back: from the dashboard, to the gold view, to the clean table, to the file as it arrived.

### 10.1 NiFi and Ozone: how the data comes in (1 min) [20 min: 0]

| Where to click | What you say |
|---|---|
| Switch to the **NiFi** tab. Double-click the box **Beta bronze ingest**. | "This is where the journey of the data starts. NiFi picks up Beta's files and delivers them into storage. Anything it cannot deliver waits in the failure queue: nothing is lost." |
| Switch to the **Ozone Recon** tab. Click **Namespace Usage**, then `s3v`, `warehouse`, `bronze`. | "And this is where they land: Ozone. One folder per table, the files exactly as they came. That is bronze." |

### 10.2 Lakehouse: bronze, silver, gold (1½ min) [20 min: 1]

| Where to click | What you say |
|---|---|
| Switch to the **PRISM portal** tab. Menu on the left: click **Connect**. Point at **45** source files and the **Data** column. | "This is the PRISM portal. Connect lists every Beta source file NiFi brought in: 45 files from 8 source systems, with where each landed in Ozone, its rows and when it arrived. The manifest marks each one: Beta's real data or simulated." |
| Menu: click **Lakehouse**. Point at **45** bronze, **32** silver, **10** gold. | "Beta's lakehouse, read live: 45 bronze tables, 32 silver, 10 gold views." |
| Click the tab **Silver**. Click **iceberg.beta_silver.erp_invoice**. Point at **Snapshots**. | "Silver: the clean tables. This is the invoice table the assistant read a few minutes ago. Each load is a snapshot, so we can see the table as it was at any load." |
| Click the tab **Gold**. | "Gold: the KPI views. Every dashboard you saw reads one of these." |

### 10.3 Studio and SQL: one source of truth (1½ min) [20 min: 0]

| Where to click | What you say |
|---|---|
| Menu: click **Studio**. Click **D3 Sales pipeline**. | "Studio: the same six dashboards, inside the platform. The same 4.1 million." |
| Menu: click **SQL workbench**. Paste the query below. Click **Run on Trino**. | "And anyone with access can ask the data directly. The 90+ days bucket: 88,650 dirhams. The third time we see it: in the assistant, in the dashboard, and here. One source of truth." |

Query to paste:

```
SELECT bucket, count(*) AS rows_in_bucket, sum(open_amount_aed) AS open_aed
FROM iceberg.beta_gold.ar_ageing GROUP BY bucket ORDER BY bucket
```

**GOOD TO KNOW**
- In the PRISM portal, show only **Connect**, **Lakehouse**, **Studio** and **SQL workbench**: they read Beta's data. The other portal pages show the portal's built-in example company. Do not open them.
- The portal menu is long: move the mouse over it and scroll with the wheel.
- Do not point at the small coloured health dots next to **Runs on**.
- If a tab is slow, skip it: **Insights** in the app already showed the dashboards.

**IF THEY ASK**

- *Why bronze, silver and gold?* "Bronze keeps the source as it came, so we can always go back. Silver is clean. Gold is what people report on."
- *How does new data get in?* "A file dropped in NiFi's inbox is in bronze within seconds; Spark and the gold views then refresh it."
- *Does the application write back into PRISM?* "Today the application reads PRISM. Sending approved quotations and replies back into PRISM is part of the full rollout."

---

# PART 11 Close (1 min)

**WHO:** Vasanth

| Where to click | What you say |
|---|---|
| Switch to the app. Menu: click **Overview**. Scroll to **How the platform works**. Stop clicking. Look at the people. | "Let me sum up the journey. A partner request came in; the app found what was missing and routed the complete one. The drawings were counted per floor. The HVAC schedule was selected from Beta's tables. The counts became quantities with spare, and every gap was flagged. Costing priced them, the same 348,423.53 as Beta's sheet. GM Sales approved it from a notification, and it went into the ERP by itself. And under all of it, PRISM: one governed copy of Beta's data, read live by the assistant and by six dashboards." |
| Be open. | "Next comes the full rollout: DWG conversion and scanned PDFs, the take-off flowing straight into the schedule, Beta's own ERP, results written back to PRISM, and sign-in with your company account." |
| Stop talking, and wait. | "Which part would you like to see again, or try yourself?" |

**IF THEY ASK:** *What do you need from us?* "Three things: Beta's performance tables for the four missing models, an answer on the basement and podium quantities, and the drawings of one real project."

---

## Files to upload

All in `C:\Users\Admin\Downloads\Beta_Presentation_Pack`.

| File | Where in the app | Part | What you should see |
|---|---|---|---|
| `01_UC1A_drawings\SH-EL-LT-L07.dxf` and `SH-EL-LT-B01.dxf` (both together) | **Drawing take-off > Drawing upload and take-off**, **Choose files** | 3 | Both **Counted**; legends 13 and 11 symbols; 25 of 25 rows match |
| `02_UC1B_HVAC_schedule_level_5th.xlsx` | **HVAC selection > Schedule selection (Excel)**, **Choose file** | 4.2 | 257 lines selected |
| `03_UC1B_HVAC_schedule_level_5th.pdf` | Same page, **Choose file** | 4.2 | 257 lines again |

## How the data moves: the links you show

| From | To | What moves | Where you point |
|---|---|---|---|
| Partner requests | Drawing take-off, HVAC selection or Costing | The request, by its scope; owner from Beta's history | Part 2.2: **Routing**, **Route request** (PRQ00003 → Drawing take-off, Sales Rep 06) |
| Drawing take-off | Floor schedules | Counts per symbol and per floor | Part 3: counts per level (direct link in the full rollout) |
| HVAC selection | Costing | Selected models and sizes | Part 6.2: **HVAC outlet pricing**, level 5th, 79 of 257 lines priced |
| Floor schedules | Costing | Quantities with 5% spare | Part 6.1: **LC-BRT-TMP**, quantity 2 from the SCH light sensor column |
| Costing | Floor schedules | Priced quantities, for the check | Part 5: reconciliation, 462 vs 513 and 0 vs 159 |
| Costing | Approval | Value and margin, matched to the matrix | Part 7: AP-02, GM Sales |
| Approval | ERP (Odoo) | The customer view of the approved quotation | Part 7: S00001, AED 348,423.53 |
| PRISM silver | ERP assistant | Invoices, stock, sales | Part 8: AED 88,650.12 with source |
| PRISM gold | Insights and landing page | KPI views | Parts 1 and 9 |

## Numbers to know

*Print this page and keep it next to the keyboard.*

| | |
|---|---|
| Landing page | 768.1 h saved; AED 59.5M quoted; 28% win rate; 10 countries |
| PRISM | 45 bronze, 32 silver, 10 gold |
| PRQ00282 | HVAC air outlets, Kenya; 3 missing (airflow per outlet, noise limit, consultant name); 70% |
| PRQ00003 | Lighting control, Bahrain; 9 of 9 fields, 100%; route to Drawing take-off, owner Sales Rep 06 (19 of 58) |
| Partner requests | 330 requests; 48% incomplete on arrival (D4) |
| Drawing take-off | 25 of 25 rows match; legends 13 and 11 symbols |
| HVAC single pick | SAR 200 l/s NC 30: 300x200 Interpolated |
| HVAC level 5th | 257 lines; 131 of 131 checked lines agree with Beta; in costing 79 of 257 lines priced |
| SCH | Presence and stair 438, 462 with spare, against 513 priced: gap 51. High-bay 0 against 159. Light sensor 2 with spare |
| Quotation Q-BI-0001 | AED 348,423.53 at 15% margin; AED 331,288.89 at 10%; T&C AED 40,000 |
| Approval | AP-02, AED 100,000 to 499,999, GM Sales |
| Odoo | S00001, customer Zarqa Vale, AED 348,423.53 |
| ERP assistant | 90+ days overdue: 2 invoices, AED 88,650.12 |
| D1 | 768.1 h, 329 AI runs, AED 59.5M quoted, AED 17M won, 28% |
| D2 | 96.5% of selections within limits |
| D3 | AED 4.1M open, 27 quotations |
| D4 | 330 requests, 10 countries, 48% incomplete |
| D5 | AED 3.4M open receivables; 90+ days AED 88.7K (88,650.12) |
| D6 | 8 jobs, 208 runs, 97.5% success |

## If something goes wrong

| What happens | What you do | What you say |
|---|---|---|
| A page stays empty | Press F5. If the app stopped, start it again (see "Before you present"). | "One moment, I load this page again." |
| You see the landing page by mistake | **Sign in to the platform →**, **admin** and the password, **Sign in →**. | "Let me sign in again." |
| The bell shows no number | The data was not reset. Use the menu: **Partner requests > Request triage** or **Costing and quotes > Approval and export**. | (Keep going.) |
| **Route request** is not there | You are on an incomplete request. Click **PRQ00003**. | (Keep going.) |
| **Pick a schedule...** is empty in costing | The HVAC level was not run. Skip 6.2. | "I show the HVAC pricing in the follow-up." |
| The quotation is already approved | User **Platform admin**, **Admin > Data reset > Reset data**. | "Let me put the app back to the start." |
| You are the wrong user | **User** box at the top right: pick the right role. | "Let me change my role." |
| The chat takes long | After 30 seconds, close it and use **ERP assistant > Approved question bank**. | "Let me show you the approved questions." |
| A number is different from the script | Read the number on the screen. | (Read the number on the screen.) |
| NiFi, Ozone or the portal does not open | Skip Part 10. **Insights** already showed the data. | "I will show the platform consoles in a follow-up session." |
| You run out of time | Go to Part 7 (approval and Odoo), then close. | "Let me show you one last thing." |
