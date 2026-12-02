"""
PRJ 240: ESG Campus Electricity Monitoring System
Database Module (SQLite)

Handles database creation, table schema setup, and data seeding for college electricity telemetry.
"""

import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash

DB_FILE = os.path.join(os.path.dirname(__file__), "electricity.db")

def get_connection():
    """Establish and return a connection to the SQLite database with dictionary rows."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create tables and seed initial sample college electricity records if database is new."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Campus Zones Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS campus_zones (
        zone_code TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        total_monthly_kwh INTEGER NOT NULL,
        daily_avg_kwh INTEGER NOT NULL,
        cost_per_kwh REAL NOT NULL DEFAULT 8.0,
        carbon_factor REAL NOT NULL DEFAULT 0.82
    );
    """)

    # 2. Hourly Telemetry Table (24-Hour Load Curve)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS hourly_telemetry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        zone_code TEXT NOT NULL,
        hour_time TEXT NOT NULL,
        kwh REAL NOT NULL,
        FOREIGN KEY (zone_code) REFERENCES campus_zones (zone_code)
    );
    """)

    # 3. Monthly Telemetry Table (Annual Usage)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS monthly_telemetry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        zone_code TEXT NOT NULL,
        month_name TEXT NOT NULL,
        month_index INTEGER NOT NULL,
        kwh REAL NOT NULL,
        FOREIGN KEY (zone_code) REFERENCES campus_zones (zone_code)
    );
    """)

    # 4. Zone Distribution Table (Share of total campus electricity)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS zone_distribution (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        percentage INTEGER NOT NULL,
        color TEXT NOT NULL,
        kwh_display TEXT NOT NULL
    );
    """)

    # 5. ESG Suggestions Table (Actionable interventions)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS esg_suggestions (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        icon TEXT NOT NULL,
        description TEXT NOT NULL,
        savings TEXT NOT NULL,
        impact TEXT NOT NULL
    );
    """)

    # 6. Canonical Electricity Records Table (Only added if not already existing)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS electricity_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        record_date TEXT NOT NULL,
        zone_code TEXT NOT NULL,
        building TEXT,
        month TEXT,
        usage_kwh REAL NOT NULL CHECK(usage_kwh >= 0),
        data_source TEXT DEFAULT 'demonstration',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        meter_type TEXT DEFAULT 'mains',
        dataset_id INTEGER,
        FOREIGN KEY (zone_code) REFERENCES campus_zones (zone_code),
        FOREIGN KEY (dataset_id) REFERENCES dataset_imports (id)
    );
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_records_date_zone 
    ON electricity_records(record_date, zone_code);
    """)

    # 7. Dataset Import History Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dataset_imports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        import_timestamp TEXT NOT NULL,
        status TEXT NOT NULL,
        data_source TEXT NOT NULL,
        records_received INTEGER DEFAULT 0,
        records_imported INTEGER DEFAULT 0,
        records_skipped INTEGER DEFAULT 0,
        records_rejected INTEGER DEFAULT 0,
        start_date TEXT,
        end_date TEXT,
        total_kwh REAL DEFAULT 0.0,
        zones_count INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        error_details TEXT
    );
    """)

    # 8. Persistent Application Settings Table (For server-side active dataset)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    # 9. Administrators & Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'viewer',
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Migration: Ensure is_active and role columns exist in users table
    cursor.execute("PRAGMA table_info(users)")
    user_cols = [row["name"] for row in cursor.fetchall()]
    if "is_active" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1")
    if "role" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'viewer'")

    # 10. System Audit Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        username TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT,
        ip_address TEXT
    );
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp DESC);
    """)

    # Seed and configure initial default institutional accounts:
    # admin: Administrator role
    # shriya: Viewer role
    cursor.execute("SELECT COUNT(*) FROM users WHERE LOWER(username) = 'shriya'")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, ?, 1)",
            ("shriya", generate_password_hash("shriya1234"), "viewer")
        )
    else:
        cursor.execute("UPDATE users SET role = 'viewer', is_active = 1 WHERE LOWER(username) = 'shriya'")

    cursor.execute("SELECT COUNT(*) FROM users WHERE LOWER(username) = 'admin'")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, ?, 1)",
            ("admin", generate_password_hash("ESG@2026"), "admin")
        )
    else:
        cursor.execute("UPDATE users SET role = 'admin', is_active = 1 WHERE LOWER(username) = 'admin'")

    # Migration: Ensure dataset_id exists in electricity_records
    cursor.execute("PRAGMA table_info(electricity_records)")
    columns = [row["name"] for row in cursor.fetchall()]
    if "dataset_id" not in columns:
        cursor.execute("ALTER TABLE electricity_records ADD COLUMN dataset_id INTEGER REFERENCES dataset_imports(id)")
    if "meter_type" not in columns:
        cursor.execute("ALTER TABLE electricity_records ADD COLUMN meter_type TEXT DEFAULT 'mains'")

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_records_dataset_date 
    ON electricity_records(dataset_id, record_date, zone_code);
    """)

    conn.commit()

    # Backfill legacy electricity records with their provenance dataset_id if needed
    cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE dataset_id IS NULL")
    unassigned = cursor.fetchone()[0]
    if unassigned > 0:
        cursor.execute("UPDATE electricity_records SET dataset_id = 1 WHERE data_source = 'demonstration' AND dataset_id IS NULL")
        cursor.execute("UPDATE electricity_records SET dataset_id = 17 WHERE data_source = 'uploaded_csv' AND record_date <= '2025-12-31' AND dataset_id IS NULL")
        cursor.execute("UPDATE electricity_records SET dataset_id = 19 WHERE data_source = 'uploaded_csv' AND record_date >= '2026-09-01' AND dataset_id IS NULL")
        cursor.execute("UPDATE electricity_records SET dataset_id = 19 WHERE dataset_id IS NULL AND data_source = 'uploaded_csv'")
        conn.commit()

    # Seed dataset_imports history table if empty
    cursor.execute("SELECT COUNT(*) FROM dataset_imports")
    if cursor.fetchone()[0] == 0:
        seed_dataset_imports(cursor)
        conn.commit()

    # Check if data already exists in campus_zones
    cursor.execute("SELECT COUNT(*) FROM campus_zones")
    if cursor.fetchone()[0] == 0:
        seed_data(cursor)
        conn.commit()
        print("[Database] Initialized and seeded with campus electricity records.")
    else:
        print("[Database] Tables verified. Existing data loaded.")

    # Check if electricity_records table needs initial baseline demonstration records
    cursor.execute("SELECT COUNT(*) FROM electricity_records")
    if cursor.fetchone()[0] == 0:
        seed_electricity_records(cursor)
        conn.commit()
        print("[Database] Seeded canonical demonstration records in electricity_records.")

    conn.close()

