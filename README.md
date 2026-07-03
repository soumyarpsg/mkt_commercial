# Spencer's Retail Limited — Marketing Commercial Approval Dashboard

A production-ready, fully offline internal web application for the Marketing and
Commercial teams: post activities, request and compare vendor quotations, track
the 11-stage approval workflow, manage rate cards and vendors, upload proof of
work, and export reports — with every date shown as **DD-MM-YYYY**.

Built with **Flask + SQLAlchemy + SQLite** (portable to SQL Server, PostgreSQL
or MySQL via a single environment variable) and **Bootstrap 5, jQuery,
DataTables, Chart.js, Select2, SweetAlert2, Font Awesome and Poppins** — all
bundled locally in `static/vendor/`, so the app runs with **no internet
connection and no paid APIs**. There is **no login** — it opens straight into
the dashboard.

---

## 1. Installation

Requires Python 3.10+.

```bash
cd spencers
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt

# Optional but recommended: load realistic Spencer's sample data
python seed.py

python run.py
```

Open **http://127.0.0.1:5000** — the dashboard loads immediately.

- `PORT=8080 python run.py` — run on another port.
- `FLASK_DEBUG=1 python run.py` — auto-reload during development.
- `python seed.py` can be re-run at any time; it wipes and regenerates demo data.

### Switching databases later

The schema uses plain SQLAlchemy, so pointing at another database is one line:

```bash
export DATABASE_URL="postgresql://user:pass@host/dbname"
# or mssql+pyodbc://..., mysql+pymysql://...
python run.py
```

---

## 2. Module guide

| Module | Where | Highlights |
|---|---|---|
| **Dashboard** | `/` | 12 KPI cards, 7 charts (monthly, region, vendor, material usage, cost comparison, commercial approval status, completion trend), recent/upcoming/delayed widgets, mini calendar, sticky notes, recent files. Auto-refreshes every 30 s. |
| **Activity List** | `/activities/` | DataTable with every commercial column (vendors, codes, L1 vendor, approved vendor, approved/lowest/difference/savings), advanced filters (region, store, category, status, date range), row actions: View, Edit, Delete, Duplicate, Download BAQ, Upload Proof, Timeline, Comments. |
| **Post Activity** | `/activities/new` | Auto ID (`MKT-2026-000001`), duplicate detection, searchable dropdowns (vendor search shows code, name, phone, email), unlimited material rows with add/duplicate/delete, auto-filled rates from the rate card, live lowest-vendor comparison when the selected rate is above L1, overall vs element-wise quotation toggle, drag-and-drop uploads (artwork, PO, references, documents, Excel), Save Draft / Submit / Reset with auto-save. |
| **Activity Detail** | `/activities/<id>` | Commercial summary, 11-stage workflow timeline with **Mark Complete / Undo** and timestamps + remarks, cancel & reschedule, proof-of-work gallery and timeline views, comments, printable summary. |
| **Calendar** | `/activities/calendar` | Month view of activities by required date. |
| **Rate Cards** | `/ratecards/` | CRUD, Excel import/export, and a **lowest / 2nd lowest / 3rd lowest** vendor comparison tool. |
| **Vendors** | `/vendors/` | Full vendor master (code, name, GST, PAN, phone, email, address, region, category) with Excel import/export. |
| **Materials** | `/masters/materials` | Material master with categories and default units, Excel import/export. |
| **Reports** | `/reports/` | Daily / weekly / monthly / vendor / region / material reports with preview and **Excel, PDF, CSV** downloads, plus **one-click backup & restore** of the database. |
| **Audit Trail** | `/reports/audit` | Every action logged with date, time, activity and remarks (no usernames — the app has no login). |
| **Master Data** | `/masters/` | Regions, stores, departments, categories, units, material categories, activity types, campaigns and elements. |

### Business rules baked in

- **All dates are DD-MM-YYYY**, everywhere: screens, tables, Excel, PDF, filenames.
- **Commercial Approval TAT is entered manually** (e.g. “4 Hours”, “2 Days”) and never calculated by the system.
- **BAQ Excel** downloads as `ActivityName_Quotation_RequiredDate.xlsx`.
- Workflow: Quotation Requested → Quotation Submitted → Commercial Approval Pending → Commercial Approval Completed → Department Head Approval Pending → Department Head Approval Completed → Creative Sent to Vendor → Work Started → Work Completed → Proof Uploaded → Closed.
- Completing **Proof Uploaded** happens automatically when proof files are added; completing **Closed** marks the activity **Completed**.
- Savings = quoted total − approved total; Difference = approved total − lowest total (highlighted in red when approved > lowest).

---

## 3. Project layout

```
spencers/
├── run.py                  # entry point
├── seed.py                 # demo data generator
├── requirements.txt
├── app/
│   ├── __init__.py         # app factory, DB config
│   ├── models.py           # all SQLAlchemy models
│   ├── utils.py            # DD-MM-YYYY helpers, audit, Excel builders
│   └── routes/             # blueprints: dashboard, activities, vendors,
│                           # ratecards, masters, reports
├── templates/              # Jinja pages (base + one per module)
├── static/
│   ├── css/style.css       # Spencer's red/orange theme
│   ├── js/app.js           # shared helpers
│   ├── vendor/             # offline Bootstrap, jQuery, DataTables, Chart.js,
│   │                       # Select2, SweetAlert2, Font Awesome, Poppins
│   └── uploads/            # artwork / proofs / documents
└── backups/                # one-click database backups
```

## 4. Notes

- Uploads are stored under `static/uploads/` and served directly; back them up
  along with the database if needed.
- Excel import templates: export first, edit the file, and re-import — headers
  are matched case-insensitively.
- The app is intended for a trusted internal network (no authentication by design).
