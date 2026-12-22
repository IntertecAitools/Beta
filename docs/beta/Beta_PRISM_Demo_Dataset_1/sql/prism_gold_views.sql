-- PRISM IDP: gold-layer views that feed the six demo dashboards (Trino SQL).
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
