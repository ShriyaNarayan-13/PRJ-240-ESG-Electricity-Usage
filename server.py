"""
PRJ 240: Development of Systems for Effective ESG Intervention
in Higher Education

Backend REST API Server (Python + Flask + SQLite)
Features:
- Secure login and logout
- Campus electricity telemetry
- ESG KPIs and analytics
- Zone-wise consumption
- AI insights and recommendations
"""

import os
import csv
import io
import zipfile
import secrets
from datetime import datetime

from functools import wraps
from flask import (
    Flask,
    jsonify,
    request,
    send_from_directory,
    Response,
    session,
    redirect,
    abort,
    g
)
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

import database
import ai_model
import calculations
import reports_pdf


# --------------------------------------------------
# 1. INITIALIZE APPLICATION & PERSISTENT SECURITY
# --------------------------------------------------

# Disable unrestricted default static file serving from root
app = Flask(__name__, static_folder=None)

# Initialize database schema, active dataset, and roles
database.init_db()

# Persistent secret key from environment or SQLite app_settings
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or database.get_or_create_secret_key()

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,  # Local development using HTTP; browser accepts over localhost
    PERMANENT_SESSION_LIFETIME=1800
)

CORS(app, supports_credentials=True)


# --------------------------------------------------
# 2. AUTHENTICATION & ROLE-BASED ACCESS CONTROL (RBAC)
# --------------------------------------------------

def get_current_user():
    """
    Verify session and retrieve fresh user record from SQLite.
    Evicts inactive or deleted users immediately.
    """
    if not session.get("authenticated") or not session.get("username"):
        return None
    username = session.get("username")
    user = database.get_user_by_username(username)
    if not user or user.get("is_active") != 1:
        # Inactive or deleted user! Invalidate session immediately
        session.clear()
        return None
    # Keep session role and ID synchronized with database
    session["role"] = user["role"]
    session["user_id"] = user["id"]
    return user


