# PRJ 240: Development of Systems for Effective Environmental, Social and Governance (ESG) Intervention in Higher Education

### Application: ESG Campus Electricity Monitoring System
**Selected Domain:** Environmental Pillar (E) — Higher Education Electricity Consumption, Energy Conservation, and Scope 2 Emissions  
**Project Identifier:** PRJ 240  
**Implementation Architecture:** Python Flask REST API · SQLite Database · Scikit-Learn Machine Learning · ReportLab Institutional PDF Engine · HTML5 / CSS3 / Vanilla JavaScript · Chart.js Visualizations  
**Default Server Binding:** `http://127.0.0.1:5000`

---

## 1. Executive Summary & Academic Context

Higher education campuses represent complex micro-urban environments containing lecture theatres, energy-intensive science laboratories, high-density residential student hostels, air-conditioned central libraries, and administrative blocks. Under the **Environmental, Social, and Governance (ESG)** framework—specifically aligning with **UN Sustainable Development Goal 7** (*Affordable and Clean Energy*) and **SDG 13** (*Climate Action*)—monitoring and managing campus electricity consumption is critical for institutional sustainability, carbon disclosure, and fiscal governance.

The **PRJ 240 ESG Campus Electricity Monitoring System** is an end-to-end institutional software prototype designed to provide:
1. **Centralized Telemetry Ingestion & Isolation:** Traceable CSV and ZIP batch upload workflows with cryptographic database tracking (`import_history`), ensuring multi-dataset isolation without accidental aggregation.
2. **Explainable KPI Metrics:** Clear, auditable breakdowns for Total Electricity Consumption ($kWh$), Daily Average ($kWh/\text{day}$), Commercial Projected Cost ($\text{Rs. } 8.00/kWh$), and Scope 2 Greenhouse Gas Emissions ($0.82\ kg\ CO_2/kWh$).
3. **Rigorous Machine Learning Forecasting:** Comparative monthly regression utilizing **Seasonal Harmonic Regression** ($t + \text{harmonics}$) evaluated against a **Baseline Ordinary Least Squares (OLS)** model on chronological train/test partitions.
4. **Statistical Outlier Detection:** Automated daily and off-hour anomaly identification using $|z| \ge 2.50\sigma$ thresholding, accompanied by a reproducible **Synthetic Benchmark Testbed** ($N=100$) providing transparent supervised metrics (Accuracy, Precision, Recall, F1-Score).
5. **Role-Based Access Control (RBAC):** Server-enforced authorization distinguishing institutional **Administrators** from read-only **Viewers**, supported by tamper-resistant security audit trails.
6. **Executive Monthly Reporting:** Automated 2-page publication-grade PDF reporting engineered via **ReportLab**, compliant with Unicode glyph rendering and academic disclosure standards.

---

