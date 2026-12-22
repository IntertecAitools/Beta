"""Data dictionary, Trino/Iceberg DDL and gold-layer KPI views for the Beta demo dataset."""
import pandas as pd, os, re
D = "/home/claude/work/prism_demo/data"
OUT = "/home/claude/work/prism_demo/out"
os.makedirs(OUT, exist_ok=True)

G = {  # generic column descriptions
    "is_synthetic": "True when the row is generated demo data, false when it comes from Beta's files",
    "is_sample_pack": "True for drawings or projects from Beta's own sample packs",
    "scenario": "baseline = manual history; pov_simulated = simulated proof-of-value run; sample_pack_result = real result on Beta's sample",
    "project_id": "Project key (SP-* = Beta sample pack, PR* = fictional project)", "customer_id": "Customer key", "salesrep_id": "Sales rep key",
    "item_code": "Item key in the item master", "quote_id": "Quotation key", "so_id": "Sales order key", "drawing_id": "Drawing key", "space_id": "Space key",
    "proposal_id": "Layout proposal key", "partner_id": "Partner key", "request_id": "Partner request key", "user_id": "Assistant user key",
    "question_id": "Benchmark question key", "status": "Workflow status", "source": "Where the row came from", "project_ref": "Project key of the sample pack",
    "line_no": "Line number within its document", "qty": "Quantity", "country": "Country", "city": "City", "scope": "Product scope of the request or quotation",
    "description": "Item description", "model": "Beta model code(s) covered by the table", "nc": "Noise criteria value (<15 stored as 15)",
    "nc_text": "Noise criteria as printed (<15 kept as text)", "total_pressure_pa": "Total pressure in pascals", "neck_velocity_ms": "Neck velocity in m/s",
    "perf_id": "Performance row key", "role": "User role", "started_at": "Start timestamp", "duration_seconds": "Run time in seconds",
    "x_m": "X position in metres from the space origin", "y_m": "Y position in metres from the space origin", "rule_id": "Placement rule applied",
    "beta_model": "Beta model selected", "consultant_type": "Outlet type as written by the consultant", "specified_size": "Size as specified by the consultant",
    "airflow_lps": "Airflow in litres per second", "location": "Room or area", "level": "Building level (sheet name in the specimen)",
}
S = {  # table-specific descriptions
    "ref_perf_ceiling_diffuser": dict(source_page="Page in Beta's PDF", duty="Supply or return", size_mm="Neck size W x H in mm", neck_area_m2="Neck area An (m2)",
        effective_area_m2="Effective area Ak (m2)", airflow_lps="Airflow per diffuser (L/s)", throw_m_low="Throw (m) at the lowest terminal velocity",
        throw_m_mid="Throw (m) at the middle terminal velocity", throw_m_high="Throw (m) at the highest terminal velocity"),
    "ref_perf_linear_grille": dict(spacing_mm="Blade spacing (mm)", deflection_deg="Blade deflection (deg)", width_in="Width (inches, as catalogued)", width_mm="Width (mm)",
        neck_area_sqft_per_ft="Neck area An (sq ft per ft)", effective_area_sqft_per_ft="Effective area Ak (sq ft per ft)", cfm_per_ft="Airflow (CFM per ft, as catalogued)",
        airflow_lps_per_m="Airflow (L/s per metre)", neck_velocity_fpm="Neck velocity (fpm, as catalogued)", total_pressure_inwg="Total pressure (in. w.g., as catalogued)"),
    "erp_item_master": dict(item_id="Numeric item id", division="Manufacture, Trade or Supply", category="Catalogue category", family="Product family",
        brand="Brand", model_code="Model code", size="Size or neck", uom="Unit of measure", origin="Local, Imported or Local purchase",
        supplier_list_price_aed="Supplier list price (AED), bought-in items", supplier_discount_pct="Supplier discount (fraction)",
        customs_pct="Customs duty (fraction)", std_cost_aed="Standard or landed cost (AED)", list_price_aed="Selling list price (AED)",
        lead_time_days="Lead time (days)", price_source="Beta costing sheet or synthetic", active="Item active"),
    "erp_salesrep": dict(name="Placeholder name", team="Sales team", region="Region covered"),
    "erp_customer": dict(customer_name="Fictional customer name", customer_type="Contractor or reseller type", segment="Domestic or Export",
        credit_limit_aed="Credit limit (AED)", payment_terms_days="Payment terms (days)", created_date="Customer since"),
    "erp_project": dict(project_name="Project name (fictional, or sample-pack description)", project_type="Building type", floors="Floors above ground",
        basements="Basement levels", podiums="Podium levels", consultant="Design consultant (fictional)", mep_customer_id="MEP contractor customer",
        stage="Project stage", start_date="Project start"),
    "erp_quotation_header": dict(revision="Revision number", source_channel="Direct, Tender or Partner portal", drawing_received_date="Date drawings arrived",
        quote_date="Date the quotation was ready", sent_date="Date sent to the customer", decision_date="Date won, lost or expired", lost_reason="Reason if lost",
        currency="Currency", subtotal_aed="Sum of line values (AED)", tc_allowance_aed="T&C allowance added (AED)", total_value_aed="Quotation total (AED)",
        total_cost_aed="Total cost (AED)", margin_pct="Margin on price (fraction)", customer_discount_pct="Discount given to the customer (fraction)",
        prep_effort_hours="Estimator hours spent preparing", prep_working_days="Working days from drawings to ready quotation",
        approval_role="Approver by value band", approval_hours="Hours waiting for approval", prepared_with="Manual (baseline) or AI-assisted"),
    "erp_quotation_line": dict(unit_cost_aed="Unit cost (AED)", unit_price_aed="Unit price before customer discount (AED)", discount_pct="Customer discount (fraction)",
        line_value_aed="Line value after discount (AED)", line_cost_aed="Line cost (AED)"),
    "erp_sales_order": dict(order_date="Order date", order_value_aed="Order value (AED)"),
    "erp_invoice": dict(invoice_id="Invoice key", invoice_date="Invoice date", due_date="Due date", amount_aed="Invoice amount (AED)", paid_date="Date paid, empty if open"),
    "erp_stock_on_hand": dict(warehouse_id="Warehouse key", warehouse_name="Warehouse", qty_on_hand="Quantity on hand", qty_reserved="Quantity reserved for orders",
        reorder_level="Reorder level", avg_monthly_usage="Average monthly usage (last 6 months)", last_receipt_date="Last goods receipt", snapshot_date="Snapshot date"),
    "erp_purchase_order": dict(po_id="Purchase order key", supplier="Supplier brand", unit_cost_aed="Unit cost (AED)", order_date="Order date", eta_date="Expected arrival",
        received_date="Date received"),
    "ptl_partner": dict(partner_name="Placeholder partner name", partner_type="Reseller, contractor or distributor", onboarded_date="Partner since"),
    "ptl_request": dict(received_at="Received timestamp", channel="Portal or email", attachments="Files attached", fields_missing_count="Required fields missing on arrival",
        completeness_pct="Share of required fields present (%)", first_response_hours="Hours to first reply", info_request_cycles="Times Beta had to ask for more information",
        days_to_quote="Days from request to quotation", handled_by="Desk or rep handling it"),
    "ptl_request_missing_field": dict(missing_field="Required field that was missing"),
    "dsg_rule": dict(applies_to="Space type the rule covers", detector="Detector type placed (P, C, HB)", formula="How the count is worked out", parameters="Rule parameters (JSON)"),
    "dsg_drawing": dict(file_name="File name", discipline="Discipline", level_type="Typical, Amenity, Roof, Basement or Podium", level_name="Level", author="Consultant or Beta",
        file_format="File format", received_date="Date received", devices_detected="Device blocks read from the drawing"),
    "dsg_space": dict(space_type="Corridor, lobby, stair, room or car park zone", length_m="Length (m)", width_m="Width (m)", area_m2="Area (m2)"),
    "dsg_detected_device": dict(device_id="Device key", device_class="Device type", block_name="CAD block name", layer="CAD layer"),
    "dsg_layout_proposal": dict(version="Layout version", rule_set="Rule set version", coverage_diameter_m="Detector coverage diameter used (m)",
        ai_presence_P="Presence detectors proposed", ai_stair_C="Stair (type C) detectors proposed", ai_highbay_HB="High-bay detectors proposed",
        engineer_final_P="Presence detectors after engineer review", engineer_final_C="Stair detectors after review", engineer_final_HB="High-bay detectors after review",
        edits_count="Edits the engineer made", coverage_pct="Share of floor area covered (%)", proposed_at="When the layout was proposed",
        approved_at="When it was approved", approved_by="Approver role"),
    "dsg_sensor_placement": dict(placement_id="Placement key", detector_type="P, C or HB"),
    "dsg_floor_schedule": dict(floor_group="Floor group as in Beta's SCH tab", floors_in_group="Floors in the group", light_sensor="Light sensors",
        corridor_lobby_P="Corridor and lobby presence detectors (P)", stair_C="Stair detectors (C)", garbage_P="Garbage room detectors (P)",
        gym_toilet_P="Gym and toilet detectors (P)", highbay_HB="High-bay detectors (car park)"),
    "sel_selection_line": dict(selection_line_id="Selection line key", fcu_ref="Fan coil unit reference", velocity_ms="Face or neck velocity (m/s)",
        pressure_drop_pa="Pressure drop (Pa)", acoustic_limit="Project acoustic limit (NR band)", nr_upper="Upper NR value used for the check",
        basis="Selection basis or discharge pattern", proposed_size="Larger size Beta proposed, if any", proposed_velocity_ms="Velocity at the proposed size",
        proposed_nc="NC at the proposed size", proposed_pressure_drop_pa="Pressure drop at the proposed size",
        meets_acoustic_limit="NC within the NR limit at the specified size", resized="Beta proposed a different size"),
    "sel_outlet_schedule": dict(schedule_line_id="Schedule line key", sheet="Sheet in specimen 1", section="Section heading", tower="Tower", apartment="Apartment type",
        equipment_ref="Fan coil or AHU reference", area_served="Room served", duty="SA, RA, EA or combination", overall_len_mm="Overall length or neck width (mm)",
        neck_mm="Neck height, width or diameter (mm)", supply_len_mm="Supply length (mm)", return_len_mm="Return or extract length (mm)", dummy_len_mm="Dummy length (mm)"),
    "sel_request_line": dict(request_line_id="Request line key", excel_ref="Reference in the consultant's sheet", airflow_lps_each="Airflow per outlet (L/s)",
        ral_zone="RAL colour and zone (FOH/BOH)"),
    "sel_model_map": dict(lines="Selection lines with this mapping", share_of_type="Share of that consultant type mapped to this model"),
    "ast_user": dict(display_name="Placeholder name", can_see_margin="May see cost and margin", can_see_all_customers="May see all customers, not only own"),
    "ast_question_bank": dict(primary_role="Role that asks it most", question="Question in plain English", main_table="Main table that answers it", logic="Filter or logic used"),
    "ast_query_log": dict(query_id="Query key", asked_at="Timestamp", question_text="Question asked", answered="Answer returned",
        blocked_by_access_rule="Refused because of the user's role", latency_ms="Response time (ms)", rows_returned="Rows behind the answer", feedback="User feedback"),
    "ops_ai_run": dict(run_id="Run key", use_case="Use case", reference_id="Drawing, level, quotation or request the run worked on",
        manual_baseline_minutes="Estimated minutes for the same task by hand", outcome="Accepted, edited or routed", llm_model="Language model used",
        tokens_in="Input tokens", tokens_out="Output tokens"),
    "ops_pipeline_run": dict(job_name="Pipeline job", layer="Medallion layer", rows_written="Rows written"),
    "ops_dq_result": dict(table_name="Table checked", rule="Data quality rule", checked_at="Check timestamp", rows_checked="Rows checked", pass_rate_pct="Rows passing (%)"),
}