def login_required(f):
    """Decorator requiring an active authenticated user session."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({
                    "status": "error",
                    "message": "Authentication required. Please log in."
                }), 401
            return redirect("/login")
        g.current_user = user
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator requiring active administrator role."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({
                    "status": "error",
                    "message": "Authentication required. Please log in."
                }), 401
            return redirect("/login")
        if user.get("role") != "admin":
            database.log_audit(
                user.get("username"),
                "ACCESS_DENIED",
                f"Unauthorized attempt to access administrator endpoint: {request.path}",
                request.remote_addr
            )
            return jsonify({
                "status": "error",
                "message": "Forbidden: Administrator privileges required."
            }), 403
        g.current_user = user
        return f(*args, **kwargs)
    return decorated_function


@app.route("/login", methods=["GET"])
def serve_login():
    """Display the login page."""
    if session.get("authenticated") and get_current_user():
        return redirect("/")
    return send_from_directory(".", "login.html")


@app.route("/api/login", methods=["POST"])
def login():
    """Authenticate user strictly against database and establish session."""
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")

    if not isinstance(username, str) or not isinstance(password, str):
        database.log_audit("unknown", "LOGIN_FAILED", "Malformed login payload", request.remote_addr)
        return jsonify({
            "status": "error",
            "message": "Invalid login details."
        }), 400

    username_clean = username.strip().lower()

    # Authenticate strictly against database records
    db_user = database.get_user_by_username(username_clean)
    if not db_user or db_user.get("is_active") != 1:
        database.log_audit(
            username_clean or "unknown",
            "LOGIN_FAILED",
            "Invalid username or inactive user attempt",
            request.remote_addr
        )
        return jsonify({
            "status": "error",
            "message": "Invalid username or password."
        }), 401

    if not check_password_hash(db_user["password_hash"], password):
        database.log_audit(
            db_user["username"],
            "LOGIN_FAILED",
            "Invalid password attempt",
            request.remote_addr
        )
        return jsonify({
            "status": "error",
            "message": "Invalid username or password."
        }), 401

    # Login successful
    session.clear()
    session["authenticated"] = True
    session["user_id"] = db_user["id"]
    session["username"] = db_user["username"]
    session["role"] = db_user["role"]
    session["csrf_token"] = secrets.token_hex(24)
    session.permanent = True

    database.log_audit(
        db_user["username"],
        "LOGIN_SUCCESS",
        f"User authenticated successfully as {db_user['role']}",
        request.remote_addr
    )

    return jsonify({
        "status": "success",
        "message": "Login successful.",
        "username": db_user["username"],
        "role": db_user["role"],
        "csrf_token": session["csrf_token"]
    })


@app.route("/api/auth/me", methods=["GET"])
@login_required
def get_auth_me():
    """Return currently authenticated user identity and role from SQLite."""
    user = g.current_user
    return jsonify({
        "status": "success",
        "authenticated": True,
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "is_admin": (user["role"] == "admin"),
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "is_admin": (user["role"] == "admin")
        },
        "csrf_token": session.get("csrf_token")
    })


@app.route("/logout", methods=["GET", "POST"])
def logout_redirect():
    """Clear session and redirect user to login."""
    u = session.get("username", "anonymous")
    database.log_audit(u, "LOGOUT", "User logged out", request.remote_addr)
    session.clear()
    return redirect("/login")


@app.route("/api/logout", methods=["POST"])
def logout():
    """Log out the current user and invalidate session."""
    u = session.get("username", "anonymous")
    database.log_audit(u, "LOGOUT", "User logged out via API", request.remote_addr)
    session.clear()
    return jsonify({
        "status": "success",
        "message": "Logged out successfully."
    })


@app.before_request
def enforce_security():
    """
    Enforce global authentication and role authorization:
    1. Public routes allowed without auth: /login, /api/login, /logout, /api/logout, and safe static assets.
    2. All application pages and /api/ endpoints require valid session and active user in database.
    3. Administrator-only endpoints return 403 Forbidden for Viewer role.
    4. Inactive or deleted users are evicted immediately.
    5. CSRF origin verification on state-changing requests.
    """
    path = request.path

    # 1. Public routes
    if path in ("/login", "/api/login", "/logout", "/api/logout"):
        return None

    # Public static assets needed by login screen
    if path in ("/css/style.css", "/js/app.js", "/js/data.js", "/favicon.ico"):
        return None

    # 2. Check active user authentication from database
    user = get_current_user()
    if not user:
        if path.startswith("/api/"):
            return jsonify({
                "status": "error",
                "message": "Authentication required. Please log in."
            }), 401
        return redirect("/login")

    # Set g.current_user for downstream route handlers
    g.current_user = user

    # 3. Administrator-only endpoints check
    admin_prefixes = (
        "/api/upload",
        "/api/dataset/activate",
        "/api/admin/users",
        "/api/audit/logs"
    )
    is_admin_req = any(path == p or path.startswith(p + "/") for p in admin_prefixes)

    if is_admin_req and user.get("role") != "admin":
        database.log_audit(
            user.get("username"),
            "ACCESS_DENIED",
            f"Viewer forbidden from accessing administrative endpoint: {path}",
            request.remote_addr
        )
        return jsonify({
            "status": "error",
            "message": "Forbidden: Administrator role required to perform this operation."
        }), 403

    # 4. State-changing request CSRF validation
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        origin = request.headers.get("Origin")
        if origin and request.host:
            # Check Origin matches Host
            if not (origin.endswith(request.host) or request.host in origin):
                database.log_audit(
                    user.get("username", "anonymous"),
                    "CSRF_REJECTED",
                    f"Cross-origin request rejected from Origin: {origin}",
                    request.remote_addr
                )
                return jsonify({
                    "status": "error",
                    "message": "Forbidden: Invalid origin header."
                }), 403

    return None


# --------------------------------------------------
# 3. DASHBOARD AND STRICT STATIC FILE SERVING
# --------------------------------------------------

@app.route("/")
@login_required
def serve_index():
    """Serve the existing dashboard after authenticating."""
    return send_from_directory(".", "index.html")


@app.route("/<path:path>")
def serve_static(path):
    """
    Serve strictly permitted frontend assets without exposing Python files,
    databases, backups, CSVs, or internal project files.
    """
    normalized_path = path.replace("\\", "/").strip("/")
    forbidden_exts = (
        ".db", ".sqlite", ".py", ".pyc", ".bak", ".csv", ".zip", 
        ".env", ".json", ".md", ".txt", ".log", ".sh", ".ps1"
    )
    lower_path = normalized_path.lower()

    # Block any traversal, hidden files, or sensitive extensions
    if any(lower_path.endswith(ext) for ext in forbidden_exts) or ".." in lower_path or lower_path.startswith("."):
        abort(404)

    # Allowed frontend asset paths
    allowed_assets = {
        "css/style.css",
        "js/app.js",
        "js/data.js",
        "favicon.ico"
    }

    if normalized_path in allowed_assets:
        return send_from_directory(".", normalized_path)

    # Allowed image/font assets in dedicated directories
    parts = normalized_path.split("/")
    if (
        len(parts) == 2
        and parts[0] in ("images", "assets", "fonts")
        and parts[1].lower().endswith(
            (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".woff", ".woff2", ".ttf")
        )
    ):
        return send_from_directory(".", normalized_path)

    abort(404)


# --------------------------------------------------
# 4. SYSTEM STATUS
# --------------------------------------------------

@app.route("/api/status", methods=["GET"])
def get_status():
    """Return database status and data freshness."""

    conn = database.get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM electricity_records"
        )
        total_records = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM electricity_records
            WHERE data_source = 'uploaded_csv'
            """
        )
        uploaded_records = cursor.fetchone()[0]

        cursor.execute(
            "SELECT MAX(created_at) FROM electricity_records"
        )
        max_created = cursor.fetchone()[0]

    finally:
        conn.close()

    dataset_param = request.args.get("dataset")
    dataset_id_param = request.args.get("dataset_id", type=int)
    active_meta = database.get_active_dataset_metadata(dataset_param, dataset_id=dataset_id_param)

    # Active dataset record count
    active_dataset_records = active_meta.get("records_imported", 0)

    if dataset_param == "user":
        if active_dataset_records > 0 or uploaded_records > 0:
            data_freshness = "telemetry_active"
            source_label = f"Active User-Uploaded Telemetry ({active_dataset_records or uploaded_records} records)"
        else:
            data_freshness = "empty_user_dataset"
            source_label = "My Uploaded Dataset (Awaiting CSV Upload)"
    elif dataset_param == "iitd":
        data_freshness = "reference_dataset"
        source_label = "Campus Reference Telemetry (Library Submeter)"
    elif dataset_param == "demo":
        data_freshness = "demonstration_baseline"
        source_label = "Campus Demonstration Baseline (SQLite)"
    else:
        # Default behavior when no dataset param is provided (preserves test suite compatibility)
        data_freshness = (
            "telemetry_active"
            if uploaded_records > 0
            else "demonstration_baseline"
        )
        source_label = (
            "Active User-Uploaded Telemetry"
            if uploaded_records > 0
            else "Demonstration Baseline Data (SQLite)"
        )

    last_updated = (
        max_created
        if max_created
        else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    curr_user = get_current_user()
    current_user_info = {
        "username": curr_user["username"],
        "role": curr_user["role"],
        "is_admin": (curr_user["role"] == "admin")
    } if curr_user else None

    return jsonify({
        "status": "online",
        "project": "PRJ 240 ESG Campus Electricity Monitoring System",
        "database": "SQLite (electricity.db)",
        "version": "1.1.0",
        "current_user": current_user_info,
        "selected_dataset": dataset_param or ("user" if uploaded_records > 0 else "demo"),
        "data_freshness": data_freshness,
        "data_source_label": source_label,
        "total_records": total_records,
        "uploaded_records": active_dataset_records if (active_meta and active_meta.get("data_source") == "uploaded_csv") else uploaded_records,
        "demonstration_records": total_records - uploaded_records,
        "last_updated": last_updated,
        "active_dataset": active_meta
    })


# --------------------------------------------------
# 5. ELECTRICITY KPIs
# --------------------------------------------------

@app.route("/api/kpis", methods=["GET"])
def get_kpis():
    """
    Retrieve electricity and ESG KPI summaries.

    Query parameters:
    zone, period, start_date, end_date, tariff, dataset, dataset_id
    """

    zone = request.args.get("zone", "all")
    period = request.args.get("period", "current_month")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    tariff_param = request.args.get("tariff")
    dataset = request.args.get("dataset")
    dataset_id = request.args.get("dataset_id", type=int)

    try:
        tariff = (
            float(tariff_param)
            if tariff_param
            else calculations.DEFAULT_TARIFF_INR_PER_KWH
        )

        if tariff < 0:
            raise ValueError("Tariff cannot be negative.")

        kpi_data = calculations.get_kpi_summary(
            zone_code=zone,
            start_date=start_date,
            end_date=end_date,
            period=period,
            tariff=tariff,
            dataset=dataset,
            dataset_id=dataset_id
        )

        return jsonify(kpi_data)

    except (ValueError, TypeError) as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 400


# --------------------------------------------------
# 6. CSV TELEMETRY UPLOAD AND DATA SYNCHRONIZATION
# --------------------------------------------------

def sync_monthly_telemetry(conn, dataset_id=None):
    """
    Synchronize monthly_telemetry and campus_zones from electricity_records
    for the specified dataset (or the currently active dataset).
    Never invents records or adds usage twice.
    """
    cursor = conn.cursor()
    if dataset_id is None:
        try:
            dataset_id = database.get_active_dataset_id()
        except Exception:
            dataset_id = None

    if dataset_id is not None:
        cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE dataset_id = ?", (dataset_id,))
        count = cursor.fetchone()[0]
        if count > 0:
            cursor.execute("""
                SELECT zone_code, month, SUM(usage_kwh) as total_kwh
                FROM electricity_records
                WHERE dataset_id = ?
                GROUP BY zone_code, month
            """, (dataset_id,))
            zone_sums = cursor.fetchall()
            for row in zone_sums:
                cursor.execute("""
                    UPDATE monthly_telemetry
                    SET kwh = ?
                    WHERE zone_code = ? AND month_name = ?
                """, (round(row["total_kwh"], 1), row["zone_code"], row["month"]))

            cursor.execute("""
                SELECT month, SUM(usage_kwh) as total_kwh
                FROM electricity_records
                WHERE dataset_id = ?
                GROUP BY month
            """, (dataset_id,))
            all_sums = cursor.fetchall()
            for row in all_sums:
                cursor.execute("""
                    UPDATE monthly_telemetry
                    SET kwh = ?
                    WHERE zone_code = 'all' AND month_name = ?
                """, (round(row["total_kwh"], 1), row["month"]))

            cursor.execute("""
                SELECT month FROM electricity_records WHERE dataset_id = ? ORDER BY record_date DESC LIMIT 1
            """, (dataset_id,))
            latest_month_row = cursor.fetchone()
            if latest_month_row:
                latest_month = latest_month_row[0]
                for row in zone_sums:
                    if row["month"] == latest_month:
                        kwh = round(row["total_kwh"], 1)
                        daily = round(kwh / 30.0, 1)
                        cursor.execute("""
                            UPDATE campus_zones
                            SET total_monthly_kwh = ?, daily_avg_kwh = ?
                            WHERE zone_code = ?
                        """, (kwh, daily, row["zone_code"]))
                for row in all_sums:
                    if row["month"] == latest_month:
                        kwh = round(row["total_kwh"], 1)
                        daily = round(kwh / 30.0, 1)
                        cursor.execute("""
                            UPDATE campus_zones
                            SET total_monthly_kwh = ?, daily_avg_kwh = ?
                            WHERE zone_code = 'all'
                        """, (kwh, daily))
            conn.commit()
            return

    # Baseline demonstration sync fallback
    cursor.execute("""
        SELECT zone_code, month, SUM(usage_kwh) as total_kwh
        FROM electricity_records
        WHERE data_source = 'demonstration'
        GROUP BY zone_code, month
    """)
    zone_sums = cursor.fetchall()
    for row in zone_sums:
        cursor.execute("""
            UPDATE monthly_telemetry
            SET kwh = ?
            WHERE zone_code = ? AND month_name = ?
        """, (round(row["total_kwh"], 1), row["zone_code"], row["month"]))

    cursor.execute("""
        SELECT month, SUM(usage_kwh) as total_kwh
        FROM electricity_records
        WHERE data_source = 'demonstration'
        GROUP BY month
    """)
    all_sums = cursor.fetchall()
    for row in all_sums:
        cursor.execute("""
            UPDATE monthly_telemetry
            SET kwh = ?
            WHERE zone_code = 'all' AND month_name = ?
        """, (round(row["total_kwh"], 1), row["month"]))

    conn.commit()


@app.route("/api/upload", methods=["POST"])
def upload_csv():
    """Import one CSV file or multiple CSV files from a ZIP without extracting."""
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "Please select a CSV or ZIP dataset file."}), 400

    uploaded = request.files["file"]
    if not uploaded.filename:
        return jsonify({"status": "error", "message": "Please select a file."}), 400

    fn_lower = uploaded.filename.lower()
    if not (fn_lower.endswith(".csv") or fn_lower.endswith(".zip")):
        return jsonify({"status": "error", "message": "Invalid file format. Only CSV files are supported (or a .zip file containing CSV files)."}), 400

    datasets = []
    file_errors = []

    try:
        payload = uploaded.stream.read()
        if fn_lower.endswith(".zip"):
            if len(payload) > 50 * 1024 * 1024:
                return jsonify({"status": "error", "message": "ZIP exceeds the 50 MB upload limit."}), 413

            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                members = [
                    item for item in archive.infolist()
                    if not item.is_dir() and item.filename.lower().endswith(".csv")
                ]
                if not members:
                    return jsonify({"status": "error", "message": "No CSV files were found inside the ZIP."}), 400
                if len(members) > 100:
                    return jsonify({"status": "error", "message": "ZIP may contain at most 100 CSV files."}), 400
                if sum(item.file_size for item in members) > 250 * 1024 * 1024:
                    return jsonify({"status": "error", "message": "Uncompressed CSV data exceeds the 250 MB limit."}), 400

                for member in members:
                    try:
                        content = archive.read(member).decode("utf-8-sig")
                        reader = csv.DictReader(io.StringIO(content, newline=None))
                        if not reader.fieldnames:
                            file_errors.append(f"{member.filename}: missing header row.")
                            continue

                        header_map = {}
                        for col in reader.fieldnames:
                            key = col.strip().lower()
                            if key in ("record_date", "date", "timestamp"):
                                header_map["record_date"] = col
                            elif key in ("zone_code", "zone", "campus_zone"):
                                header_map["zone_code"] = col
                            elif key in ("usage_kwh", "usage", "kwh", "consumption_kwh"):
                                header_map["usage_kwh"] = col
                            elif key in ("building", "facility"):
                                header_map["building"] = col
                            elif key == "month":
                                header_map["month"] = col

                        required = {"record_date", "zone_code", "usage_kwh"}
                        if not required.issubset(header_map):
                            file_errors.append(
                                f"{member.filename}: requires record_date, zone_code, usage_kwh."
                            )
                            continue
                        datasets.append((member.filename, list(reader), header_map))
                    except (UnicodeDecodeError, RuntimeError, zipfile.BadZipFile) as exc:
                        file_errors.append(f"{member.filename}: unable to read CSV ({exc}).")
        else:
            # Single CSV File
            if len(payload) > 25 * 1024 * 1024:
                return jsonify({"status": "error", "message": "CSV exceeds the 25 MB upload limit."}), 413
            try:
                content = payload.decode("utf-8-sig")
                reader = csv.DictReader(io.StringIO(content, newline=None))
                if not reader.fieldnames:
                    return jsonify({"status": "error", "message": "Uploaded CSV is empty or missing a header row."}), 400

                header_map = {}
                for col in reader.fieldnames:
                    key = col.strip().lower()
                    if key in ("record_date", "date", "timestamp"):
                        header_map["record_date"] = col
                    elif key in ("zone_code", "zone", "campus_zone"):
                        header_map["zone_code"] = col
                    elif key in ("usage_kwh", "usage", "kwh", "consumption_kwh"):
                        header_map["usage_kwh"] = col
                    elif key in ("building", "facility"):
                        header_map["building"] = col
                    elif key == "month":
                        header_map["month"] = col

                required = {"record_date", "zone_code", "usage_kwh"}
                if not required.issubset(header_map):
                    return jsonify({
                        "status": "error",
                        "message": "CSV missing required columns. Required headers: record_date, zone_code, usage_kwh."
                    }), 400

                datasets.append((uploaded.filename, list(reader), header_map))
            except UnicodeDecodeError as exc:
                return jsonify({"status": "error", "message": f"Unable to read CSV file: {exc}"}), 400

        if not datasets:
            return jsonify({
                "status": "error",
                "message": "No compatible CSV files found. Required columns: record_date, zone_code, usage_kwh.",
                "summary": {"errors": file_errors[:5]}
            }), 400

    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        return jsonify({"status": "error", "message": f"Invalid or unreadable file: {exc}"}), 400

    conn = database.get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT zone_code, name FROM campus_zones")
        valid_zones = {row["zone_code"]: row["name"] for row in cursor.fetchall()}

        # 1. Create a distinct, isolated dataset entry in dataset_imports first
        cursor.execute("""
            INSERT INTO dataset_imports (
                filename, import_timestamp, status, data_source, is_active
            ) VALUES (?, datetime('now', 'localtime'), 'processing', 'uploaded_csv', 1)
        """, (uploaded.filename,))
        new_dataset_id = cursor.lastrowid

        # 2. Scope duplicate detection to re-imports of this exact file and within this upload batch
        cursor.execute("""
            SELECT e.record_date, e.zone_code 
            FROM electricity_records e
            JOIN dataset_imports d ON e.dataset_id = d.id
            WHERE d.filename = ? AND d.status = 'completed'
        """, (uploaded.filename,))
        existing_pairs = {(row["record_date"], row["zone_code"]) for row in cursor.fetchall()}

        processed = imported = duplicates = rejected = 0
        errors = file_errors[:]
        rows_to_insert = []

        for filename, rows, header_map in datasets:
            for row_idx, row in enumerate(rows, start=2):
                processed += 1
                raw_date = (row.get(header_map["record_date"]) or "").strip()
                raw_zone = (row.get(header_map["zone_code"]) or "").strip().lower()
                raw_usage = (row.get(header_map["usage_kwh"]) or "").strip()
                building_col = header_map.get("building")
                month_col = header_map.get("month")
                building = (row.get(building_col) or "").strip() if building_col else ""
                month = (row.get(month_col) or "").strip() if month_col else ""

                try:
                    valid_dt = datetime.strptime(raw_date, "%Y-%m-%d")
                    fmt_date = valid_dt.strftime("%Y-%m-%d")
                    if not month:
                        month = valid_dt.strftime("%b")
                except ValueError:
                    rejected += 1
                    if len(errors) < 100:
                        errors.append(f"{filename}, row {row_idx}: invalid date '{raw_date}'.")
                    continue

                if raw_zone not in valid_zones:
                    rejected += 1
                    if len(errors) < 100:
                        errors.append(f"{filename}, row {row_idx}: unknown zone '{raw_zone}'.")
                    continue

                try:
                    kwh_val = float(raw_usage)
                    if not (0 <= kwh_val < float("inf")):
                        raise ValueError
                except (ValueError, TypeError):
                    rejected += 1
                    if len(errors) < 100:
                        errors.append(f"{filename}, row {row_idx}: invalid consumption '{raw_usage}'.")
                    continue

                if not building:
                    building = valid_zones[raw_zone]

                pair_key = (fmt_date, raw_zone)
                if pair_key in existing_pairs:
                    duplicates += 1
                    continue

                existing_pairs.add(pair_key)
                rows_to_insert.append((
                    fmt_date, raw_zone, building, month, kwh_val, "uploaded_csv", new_dataset_id
                ))

        if rows_to_insert:
            cursor.executemany(
                """
                INSERT INTO electricity_records
                (record_date, zone_code, building, month, usage_kwh, data_source, dataset_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert
            )

        total_kwh_imported = sum(r[4] for r in rows_to_insert) if rows_to_insert else 0.0
        dates = [r[0] for r in rows_to_insert] if rows_to_insert else []
        min_date = min(dates) if dates else None
        max_date = max(dates) if dates else None
        zones_count = len({r[1] for r in rows_to_insert}) if rows_to_insert else 0
        status_val = "completed" if (rows_to_insert or duplicates > 0) else "rejected"

        cursor.execute("""
            UPDATE dataset_imports SET
                status = ?,
                records_received = ?,
                records_imported = ?,
                records_skipped = ?,
                records_rejected = ?,
                start_date = ?,
                end_date = ?,
                total_kwh = ?,
                zones_count = ?,
                is_active = ?,
                error_details = ?
            WHERE id = ?
        """, (
            status_val,
            processed,
            len(rows_to_insert),
            duplicates,
            rejected,
            min_date,
            max_date,
            round(total_kwh_imported, 2),
            zones_count,
            1 if (rows_to_insert or duplicates > 0) else 0,
            "; ".join(errors[:3]) if errors else None,
            new_dataset_id
        ))

        if rows_to_insert or duplicates > 0:
            cursor.execute("UPDATE dataset_imports SET is_active = CASE WHEN id = ? THEN 1 ELSE 0 END", (new_dataset_id,))
            cursor.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('active_dataset_id', ?)", (str(new_dataset_id),))
            conn.commit()
            sync_monthly_telemetry(conn, new_dataset_id)
        else:
            conn.commit()

        imported = len(rows_to_insert)

        database.log_audit(
            session.get("username", "admin"),
            "TELEMETRY_UPLOAD",
            f"Uploaded '{uploaded.filename}': {imported} rows imported, {duplicates} duplicates skipped, {rejected} rejected.",
            request.remote_addr
        )

        return jsonify({
            "status": "success",
            "dataset_id": new_dataset_id,
            "message": (
                f"Read {len(datasets)} file(s); processed {processed} rows: "
                f"{imported} imported, {duplicates} duplicates skipped, {rejected} rejected."
            ),
            "summary": {
                "dataset_id": new_dataset_id,
                "files_processed": len(datasets),
                "total_rows": processed,
                "imported": imported,
                "duplicates_skipped": duplicates,
                "rejected": rejected,
                "errors": errors[:5],
                "date_range": f"{min_date} to {max_date}" if min_date else "N/A",
                "total_kwh": round(total_kwh_imported, 2)
            },
            "active_dataset": database.get_active_dataset_metadata(dataset_id=new_dataset_id)
        })

    except Exception:
        conn.rollback()
        app.logger.exception("Dataset import failed")
        return jsonify({
            "status": "error",
            "message": "Database import failed. Check the server terminal."
        }), 500
    finally:
        conn.close()


@app.route("/api/imports/history", methods=["GET"])
def get_imports_history():
    """Return all traceable dataset upload and import history records from SQLite."""
    history = database.get_all_dataset_imports()
    return jsonify({
        "status": "success",
        "count": len(history),
        "imports": history
    })


@app.route("/api/dataset/active", methods=["GET"])
def get_active_dataset():
    """Return comprehensive metadata for the currently active dataset."""
    dataset_key = request.args.get("dataset")
    dataset_id = request.args.get("dataset_id", type=int)
    meta = database.get_active_dataset_metadata(dataset_key, dataset_id=dataset_id)
    return jsonify({
        "status": "success",
        "active_dataset": meta
    })


@app.route("/api/dataset/activate/<int:dataset_id>", methods=["POST"])
def activate_dataset_route(dataset_id):
    """Activate a specific historical dataset in SQLite so all views reflect it."""
    try:
        meta = database.set_active_dataset_id(dataset_id)
        conn = database.get_connection()
        try:
            sync_monthly_telemetry(conn, dataset_id)
        finally:
            conn.close()

        database.log_audit(
            session.get("username", "admin"),
            "DATASET_ACTIVATION",
            f"Switched active dataset to #{dataset_id} ('{meta['dataset_name']}')",
            request.remote_addr
        )

        return jsonify({
            "status": "success",
            "message": f"Dataset #{dataset_id} ('{meta['dataset_name']}') is now active.",
            "active_dataset": meta
        })
    except ValueError as err:
        return jsonify({"status": "error", "message": str(err)}), 404
    except Exception as err:
        app.logger.exception("Failed to activate dataset")
        return jsonify({"status": "error", "message": f"Failed to activate dataset: {err}"}), 500



@app.route("/api/user-telemetry/summary", methods=["GET"])
def user_telemetry_summary():
    """Return daily totals from uploaded telemetry for the dashboard chart."""
    conn = database.get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT record_date, SUM(usage_kwh) AS usage_kwh
            FROM electricity_records
            WHERE data_source = 'uploaded_csv'
            GROUP BY record_date
            ORDER BY record_date DESC
            LIMIT 30
        """)
        rows = cursor.fetchall()
        rows = list(reversed(rows))
        return jsonify({
            "status": "success",
            "recent_30_days": [
                {"record_date": row["record_date"], "usage_kwh": row["usage_kwh"]}
                for row in rows
            ]
        })
    except Exception:
        app.logger.exception("Uploaded telemetry summary failed")
        return jsonify({"status": "error", "message": "Unable to load uploaded telemetry."}), 500
    finally:
        conn.close()