## 2. System Architecture

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                   CLIENT TIER (BROWSER)                                │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │  Responsive HTML5 · Modern CSS3 (Dark/Light Modes) · Vanilla ES6 JavaScript    │   │
│   │  Multi-Page Tabbed Views: Dashboard, Zones, Load Trends, ML Forecast, Anomaly, │   │
│   │  Model Evaluation, ESG Interventions · Dynamic Chart.js Load Profiles          │   │
│   └────────────────────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ HTTP / JSON REST API
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              APPLICATION SERVER (FLASK 3.1)                            │
│  Runs on http://127.0.0.1:5000 (Protected Root, Whitelist-Only Static Asset Serving)   │
│  ┌───────────────────────┐  ┌───────────────────────┐  ┌────────────────────────────┐  │
│  │ Authentication & RBAC │  │  Data & KPI Engine    │  │   PDF Generation Engine    │  │
│  │ · Session Management  │  │  · calculations.py    │  │   · reports_pdf.py         │  │
│  │ · CSRF Origin Checks  │  │  · Explanations & Math│  │   · ReportLab TrueType     │  │
│  │ · Security Decorators │  │  · Metric Formulations│  │   · 2-Page Executive Brief │  │
│  └───────────────────────┘  └───────────────────────┘  └────────────────────────────┘  │
│                                            │                                           │
│                                            ▼ Imports Models                            │
│                             ┌───────────────────────────────┐                          │
│                             │     AI & ML Engine (ai_model) │                          │
│                             │ · Seasonal Harmonic Regressor │                          │
│                             │ · Baseline OLS Model          │                          │
│                             │ · Statistical Z-Score Anomaly │                          │
│                             │ · Dynamic Synthetic Benchmark │                          │
│                             └───────────────────────────────┘                          │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ Parameterized SQL Queries (sqlite3)
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                DATABASE LAYER (SQLITE 3)                               │
│                                      electricity.db                                    │
│   ┌───────────────────────┬─────────────────────────┬──────────────────────────────┐   │
│   │ users                 │ import_history          │ electricity_records          │   │
│   │ · id, username        │ · id, filename          │ · id, dataset_id, date       │   │
│   │ · password_hash       │ · records_imported      │ · zone, usage_kwh, peak_kw   │   │
│   │ · role, is_active     │ · is_active, status     │ · data_source                │   │
│   ├───────────────────────┼─────────────────────────┼──────────────────────────────┤   │
│   │ audit_logs            │ app_settings            │ baseline_demonstration       │   │
│   │ · timestamp, username │ · setting_key           │ · zone_distribution          │   │
│   │ · action, details, ip │ · setting_value         │ · campus_zones, suggestions  │   │
│   └───────────────────────┴─────────────────────────┴──────────────────────────────┘   │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Directory Structure

```
PRJ240_ESG_PROJECT/
├── server.py               # Main Flask application, routing, authentication, RBAC, static asset whitelist
├── database.py             # SQLite database migrations, schema definitions, user management, audit logging
├── calculations.py         # Institutional KPI computations, substituted arithmetic, cost & carbon formulas
├── ai_model.py             # Machine learning forecasting, seasonal harmonic regression, benchmark evaluation
├── reports_pdf.py          # ReportLab 2-page PDF generator with Unicode TrueType typography & disclosures
├── electricity.db          # Centralized SQLite database storing active telemetry (Dataset 153: 10,650 rows)
├── index.html              # Single Page Application HTML markup across 7 separate analytical views
├── css/
│   └── style.css           # Institutional emerald green styling, CSS variables, dark/light theme support
├── js/
│   ├── app.js              # Frontend controller, Chart.js rendering, modal event handling, RBAC DOM toggles
│   └── data.js             # Local fallback data layer for graceful offline degradation
├── requirements.txt        # Exact tested Python dependencies
└── README.md               # Comprehensive academic project documentation
```

---

## 4. Installation and Setup

### Prerequisites
- Python 3.10, 3.11, 3.12, 3.13, or 3.14 (64-bit)
- Standard web browser (Google Chrome, Microsoft Edge, Mozilla Firefox)

### Step 1: Clone or Navigate to Project Directory
```powershell
cd "C:\Users\Shriya Narayan\Documents\PRJ240_ESG_PROJECT"
```

### Step 2: Install Required Dependencies
Install the tested runtime dependencies via `pip`:
```powershell
pip install -r requirements.txt
```

### Step 3: Launch the Flask Backend Server
The server is strictly configured to execute on port `5000`:
```powershell
python server.py
```
*Expected Server Output:*
```
 * Serving Flask app 'server'
 * Debug mode: off
 * Running on http://127.0.0.1:5000
```

### Step 4: Access the Application
Open your web browser and navigate to:
```
http://127.0.0.1:5000
```
Unauthenticated requests are automatically redirected to `http://127.0.0.1:5000/login`.

---

## 5. Role-Based Access Control (RBAC) & User Management

The application enforces a **Centralized Institutional Electricity Database** where all users share the authoritative telemetry, but access to state-changing and administrative capabilities is strictly gated by role.

### Permission Matrix