def trino_type(col, s):
    if col.endswith("_aed") or col in ("unit_cost_aed",): return "DECIMAL(18,2)"
    if s.dtype == bool or set(s.dropna().astype(str).unique()) <= {"True", "False"} and s.notna().any(): return "BOOLEAN"
    if col.endswith("_date") or col in ("start_date",): return "DATE"
    if col.endswith("_at"): return "TIMESTAMP(0)"
    if pd.api.types.is_integer_dtype(s): return "BIGINT"
    if pd.api.types.is_float_dtype(s):
        return "BIGINT" if s.dropna().apply(float.is_integer).all() and col not in ("velocity_ms",) and not col.endswith(("_pct", "_m", "_m2", "_ms", "_pa", "_hours", "_lps", "_inwg")) else "DOUBLE"
    return "VARCHAR"

man = pd.read_csv(f"{D}/_manifest.csv")
rows, ddl = [], ["-- PRISM IDP: Beta Industrial demo dataset", "-- Trino + Iceberg DDL for the silver layer (bronze = raw CSV landed by NiFi, same columns as VARCHAR)",
                 "CREATE SCHEMA IF NOT EXISTS iceberg.beta_bronze;", "CREATE SCHEMA IF NOT EXISTS iceberg.beta_silver;", "CREATE SCHEMA IF NOT EXISTS iceberg.beta_gold;", ""]