# --------------------------------------------------
# 7. CSV TEMPLATE
# --------------------------------------------------

@app.route("/api/template/csv", methods=["GET"])
def download_csv_template():
    """Return a sample CSV template."""

    csv_content = (
        "record_date,zone_code,building,month,usage_kwh\n"
        "2026-10-01,academic,Academic Block A & B,Oct,350.5\n"
        "2026-10-01,labs,Science & Computer Labs,Oct,480.0\n"
        "2026-10-01,library,Central Library,Oct,115.2\n"
        "2026-10-01,hostel,Student Hostels,Oct,310.0\n"
        "2026-10-01,admin,Admin & Auditorium,Oct,95.0\n"
    )

    return Response(
        csv_content,
        mimetype="text/csv",
        headers={
            "Content-Disposition":
                "attachment; filename=campus_electricity_sample_template.csv"
        }
    )


# --------------------------------------------------
# 8. CAMPUS ZONES
# --------------------------------------------------

@app.route("/api/zones", methods=["GET"])
def get_zones():
    """Return all campus zones."""

    conn = database.get_connection()

    try:
        zones = conn.execute(
            "SELECT zone_code, name FROM campus_zones"
        ).fetchall()

        return jsonify([dict(zone) for zone in zones])

    finally:
        conn.close()


