# Beta Industrial: AI demo sample dataset for PRISM IDP

Companion to the BRD "Beta Industrial: AI Demo Platform on PRISM IDP" (Intertec Systems, 7 December 2026).

## What is here

| Path | Contents |
| --- | --- |
| `data/<source>/<table>.csv` | 32 tables, one folder per source system: `adam_erp`, `partner_portal`, `design_1a`, `selection_1b`, `reference_catalogue`, `erp_assistant`, `platform_ops` |
| `data/stand_in_inputs/` | Stand-ins for what Beta still owes: two synthetic complex drawings (DXF) with answer keys, the combined performance data, selection screens and 80 reference runs, upload limits, costing fields and approval matrix |
| `data/_manifest.csv` | Every table with rows, source, grain and whether it is Beta's real data |
| `data/_data_dictionary.csv` | Every column with its Trino type, null share, an example and a description |
| `sql/prism_silver_ddl.sql` | Iceberg DDL for the silver layer (schemas `beta_bronze`, `beta_silver`, `beta_gold`) |
| `sql/prism_gold_views.sql` | Ten gold views that feed the six demo dashboards |
| `gen/*.py` | The generator (seed 2026). `parse_beta.py` reads Beta's catalogue PDFs and specimens from the attachment |
| `Beta_PRISM_Demo_Sample_Dataset.xlsx` | The same tables in one workbook, with a README, table list, data dictionary and KPI definitions |

## Real versus synthetic

Beta's own data: catalogue performance tables (4WSAD ceiling diffusers, linear grilles), air outlet selection specimens 1 to 3, the SCH tab of the sample tower, the seven lighting-control rates of the costing sheet, and the five sample-pack drawings. Everything else is generated to look like Beta's business. Customer, partner, project and person names are fictional. Columns `is_synthetic` and `scenario` mark each row; `pov_simulated` rows are simulated proof-of-value runs, not measurements.

## Loading into PRISM IDP

1. NiFi: `ListFile` on `data/`, `PutS3Object` to the object store at `s3a://beta-demo/bronze/<folder>/<table>/` (CSV, one landing per run).
2. Spark: read bronze CSV, cast to the types in `sql/prism_silver_ddl.sql`, write Iceberg tables in `beta_silver`. Timestamps are ISO 8601 with a `T`; parse them with `to_timestamp` (Spark) or `from_iso8601_timestamp` (Trino).
3. Trino: run `sql/prism_gold_views.sql` to create the gold views.
4. Superset: add the gold views as datasets and build the six dashboards in the BRD.

Conventions: currency AED (assumed), history January 2025 to November 2026, simulated PoV 9 November to 4 December 2026, reference date for ageing 7 December 2026.