def seed_data(cursor):
    """Seed initial college electricity telemetry."""
    # Campus Zones
    zones = [
        ("all", "Entire Campus", 48250, 1608, 8.0, 0.82),
        ("academic", "Academic Block A & B", 12500, 416, 8.0, 0.82),
        ("labs", "Science & Computer Labs", 16800, 560, 8.0, 0.82),
        ("library", "Central Library", 4200, 140, 8.0, 0.82),
        ("hostel", "Student Hostels", 11250, 375, 8.0, 0.82),
        ("admin", "Admin & Auditorium", 3500, 116, 8.0, 0.82)
    ]
    cursor.executemany("""
    INSERT INTO campus_zones (zone_code, name, total_monthly_kwh, daily_avg_kwh, cost_per_kwh, carbon_factor)
    VALUES (?, ?, ?, ?, ?, ?)
    """, zones)

    # Hourly Telemetry Data mapping
    hourly_records = {
        "all": [("00:00", 28), ("02:00", 22), ("04:00", 20), ("06:00", 35), ("08:00", 85), ("10:00", 165),
                ("12:00", 190), ("14:00", 180), ("16:00", 155), ("18:00", 110), ("20:00", 85), ("22:00", 55)],
        "academic": [("00:00", 2), ("02:00", 2), ("04:00", 3), ("06:00", 8), ("08:00", 32), ("10:00", 62),
                     ("12:00", 70), ("14:00", 65), ("16:00", 50), ("18:00", 15), ("20:00", 5), ("22:00", 3)],
        "labs": [("00:00", 10), ("02:00", 10), ("04:00", 10), ("06:00", 12), ("08:00", 35), ("10:00", 68),
                 ("12:00", 82), ("14:00", 78), ("16:00", 64), ("18:00", 28), ("20:00", 18), ("22:00", 12)],
        "library": [("00:00", 1), ("02:00", 1), ("04:00", 1), ("06:00", 2), ("08:00", 12), ("10:00", 18),
                    ("12:00", 22), ("14:00", 21), ("16:00", 20), ("18:00", 24), ("20:00", 22), ("22:00", 8)],
        "hostel": [("00:00", 12), ("02:00", 7), ("04:00", 5), ("06:00", 12), ("08:00", 18), ("10:00", 8),
                   ("12:00", 6), ("14:00", 6), ("16:00", 10), ("18:00", 32), ("20:00", 42), ("22:00", 30)],
        "admin": [("00:00", 3), ("02:00", 2), ("04:00", 1), ("06:00", 1), ("08:00", 8), ("10:00", 17),
                  ("12:00", 18), ("14:00", 18), ("16:00", 12), ("18:00", 4), ("20:00", 2), ("22:00", 2)]
    }

    for zone, hours in hourly_records.items():
        for time_str, kwh in hours:
            cursor.execute("INSERT INTO hourly_telemetry (zone_code, hour_time, kwh) VALUES (?, ?, ?)",
                           (zone, time_str, kwh))

    # Monthly Telemetry Data mapping
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_records = {
        "all": [36000, 38500, 44200, 52100, 56400, 28000, 32000, 45000, 48250, 46800, 42000, 37500],
        "academic": [9200, 9800, 11500, 13800, 14500, 6000, 7500, 11800, 12500, 12100, 11000, 9500],
        "labs": [13200, 14000, 15600, 17800, 18500, 11000, 12500, 16000, 16800, 16200, 15000, 13800],
        "library": [3400, 3600, 4000, 4500, 4800, 2200, 2800, 3900, 4200, 4100, 3800, 3500],
        "hostel": [8100, 8800, 10200, 12500, 13800, 4000, 6000, 10500, 11250, 10800, 9800, 8500],
        "admin": [2100, 2300, 2900, 3500, 3800, 1800, 2000, 3100, 3500, 3400, 3100, 2700]
    }

    for zone, values in monthly_records.items():
        for idx, kwh in enumerate(values):
            cursor.execute("INSERT INTO monthly_telemetry (zone_code, month_name, month_index, kwh) VALUES (?, ?, ?, ?)",
                           (zone, months[idx], idx + 1, kwh))

    # Zone Distribution
    distribution = [
        ("Science & Computer Labs", 35, "#10b981", "16,800 kWh"),
        ("Academic Blocks A & B", 26, "#0284c7", "12,500 kWh"),
        ("Student Hostels", 23, "#f59e0b", "11,250 kWh"),
        ("Central Library", 9, "#8b5cf6", "4,200 kWh"),
        ("Admin & Auditorium", 7, "#64748b", "3,500 kWh")
    ]
    cursor.executemany("""
    INSERT INTO zone_distribution (name, percentage, color, kwh_display)
    VALUES (?, ?, ?, ?)
    """, distribution)

    # ESG Suggestions
    suggestions = [
        ("sug-1", "Smart Lab Equipment & PC Idle-Shutdown", "Technological Intervention", "💻",
         "Install automated shutdown scripts on 350+ laboratory computers and enforce master switches on testing benches post 5:00 PM.",
         "Estimated 6.5% (~3,100 kWh/mo)", "High Impact"),
        ("sug-2", "HVAC Temperature Calibration (24°C Standard)", "Operational Governance", "❄️",
         "Calibrate AC thermostats in seminar halls and staff rooms to standard 24°C instead of 18°C. Each 1°C increase saves ~6% AC power.",
         "Estimated 4.2% (~2,000 kWh/mo)", "High Impact"),
        ("sug-3", "Occupancy Sensors in Corridors & Restrooms", "Infrastructure Retrofit", "💡",
         "Deploy PIR motion detection switches in low-traffic corridors of Academic Block B and restrooms to eliminate overnight light waste.",
         "Estimated 2.8% (~1,350 kWh/mo)", "Medium Impact"),
        ("sug-4", "Solar Rooftop Net-Metering Feasibility", "Renewable Energy (E-Pillar)", "☀️",
         "Feasibility proposal for 50 kWp rooftop solar PV on Central Library roof to generate clean baseline power during peak academic daylight hours.",
         "Estimated 18.0% Clean Offset", "Long-term ESG")
    ]
    cursor.executemany("""
    INSERT INTO esg_suggestions (id, title, category, icon, description, savings, impact)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, suggestions)

def seed_electricity_records(cursor):
    """
    Seed canonical electricity records with explicit demonstration tags.
    Preserves historical baseline consistency with Jan-Mar and September figures.
    """
    # 20 canonical baseline demonstration records across 5 campus zones
    records = [
        # Jan 2026 (Month 1 Baseline)
        ("2026-01-31", "academic", "Academic Block A & B", "Jan", 9200.0, "demonstration"),
        ("2026-01-31", "labs", "Science & Computer Labs", "Jan", 13200.0, "demonstration"),
        ("2026-01-31", "library", "Central Library", "Jan", 3400.0, "demonstration"),
        ("2026-01-31", "hostel", "Student Hostels", "Jan", 8100.0, "demonstration"),
        ("2026-01-31", "admin", "Admin & Auditorium", "Jan", 2100.0, "demonstration"),
        # Feb 2026 (Month 2 Baseline)
        ("2026-02-28", "academic", "Academic Block A & B", "Feb", 9800.0, "demonstration"),
        ("2026-02-28", "labs", "Science & Computer Labs", "Feb", 14000.0, "demonstration"),
        ("2026-02-28", "library", "Central Library", "Feb", 3600.0, "demonstration"),
        ("2026-02-28", "hostel", "Student Hostels", "Feb", 8800.0, "demonstration"),
        ("2026-02-28", "admin", "Admin & Auditorium", "Feb", 2300.0, "demonstration"),
        # Mar 2026 (Month 3 Baseline)
        ("2026-03-31", "academic", "Academic Block A & B", "Mar", 11500.0, "demonstration"),
        ("2026-03-31", "labs", "Science & Computer Labs", "Mar", 15600.0, "demonstration"),
        ("2026-03-31", "library", "Central Library", "Mar", 4000.0, "demonstration"),
        ("2026-03-31", "hostel", "Student Hostels", "Mar", 10200.0, "demonstration"),
        ("2026-03-31", "admin", "Admin & Auditorium", "Mar", 2900.0, "demonstration"),
        # Current Reporting Period (September 2026 Baseline - 48,250 kWh consolidated)
        ("2026-09-30", "academic", "Academic Block A & B", "Sep", 12500.0, "demonstration"),
        ("2026-09-30", "labs", "Science & Computer Labs", "Sep", 16800.0, "demonstration"),
        ("2026-09-30", "library", "Central Library", "Sep", 4200.0, "demonstration"),
        ("2026-09-30", "hostel", "Student Hostels", "Sep", 11250.0, "demonstration"),
        ("2026-09-30", "admin", "Admin & Auditorium", "Sep", 3500.0, "demonstration")
    ]
    cursor.executemany("""
    INSERT INTO electricity_records (record_date, zone_code, building, month, usage_kwh, data_source)
    VALUES (?, ?, ?, ?, ?, ?)
    """, records)

def seed_dataset_imports(cursor):
    """Seed initial dataset import history records for traceable provenance."""
    # 1. Baseline demonstration dataset record
    cursor.execute("""
    INSERT INTO dataset_imports (
        filename, import_timestamp, status, data_source,
        records_received, records_imported, records_skipped, records_rejected,
        start_date, end_date, total_kwh, zones_count, is_active, error_details
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "campus_baseline_demonstration.csv",
        "2026-09-30 18:00:00",
        "completed",
        "demonstration",
        20, 20, 0, 0,
        "2026-01-31", "2026-09-30",
        48250.0, 5, 0, None
    ))

    # 2. Check if user-uploaded records exist in electricity_records
    cursor.execute("""
    SELECT COUNT(*), MIN(record_date), MAX(record_date), SUM(usage_kwh), COUNT(DISTINCT zone_code)
    FROM electricity_records WHERE data_source = 'uploaded_csv'
    """)
    row = cursor.fetchone()
    if row and row[0] > 0:
        cursor.execute("""
        INSERT INTO dataset_imports (
            filename, import_timestamp, status, data_source,
            records_received, records_imported, records_skipped, records_rejected,
            start_date, end_date, total_kwh, zones_count, is_active, error_details
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "campus_telemetry_upload.csv",
            "2026-10-25 12:00:00",
            "completed",
            "uploaded_csv",
            row[0], row[0], 0, 0,
            row[1], row[2],
            round(row[3] or 0.0, 2),
            row[4] or 1,
            1, None
        ))

def log_dataset_import(filename, status, data_source, records_received, records_imported,
                       records_skipped=0, records_rejected=0, start_date=None, end_date=None,
                       total_kwh=0.0, zones_count=0, is_active=1, error_details=None):
    """Safely log a dataset upload/import event into dataset_imports."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        if is_active:
            cur.execute("UPDATE dataset_imports SET is_active = 0 WHERE data_source = ?", (data_source,))
        cur.execute("""
        INSERT INTO dataset_imports (
            filename, import_timestamp, status, data_source,
            records_received, records_imported, records_skipped, records_rejected,
            start_date, end_date, total_kwh, zones_count, is_active, error_details
        ) VALUES (
            ?, datetime('now', 'localtime'), ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?
        )
        """, (
            filename, status, data_source,
            records_received, records_imported, records_skipped, records_rejected,
            start_date, end_date, round(total_kwh or 0.0, 2), zones_count,
            1 if is_active else 0, error_details
        ))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def get_all_dataset_imports():
    """Retrieve full traceable dataset import history from SQLite."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
        SELECT id, filename, import_timestamp, status, data_source,
               records_received, records_imported, records_skipped, records_rejected,
               start_date, end_date, total_kwh, zones_count, is_active, error_details
        FROM dataset_imports
        ORDER BY id DESC
        """)
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