# --------------------------------------------------
# 9. ZONE-WISE ELECTRICITY DATA
# --------------------------------------------------

@app.route("/api/data/<zone_code>", methods=["GET"])
def get_zone_data(zone_code):
    """Return consumption history and ESG calculations for selected dataset."""
    dataset = request.args.get("dataset")
    dataset_id_param = request.args.get("dataset_id", type=int)
    conn = database.get_connection()

    try:
        zone = conn.execute(
            "SELECT * FROM campus_zones WHERE zone_code = ?",
            (zone_code,)
        ).fetchone()

        if not zone:
            zone = conn.execute(
                "SELECT * FROM campus_zones WHERE zone_code = 'all'"
            ).fetchone()

        if not zone:
            return jsonify({
                "status": "error",
                "message": "Campus zone data is unavailable."
            }), 404

        zone_name = zone["name"]

        # Determine target dataset ID
        target_id = dataset_id_param
        if target_id is None:
            if dataset == "demo":
                target_id = 1
            elif dataset == "user":
                active_id = database.get_active_dataset_id()
                cursor = conn.cursor()
                cursor.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,))
                r = cursor.fetchone()
                target_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
                if target_id is None:
                    cursor.execute("SELECT id FROM dataset_imports WHERE data_source = 'uploaded_csv' AND status = 'completed' ORDER BY id DESC LIMIT 1")
                    r = cursor.fetchone()
                    target_id = r[0] if r else None
            else:
                target_id = database.get_active_dataset_id()

        cursor = conn.cursor()
        if target_id:
            cursor.execute("SELECT data_source FROM dataset_imports WHERE id = ?", (target_id,))
            imp_row = cursor.fetchone()
            is_demo = (imp_row and imp_row["data_source"] == "demonstration")
        else:
            is_demo = (dataset == "demo")

        if is_demo or (target_id == 1 and dataset != "user"):
            hourly_rows = conn.execute(
                """
                SELECT hour_time, kwh
                FROM hourly_telemetry
                WHERE zone_code = ?
                ORDER BY id ASC
                """,
                (zone["zone_code"],)
            ).fetchall()

            monthly_rows = conn.execute(
                """
                SELECT month_name, kwh
                FROM monthly_telemetry
                WHERE zone_code = ?
                ORDER BY month_index ASC
                """,
                (zone["zone_code"],)
            ).fetchall()

            total_kwh = zone["total_monthly_kwh"]
            cost_per_kwh = zone["cost_per_kwh"]
            carbon_factor = zone["carbon_factor"]

            projected_cost = round(total_kwh * cost_per_kwh)
            co2_metric_tons = round(
                (total_kwh * carbon_factor) / 1000,
                1
            )

            return jsonify({
                "zone_code": zone["zone_code"],
                "name": zone["name"],
                "total_monthly_kwh": total_kwh,
                "daily_avg_kwh": zone["daily_avg_kwh"],
                "cost_per_kwh": cost_per_kwh,
                "projected_cost": projected_cost,
                "carbon_factor": carbon_factor,
                "co2_metric_tons": co2_metric_tons,
                "has_hourly": True,
                "daily_hourly": [
                    {"time": row["hour_time"], "kwh": row["kwh"]}
                    for row in hourly_rows
                ],
                "monthly_history": [
                    {"month": row["month_name"], "kwh": row["kwh"]}
                    for row in monthly_rows
                ],
                "annual_history": [
                    {"year": "2026", "kwh": total_kwh}
                ],
                "empty": False
            })

        # Otherwise, query electricity_records specifically for target_id
        if target_id is None:
            user_count = 0
        else:
            if zone_code and zone_code != "all":
                cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE dataset_id = ? AND zone_code = ?", (target_id, zone_code))
            else:
                cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE dataset_id = ?", (target_id,))
            user_count = cursor.fetchone()[0]

        if user_count == 0:
            return jsonify({
                "zone_code": zone["zone_code"],
                "name": zone_name,
                "total_monthly_kwh": 0.0,
                "daily_avg_kwh": 0.0,
                "cost_per_kwh": zone["cost_per_kwh"],
                "projected_cost": 0,
                "carbon_factor": zone["carbon_factor"],
                "co2_metric_tons": 0.0,
                "has_hourly": False,
                "daily_hourly": [],
                "monthly_history": [],
                "annual_history": [],
                "empty": True,
                "message": "Upload a CSV to view analysis."
            })

        # Query user-uploaded monthly summary
        if zone_code and zone_code != "all":
            cursor.execute("SELECT MIN(strftime('%Y', record_date)), MAX(strftime('%Y', record_date)), MIN(record_date), MAX(record_date) FROM electricity_records WHERE dataset_id = ? AND zone_code = ?", (target_id, zone_code))
        else:
            cursor.execute("SELECT MIN(strftime('%Y', record_date)), MAX(strftime('%Y', record_date)), MIN(record_date), MAX(record_date) FROM electricity_records WHERE dataset_id = ?", (target_id,))
        y_row = cursor.fetchone()
        min_yr, max_yr, min_d, max_d = y_row[0], y_row[1], y_row[2], y_row[3]
        multi_year = (min_yr and max_yr and min_yr != max_yr)

        if multi_year:
            if zone_code and zone_code != "all":
                cursor.execute("""
                    SELECT strftime('%Y-%m', record_date) as ym, month, strftime('%Y', record_date) as yr, SUM(usage_kwh) as kwh 
                    FROM electricity_records 
                    WHERE dataset_id = ? AND zone_code = ?
                    GROUP BY ym
                    ORDER BY ym ASC
                """, (target_id, zone_code))
            else:
                cursor.execute("""
                    SELECT strftime('%Y-%m', record_date) as ym, month, strftime('%Y', record_date) as yr, SUM(usage_kwh) as kwh 
                    FROM electricity_records 
                    WHERE dataset_id = ?
                    GROUP BY ym
                    ORDER BY ym ASC
                """, (target_id,))
            m_rows = cursor.fetchall()
            monthly_rows = [{"month": r["ym"], "kwh": round(r["kwh"], 1), "year": r["yr"]} for r in m_rows]
        else:
            if zone_code and zone_code != "all":
                cursor.execute("""
                    SELECT month, SUM(usage_kwh) as kwh 
                    FROM electricity_records 
                    WHERE dataset_id = ? AND zone_code = ?
                    GROUP BY month
                    ORDER BY MIN(record_date) ASC
                """, (target_id, zone_code))
            else:
                cursor.execute("""
                    SELECT month, SUM(usage_kwh) as kwh 
                    FROM electricity_records 
                    WHERE dataset_id = ?
                    GROUP BY month
                    ORDER BY MIN(record_date) ASC
                """, (target_id,))
            m_rows = cursor.fetchall()
            monthly_rows = [{"month": r["month"], "kwh": round(r["kwh"], 1)} for r in m_rows]

        # Annual aggregation
        if zone_code and zone_code != "all":
            cursor.execute("""
                SELECT strftime('%Y', record_date) as yr, SUM(usage_kwh) as kwh, COUNT(DISTINCT strftime('%m', record_date)) as mos_cnt
                FROM electricity_records 
                WHERE dataset_id = ? AND zone_code = ?
                GROUP BY yr
                ORDER BY yr ASC
            """, (target_id, zone_code))
        else:
            cursor.execute("""
                SELECT strftime('%Y', record_date) as yr, SUM(usage_kwh) as kwh, COUNT(DISTINCT strftime('%m', record_date)) as mos_cnt
                FROM electricity_records 
                WHERE dataset_id = ?
                GROUP BY yr
                ORDER BY yr ASC
            """, (target_id,))
        ann_rows = cursor.fetchall()
        annual_rows = []
        for r in ann_rows:
            yr_str = str(r["yr"])
            mos_cnt = int(r["mos_cnt"]) if ("mos_cnt" in r.keys() and r["mos_cnt"]) else 12
            is_partial = (mos_cnt < 12)
            display_yr = f"{yr_str} (Partial - {mos_cnt} mos)" if is_partial else yr_str
            annual_rows.append({
                "year": display_yr,
                "raw_year": yr_str,
                "kwh": round(r["kwh"], 1),
                "is_partial": is_partial,
                "months_count": mos_cnt,
                "note": f"Partial Year ({mos_cnt} months recorded)" if is_partial else "Complete 12-Month Calendar Year"
            })

        tot_kwh = sum(r["kwh"] for r in monthly_rows)
        proj_cost = round(tot_kwh * zone["cost_per_kwh"])
        co2_tons = round((tot_kwh * zone["carbon_factor"]) / 1000.0, 1)

        try:
            d1 = datetime.strptime(min_d, "%Y-%m-%d").date()
            d2 = datetime.strptime(max_d, "%Y-%m-%d").date()
            calendar_days = max(1, (d2 - d1).days + 1)
        except Exception:
            calendar_days = max(1, len(monthly_rows) * 30)

        daily_avg = round(tot_kwh / calendar_days, 1)

        return jsonify({
            "zone_code": zone["zone_code"],
            "name": zone_name,
            "total_monthly_kwh": round(tot_kwh, 1),
            "daily_avg_kwh": daily_avg,
            "cost_per_kwh": zone["cost_per_kwh"],
            "projected_cost": proj_cost,
            "carbon_factor": zone["carbon_factor"],
            "co2_metric_tons": co2_tons,
            "has_hourly": False,
            "daily_hourly": [],
            "dailyHourly": [],
            "monthly_history": monthly_rows,
            "monthlyHistory": monthly_rows,
            "annual_history": annual_rows,
            "annualHistory": annual_rows,
            "empty": False
        })

    finally:
        conn.close()