for t in man.itertuples():
    df = pd.read_csv(f"{D}/{t.folder}/{t.table}.csv")
    cols = []
    for c in df.columns:
        ty = trino_type(c, df[c])
        ex = df[c].dropna().iloc[0] if df[c].notna().any() else ""
        desc = S.get(t.table, {}).get(c) or G.get(c) or c.replace("_", " ").capitalize()
        real = "Beta file" if t.real_data else ("Beta file" if (c in ("ai_presence_P",) and False) else "Synthetic")
        rows.append(dict(table=t.table, column=c, trino_type=ty, nulls_pct=round(100 * df[c].isna().mean(), 1), example=str(ex)[:60], description=desc,
                         origin="Beta's file" if t.real_data else "Synthetic or mixed (see is_synthetic)"))
        cols.append(f"  {c} {ty}")
    part = ""
    for pc in ("quote_date", "received_at", "asked_at", "order_date", "invoice_date", "started_at"):
        if pc in df.columns:
            part = f"\nWITH (partitioning = ARRAY['month({pc})'])" if trino_type(pc, df[pc]) != "VARCHAR" else ""; break
    ddl.append(f"-- {t.table}: {t.description}\nCREATE TABLE IF NOT EXISTS iceberg.beta_silver.{t.table} (\n" + ",\n".join(cols) + f"\n){part};\n")