def get_active_dataset_id():
    """Retrieve the currently active dataset ID from persistent app_settings in SQLite."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

        # If no user records exist in electricity_records, default to demonstration baseline (ID 1)
        cur.execute("SELECT COUNT(*) FROM electricity_records WHERE data_source = 'uploaded_csv'")
        user_records_count = cur.fetchone()[0]
        if user_records_count == 0:
            return 1

        cur.execute("SELECT value FROM app_settings WHERE key = 'active_dataset_id'")
        row = cur.fetchone()
        if row and row[0]:
            try:
                active_id = int(row[0])
                cur.execute("SELECT id FROM dataset_imports WHERE id = ?", (active_id,))
                if cur.fetchone():
                    cur.execute("SELECT COUNT(*) FROM electricity_records WHERE dataset_id = ?", (active_id,))
                    if cur.fetchone()[0] > 0 or active_id == 1:
                        return active_id
            except (ValueError, TypeError):
                pass

        # If not set or invalid, look for is_active = 1 in dataset_imports that has records
        cur.execute("""
            SELECT d.id FROM dataset_imports d
            WHERE d.is_active = 1 AND EXISTS (SELECT 1 FROM electricity_records e WHERE e.dataset_id = d.id)
            ORDER BY d.id DESC LIMIT 1
        """)
        row = cur.fetchone()
        if row:
            active_id = int(row[0])
        else:
            cur.execute("""
                SELECT d.id FROM dataset_imports d
                WHERE d.status = 'completed' AND EXISTS (SELECT 1 FROM electricity_records e WHERE e.dataset_id = d.id)
                ORDER BY d.id DESC LIMIT 1
            """)
            row = cur.fetchone()
            active_id = int(row[0]) if row else 1

        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('active_dataset_id', ?)", (str(active_id),))
        cur.execute("UPDATE dataset_imports SET is_active = CASE WHEN id = ? THEN 1 ELSE 0 END", (active_id,))
        conn.commit()
        return active_id
    finally:
        conn.close()

def set_active_dataset_id(dataset_id):
    """
    Persistently set the active dataset in app_settings and mark is_active in dataset_imports.
    Returns the newly active dataset metadata.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        cur.execute("SELECT id, filename, data_source FROM dataset_imports WHERE id = ?", (dataset_id,))
        imp = cur.fetchone()
        if not imp:
            raise ValueError(f"Dataset with ID #{dataset_id} does not exist.")

        cur.execute("UPDATE dataset_imports SET is_active = CASE WHEN id = ? THEN 1 ELSE 0 END", (dataset_id,))
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('active_dataset_id', ?)", (str(dataset_id),))
        conn.commit()
    finally:
        conn.close()
    return get_active_dataset_metadata(dataset_id=dataset_id)