# --------------------------------------------------
# LIBRARY DATA API (READ-ONLY)
# --------------------------------------------------

@app.route("/api/library/monthly", methods=["GET"])
def get_library_monthly_data():
    """Return monthly library mains energy from imported real data."""

    conn = database.get_connection()

    try:
        rows = conn.execute("""
            SELECT
                year,
                CAST(strftime('%m', record_date) AS INTEGER) AS month_number,
                month,
                ROUND(SUM(usage_kwh), 2) AS usage_kwh,
                COUNT(*) AS recorded_days,
                ROUND(AVG(coverage_pct), 2) AS avg_coverage_pct
            FROM iitd_daily_energy
            WHERE source_file = ?
              AND zone_code = 'library'
              AND meter_type = 'mains'
            GROUP BY year, month_number, month
            ORDER BY year, month_number
        """, ("library_build_mains.csv",)).fetchall()

        return jsonify({
            "source": "Campus Library Mains Submeter",
            "unit": "kWh",
            "data": [dict(row) for row in rows]
        })

    finally:
        conn.close()


# --------------------------------------------------
# 10. ENERGY DISTRIBUTION
# --------------------------------------------------

@app.route("/api/distribution", methods=["GET"])
def get_distribution():
    """Return zone-wise energy distribution."""
    dataset = request.args.get("dataset")
    dataset_id = request.args.get("dataset_id", type=int)
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    month = request.args.get("month")
    year = request.args.get("year")
    dist_res = calculations.calculate_zone_distribution_dynamic(
        dataset=dataset,
        dataset_id=dataset_id,
        start_date=start_date,
        end_date=end_date,
        year=year,
        month=month
    )
    zones = dist_res.get("zones", []) if isinstance(dist_res, dict) else dist_res
    return jsonify(zones)


