# 🧾 Smart Invoice Processing & Financial Document Automation System

**Teyzix Core Internship — Task PY-3**
Production-ready Python system that automates invoice ingestion, data extraction,
validation, storage, reporting, and export for accounting/finance teams.

---

## Why this project

Manually keying in vendor invoices is slow and error-prone. This system takes
a folder (or a single upload) of invoice PDFs and turns them into clean,
validated, queryable financial records — plus daily/monthly/vendor/tax reports
and one-click Excel/CSV/PDF exports — with zero manual data entry.

---

## Features

### Core (required by spec)
- **Invoice upload** — single or multiple PDFs, format validation, duplicate detection
- **Data extraction** — invoice number, vendor, customer, dates, tax, total, currency, status
- **Validation engine** — missing fields, bad formats, duplicate numbers, invalid dates/numbers
- **Database storage** — vendors, invoices, processing/validation metadata (SQLite by default)
- **Search & filtering** — by invoice number, vendor, date range, status, amount range
- **Report generation** — daily, monthly summary, vendor-wise, tax summary, outstanding payments
- **Data export** — Excel (styled, multi-sheet), CSV, PDF summary report
- **Activity logging** — rotating file logs + a queryable `activity_logs` DB table
- **Dashboard** — full Streamlit web app (KPIs, charts, upload, search, reports, export, logs)
- **Error handling** — corrupted PDFs, missing data, invalid formats, DB errors, duplicates

### Bonus features implemented
- ✅ **OCR fallback** for scanned/image-only invoices (auto-activates if `pytesseract` + `pdf2image` are installed)
- ✅ **Automatic duplicate detection** (by invoice number + vendor, and by file hash)
- ✅ **AI-based expense category classification** (deterministic keyword-scoring engine — no external API needed)
- ✅ **Financial analytics dashboard** with interactive charts (vendor spend, payment status split, tax trend)
- ✅ **Scheduled batch processing** — watches an `incoming/` folder and auto-processes new invoices via APScheduler
- ✅ **Docker deployment** — `Dockerfile` + `docker-compose.yml`

---

## Architecture

```
invoice_system/
├── app/
│   ├── config.py        # environment-variable driven settings
│   ├── logger.py         # rotating, multi-stream logging
│   ├── models.py         # SQLAlchemy ORM schema
│   ├── database.py       # DatabaseManager: CRUD, search, dashboard aggregates
│   ├── extractor.py      # InvoiceExtractor: PDF text + OCR fallback + regex field parsing
│   ├── validator.py      # InvoiceValidator: business rule validation
│   ├── classifier.py     # ExpenseClassifier: rule-based category prediction (bonus)
│   ├── processor.py      # InvoiceProcessor: orchestrates the full pipeline
│   ├── reports.py        # ReportGenerator: pandas-based report builders
│   ├── exporter.py       # DataExporter: Excel / CSV / PDF output
│   ├── scheduler.py       # BatchScheduler: scheduled batch processing (bonus)
│   └── dashboard.py       # Streamlit dashboard (UI layer)
├── tests/
│   └── test_core.py       # pytest unit tests
├── sample_invoices/        # generated sample invoice PDFs (incl. edge cases)
├── generate_sample_invoices.py
├── main.py                 # CLI entry point
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── DATABASE_SCHEMA.md
```

**Design principles applied:** layered architecture (extraction → validation →
classification → persistence → reporting), single-responsibility classes,
dependency-light core (no required external services besides Python packages),
all configuration via environment variables, and a CLI that mirrors every
dashboard capability so the system is usable headless/in CI.

---

## Setup

```bash
# 1. Clone and enter the project
cd invoice_system

# 2. Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env

# 5. Generate sample invoices (optional, for testing)
python3 generate_sample_invoices.py
```

## Running it

### Option A — Streamlit Dashboard (recommended)
```bash
streamlit run app/dashboard.py
```
Open the printed local URL. Upload PDFs from `sample_invoices/`, browse the
Dashboard tab for live KPIs and charts, search/filter/update/delete records,
generate reports, and export to Excel/CSV/PDF.

### Option B — Command-line interface
```bash
python3 main.py upload-dir sample_invoices
python3 main.py search --vendor "Acme"
python3 main.py report vendor
python3 main.py export excel
python3 main.py dashboard-stats
```

### Option C — Docker
```bash
docker compose up --build
```
Then open `http://localhost:8501`.

### Scheduled batch processing (bonus)
Drop PDFs into `data/incoming/` and run:
```bash
python3 -m app.scheduler
```
New files are picked up automatically every `BATCH_INTERVAL_MINUTES` (set in `.env`).

### Running tests
```bash
pytest tests/ -v
```

---

## Sample data

`sample_invoices/` contains 7 generated PDFs covering normal cases plus two
intentional edge cases used to demonstrate the validation/duplicate-detection
logic:
- `invoice_005_duplicate.pdf` — duplicate of `INV-1001` for the same vendor (flagged `is_duplicate=True`)
- `invoice_006_incomplete.pdf` — missing total amount (flagged `validation_status=Invalid`)

---

## Configuration (`.env`)

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///./data/invoices.db` |
| `MAX_FILE_SIZE_MB` | Upload size limit | `20` |
| `BATCH_FOLDER` | Folder watched by the scheduler | `./data/incoming` |
| `BATCH_INTERVAL_MINUTES` | Scheduler polling interval | `30` |
| `LOG_LEVEL` | Logging verbosity | `INFO` |

Switching to PostgreSQL/MySQL only requires changing `DATABASE_URL`, e.g.
`postgresql+psycopg2://user:pass@host:5432/invoices`.

---

## Extraction approach

PDFs are parsed with `pdfplumber`; field values are pulled out with a labeled
regex-pattern engine tuned to common invoice layouts ("Invoice Number:",
"Total Amount:", "Due Date:", etc.). If a PDF has no extractable text layer
(i.e. it's a scanned image), the extractor automatically falls back to OCR via
`pytesseract` + `pdf2image` when those optional packages are installed.
This keeps the core dependency footprint light while still supporting scanned
invoices for teams that need it.

---

## Known limitations / next steps

- Regex-based extraction works well for clearly-labeled invoices; highly
  irregular layouts would benefit from a trained NER/LLM-based extractor as a
  future enhancement.
- Multi-currency conversion/normalization is not implemented (currency is
  stored as detected, not converted).
- Authentication/multi-user roles are not included — this is a single-tenant
  internal tool as scoped by the task brief.

---

## Author

Umar Khan — Computer Science, Iqra University
Teyzix Core Python Development Internship (June Batch 2026)
GitHub: [umar138](https://github.com/umar138)