def get_active_dataset_metadata(dataset_key=None, dataset_id=None):
    """
    Retrieve comprehensive metadata for the specified or currently active dataset.
    Prioritizes dataset_id if provided.
    Supports dataset_key ('demo', 'user', 'iitd').
    Defaults to the persistently active dataset ID from SQLite.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()

        target_id = dataset_id
        if target_id is None:
            if dataset_key == "demo":
                cur.execute("SELECT id FROM dataset_imports WHERE data_source = 'demonstration' ORDER BY id ASC LIMIT 1")
                row = cur.fetchone()
                target_id = row[0] if row else 1
            elif dataset_key == "user":
                # Check if current active dataset is a user upload
                cur.execute("SELECT value FROM app_settings WHERE key = 'active_dataset_id'")
                sett = cur.fetchone()
                if sett:
                    cur.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (int(sett[0]),))
                    curr_imp = cur.fetchone()
                    if curr_imp and curr_imp["data_source"] == "uploaded_csv":
                        target_id = curr_imp["id"]

                if target_id is None:
                    # Find latest uploaded dataset
                    cur.execute("SELECT id FROM dataset_imports WHERE data_source = 'uploaded_csv' AND status = 'completed' ORDER BY id DESC LIMIT 1")
                    row = cur.fetchone()
                    if row:
                        target_id = row[0]
                    else:
                        # No user dataset exists yet
                        return {
                            "dataset_id": None,
                            "dataset_key": "user",
                            "dataset_name": "No File Uploaded",
                            "data_source_type": "Uploaded Dataset (Empty)",
                            "data_source": "uploaded_csv",
                            "import_time": "Awaiting Upload",
                            "records_received": 0,
                            "records_imported": 0,
                            "records_skipped": 0,
                            "records_rejected": 0,
                            "start_date": None,
                            "end_date": None,
                            "date_range": "No telemetry uploaded yet",
                            "total_kwh": 0.0,
                            "all_time_kwh": 0.0,
                            "zones_count": 0,
                            "zones_list": [],
                            "status": "Awaiting Telemetry Upload",
                            "is_active": False,
                            "is_empty": True
                        }
            else:
                # Neither specified: retrieve persistently active dataset
                cur.execute("SELECT value FROM app_settings WHERE key = 'active_dataset_id'")
                row = cur.fetchone()
                if row and row[0]:
                    try:
                        target_id = int(row[0])
                    except (ValueError, TypeError):
                        target_id = None
                if target_id is None:
                    cur.execute("SELECT id FROM dataset_imports WHERE is_active = 1 ORDER BY id DESC LIMIT 1")
                    row = cur.fetchone()
                    target_id = row[0] if row else 1

        # Retrieve import info for target_id
        cur.execute("SELECT * FROM dataset_imports WHERE id = ?", (target_id,))
        imp = cur.fetchone()
        if not imp:
            # Fallback to demo
            cur.execute("SELECT * FROM dataset_imports ORDER BY id ASC LIMIT 1")
            imp = cur.fetchone()

        if not imp:
            # Absolute fallback if table empty
            return {
                "dataset_id": 1,
                "dataset_key": "demo",
                "dataset_name": "campus_baseline_demonstration.csv",
                "data_source_type": "Demonstration Dataset",
                "data_source": "demonstration",
                "import_time": "2026-09-30 18:00:00",
                "records_received": 20,
                "records_imported": 20,
                "records_skipped": 0,
                "records_rejected": 0,
                "start_date": "2026-01-31",
                "end_date": "2026-09-30",
                "date_range": "2026-01-31 to 2026-09-30",
                "total_kwh": 48250.0,
                "all_time_kwh": 166950.0,
                "zones_count": 5,
                "zones_list": ["academic", "labs", "library", "hostel", "admin"],
                "status": "Active (Demonstration Baseline)",
                "is_active": True,
                "is_empty": False
            }

        # Query electricity_records specifically for target_id
        cur.execute("""
            SELECT COUNT(*), MIN(record_date), MAX(record_date), SUM(usage_kwh), COUNT(DISTINCT zone_code)
            FROM electricity_records WHERE dataset_id = ?
        """, (imp["id"],))
        rec_stats = cur.fetchone()
        cnt = rec_stats[0] if rec_stats else 0

        cur.execute("SELECT DISTINCT zone_code FROM electricity_records WHERE dataset_id = ?", (imp["id"],))
        zones = [r[0] for r in cur.fetchall()]

        # If it's the demonstration baseline, reporting period total is 48250.0 kWh
        is_demo = (imp["data_source"] == "demonstration")
        total_kwh = 48250.0 if is_demo else round(rec_stats[3] or 0.0, 2)
        all_time_kwh = round(rec_stats[3] or (166950.0 if is_demo else 0.0), 2)
        start_date = rec_stats[1] or imp["start_date"]
        end_date = rec_stats[2] or imp["end_date"]
        date_range = f"{start_date} to {end_date}" if (start_date and end_date) else ("September 2026 Baseline" if is_demo else "N/A")

        calendar_days = 30
        if start_date and end_date:
            try:
                from datetime import datetime as _dt
                d1 = _dt.strptime(start_date, "%Y-%m-%d").date()
                d2 = _dt.strptime(end_date, "%Y-%m-%d").date()
                calendar_days = max(1, (d2 - d1).days + 1)
            except Exception:
                calendar_days = 30

        active_id_setting = None
        try:
            cur.execute("SELECT value FROM app_settings WHERE key = 'active_dataset_id'")
            row_s = cur.fetchone()
            if row_s and row_s[0]:
                active_id_setting = int(row_s[0])
        except Exception:
            pass

        is_currently_active = (imp["id"] == active_id_setting) if active_id_setting is not None else bool(imp["is_active"])
        status_text = "Active & Synchronized" if is_currently_active else "Inactive (Historical)"
        if is_demo:
            status_text = "Active (Demonstration Baseline)" if is_currently_active else "Demonstration Baseline"

        fname_lower = (imp["filename"] or "").lower()
        if is_demo:
            ds_type = "Demonstration Dataset"
        elif "synthetic" in fname_lower or "prototype" in fname_lower or "reviewer" in fname_lower:
            ds_type = "Synthetic Academic Prototype Dataset"
        else:
            ds_type = "Uploaded Campus Dataset"

        return {
            "dataset_id": imp["id"],
            "dataset_key": "demo" if is_demo else "user",
            "dataset_name": imp["filename"],
            "data_source_type": ds_type,
            "data_source": imp["data_source"],
            "import_time": imp["import_timestamp"],
            "records_received": imp["records_received"] if imp["records_received"] else cnt,
            "records_imported": imp["records_imported"] if imp["records_imported"] else cnt,
            "records_skipped": imp["records_skipped"] or 0,
            "records_rejected": imp["records_rejected"] or 0,
            "start_date": start_date,
            "end_date": end_date,
            "date_range": date_range,
            "calendar_days": calendar_days,
            "total_kwh": total_kwh,
            "all_time_kwh": total_kwh,
            "zones_count": rec_stats[4] or len(zones),
            "zones_list": zones,
            "status": status_text,
            "is_active": is_currently_active,
            "is_empty": (cnt == 0 and not is_demo)
        }
    finally:
        conn.close()

def get_all_users():
    """Retrieve all user accounts (omitting sensitive password hashes)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, role, is_active, created_at FROM users ORDER BY id ASC")
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