| Feature / Action / Endpoint | Administrator (`admin`) | Viewer (`shriya` / `shreya`) |
|:---|:---:|:---:|
| Campus Dashboard & KPI Overview | Yes | Yes |
| Zone Distribution & Facility Analysis | Yes | Yes |
| Load Trends & Historical Charts | Yes | Yes |
| Predictive Analytics (Seasonal ML) | Yes | Yes |
| Anomaly Detection & Alerts | Yes | Yes |
| Model Evaluation & Synthetic Benchmark | Yes | Yes |
| ESG Conservation Pathways | Yes | Yes |
| Download Monthly PDF Report | Yes | Yes |
| Theme Toggle (Dark / Light) | Yes | Yes |
| Upload Telemetry (CSV / ZIP) | Yes | **Blocked (HTTP 403)** |
| Switch Active Dataset (`/api/dataset/activate`) | Yes | **Blocked (HTTP 403)** |
| Manage User Accounts (`/api/admin/users`) | Yes | **Blocked (HTTP 403)** |
| View System Security Audit Log (`/api/audit/logs`) | Yes | **Blocked (HTTP 403)** |
| Delete Administrator Accounts | Yes | **Blocked (HTTP 403)** |

### User Accounts & Secure Initialization
Existing database accounts are preserved with secure cryptographic password hashes:

| Username | System Role | Default Password | Description |
|:---|:---:|:---:|:---|
| `admin` | **Administrator** | `ESG@2026` | Full institutional administrative authority. |
| `shriya` | **Viewer** | `shriya1234` | Read-only academic viewer. |
| `shreya` | *Alias to `shriya`* | `shriya1234` | Automatic username alias resolving to `shriya`. |

### Security Safeguards
1. **Password Hashing:** Passwords are never stored in plaintext. Passwords are hashed and verified using Werkzeug's PBKDF2/SHA-256 implementation (`generate_password_hash` and `check_password_hash`).
2. **Persistent Flask Secret Key:** Rather than generating an ephemeral random key on server restart (which invalidates active sessions), a 64-character cryptographically secure hex key is persisted in the SQLite `app_settings` table.
3. **Session Hardening:** Cookies are delivered with `HttpOnly=True`, `SameSite="Lax"`, and a 12-hour session lifetime. Logging out immediately calls `session.clear()`.
4. **Last Administrator Protection:** The backend explicitly prevents deleting, deactivating, or demoting the last active administrator, preventing institutional lockout.
5. **CSRF & Origin Verification:** State-changing requests (`POST`, `PUT`, `DELETE`) require verifying that the request `Origin` or `Referer` header matches the trusted server host.
6. **Immutable Audit Trail:** All authentication events (`LOGIN_SUCCESS`, `LOGIN_FAILED`, `LOGOUT`), dataset operations (`UPLOAD_CSV`, `ACTIVATE_DATASET`), user management changes (`CREATE_USER`, `UPDATE_ROLE`), and unauthorized access attempts (`ACCESS_DENIED`) are permanently recorded in the `audit_logs` SQLite table.

---

## 6. Static File Serving Security Hardening

To prevent directory traversal and unauthorized access to sensitive application files:
- The default Flask static handler is disabled (`Flask(__name__, static_folder=None)`).
- Static assets are routed through a hardened `serve_static()` endpoint.
- Direct downloads of `.db`, `.sqlite`, `.py`, `.pyc`, `.bak`, `.csv`, `.zip`, `.env`, and hidden files (`.*`) are strictly blocked with `HTTP 404/403`.
- Path traversal sequences (`..`) are rejected immediately.
- Only explicitly whitelisted assets (`css/style.css`, `js/app.js`, `js/data.js`, `favicon.ico`, `images/*`, `assets/*`) are served to web clients.

---

## 7. Machine Learning & Statistical Methodology

The machine learning subsystem in `ai_model.py` provides transparent, explainable algorithms suited for academic review:

### A. Monthly Forecasting: Seasonal Harmonic Regression vs. Baseline OLS
Campus electricity load exhibits pronounced seasonal oscillation driven by academic calendar cycles, summer air conditioning, and winter lighting/heating requirements.
- **Data Partition:** 70 monthly chronological observations partitioned into **56 training months** and **14 held-out test months**.
- **Baseline OLS Model:**
  $$\widehat{y}(t) = \beta_0 + \beta_1 t$$
