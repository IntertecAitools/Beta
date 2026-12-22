# Import templates

These files show accepted column names only. The example row is a placeholder and must be replaced with project-approved data before use.

- `erp_item_master.template.csv`: `code`, `description`; optional `unit`, `unit_rate`.
- `schedule.template.csv`: `description`, `quantity`; optional `item_code`, `unit`/`uom`, `spares_pct`, `source_row`.
- `product_catalog.template.csv`: `product_code`, `description`, `airflow_min`, `airflow_max`; optional technical fields `max_velocity`, `nc_rating`, `max_pressure_drop`, `throw_min`, `throw_max`.

CSV or XLSX (first worksheet) is supported. XLS is not supported. Values, units and technical semantics must match the approved Beta source documents.
- `performance_curve_points.template.csv`: `product_code`, `airflow`; optional numeric metrics `velocity`, `nc_rating`, `pressure_drop`, `throw`. Import after the matching product codes exist in the product catalogue. At least one metric per row is required. Use consistent units and only approved measured catalogue points.
