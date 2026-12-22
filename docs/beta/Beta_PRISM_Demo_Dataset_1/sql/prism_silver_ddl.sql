-- PRISM IDP: Beta Industrial demo dataset
-- Trino + Iceberg DDL for the silver layer (bronze = raw CSV landed by NiFi, same columns as VARCHAR)
CREATE SCHEMA IF NOT EXISTS iceberg.beta_bronze;
CREATE SCHEMA IF NOT EXISTS iceberg.beta_silver;
CREATE SCHEMA IF NOT EXISTS iceberg.beta_gold;

-- ref_perf_ceiling_diffuser: Tested supply performance of 4WSAD/4WRAD ceiling diffusers: airflow, total pressure, throw and NC at nine neck velocities per size.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ref_perf_ceiling_diffuser (
  perf_id VARCHAR,
  source_page BIGINT,
  model VARCHAR,
  duty VARCHAR,
  size_mm VARCHAR,
  neck_area_m2 DOUBLE,
  effective_area_m2 DOUBLE,
  neck_velocity_ms DOUBLE,
  airflow_lps DOUBLE,
  total_pressure_pa DOUBLE,
  throw_m_low DOUBLE,
  throw_m_mid DOUBLE,
  throw_m_high DOUBLE,
  nc BIGINT,
  nc_text VARCHAR
);

-- ref_perf_linear_grille: Tested supply performance of SLR/SLG/RLR/RLG linear grilles, 12 mm spacing, 0 deg deflection, converted to SI.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ref_perf_linear_grille (
  perf_id VARCHAR,
  model VARCHAR,
  spacing_mm BIGINT,
  deflection_deg BIGINT,
  width_in BIGINT,
  width_mm BIGINT,
  neck_area_sqft_per_ft DOUBLE,
  effective_area_sqft_per_ft DOUBLE,
  cfm_per_ft BIGINT,
  airflow_lps_per_m DOUBLE,
  neck_velocity_fpm BIGINT,
  neck_velocity_ms DOUBLE,
  total_pressure_inwg DOUBLE,
  total_pressure_pa DOUBLE,
  nc BIGINT
);

-- erp_item_master: Item master for the three divisions. Lighting-control rates are Beta's own costing-sheet rates; all other prices are synthetic.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_item_master (
  item_id BIGINT,
  item_code VARCHAR,
  description VARCHAR,
  division VARCHAR,
  category VARCHAR,
  family VARCHAR,
  brand VARCHAR,
  model_code VARCHAR,
  size VARCHAR,
  uom VARCHAR,
  origin VARCHAR,
  supplier_list_price_aed DECIMAL(18,2),
  supplier_discount_pct DOUBLE,
  customs_pct DOUBLE,
  std_cost_aed DECIMAL(18,2),
  list_price_aed DECIMAL(18,2),
  lead_time_days BIGINT,
  price_source VARCHAR,
  active BOOLEAN
);

-- erp_salesrep: Sales reps with team and region (placeholder names).
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_salesrep (
  salesrep_id VARCHAR,
  name VARCHAR,
  team VARCHAR,
  region VARCHAR
);

-- erp_customer: Customers: MEP, main and electrical contractors and resellers in the UAE, GCC, Jordan and East and West Africa. Names are fictional.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_customer (
  customer_id VARCHAR,
  customer_name VARCHAR,
  customer_type VARCHAR,
  country VARCHAR,
  city VARCHAR,
  segment VARCHAR,
  credit_limit_aed DECIMAL(18,2),
  payment_terms_days BIGINT,
  salesrep_id VARCHAR,
  created_date DATE,
  is_synthetic BOOLEAN
);

-- erp_project: Construction projects Beta quotes for. SP-01 to SP-07 are the projects in Beta's sample packs; PR* projects are fictional.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_project (
  project_id VARCHAR,
  project_name VARCHAR,
  project_type VARCHAR,
  floors BIGINT,
  basements BIGINT,
  podiums BIGINT,
  city VARCHAR,
  country VARCHAR,
  consultant VARCHAR,
  mep_customer_id VARCHAR,
  stage VARCHAR,
  start_date DATE,
  is_sample_pack BOOLEAN,
  is_synthetic BOOLEAN
);

