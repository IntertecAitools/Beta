# Beta Industrial — Local Engineering-to-Quotation POC

A standalone local POC for the four agreed work areas: **UC1A drawing intake/review, UC1B air-outlet candidate filtering, UC2 schedule reconciliation, and UC3 costing/quotation approval**. It uses React + TypeScript + Vite, Node.js + Express, SQLite, and small Python utilities for PDF/DXF/XLSX file handling. It does not use Streamlit, PRISM, cloud services, AI/LLMs, or ML.

> **Important:** This is a functional local POC foundation with explicit engineering/commercial review gates. It is not a Beta-validated production system. The original Beta source documents and drawing pack were not available in the workspace used for this build, so no missing Beta rules, catalogue values, official templates, or symbol mappings have been invented.

## Requirements
- Node.js 20+ (Node 22 recommended) and npm 10+
- Python 3.10+
- Windows 10/11, macOS or Linux

## Windows PowerShell setup
Run these commands from the extracted `beta-industrial-poc` folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item backend/.env.example backend/.env
npm install
npm run dev
```

Open the frontend at http://localhost:5173. API health is http://localhost:4000/api/health. SQLite database and uploaded files are stored locally under `backend/data` and `backend/storage/uploads` by default.

If PowerShell blocks virtual-environment activation, use `Set-ExecutionPolicy -Scope Process Bypass` in that terminal, then activate again.

## Workflow

### UC1A — drawing intake and engineer take-off
- Upload PDF, DXF or DWG; each upload is SHA-256 hashed and associated with a project.
- DXF extraction inventories model-space entities, layers, block inserts, text and geometry, with optional exact block/layer mapping suggestions. PDF extraction reads selectable text and uses OCR on image-only pages when Tesseract is installed.
- Add take-off quantities manually and keep them pending until an engineer approves/rejects them.
- DWG conversion requires the separately installed ODA File Converter. Scanned-PDF OCR requires Tesseract. Automatic quantity take-off, drawing overlays and sensor redesign are not implemented.

### UC1B — air-outlet candidate filtering
- Import a project performance catalogue as CSV or XLSX (first worksheet).
- Optionally import curve-point rows (`product_code, airflow, velocity, nc_rating, pressure_drop, throw`) for products with measured performance data. Create a request with required airflow and optional maximum velocity, NC, pressure-drop and throw constraints.
- When curve points exist, the engine linearly interpolates between the nearest supplied airflow points and never extrapolates; otherwise it uses the conservative catalogue envelope filter. It filters products against the values supplied. Missing catalogue metrics do not pass a requested constraint. Suggestions remain unapproved until engineer review.
- This is a deterministic filter with linear interpolation only between supplied curve points; it is not a complete acoustics calculation or certified HVAC selection engine.

### UC2 — schedule and ERP reconciliation
- Import ERP item master CSV/XLSX, then schedule CSV/XLSX.
- Exact item-code matches against the imported project ERP list are approved automatically. Other mappings remain `REVIEW_REQUIRED` and must be mapped to a real ERP code in that project's item master.
- Spares are calculated per line and rounded up. If `spares_pct` is absent, the POC uses **0%**, not an assumed Beta rule.
- UC2→UC3 handoff is blocked until at least one schedule line exists and every line is approved.
- A normalized Schedule Review XLSX can be exported for review; it is not the official Beta SCH workbook. The official Beta SCH workbook/export template has not been validated.

### UC3 — costing and quotation
- Costing requires a UC2→UC3 handoff and approved ERP mappings.
- Unit rates are taken from the imported ERP item master or entered by the estimator. A positive rate is required. Supplier discount and customs default to 0% unless explicitly supplied through the API; verify the applicable commercial basis before use.
- Margin and terms amount are entered for each quotation. The interface labels them as assumptions; the POC does not infer an approval matrix.
- Draft quotations can be submitted, approved or rejected. A customer CSV export is available only after approval and contains customer-facing line values plus terms and quotation total, not supplier cost/discount/customs/margin detail.

### Optional drawing tools (Windows)

- **PDF OCR:** install Tesseract OCR separately. Set `TESSERACT_CMD` in `backend/.env` to the full path of `tesseract.exe`. If unavailable, PDF text extraction still works and the response reports an OCR warning.
- **DWG:** install ODA File Converter separately and confirm that its licence permits your intended use. Set `ODA_FILE_CONVERTER` in `backend/.env` to the executable path. DWG is converted to a temporary DXF for inventory; the original upload is retained.
- **CAD symbol mapping:** copy `drawing-engine/cad_symbol_mapping.example.json` to `drawing-engine/cad_symbol_mapping.json`, add only Beta-confirmed exact block names and optional layer names, and set `CAD_SYMBOL_MAPPING` to that file. Each mapped insert produces a provisional quantity candidate and still requires engineer approval. The included example has no Beta rules.

### UC3 customer quotation export

Approved quotations export item code, description, quantity, unit, customer unit rate, customer line total, terms/additional charges and quotation total. Internal supplier rate, supplier discount, customs and margin are not included. Line values are allocated proportionally from the approved selling price and rounded so the line totals reconcile to the quotation selling price.

## Import templates
See `sample-data/`. These are column templates only, not Beta-supplied product or ERP data. CSV and XLSX are supported for ERP, product catalogue and schedule imports. XLS is not supported.

## Tests

```powershell
npm run test:all
```

Frontend production build:

```powershell
npm run build
```

## POC limitations and safety
- Local single-user POC: no authentication, RBAC, multi-user locking, malware scanning, cloud deployment, or production secrets management.
- SQLite only. A MySQL migration adapter is not implemented.
- CAD output is evidence only. Never treat a DXF inventory count as a confirmed device quantity.
- Do not use stand-in/synthetic data as Beta production data.
- Confirm Beta drawings, CAD conversion/licensing, catalogue, engineering rules, official schedule/quotation templates, currency, rates, discounts, customs, margin, terms and approval matrix before a customer or production use.
- UC4, UC5, PRISM and AI/LLM capabilities are out of scope.

See `docs/IMPLEMENTATION_STATUS.md` for the tested scope and remaining gaps.
