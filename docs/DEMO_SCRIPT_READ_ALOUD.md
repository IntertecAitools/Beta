# Read-aloud script: Beta Industrial, Design-to-Quote

**Just read the plain text aloud. The grey lines in brackets tell you what to click; do not read them.**

| | |
|---|---|
| **Who** | **Vasanth**: Parts 1, 5 to 10. **Bhandhavya**: Parts 2, 3 and 4. |
| **Time** | About 40 minutes. |
| **Open before you start** | Tab 1 the app (http://127.0.0.1:8000), tab 2 Odoo (http://127.0.0.1:8069, signed in, **Sales**), tab 3 NiFi (https://localhost:8443/nifi, signed in), tab 4 Ozone Recon (http://127.0.0.1:9888), tab 5 PRISM portal (http://127.0.0.1:8090, signed in). |
| **Ten minutes before** | Sign in to the app as **admin**. Click **Admin > Data reset > Reset data**. The bell shows a red **2**. Click **Insights** and click **D1** to **D6** once. Click **Sign out**. You are on the landing page. |

*Every sentence in this script describes something that is on the screen. Read the numbers on the screen if they are different.*

---

# PART 1 Welcome and the Overview

**VASANTH**

*(The landing page is on the screen.)*

Good morning everyone, and thank you for your time today.

My name is Vasanth, from Intertec, and with me is my colleague Bhandhavya. Today we will show you Beta Industrial's Design-to-Quote platform.

Instead of showing you the screens one by one, we will follow one piece of work through the whole platform. It starts when a partner sends a request. Then the drawings are counted, the HVAC products are selected, the quantities are built floor by floor, the quotation is priced and approved, and at the end it goes into the ERP. At every step we will show you what data comes in, what goes out to the next step, and how the data platform under it, PRISM, supports it.

*(Point at the four figures under the buttons.)*

Before I sign in, look at these four figures. They are not typed into the page. They are read live from PRISM: 768 engineering hours saved by AI, 59.5 million dirhams quoted, a 28 percent win rate, and partners in 10 countries. So PRISM is already working on the very first page.

*(Click **Sign in to the platform →**. Type **admin** and the password. Click **Sign in →**.)*

I sign in as the platform administrator. The platform knows each person's role, and the server checks the role on every action.

*(The Overview opens. Point at the six boxes.)*

This is the Overview. These six boxes are the six work areas of the platform: Drawing take-off, HVAC selection, Floor schedules, Costing and quotes, Partner requests, and the ERP assistant. One click opens each one.

*(Scroll down to **How the platform works**. Move the mouse from step 1 to step 6.)*

Here you see how the work flows: upload drawings, analyse and select, extract quantities, cost and quote, partner request, and ERP assist. What comes out of one step goes into the next one.

*(Point at the **PRISM data platform** box.)*

And under every step is PRISM. NiFi brings Beta's files in. Ozone stores them exactly as they arrived; we call that bronze. Spark cleans them into proper tables; that is silver. And Trino serves them, with ready-made KPI views on top; that is gold. Everybody works from the same data.

*(Scroll to **Recent quotations**. Point at **Q-BI-0001**.)*

And at the end of the journey there is a quotation. Here is one for the tower SP-01: 348,423 dirhams and 53 fils, waiting for approval. In the next minutes you will see how it got here, and then we will approve it together.

*(Point at the bell with the red 2.)*

One more thing: the bell at the top. It shows two items waiting for a decision. We will open them when we reach them.

Every job starts with a request, so I will now hand over to Bhandhavya, who will show you how a request comes in.

*(Give the mouse to Bhandhavya.)*

---

# PART 2 Partner requests: the work arrives

**BHANDHAVYA**

*(Top right, **User** box: pick **Estimator**. Menu: **Partner requests > Request triage**.)*

Thank you, Vasanth.

This is the partner desk. Here we see 330 partner requests from the dataset Beta gave us. Every request has a scope, for example HVAC air outlets or lighting control, and every scope needs certain information before we can work on it.

*(Click **PRQ00282**.)*

Let me open one request: PRQ00282. It is a request for HVAC air outlets from a partner in Kenya.

*(Point at the three **Missing** fields.)*

The platform checks the request against the fields this scope needs, and it finds three things missing: the airflow per outlet, the acoustic limit, and the consultant's name. The request is 70 percent complete. Without the airflow, nobody can select an outlet, so the next step would be stuck.

*(Scroll down to **Draft reply**.)*

So the platform writes the reply for us. It asks the partner for exactly these three things, and nothing more. But it does not send it by itself. A manager must review it first.

*(**User** box: pick **GM Sales**. Click the **bell**. Click **Reply to PRQ00282 is waiting for your review**.)*

Now I am GM Sales. The bell tells me there is a reply waiting for my review. One click, and the reply is open in front of me.

*(Click **Approve and send (simulated)**.)*

I approve it. The platform records my name, my role and the time.

*(**User** box: pick **Estimator**. Click the **bell**.)*

And now, back as the estimator, the bell tells me that the reply was approved by GM Sales. So the person who prepared it always knows who reviewed it and what they decided.

*(Click **PRQ00003** in the list.)*

Now let us look at a complete request: PRQ00003, for lighting control, from a partner in Bahrain. All nine required fields are present: 100 percent. Nothing to ask.

*(Scroll down to **Routing**.)*

So the question is: where does it go next? The platform proposes the next step. Lighting control starts with the drawing take-off, and the owner is Sales Rep 06, because in the request history this is the person who handled this scope most often: 19 of 58 requests.

*(Click **Route request**.)*

I route it. The work now moves to the next step, and the platform records who routed it and when.

*(Menu: **Partner requests > Request metrics**.)*

And here are the figures behind the desk: how many requests arrive incomplete, how fast the first reply goes out, and how many days it takes to quote.

The request we routed goes to the drawing take-off, so let us go there.

---

# PART 3 Drawing take-off: counts per floor

**BHANDHAVYA**

*(Menu: **Drawing take-off > Drawing upload and take-off**.)*

This is the drawing take-off. The engineer uploads the electrical drawings of a building here, one drawing per level.

*(Click **Choose files**. Open **Beta_Presentation_Pack > 01_UC1A_drawings**. Select both files. Click **Open** and upload. Short way: **Load drawings SH-EL-LT-L07 + B01**.)*

I upload two drawings from Beta's sample pack.

*(Wait for **Counted** on both.)*

Both are counted. The platform read the legend on each drawing by itself: 13 symbols on the first drawing and 11 on the second. Every drawing has its own legend, so the platform uses that legend to know what each symbol means.

*(Scroll down to the counts per level.)*

And here is the result: every symbol, counted per floor, with a total for the building. For example, 88 downlights and 22 high-bay detectors.

*(Point at **Per level detail**.)*

We checked every count against the answer key of these drawings: 25 of 25 rows match.

*(Point at the symbol selection.)*

The engineer chooses which symbols to count and can correct a count. Every change is written in the audit trail.

*(Click **Download Excel report**.)*

And the same counts come out as an Excel report, with quantities per floor and a building total.

These counts per floor are the kind of numbers the floor schedule needs. But a building has lighting and HVAC, so let me show you the HVAC side.

---

# PART 4 HVAC selection: products per line

**BHANDHAVYA**

*(Menu: **HVAC selection > Single selection**.)*

This is the HVAC selection. It uses Beta's own performance tables.

*(Click **Grilles and registers**. Model **SAR**. Airflow **200**, NC **30**. Click **Select**.)*

I enter what a consultant asks for: a supply grille, 200 litres per second, with a noise limit of NC 30.

*(Point at **300x200** and **Interpolated**.)*

The answer is size 300 by 200. And the platform tells us how it got there: interpolated, which means between two tested points in Beta's tables. Every value is marked as tested, interpolated, extrapolated or estimated, so the engineer always knows how solid the number is.

*(Point at the line under the result.)*

It also reminds the engineer to check the result in Beta's selection software before a customer submittal.

*(Menu: **HVAC selection > Schedule selection (Excel)**.)*

In real projects, engineers get a full schedule with hundreds of lines. So here we select a whole schedule at once.

*(Under **One level of specimen 3**, pick **5th (257)**. Click **Run level**.)*

This is a real schedule from Beta, the fifth floor, with 257 lines.

*(Point at the result.)*

It is done in about one second. And on every line where Beta's performance table exists, the platform gives the same answer as Beta's own engineers: 131 out of 131.

*(Point at the flagged lines.)*

Lines that go over the limits are flagged, and lines whose model has no performance table in the dataset are marked, so the engineer knows where to look.

*(Click **Choose file**. Pick **02_UC1B_HVAC_schedule_level_5th.xlsx**. Click **Open**.)*

Consultants send their schedules in Excel, so here is the same floor as an Excel file: 257 lines, selected again in about a second.

*(Click **Choose file**. Pick **03_UC1B_HVAC_schedule_level_5th.pdf**.)*

And sometimes they send a PDF. The platform reads the table from the PDF and runs the same selection.

This selection is now saved in the platform. It does not stop here: Vasanth will pick it up in costing.

So we now have counts per floor and a selected HVAC schedule. Vasanth will turn them into quantities and a price.

*(Give the mouse to Vasanth.)*

---

# PART 5 Floor schedules: quantities per floor

**VASANTH**

*(Menu: **Floor schedules > SCH floor schedule**.)*

Thank you, Bhandhavya.

This is the SCH floor schedule for the tower SP-01. Each row is a floor group, and each column is a detector type. On the right, the source column shows the exact line of Beta's file behind each row, so every number can be traced.

*(Point at **TOTAL**, **SPARE**, **TOTAL WITH SPARE**.)*

The platform adds 5 percent spare to each column and rounds up. For the presence and stair detectors that is 438, and 462 with the spare.

*(Point at the light sensor column: **TOTAL WITH SPARE 2**.)*

And for the light sensor: one, plus spare, gives 2. Please remember this number 2. We will see it again in a moment in costing.

*(Scroll down to **Reconciliation with the priced quantities**.)*

Now the platform checks the schedule against what costing prices. Costing prices 513 presence detectors, but the schedule has 462. That is a difference of 51, and the platform flags it. For the high-bay detectors, costing prices 159, and the schedule has none. That is flagged as well.

*(Point at the **BASEMENT** and **PODIUM** rows.)*

The 51 and the 159 match these basement and podium rows. That is a question for Beta. The platform does not hide a difference; it shows it, and a person decides.

The quantities now go into costing.

---

# PART 6 Costing: from quantities to a price

**VASANTH**

*(Menu: **Costing and quotes > Costing and quotation**.)*

This is the costing for the tower SP-01.

*(Point at the **Quantity source** column and the **LC-BRT-TMP** row.)*

Look at this column: it tells us where each quantity comes from. The light sensor has quantity 2, taken from the floor schedule with its spare. That is the same 2 we just saw. So the data moved from one step to the next, and nobody typed it again.

*(Point at **LC-PD360-8M** and **LC-HB360-10M**.)*

And the detectors: 513 and 159, the same quantities the schedule flagged a minute ago.

*(Point at the discount and customs columns.)*

Every line is priced with Beta's rules: a 50 percent supplier discount on imported items, but not on frames, and 5 percent customs on imported items.

*(Point at **Total selling value 348,423.53**.)*

At a 15 percent margin, plus the terms-and-conditions allowance of 40,000, the total is 348,423 dirhams and 53 fils. That is the same figure as Beta's costing sheet.

*(Drag the margin slider to **10%**, then back to **15%**.)*

If I change the margin, everything is recalculated at once: at 10 percent it is 331,288 dirhams and 89 fils. And back to 15.

*(Scroll to the bottom, **HVAC outlet pricing**. In **Pick a schedule...**, choose **Specimen 3: Beta's completed selections, level 5th (257 lines)**.)*

And now the HVAC side. This is the fifth-floor selection that Bhandhavya ran a few minutes ago. I pick it here.

*(Point at the items and quantities.)*

Every selected model and size is matched to an item in the item list, and the quantities are added up: 79 of the 257 lines are priced.

*(Point at **Why lines are not priced**.)*

And the platform tells us exactly why the other lines are not priced, for example because a model is sold per metre. It never guesses; it lists them.

The quotation is ready. Now, who must approve it?

---

# PART 7 Approval and the ERP

**VASANTH**

*(Menu: **Costing and quotes > Approval and export**. **Q-BI-0001** is selected.)*

The quotation has been submitted by the estimator. The platform reads Beta's approval matrix: 348,000 dirhams is in the band from 100,000 to 499,999, which is rule AP-02. So it goes to GM Sales.

*(Point at **All fired rules**.)*

And it lists every rule that matched, so nobody has to guess why it went to this person.

*(**User** box: pick **GM Sales**. Click the **bell**.)*

Now I am GM Sales. I do not have to search for work. The bell tells me: a quotation from the estimator is waiting for my approval, with the amount and the rule.

*(Click **Q-BI-0001 v1 is waiting for your approval**.)*

One click, and I am on the quotation.

*(Click **Approve**.)*

I approve it. My name and the time are recorded.

*(Point at **ERP posting: Posted, ERP ref S00001**.)*

And at the moment of approval, the quotation goes into the ERP by itself, as sales quotation S00001. It is posted only once: approving again can never create a second order.

*(Switch to the **Odoo** tab. Click **Sales**, then **S00001**.)*

Here it is in the ERP, Odoo: customer Zarqa Vale, reference Q-BI-0001 version 1, nine lines, and a total of 348,423 dirhams and 53 fils. The same total, and nobody typed it again.

*(Back to the app tab. **User** box: pick **Estimator**. Click the **bell**.)*

And the estimator who sent it is told at once: the quotation was approved by GM Sales.

*(Click **Customer PDF**.)*

The customer PDF is ready too. It shows no cost, no margin and no approval details: only what the customer should see.

The data is now in the ERP. So how do people ask questions about it? With the ERP assistant.

---

# PART 8 ERP assistant

**VASANTH**

*(Click the round blue **chat button** at the bottom right.)*

From any page, one click opens the ERP assistant.

*(In **Ask as**, pick **Finance user 1 (Finance)**. Click **Which invoices are more than 90 days overdue, and what is the total?**)*

I ask as a finance user, in plain English: which invoices are more than 90 days overdue, and what is the total? It takes a few seconds, because it is reading the invoice table in PRISM right now, read-only.

*(Point at the answer. Click the source chip **S1**.)*

Two invoices, 88,650 dirhams and 12 fils. And here is the source: the query and the rows behind the answer. Every figure can be checked.

*(In **Ask as**, pick **Sales user 1**. Type: What margin did we make on our quotations? Click **Ask**.)*

Now a sales user asks for the margin. The answer is refused, because sales users may not see margin. This rule is applied by the server before any data is read.

*(Click **✕**.)*

Please remember the figure 88,650. You will see it again twice.

---

# PART 9 Insights: the dashboards

**VASANTH**

*(Menu: **Insights**.)*

This is Insights: six dashboards, one for each audience, read live from PRISM's gold views.

*(D1 is open. Point at the five figures.)*

D1 is for management: 768 hours saved by AI, 329 AI runs, 59.5 million dirhams quoted, 17 million won, and a 28 percent win rate.

*(Click **D2**.)*

D2 is for the design team: the quality of the take-off and of the HVAC selection. 96.5 percent of selections are within the limits.

*(Click **D3**.)*

D3 is sales: an open pipeline of 4.1 million dirhams across 27 quotations.

*(Click **D4**.)*

D4 is the partner desk Bhandhavya showed you: 330 requests from 10 countries, and 48 percent of them arrive incomplete. That is why the check at the start matters so much.

*(Click **D5**.)*

D5 is finance. Over 90 days: 88,650 dirhams. The same figure the assistant gave us, because it comes from the same source.

*(Click **D6**.)*

And D6 watches the platform itself: 8 jobs, 208 runs, and 97.5 percent of them successful.

*(On any chart, move the mouse over a point. Click **Table**, then **Chart**.)*

Every chart shows its figures when you move over it, and every chart can also be read as a table.

Now let me show you PRISM itself, where all this data lives.

---

# PART 10 PRISM: where the data lives, and close

**VASANTH**

*(Switch to the **NiFi** tab. Double-click **Beta bronze ingest**.)*

This is NiFi, where the data comes in. This flow picks up Beta's files and delivers them into storage. If something cannot be delivered, it waits in the failure queue, so nothing is lost.

*(Switch to **Ozone Recon**. Click **Namespace Usage**, then **s3v**, **warehouse**, **bronze**.)*

And this is Ozone, where the files land: one folder per table, exactly as they arrived. That is the bronze layer.

*(Switch to the **PRISM portal**. Click **Connect**.)*

This is the PRISM portal. Connect shows every source file Beta gave us, as NiFi brought it in: 45 files from 8 source systems. For each file you see where it landed in Ozone, how many rows it has, and when it arrived. And each file is marked from the dataset's own manifest: Beta's real data, such as the catalogue performance tables and the HVAC specimens, or simulated data, such as the ERP history and the partner portal. So we always know what is real.

*(Menu: **Lakehouse**.)*

And here is Beta's lakehouse, read live: 45 tables in bronze, 32 clean tables in silver, and 10 KPI views in gold.

*(Click **Silver**, then **iceberg.beta_silver.erp_invoice**.)*

This is the invoice table the assistant read a few minutes ago. Every load is kept as a snapshot, so we can see the table as it was at any point.

*(Click **Gold**.)*

And these are the gold views that every dashboard reads.

*(Menu: **Studio**. Click **D3 Sales pipeline**.)*

Studio shows the same six dashboards inside the platform: the same 4.1 million in the pipeline.

*(Menu: **SQL workbench**. Paste the query from the end of this script. Click **Run on Trino**.)*

And anyone with access can ask the data directly. The 90-plus days bucket: 88,650 dirhams. That is the third time we see this number: in the assistant, in the dashboard, and here. One source of truth.

*(Switch to the app. Click **Overview**. Stop clicking and look at the people.)*

Let me sum up what you saw today.

A partner request came in, and the platform found exactly what was missing and routed the complete one. The drawings were counted per floor, using each drawing's own legend. The HVAC schedule was selected from Beta's own tables. The schedule added the spare and flagged every difference with costing. Costing priced it with Beta's rules, to the same 348,423 dirhams and 53 fils as Beta's sheet. GM Sales approved it from a notification, and it went into the ERP by itself. And under all of it, PRISM keeps one governed copy of the data, read live by the assistant and by six dashboards.

Thank you. Which part would you like to see again, or try yourself?

---

## Query to paste in Part 10

```
SELECT bucket, count(*) AS rows_in_bucket, sum(open_amount_aed) AS open_aed
FROM iceberg.beta_gold.ar_ageing GROUP BY bucket ORDER BY bucket
```

## If something is different on the screen

| What happens | What you do |
|---|---|
| The bell shows no number | Use the menu instead: **Partner requests > Request triage**, or **Costing and quotes > Approval and export**. |
| The quotation is already approved | **User** box: **Platform admin**. **Admin > Data reset > Reset data**. |
| A page is empty | Press F5. |
| You see the landing page | **Sign in to the platform →**, admin and the password. |
| The chat takes more than 30 seconds | Close it, then **ERP assistant > Approved question bank**: user **U015 Finance user 1**, question **QB07**, **Ask**. |
| **Pick a schedule...** is empty in costing | Skip the HVAC pricing part. |
| A number is different | Read the number on the screen. |