def get_user_by_username(username):
    """Retrieve user credentials and profile by username with alias support."""
    if not username:
        return None
    conn = get_connection()
    try:
        cur = conn.cursor()
        cleaned = username.strip().lower()
        cur.execute(
            "SELECT id, username, password_hash, role, is_active, created_at FROM users WHERE LOWER(username) = ?",
            (cleaned,)
        )
        row = cur.fetchone()
        if not row and cleaned == "shreya":
            cur.execute(
                "SELECT id, username, password_hash, role, is_active, created_at FROM users WHERE LOWER(username) = 'shriya'"
            )
            row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_user_by_id(user_id):
    """Retrieve user account by ID."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, password_hash, role, is_active, created_at FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def create_user(username, password_hash, role="viewer"):
    """Create a new user account (role can be 'admin' or 'viewer')."""
    role_clean = role.strip().lower() if role else "viewer"
    if role_clean not in ("admin", "viewer"):
        role_clean = "viewer"
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password_hash, role, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
            (username.strip().lower(), password_hash, role_clean, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
        user_id = cur.lastrowid
        return {"id": user_id, "username": username.strip().lower(), "role": role_clean, "is_active": 1}
    finally:
        conn.close()

def delete_user(user_id):
    """Delete an administrator or viewer account by ID with last-admin protection."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, role, is_active FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        if not row:
            return False, "User not found."
        if row["role"] == "admin" and row["is_active"] == 1:
            cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?", (user_id,))
            remaining = cur.fetchone()[0]
            if remaining < 1:
                return False, "Cannot delete the last active administrator account."
        cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return True, "User deleted successfully."
    finally:
        conn.close()