-- erp_quotation_header: Quotation history Jan 2025 to Nov 2026, prepared manually (the baseline). Values, statuses and effort are synthetic but follow Beta's costing pattern.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_quotation_header (
  quote_id VARCHAR,
  revision BIGINT,
  project_id VARCHAR,
  customer_id VARCHAR,
  salesrep_id VARCHAR,
  scope VARCHAR,
  source_channel VARCHAR,
  drawing_received_date DATE,
  quote_date DATE,
  sent_date DATE,
  status VARCHAR,
  decision_date DATE,
  lost_reason VARCHAR,
  currency VARCHAR,
  subtotal_aed DECIMAL(18,2),
  tc_allowance_aed DECIMAL(18,2),
  total_value_aed DECIMAL(18,2),
  total_cost_aed DECIMAL(18,2),
  margin_pct DOUBLE,
  customer_discount_pct DOUBLE,
  prep_effort_hours DOUBLE,
  prep_working_days BIGINT,
  approval_role VARCHAR,
  approval_hours DOUBLE,
  prepared_with VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(quote_date)']);

-- erp_quotation_line: Lines of each quotation with cost, price and discount.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_quotation_line (
  quote_id VARCHAR,
  line_no BIGINT,
  item_code VARCHAR,
  qty BIGINT,
  unit_cost_aed DECIMAL(18,2),
  unit_price_aed DECIMAL(18,2),
  discount_pct DOUBLE,
  line_value_aed DECIMAL(18,2),
  line_cost_aed DECIMAL(18,2)
);