dd = pd.DataFrame(rows); dd.to_csv(f"{D}/_data_dictionary.csv", index=False)
open(f"{OUT}/prism_silver_ddl.sql", "w").write("\n".join(ddl))

GOLD = r"""-- PRISM IDP: gold-layer views that feed the six demo dashboards (Trino SQL).
-- Reference date for ageing and open-item views: 2026-12-07 (demo date). Replace with current_date in the PoV.

-- D1/D3: quotation KPIs by month and scope
CREATE OR REPLACE VIEW iceberg.beta_gold.quote_kpis_monthly AS
SELECT date_trunc('month', q.quote_date)                                   AS month,
       q.scope,
       count(*)                                                            AS quotes_prepared,
       count_if(q.sent_date IS NOT NULL)                                   AS quotes_sent,
       sum(q.total_value_aed)                                              AS value_quoted_aed,
       count_if(q.status = 'Won')                                          AS won,
       count_if(q.status IN ('Lost', 'Expired'))                           AS lost_or_expired,
       sum(CASE WHEN q.status = 'Won' THEN q.total_value_aed END)          AS value_won_aed,
       CAST(count_if(q.status = 'Won') AS DOUBLE)
         / nullif(count_if(q.status IN ('Won', 'Lost', 'Expired')), 0)     AS win_rate,
       approx_percentile(q.prep_working_days, 0.5)                         AS median_turnaround_days,
       avg(q.prep_effort_hours)                                            AS avg_effort_hours,
       avg(q.margin_pct)                                                   AS avg_margin_pct,
       approx_percentile(q.approval_hours, 0.5)                            AS median_approval_hours
FROM iceberg.beta_silver.erp_quotation_header q
GROUP BY 1, 2;

-- D3: open pipeline with age
CREATE OR REPLACE VIEW iceberg.beta_gold.quote_pipeline_open AS
SELECT q.quote_id, q.project_id, p.project_name, q.customer_id, c.customer_name, q.salesrep_id, q.scope, q.status,
       q.total_value_aed, q.margin_pct, q.sent_date,
       date_diff('day', coalesce(q.sent_date, q.quote_date), DATE '2026-12-07') AS age_days,
       CASE WHEN q.sent_date IS NOT NULL AND date_diff('day', q.sent_date, DATE '2026-12-07') > 76 THEN true ELSE false END AS expiring_14d
FROM iceberg.beta_silver.erp_quotation_header q
JOIN iceberg.beta_silver.erp_project  p ON p.project_id = q.project_id
JOIN iceberg.beta_silver.erp_customer c ON c.customer_id = q.customer_id
WHERE q.status IN ('Draft', 'Pending approval', 'Sent');

-- D5: receivables ageing
CREATE OR REPLACE VIEW iceberg.beta_gold.ar_ageing AS
SELECT i.customer_id, c.customer_name, c.country,
       CASE WHEN date_diff('day', i.due_date, DATE '2026-12-07') <= 0  THEN '0 Not due'
            WHEN date_diff('day', i.due_date, DATE '2026-12-07') <= 30 THEN '1-30'
            WHEN date_diff('day', i.due_date, DATE '2026-12-07') <= 60 THEN '31-60'
            WHEN date_diff('day', i.due_date, DATE '2026-12-07') <= 90 THEN '61-90'
            ELSE '90+' END AS bucket,
       sum(i.amount_aed) AS open_amount_aed, count(*) AS invoices
FROM iceberg.beta_silver.erp_invoice i
JOIN iceberg.beta_silver.erp_customer c ON c.customer_id = i.customer_id
WHERE i.status = 'Open'
GROUP BY 1, 2, 3, 4;

-- D5: stock cover and reorder flags
CREATE OR REPLACE VIEW iceberg.beta_gold.stock_cover AS
SELECT s.item_code, m.description, m.division, m.brand, s.warehouse_id,
       s.qty_on_hand - s.qty_reserved AS qty_available,
       s.avg_monthly_usage,
       (s.qty_on_hand - s.qty_reserved) / nullif(s.avg_monthly_usage, 0) AS cover_months,
       (s.qty_on_hand - s.qty_reserved) < s.reorder_level AS below_reorder
FROM iceberg.beta_silver.erp_stock_on_hand s
JOIN iceberg.beta_silver.erp_item_master m ON m.item_code = s.item_code;

-- D2: design accuracy per drawing (use case 1A)
CREATE OR REPLACE VIEW iceberg.beta_gold.design_accuracy AS
SELECT l.proposal_id, l.drawing_id, d.project_id, d.level_type, d.is_sample_pack,
       l.ai_presence_P + l.ai_stair_C + l.ai_highbay_HB                     AS ai_detectors,
       l.engineer_final_P + l.engineer_final_C + l.engineer_final_HB        AS engineer_detectors,
       abs((l.ai_presence_P + l.ai_stair_C + l.ai_highbay_HB)
         - (l.engineer_final_P + l.engineer_final_C + l.engineer_final_HB)) AS count_difference,
       l.edits_count, l.coverage_pct,
       date_diff('minute', l.proposed_at, l.approved_at)                    AS minutes_to_approval,
       l.scenario
FROM iceberg.beta_silver.dsg_layout_proposal l
JOIN iceberg.beta_silver.dsg_drawing d ON d.drawing_id = l.drawing_id;

-- D2: air outlet selection compliance by level (use case 1B)
CREATE OR REPLACE VIEW iceberg.beta_gold.selection_compliance AS
SELECT s.project_ref, s.level,
       count(*)                                     AS selection_lines,
       sum(s.qty)                                   AS outlets,
       count_if(s.meets_acoustic_limit)             AS lines_within_limit,
       count_if(NOT s.meets_acoustic_limit)         AS lines_over_limit,
       count_if(s.resized)                          AS lines_resized,
       max(s.velocity_ms)                           AS max_velocity_ms,
       approx_percentile(s.pressure_drop_pa, 0.9)   AS p90_pressure_drop_pa
FROM iceberg.beta_silver.sel_selection_line s
GROUP BY 1, 2;

-- D4: partner requests by month
CREATE OR REPLACE VIEW iceberg.beta_gold.partner_request_kpis_monthly AS
SELECT date_trunc('month', r.received_at) AS month, r.country, r.scope,
       count(*)                                              AS requests,
       count_if(r.fields_missing_count > 0)                  AS incomplete_on_arrival,
       approx_percentile(r.first_response_hours, 0.5)        AS median_first_response_h,
       approx_percentile(r.days_to_quote, 0.5)               AS median_days_to_quote,
       count_if(r.status = 'Won')                            AS won
FROM iceberg.beta_silver.ptl_request r
GROUP BY 1, 2, 3;

-- D5: assistant usage by day and role
CREATE OR REPLACE VIEW iceberg.beta_gold.assistant_usage_daily AS
SELECT CAST(a.asked_at AS DATE) AS day, a.role,
       count(*)                                              AS questions,
       avg(CASE WHEN a.answered THEN 1.0 ELSE 0.0 END)       AS answered_rate,
       count_if(a.blocked_by_access_rule)                    AS blocked_by_role,
       approx_percentile(a.latency_ms, 0.5)                  AS p50_latency_ms,
       avg(CASE WHEN a.feedback = 'positive' THEN 1.0 ELSE 0.0 END) AS positive_feedback_rate
FROM iceberg.beta_silver.ast_query_log a
GROUP BY 1, 2;

-- D1: AI impact by use case (simulated PoV runs against the manual baseline)
CREATE OR REPLACE VIEW iceberg.beta_gold.ai_impact AS
SELECT r.use_case,
       count(*)                                                       AS runs,
       approx_percentile(r.duration_seconds / 60.0, 0.5)              AS median_ai_minutes,
       approx_percentile(r.manual_baseline_minutes, 0.5)              AS median_manual_minutes,
       sum(r.manual_baseline_minutes - r.duration_seconds / 60.0) / 60 AS hours_saved,
       avg(CASE WHEN r.outcome LIKE 'Accepted%' OR r.outcome LIKE 'Complete%' THEN 1.0 ELSE 0.0 END) AS accepted_without_edit_rate
FROM iceberg.beta_silver.ops_ai_run r
GROUP BY 1;

-- D6: platform health
CREATE OR REPLACE VIEW iceberg.beta_gold.platform_health AS
SELECT p.job_name, p.layer, count(*) AS runs,
       avg(CASE WHEN p.status = 'Succeeded' THEN 1.0 ELSE 0.0 END) AS success_rate,
       avg(p.duration_seconds) AS avg_duration_s, max(p.started_at) AS last_run
FROM iceberg.beta_silver.ops_pipeline_run p
GROUP BY 1, 2;
"""
open(f"{OUT}/prism_gold_views.sql", "w").write(GOLD)
print(dd.groupby("table").size().sum(), "columns documented")
print(dd[dd.table == "erp_quotation_header"][["column", "trino_type"]].to_string())