def update_user_role(user_id, new_role):
    """Update role for a user account with safety checks."""
    role_clean = new_role.strip().lower() if new_role else ""
    if role_clean not in ("admin", "viewer"):
        return False, "Invalid role specified. Role must be 'admin' or 'viewer'."
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, role, is_active FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        if not row:
            return False, "User not found."
        if row["role"] == "admin" and role_clean != "admin" and row["is_active"] == 1:
            cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?", (user_id,))
            remaining = cur.fetchone()[0]
            if remaining < 1:
                return False, "Cannot demote the last active administrator."
        cur.execute("UPDATE users SET role = ? WHERE id = ?", (role_clean, user_id))
        conn.commit()
        return True, f"User role updated to {role_clean}."
    finally:
        conn.close()

def update_user_status(user_id, is_active):
    """Activate or deactivate user account with last-admin protection."""
    is_active_int = 1 if is_active else 0
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, role, is_active FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        if not row:
            return False, "User not found."
        if row["role"] == "admin" and is_active_int == 0:
            cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?", (user_id,))
            remaining = cur.fetchone()[0]
            if remaining < 1:
                return False, "Cannot deactivate the last active administrator."
        cur.execute("UPDATE users SET is_active = ? WHERE id = ?", (is_active_int, user_id))
        conn.commit()
        return True, f"User status updated to {'active' if is_active_int else 'inactive'}."
    finally:
        conn.close()