-- erp_sales_order: Orders created from won quotations.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_sales_order (
  so_id VARCHAR,
  quote_id VARCHAR,
  customer_id VARCHAR,
  project_id VARCHAR,
  order_date DATE,
  order_value_aed DECIMAL(18,2),
  scope VARCHAR,
  status VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(order_date)']);

-- erp_invoice: Invoices with due and paid dates, used for receivables ageing.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_invoice (
  invoice_id VARCHAR,
  so_id VARCHAR,
  customer_id VARCHAR,
  invoice_date DATE,
  due_date DATE,
  amount_aed DECIMAL(18,2),
  paid_date DATE,
  status VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(invoice_date)']);

-- erp_stock_on_hand: Stock on hand, reserved, reorder level and usage.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_stock_on_hand (
  item_code VARCHAR,
  warehouse_id VARCHAR,
  warehouse_name VARCHAR,
  qty_on_hand BIGINT,
  qty_reserved BIGINT,
  reorder_level BIGINT,
  avg_monthly_usage DOUBLE,
  last_receipt_date DATE,
  snapshot_date DATE,
  is_synthetic BOOLEAN
);

-- erp_purchase_order: Purchase orders for imported traded and supplied items.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.erp_purchase_order (
  po_id VARCHAR,
  supplier VARCHAR,
  item_code VARCHAR,
  qty BIGINT,
  unit_cost_aed DECIMAL(18,2),
  order_date DATE,
  eta_date DATE,
  received_date DATE,
  status VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(order_date)']);

-- ptl_partner: Registered partners and contractors who send requests through the portal.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ptl_partner (
  partner_id VARCHAR,
  partner_name VARCHAR,
  country VARCHAR,
  partner_type VARCHAR,
  onboarded_date DATE,
  is_synthetic BOOLEAN
);

-- ptl_request: Requests to quote received from partners, with completeness, response time and outcome (baseline, manual handling).
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ptl_request (
  request_id VARCHAR,
  partner_id VARCHAR,
  received_at TIMESTAMP(0),
  channel VARCHAR,
  country VARCHAR,
  scope VARCHAR,
  attachments BIGINT,
  fields_missing_count BIGINT,
  completeness_pct DOUBLE,
  first_response_hours DOUBLE,
  info_request_cycles BIGINT,
  days_to_quote DOUBLE,
  status VARCHAR,
  handled_by VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(received_at)']);

-- ptl_request_missing_field: Which required fields were missing on arrival.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ptl_request_missing_field (
  request_id VARCHAR,
  missing_field VARCHAR
);

-- dsg_rule: Placement rules used by use case 1A. Parameters are our draft until Beta confirms them.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_rule (
  rule_id VARCHAR,
  applies_to VARCHAR,
  detector VARCHAR,
  formula VARCHAR,
  parameters VARCHAR,
  status VARCHAR
);

-- dsg_drawing: Drawings received for sensor layout. DWG-0001 to DWG-0005 are Beta's real sample-pack files; the rest are fictional.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_drawing (
  drawing_id VARCHAR,
  project_id VARCHAR,
  file_name VARCHAR,
  discipline VARCHAR,
  level_type VARCHAR,
  level_name VARCHAR,
  author VARCHAR,
  file_format VARCHAR,
  received_date DATE,
  status VARCHAR,
  devices_detected BIGINT,
  is_sample_pack BOOLEAN
);

-- dsg_space: Corridors, lobbies, rooms, stairs and car park zones with their size.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_space (
  space_id VARCHAR,
  drawing_id VARCHAR,
  space_type VARCHAR,
  length_m DOUBLE,
  width_m DOUBLE,
  area_m2 DOUBLE,
  is_synthetic BOOLEAN
);

-- dsg_detected_device: Devices read from each drawing. For DWG-0001 the count (100) matches what we read from Beta's file; classes and positions are synthetic.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_detected_device (
  device_id VARCHAR,
  drawing_id VARCHAR,
  space_id VARCHAR,
  device_class VARCHAR,
  block_name VARCHAR,
  x_m DOUBLE,
  y_m DOUBLE,
  layer VARCHAR,
  is_synthetic BOOLEAN
);

-- dsg_layout_proposal: Detector counts proposed by the rules and the engineer's final counts. LAY00001 is the real sample result (9 P + 2 C); others are simulated.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_layout_proposal (
  proposal_id VARCHAR,
  drawing_id VARCHAR,
  version BIGINT,
  rule_set VARCHAR,
  coverage_diameter_m BIGINT,
  ai_presence_P BIGINT,
  ai_stair_C BIGINT,
  ai_highbay_HB BIGINT,
  engineer_final_P BIGINT,
  engineer_final_C BIGINT,
  engineer_final_HB BIGINT,
  edits_count BIGINT,
  coverage_pct DOUBLE,
  proposed_at TIMESTAMP(0),
  approved_at TIMESTAMP(0),
  approved_by VARCHAR,
  scenario VARCHAR,
  is_synthetic BOOLEAN
);

-- dsg_sensor_placement: Each proposed detector with its space and rule.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_sensor_placement (
  placement_id VARCHAR,
  proposal_id VARCHAR,
  detector_type VARCHAR,
  item_code VARCHAR,
  space_id VARCHAR,
  rule_id VARCHAR,
  x_m DOUBLE,
  y_m DOUBLE
);

-- dsg_floor_schedule: Floor schedule in Beta's SCH format. Rows marked real reproduce Beta's SCH tab (totals 312 / 84 / 40 / 2 / 1); podium and basement rows are illustrative.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.dsg_floor_schedule (
  project_id VARCHAR,
  floor_group VARCHAR,
  floors_in_group BIGINT,
  light_sensor BIGINT,
  corridor_lobby_P BIGINT,
  stair_C BIGINT,
  garbage_P BIGINT,
  gym_toilet_P BIGINT,
  highbay_HB BIGINT,
  source VARCHAR,
  is_synthetic BOOLEAN
);

-- sel_selection_line: Beta's completed air outlet selections for B2 to roof: model, velocity, NC, pressure drop against the NR limit, and a proposed size where needed.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.sel_selection_line (
  selection_line_id VARCHAR,
  source VARCHAR,
  project_ref VARCHAR,
  level VARCHAR,
  line_no BIGINT,
  fcu_ref VARCHAR,
  location VARCHAR,
  consultant_type VARCHAR,
  specified_size VARCHAR,
  qty BIGINT,
  airflow_lps DOUBLE,
  beta_model VARCHAR,
  velocity_ms DOUBLE,
  nc_text VARCHAR,
  nc BIGINT,
  pressure_drop_pa DOUBLE,
  acoustic_limit VARCHAR,
  nr_upper BIGINT,
  basis VARCHAR,
  proposed_size VARCHAR,
  proposed_velocity_ms DOUBLE,
  proposed_nc BIGINT,
  proposed_pressure_drop_pa DOUBLE,
  meets_acoustic_limit BOOLEAN,
  resized BOOLEAN
);