# --------------------------------------------------
# 11. ESG RECOMMENDATIONS
# --------------------------------------------------

@app.route("/api/suggestions", methods=["GET"])
def get_suggestions():
    """Return ESG intervention recommendations responsive to the active dataset."""
    dataset = request.args.get("dataset")
    dataset_id_param = request.args.get("dataset_id", type=int)

    conn = database.get_connection()
    try:
        cur = conn.cursor()
        target_id = dataset_id_param
        if target_id is None:
            if dataset == "demo":
                target_id = 1
            elif dataset == "user":
                active_id = database.get_active_dataset_id()
                r = cur.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,)).fetchone()
                target_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
            else:
                target_id = database.get_active_dataset_id()

        cur.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (target_id,))
        imp_row = cur.fetchone()
        is_user = (imp_row and imp_row["data_source"] == "uploaded_csv")

        if is_user and target_id:
            esg_data = calculations.calculate_esg_interventions(dataset_id=target_id)
            return jsonify(esg_data["suggestions"])
        else:
            rows = conn.execute(
                """
                SELECT id, title, category, icon, description, savings, impact
                FROM esg_suggestions
                """
            ).fetchall()
            return jsonify([dict(row) for row in rows])

    finally:
        conn.close()


# --------------------------------------------------
# 12. AI INSIGHTS
# --------------------------------------------------