- **Seasonal Harmonic Regression Model:**
  $$\widehat{y}(t) = \beta_0 + \beta_1 t + \sum_{k=1}^{2} \left[ \alpha_k \sin\left(\frac{2\pi k m}{12}\right) + \beta_k \cos\left(\frac{2\pi k m}{12}\right) \right]$$
  where $t$ is the elapsed monthly time index and $m \in \{1, \dots, 12\}$ is the calendar month index.
- **Evaluation Metrics:** Evaluated strictly against the held-out 14-month test partition without artificial metric clamping:
  - $R^2$ Score (Coefficient of Determination)
  - Mean Absolute Error (MAE in $kWh$)
  - Mean Absolute Percentage Error (MAPE in $\%$)
  - Root Mean Square Error (RMSE in $kWh$)
  - Authentic fitted equations with published numerical coefficients.

### B. Daily Anomaly Detection
Daily consumption across monitored zones is scanned using a standard normal distribution z-score:
$$z = \frac{x_i - \mu}{\sigma}$$
Observations with $|z| \ge 2.50\sigma$ are flagged as statistical anomalies, distinguishing off-hour equipment idle drain from peak operational demand surges.

### C. Synthetic Benchmark Classification Evaluation
Because raw institutional telemetry lacks ground-truth operational fault logs, reporting supervised classification metrics directly against unlabelled telemetry would fabricate ground truth. 
To maintain scientific reporting integrity:
- **Active Dataset Mode:** Explicitly marked *"Not Evaluated — Unlabelled Telemetry Dataset"*.
- **Synthetic Benchmark Testbed:** A reproducible, simulated benchmark ($N=100$ held-out test samples with 85 normal and 15 injected anomalies, seed 42) processed through the identical $|z| \ge 2.50\sigma$ detection engine:
  - $\text{True Positives (TP)} = 12$
  - $\text{True Negatives (TN)} = 84$
  - $\text{False Positives (FP)} = 1$
  - $\text{False Negatives (FN)} = 3$
  - $\text{Accuracy} = 96.0\%$
  - $\text{Precision} = 92.3\%$
  - $\text{Recall} = 80.0\%$
  - $\text{F1-Score} = 0.8571$
  - Transparent step-by-step arithmetic shown in the UI.

---

## 8. Institutional PDF Report Generation

The reporting module (`reports_pdf.py`) compiles an executive 2-page monthly summary report utilizing **ReportLab**:
- **Unicode Typography:** Employs registered TrueType fonts to eliminate black rectangle glyphs, correctly rendering the Indian Rupee symbol ($\text{Rs. }$) and chemical subscripts ($CO_2e$).
- **Strict 2-Page Constraint:** Layout, spacing, table paddings, and heading sizes are precisely bounded to prevent spilling onto a third page.
- **Academic Disclosures:** Clearly identifies telemetry as simulated academic prototype data, framing utility tariffs ($\text{Rs. } 8.00/kWh$), grid carbon intensity ($0.82\ kg\ CO_2/kWh$), and 50 kWp solar PV offset scenarios as configurable illustrative baseline assumptions.

---

## 9. Verification & Testing

The project includes automated regression and API test suites. To execute all unit and integration tests:
```powershell
python -m unittest discover -p "test_*.py"
```

---

## 10. Academic Project Review Checklist

When presenting this project to academic reviewers:
1. **Explain the ESG Governance (G) Role:** Highlight role-based access control, persistent cryptographic secret keys, and immutable audit logs that prevent unauthorized tampering with environmental disclosures.
2. **Demonstrate Environmental (E) Interventions:** Show the five targeted conservation pathways (HVAC setpoint optimization, LED retrofits, laboratory equipment scheduling, solar PV integration, and student hostel energy awareness campaigns).
3. **Showcase Explainable AI:** Navigate to **Model Evaluation & Metrics** to display the seasonal harmonic equation with genuine fitted coefficients and the reproducible 100-sample benchmark confusion matrix.
4. **Highlight Data Integrity:** Point out that the active dataset (10,650 rows across 5 zones) is isolated in SQLite and that unlabelled telemetry is never deceptively claimed as supervised ground-truth.