-- sel_outlet_schedule: Beta's outlet schedule for Tower B levels 09 to 14: apartment, area served, Beta model, duty, lengths and airflow.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.sel_outlet_schedule (
  schedule_line_id VARCHAR,
  source VARCHAR,
  project_ref VARCHAR,
  sheet VARCHAR,
  section VARCHAR,
  tower VARCHAR,
  line_no BIGINT,
  apartment VARCHAR,
  equipment_ref VARCHAR,
  area_served VARCHAR,
  beta_model VARCHAR,
  duty VARCHAR,
  overall_len_mm BIGINT,
  neck_mm BIGINT,
  supply_len_mm BIGINT,
  return_len_mm BIGINT,
  dummy_len_mm BIGINT,
  airflow_lps DOUBLE,
  qty BIGINT
);

-- sel_request_line: A consultant's outlet schedule for level 1 before selection: the input use case 1B starts from.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.sel_request_line (
  request_line_id VARCHAR,
  source VARCHAR,
  project_ref VARCHAR,
  excel_ref VARCHAR,
  location VARCHAR,
  consultant_type VARCHAR,
  specified_size VARCHAR,
  airflow_lps_each BIGINT,
  qty BIGINT,
  ral_zone VARCHAR
);

-- sel_model_map: How Beta maps the consultant's outlet type to a Beta model, learned from its own selections.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.sel_model_map (
  consultant_type VARCHAR,
  beta_model VARCHAR,
  lines BIGINT,
  share_of_type BIGINT
);

-- ast_user: Assistant users with the access rules applied to every answer.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ast_user (
  user_id VARCHAR,
  role VARCHAR,
  display_name VARCHAR,
  can_see_margin BOOLEAN,
  can_see_all_customers BOOLEAN,
  is_synthetic BOOLEAN
);

-- ast_question_bank: Twenty benchmark questions in Beta's words (to be replaced by Beta's own list) with the table and logic that answer them.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ast_question_bank (
  question_id VARCHAR,
  primary_role VARCHAR,
  question VARCHAR,
  main_table VARCHAR,
  logic VARCHAR
);

-- ast_query_log: Simulated four-week proof-of-value usage (9 Nov to 4 Dec 2026): who asked what, whether it was answered or blocked by an access rule, speed and feedback.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ast_query_log (
  query_id VARCHAR,
  asked_at TIMESTAMP(0),
  user_id VARCHAR,
  role VARCHAR,
  question_id VARCHAR,
  question_text VARCHAR,
  answered BOOLEAN,
  blocked_by_access_rule BOOLEAN,
  latency_ms BIGINT,
  rows_returned BIGINT,
  feedback VARCHAR,
  scenario VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(asked_at)']);

-- ops_ai_run: Simulated runs during the proof of value, with duration against the manual baseline. Used for the impact dashboard; replace with real runs in the PoV.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ops_ai_run (
  run_id VARCHAR,
  use_case VARCHAR,
  reference_id VARCHAR,
  started_at TIMESTAMP(0),
  duration_seconds BIGINT,
  manual_baseline_minutes BIGINT,
  outcome VARCHAR,
  llm_model VARCHAR,
  tokens_in BIGINT,
  tokens_out BIGINT,
  scenario VARCHAR,
  is_synthetic BOOLEAN
)
WITH (partitioning = ARRAY['month(started_at)']);

-- ops_pipeline_run: Nightly NiFi and Spark job runs by medallion layer.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ops_pipeline_run (
  job_name VARCHAR,
  layer VARCHAR,
  started_at TIMESTAMP(0),
  duration_seconds BIGINT,
  rows_written BIGINT,
  status VARCHAR,
  scenario VARCHAR
)
WITH (partitioning = ARRAY['month(started_at)']);

-- ops_dq_result: Data quality rule results on the silver layer.
CREATE TABLE IF NOT EXISTS iceberg.beta_silver.ops_dq_result (
  table_name VARCHAR,
  rule VARCHAR,
  checked_at TIMESTAMP(0),
  rows_checked BIGINT,
  pass_rate_pct DOUBLE
);