@app.route("/api/ai/insights/<zone_code>", methods=["GET"])
def get_ai_insights(zone_code):
    """Return AI-based energy forecasting and anomaly insights."""
    dataset = request.args.get("dataset")
    dataset_id_param = request.args.get("dataset_id", type=int)

    target_id = dataset_id_param
    if target_id is None:
        if dataset == "demo":
            target_id = 1
        elif dataset == "user":
            active_id = database.get_active_dataset_id()
            conn = database.get_connection()
            r = conn.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,)).fetchone()
            conn.close()
            target_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
        else:
            target_id = database.get_active_dataset_id()

    if dataset == "user" and target_id is None:
        return jsonify({
            "zone_code": zone_code,
            "zone_name": "My Uploaded Dataset",
            "status": "no_data",
            "ml_forecast": {
                "algorithm": "Scikit-Learn OLS Linear Regression",
                "model_name": "Scikit-Learn OLS Linear Regression",
                "predicted_kwh": 0,
                "projected_cost_inr": 0,
                "projected_carbon_mt": 0.0,
                "trend": "no_data",
                "trend_direction": "no_data",
                "status": "no_data",
                "message": "Upload a CSV to view predictive forecast."
            },
            "anomaly_analysis": {
                "anomaly_detected": False,
                "anomaly_count": 0,
                "status": "no_data",
                "anomalies": [],
                "message": "No dataset available. Upload a CSV to run anomaly detection."
            }
        })

    try:
        insights = ai_model.analyze_zone_ai(zone_code, dataset_id=target_id)
        return jsonify(insights)

    except Exception:
        app.logger.exception("AI insight generation failed")

        return jsonify({
            "status": "error",
            "message": "Unable to generate AI insights."
        }), 500


@app.route("/api/model/evaluation", methods=["GET"])
def get_model_evaluation_route():
    """Return rigorous machine learning evaluation metrics (Regression & Classification)."""
    zone_code = request.args.get("zone", "all")
    dataset = request.args.get("dataset")
    dataset_id_param = request.args.get("dataset_id", type=int)
    mode = request.args.get("mode")

    target_id = dataset_id_param
    if target_id is None:
        if dataset == "demo":
            target_id = 1
        elif dataset == "user":
            active_id = database.get_active_dataset_id()
            conn = database.get_connection()
            r = conn.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,)).fetchone()
            conn.close()
            target_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
        else:
            target_id = database.get_active_dataset_id()

    if dataset == "user" and target_id is None:
        return jsonify({
            "status": "not_evaluated",
            "zone_code": zone_code,
            "dataset": "user",
            "message": "No user dataset uploaded yet. Upload a telemetry CSV to compute model evaluation.",
            "regression_evaluation": {
                "status": "not_evaluated",
                "model_type": "Supervised Linear Regression (Ordinary Least Squares)",
                "sample_size": 0,
                "r2_score": "Not evaluated",
                "mae_kwh": "Not evaluated",
                "rmse_kwh": "Not evaluated",
                "equation": "Not evaluated (Awaiting CSV upload)",
                "methodology_note": "Awaiting user CSV upload to fit regression parameters."
            },
            "classification_evaluation": {
                "status": "not_evaluated",
                "model_type": "Statistical Z-Score Outlier Classifier (Threshold |z| >= 2.50σ)",
                "test_sample_size": 0,
                "metrics": {
                    "accuracy": "Not evaluated",
                    "accuracy_pct": "Not evaluated",
                    "precision": "Not evaluated",
                    "precision_pct": "Not evaluated",
                    "recall": "Not evaluated",
                    "recall_pct": "Not evaluated",
                    "f1_score": "Not evaluated",
                    "specificity": "Not evaluated",
                    "specificity_pct": "Not evaluated"
                },
                "contingency_matrix": {
                    "true_positives": "Not evaluated",
                    "false_positives": "Not evaluated",
                    "true_negatives": "Not evaluated",
                    "false_negatives": "Not evaluated",
                    "matrix_2x2": [
                        ["Not evaluated", "Not evaluated"],
                        ["Not evaluated", "Not evaluated"]
                    ]
                },
                "step_by_step_formulas": {
                    "accuracy": "Not evaluated (Ground-truth labels unavailable in unlabelled telemetry)",
                    "precision": "Not evaluated",
                    "recall": "Not evaluated",
                    "f1_score": "Not evaluated"
                },
                "explanation": "Ground-truth anomaly labels are not available in unlabelled telemetry. Accuracy, precision, recall, and confusion matrix are marked 'Not evaluated' to ensure honest reporting without fabricated metrics."
            }
        })

    try:
        evaluation = ai_model.get_model_evaluation(zone_code, dataset_id=target_id, mode=mode)
        return jsonify(evaluation)
    except Exception as error:
        app.logger.exception("Model evaluation computation failed")
        return jsonify({
            "status": "error",
            "message": f"Unable to compute model evaluation: {str(error)}"
        }), 500


@app.route("/api/iitd/library/summary", methods=["GET"])
def get_iitd_library_summary():
    """Return real-world Campus Library dataset analytics and multi-year trends."""
    conn = database.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='iitd_daily_energy'")
        if not cur.fetchone():
            return jsonify({
                "status": "empty",
                "message": "Campus reference dataset not yet imported."
            })

        # Overall summary stats
        cur.execute("""
            SELECT 
                COUNT(*) as total_days,
                ROUND(SUM(usage_kwh), 2) as total_kwh,
                ROUND(AVG(usage_kwh), 2) as daily_avg_kwh,
                ROUND(MAX(peak_power_w), 2) as peak_power_w,
                MIN(record_date) as start_date,
                MAX(record_date) as end_date,
                SUM(valid_readings) as total_1min_readings,
                SUM(gap_count) as total_gaps,
                ROUND(AVG(coverage_pct), 2) as avg_coverage_pct
            FROM iitd_daily_energy
            WHERE source_file = 'library_build_mains.csv'
        """)
        row = cur.fetchone()
        stats = dict(row) if row else {}

        # Year-by-year breakdown
        cur.execute("""
            SELECT 
                year,
                COUNT(*) as days_monitored,
                ROUND(SUM(usage_kwh), 1) as total_kwh,
                ROUND(AVG(usage_kwh), 1) as avg_daily_kwh,
                ROUND(MAX(peak_power_w), 1) as peak_w,
                ROUND(AVG(coverage_pct), 1) as avg_coverage
            FROM iitd_daily_energy
            WHERE source_file = 'library_build_mains.csv'
            GROUP BY year
            ORDER BY year ASC
        """)
        annual = [dict(r) for r in cur.fetchall()]

        # Recent 30 days sample for charts
        cur.execute("""
            SELECT record_date, usage_kwh, peak_power_w, avg_power_w, coverage_pct
            FROM iitd_daily_energy
            WHERE source_file = 'library_build_mains.csv'
            ORDER BY record_date DESC
            LIMIT 30
        """)
        recent_daily = [dict(r) for r in cur.fetchall()]
        recent_daily.reverse()

        return jsonify({
            "status": "success",
            "building": "Central Library",
            "source": "Campus Library Electricity Telemetry (library_build_mains.csv)",
            "summary": stats,
            "annual_trends": annual,
            "recent_30_days": recent_daily
        })
    finally:
        conn.close()


@app.route("/api/library/test", methods=["GET"])
def library_test():
    return jsonify({"status": "working", "message": "PRJ240 server is running"})


# --------------------------------------------------
# 12. ADMIN MANAGEMENT, AUDIT TRAIL & PDF REPORTS
# --------------------------------------------------