def count_active_admins():
    """Count total active administrator accounts."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1")
        return cur.fetchone()[0]
    finally:
        conn.close()

def count_users():
    """Count total user accounts."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        return cur.fetchone()[0]
    finally:
        conn.close()

def get_or_create_secret_key():
    """Retrieve or generate persistent Flask secret key."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        cur.execute("SELECT value FROM app_settings WHERE key = 'flask_secret_key'")
        row = cur.fetchone()
        if row and row["value"]:
            return row["value"]
        import secrets
        new_key = secrets.token_hex(32)
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('flask_secret_key', ?)", (new_key,))
        conn.commit()
        return new_key
    finally:
        conn.close()

def log_audit(username, action, details="", ip_address=""):
    """Record an institutional security/activity event in the audit trail."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "INSERT INTO audit_logs (timestamp, username, action, details, ip_address) VALUES (?, ?, ?, ?, ?)",
            (ts, str(username or "system"), str(action), str(details or ""), str(ip_address or ""))
        )
        conn.commit()
        return cur.lastrowid
    except Exception as e:
        print(f"[Audit Log Error] Failed to write audit event: {e}")
        return None
    finally:
        conn.close()

def get_audit_logs(limit=200):
    """Retrieve recent system audit trail events."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, timestamp, username, action, details, ip_address FROM audit_logs ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()