@app.route("/api/admin/users", methods=["GET"])
@admin_required
def get_admin_users():
    """List all registered users and roles (Administrator only)."""
    users = database.get_all_users()
    return jsonify({
        "status": "success",
        "users": users,
        "current_user": session.get("username", "")
    })


@app.route("/api/admin/users", methods=["POST"])
@admin_required
def add_admin_user():
    """Create a new user account with role (Administrator only)."""
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    role = (data.get("role") or "viewer").strip().lower()

    if not username or len(username) < 3 or len(username) > 30:
        return jsonify({
            "status": "error",
            "message": "Username must be between 3 and 30 characters."
        }), 400

    if not username.replace("_", "").isalnum():
        return jsonify({
            "status": "error",
            "message": "Username must contain only letters, numbers, and underscores."
        }), 400

    if not password or len(password) < 4:
        return jsonify({
            "status": "error",
            "message": "Password must be at least 4 characters long."
        }), 400

    if role not in ["admin", "viewer"]:
        role = "viewer"

    username_clean = username.lower()

    # Check if user already exists in database
    if database.get_user_by_username(username_clean):
        return jsonify({
            "status": "error",
            "message": f"User account '{username_clean}' already exists."
        }), 409

    pw_hash = generate_password_hash(password)
    new_user = database.create_user(username_clean, pw_hash, role)

    database.log_audit(
        session.get("username", "admin"),
        "USER_CREATED",
        f"Created user account '{username_clean}' with role '{role}'",
        request.remote_addr
    )

    return jsonify({
        "status": "success",
        "message": f"User account '{username_clean}' created successfully with role '{role}'.",
        "user": new_user
    }), 201


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_admin_user(user_id):
    """Delete a user account by ID with last-admin protection (Administrator only)."""
    all_users = database.get_all_users()
    target_user = next((u for u in all_users if u["id"] == user_id), None)

    if not target_user:
        return jsonify({
            "status": "error",
            "message": f"User ID {user_id} not found."
        }), 404

    target_name = target_user["username"].lower()
    current_name = (session.get("username") or "").lower()

    if target_name == current_name:
        return jsonify({
            "status": "error",
            "message": "Security Violation: You cannot delete your own active administrator account."
        }), 400

    success, msg = database.delete_user(user_id)
    if success:
        database.log_audit(
            session.get("username", "admin"),
            "USER_DELETED",
            f"Deleted user '{target_name}' (User ID: {user_id})",
            request.remote_addr
        )
        return jsonify({
            "status": "success",
            "message": msg
        })
    else:
        return jsonify({
            "status": "error",
            "message": msg
        }), 400


@app.route("/api/admin/users/<int:user_id>/role", methods=["POST", "PATCH"])
@admin_required
def update_user_role_route(user_id):
    """Update role for a user account (Administrator only)."""
    data = request.get_json(silent=True) or {}
    new_role = (data.get("role") or "").strip().lower()
    success, msg = database.update_user_role(user_id, new_role)
    if success:
        database.log_audit(
            session.get("username", "admin"),
            "USER_ROLE_UPDATED",
            f"User ID {user_id} role updated to '{new_role}'",
            request.remote_addr
        )
        return jsonify({"status": "success", "message": msg})
    return jsonify({"status": "error", "message": msg}), 400


@app.route("/api/admin/users/<int:user_id>/status", methods=["POST", "PATCH"])
@admin_required
def update_user_status_route(user_id):
    """Activate or deactivate a user account (Administrator only)."""
    data = request.get_json(silent=True) or {}
    is_active = bool(data.get("is_active", True))
    success, msg = database.update_user_status(user_id, is_active)
    if success:
        database.log_audit(
            session.get("username", "admin"),
            "USER_STATUS_UPDATED",
            f"User ID {user_id} active status updated to {is_active}",
            request.remote_addr
        )
        return jsonify({"status": "success", "message": msg})
    return jsonify({"status": "error", "message": msg}), 400


@app.route("/api/audit/logs", methods=["GET"])
def get_audit_trail():
    """Retrieve recent system activity and security audit trail logs."""
    limit_str = request.args.get("limit", "200")
    try:
        limit = min(max(1, int(limit_str)), 1000)
    except ValueError:
        limit = 200

    logs = database.get_audit_logs(limit)
    return jsonify({
        "status": "success",
        "logs": logs,
        "count": len(logs)
    })


@app.route("/api/reports/monthly/pdf", methods=["GET"])
def download_monthly_report_pdf():
    """Generate and return an institutional monthly ESG electricity report in PDF format."""
    month = request.args.get("month", "October")
    year = request.args.get("year", "2026")
    curr_user = get_current_user()
    username = curr_user["username"] if curr_user else session.get("username", "user")
    user_role = curr_user["role"] if curr_user else session.get("role", "viewer")

    # Fetch active dataset metadata
    active_dataset = database.get_active_dataset_metadata()
    active_id = active_dataset.get("id") if active_dataset else None
    is_demo = (active_dataset.get("data_source_type") == "Demonstration") if active_dataset else False

    # Standardize period parameter and calendar range for calculations
    import calendar
    MONTH_MAP = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
    }
    try:
        yr_int = int(year)
    except Exception:
        yr_int = 2026

    m_str = str(month).strip().lower()
    if m_str.isdigit():
        m_int = max(1, min(12, int(m_str)))
    else:
        m_int = MONTH_MAP.get(m_str, 10)

    _, last_day = calendar.monthrange(yr_int, m_int)
    start_date = f"{yr_int:04d}-{m_int:02d}-01"
    end_date = f"{yr_int:04d}-{m_int:02d}-{last_day:02d}"
    month_name = calendar.month_name[m_int]

    summary = calculations.get_kpi_summary(
        zone_code="all",
        start_date=start_date,
        end_date=end_date,
        dataset="demo" if is_demo else ("user" if active_id else None),
        dataset_id=active_id
    )
    zone_dist = calculations.calculate_zone_distribution_dynamic(
        dataset="demo" if is_demo else ("user" if active_id else None),
        dataset_id=active_id,
        start_date=start_date,
        end_date=end_date
    )

    try:
        pdf_bytes = reports_pdf.generate_monthly_pdf(
            summary_data=summary,
            zone_distribution=zone_dist,
            active_dataset=active_dataset,
            month=month_name,
            year=str(yr_int),
            username=username,
            user_role=user_role
        )

        database.log_audit(
            username,
            "REPORT_DOWNLOAD",
            f"Generated and downloaded monthly PDF report for period {month_name} {yr_int}",
            request.remote_addr
        )

        clean_month = month_name.replace(" ", "_")
        filename = f"ESG_Campus_Monthly_Report_{clean_month}_{yr_int}.pdf"
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Content-Type": "application/pdf"
            }
        )
    except Exception as e:
        app.logger.exception("Failed to generate monthly PDF report")
        return jsonify({
            "status": "error",
            "message": f"Failed to generate monthly PDF report: {str(e)}"
        }), 500


# --------------------------------------------------
# 13. RUN SERVER
# --------------------------------------------------

if __name__ == "__main__":
    port = 5000

    print("=" * 65)
    print("  PRJ 240: ESG Campus Electricity Monitoring System")
    print(f"  Backend server: http://127.0.0.1:{port}")
    print(f"  Login page:     http://127.0.0.1:{port}/login")
    print("  API status:     http://127.0.0.1:5000/api/status")
    print("  Press Ctrl+C to stop the server")
    print("=" * 65)

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False
    )




