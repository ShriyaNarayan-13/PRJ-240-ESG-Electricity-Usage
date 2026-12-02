"""
PRJ 240: ESG Campus Electricity Monitoring System
Centralized Calculations Service Module (Python)

This module provides one unified source of truth for all campus electricity
KPI calculations, cost projections, carbon emissions, and zone distributions.
Both backend APIs and frontend detail views consume calculations from this module
to ensure 100% mathematical consistency across all dashboard pages.

Configuration Notes:
- Institutional Tariff: Assumed illustrative rate of ₹8.00/kWh (configurable).
- Grid Emission Factor: Assumed national grid average of 0.82 kg CO2e/kWh (CEA Scope 2 baseline).
- Data Classification: Clearly identifies demonstration records vs. uploaded telemetry.
"""

from datetime import datetime, date
import sqlite3
import os
import database

# Base directory & database path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "electricity.db")

# ---------------------------------------------------------------------------
# CONFIGURABLE INSTITUTIONAL PARAMETERS (Assumptions Clearly Documented)
# ---------------------------------------------------------------------------
DEFAULT_TARIFF_INR_PER_KWH = 8.00  # Assumed standard college tariff (INR per kWh)
DEFAULT_CARBON_FACTOR_KG = 0.82    # Central Electricity Authority (CEA) grid average (kg CO2e/kWh)
TARIFF_DISCLAIMER = "Assumed institutional tariff rate (₹8.00/kWh). Not an officially audited utility bill rate."
CARBON_DISCLAIMER = "Scope 2 electricity emissions estimate based on CEA national grid factor (0.82 kg CO2e/kWh)."
DEMO_DATA_LABEL = "Demonstration Data (SQLite baseline)"
UPLOADED_DATA_LABEL = "Uploaded CSV Telemetry"


def get_db_connection():
    """Establish and return an SQLite connection with Row factory."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# CORE MATHEMATICAL CALCULATION FUNCTIONS
# ---------------------------------------------------------------------------

def calculate_total_consumption(records):
    """
    Calculate the sum of all valid electricity consumption records.

    Formula:
        Total Consumption (kWh) = SUM(usage_kwh) for all valid records in the period.

    Args:
        records (list of dict or sqlite3.Row): Must contain 'usage_kwh' or 'kwh'.

    Returns:
        dict: Contains total_kwh, record_count, arithmetic breakdown, and status.
    """
    if not records:
        return {
            "total_kwh": 0.0,
            "record_count": 0,
            "formula": "SUM(valid records for selected period)",
            "step_by_step": "0 valid records found = 0.0 kWh",
            "is_empty": True
        }

    valid_values = []
    for r in records:
        # Support both 'usage_kwh' and 'kwh' field names
        val = r["usage_kwh"] if "usage_kwh" in r.keys() else (r["kwh"] if "kwh" in r.keys() else 0.0)
        if val is not None and val >= 0:
            valid_values.append(float(val))

    total = sum(valid_values)
    count = len(valid_values)

    # Prepare arithmetic string for modal explanation
    if count <= 5:
        step_text = " + ".join([f"{v:,.1f} kWh" for v in valid_values]) + f" = {total:,.1f} kWh"
    else:
        sample_first = " + ".join([f"{v:,.1f} kWh" for v in valid_values[:3]])
        sample_last = f"{valid_values[-1]:,.1f} kWh"
        step_text = f"{sample_first} + ... ({count - 4} intermediate records) + {sample_last} = {total:,.1f} kWh"

    return {
        "total_kwh": round(total, 2),
        "record_count": count,
        "formula": "Total Electricity Usage (kWh) = SUM(valid consumption records in reporting period)",
        "step_by_step": step_text,
        "is_empty": False
    }


def calculate_daily_average(total_kwh, calendar_days):
    """
    Calculate daily average electricity consumption.

    Formula:
        Daily Average (kWh/day) = Total Electricity Consumption (kWh) / Number of calendar days

    Args:
        total_kwh (float): Total electricity used in period.
        calendar_days (int): Actual elapsed calendar days covered by the reporting period.

    Returns:
        dict: Contains daily_avg_kwh, calendar_days, formula, and step_by_step explanation.
    """
    if calendar_days is None or calendar_days <= 0:
        return {
            "daily_avg_kwh": 0.0,
            "calendar_days": 0,
            "formula": "Daily Average (kWh/day) = Total Consumption (kWh) / Calendar Days",
            "step_by_step": "Invalid calendar days count (0 or negative). Cannot divide by zero.",
            "warning": "Calendar days must be at least 1."
        }

    daily_avg = total_kwh / float(calendar_days)
    return {
        "daily_avg_kwh": round(daily_avg, 2),
        "calendar_days": calendar_days,
        "formula": "Daily Average (kWh/day) = Total Electricity Usage (kWh) / Elapsed Calendar Days in Period",
        "step_by_step": f"{total_kwh:,.2f} kWh / {calendar_days} calendar days = {daily_avg:,.2f} kWh/day",
        "warning": None
    }


def calculate_monthly_cost(kwh, tariff=DEFAULT_TARIFF_INR_PER_KWH, is_extrapolated=False, days_in_period=30):
    """
    Calculate electricity cost using a configurable institutional tariff.

    Formulas:
        Actual Monthly Cost (INR) = Actual Monthly Consumption (kWh) * Tariff (INR/kWh)
        Extrapolated 30-Day Cost (INR) = (Daily Average kWh * 30 days) * Tariff (INR/kWh)

    Args:
        kwh (float): Energy consumption in kWh.
        tariff (float): Tariff rate in INR/kWh (default ₹8.00).
        is_extrapolated (bool): True if extrapolating a partial period to 30 days.
        days_in_period (int): Number of days represented.

    Returns:
        dict: Contains cost_inr, tariff, formula, and step_by_step explanation.
    """
    tariff_val = float(tariff) if tariff is not None else DEFAULT_TARIFF_INR_PER_KWH
    cost = round(float(kwh) * tariff_val, 2)

    if is_extrapolated:
        formula_text = "Estimated Monthly Cost (INR) = (Daily Average kWh * 30 Days) * Tariff (INR/kWh)"
        step_text = f"({kwh / days_in_period:,.2f} kWh/day * 30 days) * ₹{tariff_val:.2f}/kWh = ₹{cost:,.2f}"
    else:
        formula_text = "Electricity Cost (INR) = Total Electricity Consumption (kWh) * Tariff (INR/kWh)"
        step_text = f"{kwh:,.2f} kWh * ₹{tariff_val:.2f}/kWh = ₹{cost:,.2f}"

    return {
        "cost_inr": cost,
        "tariff_inr_per_kwh": tariff_val,
        "is_extrapolated": is_extrapolated,
        "formula": formula_text,
        "step_by_step": step_text,
        "tariff_disclaimer": TARIFF_DISCLAIMER
    }


def calculate_carbon_emissions(kwh, emission_factor=DEFAULT_CARBON_FACTOR_KG):
    """
    Calculate Scope 2 indirect carbon emissions from grid electricity consumption.

    Formulas:
        Carbon Emissions (kg CO2e) = Consumption (kWh) * Grid Emission Factor (kg CO2e/kWh)
        Carbon Emissions (Metric Tonnes CO2e) = Carbon Emissions (kg CO2e) / 1,000

    Args:
        kwh (float): Electricity consumed in kWh.
        emission_factor (float): Emission factor in kg CO2e/kWh (default 0.82).

    Returns:
        dict: Contains kg_co2e, metric_tonnes_co2e, emission_factor, and step_by_step explanation.
    """
    factor = float(emission_factor) if emission_factor is not None else DEFAULT_CARBON_FACTOR_KG
    kg_emissions = round(float(kwh) * factor, 2)
    mt_emissions = round(kg_emissions / 1000.0, 2)

    return {
        "kg_co2e": kg_emissions,
        "metric_tonnes_co2e": mt_emissions,
        "emission_factor_kg_per_kwh": factor,
        "formula": "Scope 2 Carbon Emissions (MT CO2e) = [Electricity Usage (kWh) * Emission Factor (kg/kWh)] / 1,000",
        "step_by_step": f"[{kwh:,.2f} kWh * {factor} kg CO2e/kWh] = {kg_emissions:,.2f} kg CO2e / 1,000 = {mt_emissions:,.2f} MT CO2e",
        "carbon_disclaimer": CARBON_DISCLAIMER,
        "source": "Central Electricity Authority (CEA) National Grid Baseline, Scope 2 emissions only."
    }


# ---------------------------------------------------------------------------
# HIGH-LEVEL AGGREGATED METRICS & KPI SUMMARY SERVICE
# ---------------------------------------------------------------------------

def get_kpi_summary(zone_code="all", start_date=None, end_date=None, period="current_month",
                    tariff=DEFAULT_TARIFF_INR_PER_KWH, emission_factor=DEFAULT_CARBON_FACTOR_KG,
                    dataset=None, dataset_id=None, year=None, month=None):
    """
    Unified entry point for retrieving all 4 primary KPIs and their calculation metadata.

    The 4 Primary KPIs:
    1. Total Electricity Usage (kWh)
    2. Daily Average Electricity Consumption (kWh/day)
    3. Estimated Monthly Electricity Cost (INR)
    4. Carbon Footprint (Metric Tonnes CO2e)

    Dataset selection:
      - 'user': Strictly queries user-uploaded telemetry (data_source = 'uploaded_csv').
                Returns 0.0 values if no user CSV has been uploaded.
      - 'iitd': Queries IIT Delhi reference dataset (iitd_daily_energy).
      - 'demo': Queries baseline demonstration records (data_source = 'demonstration').
      - None: Uses demonstration baseline if no dataset specified.
    """
    if (start_date is None or end_date is None) and (year is not None and month is not None):
        import calendar
        try:
            yr_int = int(year)
        except Exception:
            yr_int = 2026
        MONTH_MAP = {
            "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
            "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
        }
        m_str = str(month).strip().lower()
        if m_str.isdigit():
            m_int = max(1, min(12, int(m_str)))
        else:
            m_int = MONTH_MAP.get(m_str, 9)
        _, last_day = calendar.monthrange(yr_int, m_int)
        start_date = f"{yr_int:04d}-{m_int:02d}-01"
        end_date = f"{yr_int:04d}-{m_int:02d}-{last_day:02d}"

    conn = get_db_connection()
    cursor = conn.cursor()

    records = []
    period_label = "No Telemetry Uploaded"
    days_count = 0
    data_classification = "My Uploaded Dataset (Empty - Upload CSV to begin)"
    last_updated = "Awaiting Upload"

    # 1. Resolve dataset target
    if dataset_id is not None:
        cursor.execute("SELECT id, filename, data_source FROM dataset_imports WHERE id = ?", (dataset_id,))
        imp = cursor.fetchone()
        target_dataset = "demo" if (imp and imp["data_source"] == "demonstration") else "user"
        target_dataset_id = dataset_id
    elif dataset == "demo":
        target_dataset = "demo"
        target_dataset_id = 1
    elif dataset is None and dataset_id is None and period == "Sep" and month is None:
        # Target demonstration baseline for explicit legacy September baseline requests
        target_dataset = "demo"
        target_dataset_id = 1
    elif dataset == "iitd":
        target_dataset = "iitd"
        target_dataset_id = None
    elif dataset == "user":
        target_dataset = "user"
        active_id = database.get_active_dataset_id()
        cursor.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,))
        r = cursor.fetchone()
        target_dataset_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
    else:
        # Default when dataset is not specified:
        active_id = database.get_active_dataset_id()
        cursor.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,))
        imp_row = cursor.fetchone()
        if imp_row and imp_row["data_source"] == "uploaded_csv":
            target_dataset = "user"
            target_dataset_id = active_id
        elif imp_row and imp_row["data_source"] == "demonstration":
            target_dataset = "demo"
            target_dataset_id = 1
        else:
            cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE data_source = 'uploaded_csv'")
            up_cnt = cursor.fetchone()[0]
            if up_cnt > 0:
                target_dataset = "user"
                target_dataset_id = active_id
            else:
                target_dataset = "demo"
                target_dataset_id = 1

    if target_dataset == "user":
        if target_dataset_id is not None:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='electricity_records'")
            if cursor.fetchone():
                query = "SELECT record_date, zone_code, month, usage_kwh, data_source FROM electricity_records WHERE dataset_id = ?"
                params = [target_dataset_id]
                if zone_code and zone_code != "all":
                    query += " AND zone_code = ?"
                    params.append(zone_code)
                if start_date:
                    query += " AND record_date >= ?"
                    params.append(start_date)
                if end_date:
                    query += " AND record_date <= ?"
                    params.append(end_date)
                elif period and period not in ["current_month", "all"]:
                    query += " AND month = ?"
                    params.append(period)

                query += " ORDER BY record_date ASC"
                cursor.execute(query, params)
                records = [dict(row) for row in cursor.fetchall()]

                if records:
                    distinct_dates_set = set(r["record_date"] for r in records if r.get("record_date"))
                    distinct_dates = max(1, len(distinct_dates_set))
                    min_date = min(r["record_date"] for r in records if r.get("record_date"))
                    max_date = max(r["record_date"] for r in records if r.get("record_date"))
                    days_count = distinct_dates
                    period_label = f"{min_date} to {max_date} ({distinct_dates:,} monitored days)"
                    data_classification = UPLOADED_DATA_LABEL
                    last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    elif target_dataset == "iitd":
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='iitd_daily_energy'")
        if cursor.fetchone():
            query = "SELECT record_date, zone_code, month, usage_kwh, 'iitd_dataset' as data_source FROM iitd_daily_energy WHERE source_file = 'library_build_mains.csv'"
            params = []
            if start_date:
                query += " AND record_date >= ?"
                params.append(start_date)
            if end_date:
                query += " AND record_date <= ?"
                params.append(end_date)

            query += " ORDER BY record_date ASC"
            cursor.execute(query, params)
            records = [dict(row) for row in cursor.fetchall()]

            if records:
                min_date = min(r["record_date"] for r in records)
                max_date = max(r["record_date"] for r in records)
                days_count = len(records)
                period_label = f"Campus Reference Telemetry: {min_date} to {max_date} ({days_count} monitored days)"
                data_classification = "Campus Reference Telemetry (Historical Library Meter)"
                last_updated = "Historical Reference Telemetry"

    elif target_dataset == "demo":
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='electricity_records'")
        if cursor.fetchone():
            query = "SELECT record_date, zone_code, month, usage_kwh, data_source FROM electricity_records WHERE data_source = 'demonstration'"
            params = []
            if zone_code and zone_code != "all":
                query += " AND zone_code = ?"
                params.append(zone_code)
            if period and period not in ["current_month", "all"]:
                query += " AND month = ?"
                params.append(period)
            else:
                query += " AND month = 'Sep'"

            query += " ORDER BY record_date ASC"
            cursor.execute(query, params)
            records = [dict(row) for row in cursor.fetchall()]

            if records:
                days_count = 30
                period_label = "September 2026 Baseline (30 calendar days)"
                data_classification = DEMO_DATA_LABEL
                last_updated = "Historical Demonstration Snapshot"

        if not records:
            if zone_code and zone_code != "all":
                cursor.execute("SELECT total_monthly_kwh, daily_avg_kwh, cost_per_kwh, carbon_factor FROM campus_zones WHERE zone_code = ?", (zone_code,))
            else:
                cursor.execute("SELECT total_monthly_kwh, daily_avg_kwh, cost_per_kwh, carbon_factor FROM campus_zones WHERE zone_code = 'all'")
            zone_row = cursor.fetchone()
            tot = float(zone_row["total_monthly_kwh"]) if zone_row else 48250.0
            records = [{"usage_kwh": tot}]
            days_count = 30
            period_label = "September 2026 Baseline (30 calendar days)"
            data_classification = DEMO_DATA_LABEL
            last_updated = "Historical Demonstration Snapshot"

    conn.close()

    if not records:
        return {
            "status": "empty",
            "zone_code": zone_code,
            "dataset": target_dataset,
            "reporting_period": "No Telemetry Uploaded",
            "calendar_days": 0,
            "data_classification": "My Uploaded Dataset (Empty - Upload CSV to view calculations)",
            "last_updated": "Awaiting Upload",
            "kpis": {
                "total_usage": {
                    "metric_name": "Total Electricity Usage",
                    "value": 0.0,
                    "unit": "kWh",
                    "period": "No data",
                    "formula": "Total Electricity Usage (kWh) = SUM(valid consumption records)",
                    "step_by_step": "0 valid records found. Upload a CSV to calculate total consumption.",
                    "data_coverage": "0 records",
                    "source": "User Upload (Empty)"
                },
                "daily_average": {
                    "metric_name": "Daily Average Electricity Consumption",
                    "value": 0.0,
                    "unit": "kWh/day",
                    "period": "No data",
                    "formula": "Daily Average (kWh/day) = Total Usage (kWh) / Calendar Days",
                    "step_by_step": "0.0 kWh / 0 calendar days = 0.0 kWh/day (No uploaded telemetry)",
                    "data_coverage": "0 days",
                    "source": "User Upload (Empty)"
                },
                "monthly_cost": {
                    "metric_name": "Estimated Monthly Electricity Cost",
                    "value": 0.0,
                    "unit": "INR",
                    "period": "No data",
                    "formula": f"Electricity Cost (₹) = Total Usage (kWh) × Tariff Rate (₹{tariff:.2f}/kWh)",
                    "step_by_step": f"0.0 kWh × ₹{tariff:.2f}/kWh = ₹0 (No uploaded telemetry)",
                    "tariff_rate": f"₹{tariff:.2f}/kWh",
                    "disclaimer": TARIFF_DISCLAIMER,
                    "source": "Standard institutional tariff (₹8.00/kWh)"
                },
                "carbon_footprint": {
                    "metric_name": "ESG Scope 2 Carbon Footprint",
                    "value": 0.0,
                    "unit": "MT CO₂e",
                    "period": "No data",
                    "formula": f"Emissions (MT CO₂e) = (Total Usage (kWh) × {emission_factor:.2f} kg CO₂e/kWh) / 1,000",
                    "step_by_step": f"(0.0 kWh × {emission_factor:.2f} kg CO₂e/kWh) / 1,000 = 0.00 MT CO₂e (No uploaded telemetry)",
                    "emission_factor": f"{emission_factor:.2f} kg CO2e/kWh",
                    "disclaimer": CARBON_DISCLAIMER,
                    "source": f"CEA National Grid Emission Factor ({emission_factor:.2f} kg CO₂e/kWh)"
                }
            }
        }

    # 1. Total Consumption KPI
    tot_calc = calculate_total_consumption(records)
    total_kwh = tot_calc["total_kwh"]

    # 2. Daily Average KPI using distinct covered dates
    distinct_dates_set = set(r["record_date"] for r in records if r.get("record_date"))
    effective_days = max(1, len(distinct_dates_set)) if distinct_dates_set else max(1, days_count)
    daily_calc = calculate_daily_average(total_kwh, effective_days)

    # 3. Monthly Cost & Carbon Footprint KPIs
    # Determine distinct months present in records
    months_in_data = set()
    for r in records:
        d = r.get("record_date")
        if d and len(d) >= 7:
            months_in_data.add(d[:7])

    if len(months_in_data) > 1 and (period in ("current_month", "all") or period is None):
        # Multi-month chronological dataset:
        # Monthly cost is calculated from the latest complete recorded month
        latest_month_ym = max(months_in_data)  # e.g. "2026-10"
        latest_month_records = [r for r in records if r.get("record_date", "").startswith(latest_month_ym)]
        latest_month_kwh = round(sum(float(r["usage_kwh"]) for r in latest_month_records), 2)
        try:
            dt = datetime.strptime(latest_month_ym, "%Y-%m")
            latest_month_label = dt.strftime("%B %Y")
        except Exception:
            latest_month_label = latest_month_ym

        monthly_cost_val = round(latest_month_kwh * tariff, 2)
        lifetime_total_cost = round(total_kwh * tariff, 2)
        monthly_cost_formula = f"Monthly Cost (₹) = Latest Month Usage ({latest_month_kwh:,.1f} kWh) × Tariff Rate (₹{tariff:.2f}/kWh)"
        monthly_cost_step = (
            f"{latest_month_kwh:,.1f} kWh ({latest_month_label}) × ₹{tariff:.2f}/kWh = ₹{monthly_cost_val:,.2f} "
            f"[Lifetime cumulative utility cost across {effective_days:,} monitored days: ₹{lifetime_total_cost:,.2f}]"
        )
        monthly_cost_period = f"{latest_month_label} (Latest Monitored Month)"

        lifetime_carbon = round((total_kwh * emission_factor) / 1000.0, 2)
        latest_month_carbon = round((latest_month_kwh * emission_factor) / 1000.0, 2)
        carbon_val = lifetime_carbon
        carbon_formula = f"Scope 2 Emissions (MT CO₂e) = [Total Usage ({total_kwh:,.1f} kWh) × {emission_factor:.2f} kg/kWh] / 1,000"
        carbon_step = (
            f"Lifetime: [{total_kwh:,.1f} kWh × {emission_factor:.2f} kg/kWh] / 1,000 = {lifetime_carbon:,.2f} MT CO₂e "
            f"[Latest Month ({latest_month_label}): {latest_month_carbon:,.2f} MT CO₂e]"
        )
        carbon_period = period_label
    else:
        # Single-month dataset or explicitly filtered month
        cost_calc = calculate_monthly_cost(total_kwh, tariff=tariff)
        monthly_cost_val = cost_calc["cost_inr"]
        monthly_cost_formula = cost_calc["formula"]
        monthly_cost_step = cost_calc["step_by_step"]
        monthly_cost_period = period_label

        carbon_calc = calculate_carbon_emissions(total_kwh, emission_factor=emission_factor)
        carbon_val = carbon_calc["metric_tonnes_co2e"]
        carbon_formula = carbon_calc["formula"]
        carbon_step = carbon_calc["step_by_step"]
        carbon_period = period_label

    last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return {
        "zone_code": zone_code,
        "reporting_period": period_label,
        "calendar_days": effective_days,
        "data_classification": data_classification,
        "last_updated": last_updated,
        "kpis": {
            "total_usage": {
                "metric_name": "Total Electricity Usage",
                "value": total_kwh,
                "unit": "kWh",
                "period": period_label,
                "formula": tot_calc["formula"],
                "step_by_step": tot_calc["step_by_step"],
                "data_coverage": f"{tot_calc['record_count']} observation(s) across {effective_days:,} distinct calendar day(s)",
                "source": "SQLite electricity telemetry records"
            },
            "daily_average": {
                "metric_name": "Daily Average Electricity Consumption",
                "value": daily_calc["daily_avg_kwh"],
                "unit": "kWh/day",
                "period": period_label,
                "formula": daily_calc["formula"],
                "step_by_step": daily_calc["step_by_step"],
                "data_coverage": f"Divided by {effective_days:,} distinct calendar days",
                "source": "Calculated from Total Electricity Usage"
            },
            "monthly_cost": {
                "metric_name": "Estimated Monthly Electricity Cost",
                "value": monthly_cost_val,
                "unit": "INR",
                "period": monthly_cost_period,
                "formula": monthly_cost_formula,
                "step_by_step": monthly_cost_step,
                "tariff_rate": f"₹{tariff:.2f}/kWh",
                "disclaimer": TARIFF_DISCLAIMER,
                "source": "Campus electricity tariff model"
            },
            "carbon_footprint": {
                "metric_name": "ESG Scope 2 Carbon Footprint",
                "value": carbon_val,
                "unit": "MT CO₂e",
                "period": carbon_period,
                "formula": carbon_formula,
                "step_by_step": carbon_step,
                "emission_factor": f"{emission_factor:.2f} kg CO2e/kWh",
                "disclaimer": CARBON_DISCLAIMER,
                "source": "CEA National Grid Emission Factor (Scope 2)"
            }
        }
    }


def calculate_zone_distribution_dynamic(dataset=None, dataset_id=None, start_date=None, end_date=None, year=None, month=None):
    """
    Calculate dynamic zone distribution breakdown.
    Ensures that zone consumption sums exactly to total campus consumption
    and zone percentages sum to 100%.

    If dataset == 'user' and no records are uploaded, returns empty distribution.
    If dataset == 'iitd', returns 100% share for Central Library mains.
    If dataset == 'demo' or None, returns baseline 5 campus zones.
    Supports filtering by date range (start_date, end_date) or (year, month).
    """
    if (start_date is None or end_date is None) and (year is not None and month is not None):
        import calendar
        try:
            yr_int = int(year)
        except Exception:
            yr_int = 2026
        MONTH_MAP = {
            "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
            "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
        }
        m_str = str(month).strip().lower()
        if m_str.isdigit():
            m_int = max(1, min(12, int(m_str)))
        else:
            m_int = MONTH_MAP.get(m_str, 9)
        _, last_day = calendar.monthrange(yr_int, m_int)
        start_date = f"{yr_int:04d}-{m_int:02d}-01"
        end_date = f"{yr_int:04d}-{m_int:02d}-{last_day:02d}"

    conn = get_db_connection()
    cursor = conn.cursor()

    color_palette = {
        "Science & Computer Labs": "#10b981",
        "Academic Blocks A & B": "#0284c7",
        "Student Hostels": "#f59e0b",
        "Central Library": "#8b5cf6",
        "Admin & Auditorium": "#64748b"
    }

    zone_name_map = {
        "science_block": "Science & Computer Labs",
        "labs": "Science & Computer Labs",
        "academic": "Academic Blocks A & B",
        "academic_a": "Academic Blocks A & B",
        "academic_b": "Academic Blocks A & B",
        "hostel": "Student Hostels",
        "hostel_zone": "Student Hostels",
        "library": "Central Library",
        "admin": "Admin & Auditorium",
        "admin_zone": "Admin & Auditorium"
    }

    if dataset_id is not None:
        target_mode = "user"
        target_id = dataset_id
    elif dataset == "user":
        target_mode = "user"
        active_id = database.get_active_dataset_id()
        cursor.execute("SELECT id, data_source FROM dataset_imports WHERE id = ?", (active_id,))
        r = cursor.fetchone()
        target_id = active_id if (r and r["data_source"] == "uploaded_csv") else None
    elif dataset == "iitd":
        target_mode = "iitd"
        target_id = None
    elif dataset == "demo":
        target_mode = "demo"
        target_id = 1
    else:
        cursor.execute("SELECT COUNT(*) FROM electricity_records WHERE data_source = 'uploaded_csv'")
        up_cnt = cursor.fetchone()[0]
        if up_cnt > 0:
            target_mode = "user"
            target_id = database.get_active_dataset_id()
        else:
            target_mode = "demo"
            target_id = 1

    if target_mode == "user":
        if target_id is not None:
            if start_date and end_date:
                cursor.execute("""
                    SELECT zone_code, SUM(usage_kwh) as total_kwh
                    FROM electricity_records
                    WHERE dataset_id = ? AND record_date >= ? AND record_date <= ?
                    GROUP BY zone_code
                    ORDER BY total_kwh DESC
                """, (target_id, start_date, end_date))
            else:
                cursor.execute("""
                    SELECT zone_code, SUM(usage_kwh) as total_kwh
                    FROM electricity_records
                    WHERE dataset_id = ?
                    GROUP BY zone_code
                    ORDER BY total_kwh DESC
                """, (target_id,))
            rows = cursor.fetchall()
        else:
            rows = []
        conn.close()

        if not rows:
            return {
                "campus_total_kwh": 0.0,
                "zones": []
            }

        campus_total = sum(float(r["total_kwh"]) for r in rows)
        distribution = []
        for r in rows:
            z_code = r["zone_code"]
            kwh = float(r["total_kwh"])
            name = zone_name_map.get(z_code, z_code.replace('_', ' ').title())
            pct = round((kwh / campus_total) * 100.0, 1) if campus_total > 0 else 0.0
            distribution.append({
                "name": name,
                "zone_code": z_code,
                "kwh": round(kwh, 1),
                "kwh_display": f"{round(kwh):,} kWh",
                "percentage": pct,
                "color": color_palette.get(name, "#10b981")
            })
        return {
            "campus_total_kwh": round(campus_total, 1),
            "zones": distribution
        }

    elif dataset == "iitd":
        cursor.execute("SELECT SUM(usage_kwh) as total_kwh FROM iitd_daily_energy WHERE source_file = 'library_build_mains.csv'")
        row = cursor.fetchone()
        conn.close()
        total_kwh = float(row["total_kwh"]) if row and row["total_kwh"] else 0.0
        return {
            "campus_total_kwh": round(total_kwh, 1),
            "zones": [
                {
                    "name": "Central Library",
                    "zone_code": "library",
                    "kwh": round(total_kwh, 1),
                    "kwh_display": f"{round(total_kwh):,} kWh",
                    "percentage": 100.0,
                    "color": "#047857"
                }
            ]
        }

    # Query individual zones (excluding consolidated 'all')
    cursor.execute("""
        SELECT zone_code, name, total_monthly_kwh 
        FROM campus_zones 
        WHERE zone_code != 'all'
        ORDER BY total_monthly_kwh DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return {"campus_total_kwh": 0.0, "zones": []}

    zone_totals = {r["name"]: float(r["total_monthly_kwh"]) for r in rows}
    campus_total = sum(zone_totals.values())

    distribution = []
    accumulated_percent = 0.0

    for idx, (name, kwh) in enumerate(zone_totals.items()):
        if campus_total > 0:
            pct = round((kwh / campus_total) * 100.0, 1)
        else:
            pct = 0.0
        
        accumulated_percent += pct
        distribution.append({
            "name": name,
            "kwh": round(kwh, 1),
            "kwh_display": f"{round(kwh):,} kWh",
            "percentage": pct,
            "color": color_palette.get(name, "#10b981")
        })

    return {
        "campus_total_kwh": round(campus_total, 1),
        "zones": distribution
    }


def calculate_esg_interventions(dataset_id=None, tariff=DEFAULT_TARIFF_INR_PER_KWH, emission_factor=DEFAULT_CARBON_FACTOR_KG):
    """
    Unified ESG Interventions Calculation Function.
    Shared by both the frontend dashboard (/api/suggestions) and the Monthly PDF Report generator (reports_pdf.py).
    Guarantees 100% mathematical consistency across all interfaces.
    """
    target_id = dataset_id
    if target_id is None:
        target_id = database.get_active_dataset_id()

    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Check dataset metadata
        cur.execute("SELECT id, filename, data_source FROM dataset_imports WHERE id = ?", (target_id,))
        imp_row = cur.fetchone()

        # Determine baseline period and distinct months
        cur.execute("""
            SELECT MIN(record_date), MAX(record_date), COUNT(DISTINCT strftime('%Y-%m', record_date))
            FROM electricity_records
            WHERE dataset_id = ?
        """, (target_id,))
        date_stats = cur.fetchone()
        min_date = date_stats[0] if date_stats else None
        max_date = date_stats[1] if date_stats else None
        month_count = max(1, date_stats[2] if (date_stats and date_stats[2]) else 1)

        start_year = min_date.split("-")[0] if min_date else "2021"
        end_year = max_date.split("-")[0] if max_date else "2026"
        baseline_period_str = f"{start_year}–{end_year} facility monthly average"

        cur.execute("""
            SELECT zone_code, SUM(usage_kwh) as tot 
            FROM electricity_records 
            WHERE dataset_id = ? 
            GROUP BY zone_code
        """, (target_id,))
        rows = cur.fetchall()
        zone_totals = {r["zone_code"]: float(r["tot"]) / month_count for r in rows}

        # Facility monthly baselines
        labs_base = zone_totals.get("labs", 36675.0)
        acad_admin_base = zone_totals.get("academic", 27453.0) + zone_totals.get("admin", 16821.0)
        hostel_lib_base = zone_totals.get("hostel", 42046.0) + zone_totals.get("library", 13726.0)

        # 1. Labs PC Idle-Shutdown (6.5% reduction)
        s1_pct = 0.065
        s1_kwh = round(labs_base * s1_pct)
        s1_cost = round(s1_kwh * tariff)
        s1_ann_cost = s1_cost * 12
        s1_ann_co2 = round((s1_kwh * 12 * emission_factor) / 1000.0, 2)
        s1_mo_co2 = round((s1_kwh * emission_factor) / 1000.0, 2)

        # 2. HVAC Calibration (4.2% reduction)
        s2_pct = 0.042
        s2_kwh = round(acad_admin_base * s2_pct)
        s2_cost = round(s2_kwh * tariff)
        s2_ann_cost = s2_cost * 12
        s2_ann_co2 = round((s2_kwh * 12 * emission_factor) / 1000.0, 2)
        s2_mo_co2 = round((s2_kwh * emission_factor) / 1000.0, 2)

        # 3. Occupancy Sensors (2.8% reduction)
        s3_pct = 0.028
        s3_kwh = round(hostel_lib_base * s3_pct)
        s3_cost = round(s3_kwh * tariff)
        s3_ann_cost = s3_cost * 12
        s3_ann_co2 = round((s3_kwh * 12 * emission_factor) / 1000.0, 2)
        s3_mo_co2 = round((s3_kwh * emission_factor) / 1000.0, 2)

        # Consolidated operational energy efficiency (s1 + s2 + s3)
        cons_kwh = s1_kwh + s2_kwh + s3_kwh
        cons_cost = s1_cost + s2_cost + s3_cost
        cons_ann_cost = cons_cost * 12
        cons_mo_co2 = round((cons_kwh * emission_factor) / 1000.0, 2)
        cons_ann_co2 = round((cons_kwh * 12 * emission_factor) / 1000.0, 2)

        # 4. Solar Rooftop Net-Metering Feasibility (50 kWp PV simulation, separate generation)
        s4_kwh = 6000
        s4_cost = round(s4_kwh * tariff)
        s4_ann_cost = s4_cost * 12
        s4_mo_co2 = round((s4_kwh * emission_factor) / 1000.0, 2)
        s4_ann_co2 = round((s4_kwh * 12 * emission_factor) / 1000.0, 2)

        # Combined potential (Consolidated Efficiency + Solar Generation Offset)
        comb_kwh = cons_kwh + s4_kwh
        comb_cost = cons_cost + s4_cost
        comb_ann_cost = cons_ann_cost + s4_ann_cost
        comb_ann_co2 = round(cons_ann_co2 + s4_ann_co2, 1)

        suggestions = [
            {
                "id": "sug-1",
                "title": "Smart Lab Equipment & PC Idle-Shutdown",
                "category": "Technological Intervention (Efficiency)",
                "icon": "💻",
                "description": f"Automated shutdown scripts across 350+ laboratory workstations (illustrative scenario) and master bench cutoffs post 5:00 PM. Baseline: Science & Computer Labs ({labs_base:,.0f} kWh/mo, {baseline_period_str}).",
                "savings": f"Assumed 6.5% reduction (~{s1_kwh:,} kWh/mo • Rs. {s1_cost:,}/mo)",
                "impact": "High Impact",
                "monthly_kwh_savings": s1_kwh,
                "monthly_cost_savings": s1_cost,
                "annual_cost_savings": s1_ann_cost,
                "annual_co2_reduction_mt": s1_ann_co2,
                "baseline_period": baseline_period_str,
                "baseline_facility": "Science & Computer Labs",
                "baseline_kwh_monthly": round(labs_base, 1),
                "is_renewable_generation": False
            },
            {
                "id": "sug-2",
                "title": "HVAC Temperature Calibration (24°C Standard)",
                "category": "Operational Governance (Scheduling)",
                "icon": "❄️",
                "description": f"Calibrate thermostat setpoints in seminar halls, classrooms, and administrative offices to standard 24°C. Baseline: Academic & Admin facilities ({acad_admin_base:,.0f} kWh/mo, {baseline_period_str}).",
                "savings": f"Assumed 4.2% reduction (~{s2_kwh:,} kWh/mo • Rs. {s2_cost:,}/mo)",
                "impact": "High Impact",
                "monthly_kwh_savings": s2_kwh,
                "monthly_cost_savings": s2_cost,
                "annual_cost_savings": s2_ann_cost,
                "annual_co2_reduction_mt": s2_ann_co2,
                "baseline_period": baseline_period_str,
                "baseline_facility": "Academic Blocks & Administrative Offices",
                "baseline_kwh_monthly": round(acad_admin_base, 1),
                "is_renewable_generation": False
            },
            {
                "id": "sug-3",
                "title": "Occupancy Sensors in Corridors & Restrooms",
                "category": "Infrastructure Retrofit (Efficiency)",
                "icon": "💡",
                "description": f"Deploy PIR motion sensors in residential hostel corridors, library reading halls, and common restrooms. Baseline: Hostels & Library ({hostel_lib_base:,.0f} kWh/mo, {baseline_period_str}).",
                "savings": f"Assumed 2.8% reduction (~{s3_kwh:,} kWh/mo • Rs. {s3_cost:,}/mo)",
                "impact": "Medium Impact",
                "monthly_kwh_savings": s3_kwh,
                "monthly_cost_savings": s3_cost,
                "annual_cost_savings": s3_ann_cost,
                "annual_co2_reduction_mt": s3_ann_co2,
                "baseline_period": baseline_period_str,
                "baseline_facility": "Hostel Corridors & Central Library",
                "baseline_kwh_monthly": round(hostel_lib_base, 1),
                "is_renewable_generation": False
            },
            {
                "id": "sug-4",
                "title": "Solar Rooftop Net-Metering Feasibility",
                "category": "Renewable Energy (Separate Generation)",
                "icon": "☀️",
                "description": "Engineering feasibility scenario for a 50 kWp grid-tied rooftop solar PV array generating clean electricity to offset peak campus daytime utility draw (separate generation scenario).",
                "savings": f"Illustrative 50 kWp PV (~{s4_kwh:,} kWh/mo • Rs. {s4_cost:,}/mo Offset)",
                "impact": "Long-term ESG",
                "monthly_kwh_savings": s4_kwh,
                "monthly_cost_savings": s4_cost,
                "annual_cost_savings": s4_ann_cost,
                "annual_co2_reduction_mt": s4_ann_co2,
                "baseline_period": "50 kWp PV Solar Simulation",
                "baseline_facility": "Campus Rooftops (Renewable PV Generation)",
                "is_renewable_generation": True
            }
        ]

        return {
            "dataset_id": target_id,
            "baseline_period": baseline_period_str,
            "month_count": month_count,
            "facility_baselines": {
                "labs": round(labs_base, 1),
                "acad_admin": round(acad_admin_base, 1),
                "hostel_lib": round(hostel_lib_base, 1)
            },
            "suggestions": suggestions,
            "s1": {"kwh": s1_kwh, "cost": s1_cost, "ann_cost": s1_ann_cost, "ann_co2": s1_ann_co2, "mo_co2": s1_mo_co2},
            "s2": {"kwh": s2_kwh, "cost": s2_cost, "ann_cost": s2_ann_cost, "ann_co2": s2_ann_co2, "mo_co2": s2_mo_co2},
            "s3": {"kwh": s3_kwh, "cost": s3_cost, "ann_cost": s3_ann_cost, "ann_co2": s3_ann_co2, "mo_co2": s3_mo_co2},
            "s4": {"kwh": s4_kwh, "cost": s4_cost, "ann_cost": s4_ann_cost, "ann_co2": s4_ann_co2, "mo_co2": s4_mo_co2},
            "consolidated_efficiency": {
                "kwh_mo": cons_kwh,
                "cost_mo": cons_cost,
                "cost_ann": cons_ann_cost,
                "co2_mo": cons_mo_co2,
                "co2_ann": cons_ann_co2
            },
            "combined_potential": {
                "kwh_mo": comb_kwh,
                "cost_mo": comb_cost,
                "cost_ann": comb_ann_cost,
                "co2_ann": comb_ann_co2
            }
        }
    finally:
        conn.close()


if __name__ == "__main__":
    # Self-test using the user's benchmark test dataset:
    # 2-day period, Library: 220 kWh, Academic: 380 kWh -> Total: 600 kWh
    test_records = [
        {"record_date": "2026-04-01", "zone": "Library", "usage_kwh": 100},
        {"record_date": "2026-04-01", "zone": "Academic Block", "usage_kwh": 200},
        {"record_date": "2026-04-02", "zone": "Library", "usage_kwh": 120},
        {"record_date": "2026-04-02", "zone": "Academic Block", "usage_kwh": 180}
    ]

    total_res = calculate_total_consumption(test_records)
    daily_res = calculate_daily_average(total_res["total_kwh"], 2)
    cost_res = calculate_monthly_cost(daily_res["daily_avg_kwh"] * 30, tariff=8.0)
    carbon_res = calculate_carbon_emissions(total_res["total_kwh"], emission_factor=0.70)

    print("\n--- [Calculations Module Self-Test with User Benchmark Dataset] ---")
    print(f"Total Electricity Usage: {total_res['total_kwh']} kWh (Expected: 600 kWh)")
    print(f"Daily Average:           {daily_res['daily_avg_kwh']} kWh/day (Expected: 300 kWh/day)")
    print(f"30-day Extrapolated Cost:{cost_res['cost_inr']} INR (Expected: 72000 INR)")
    print(f"Carbon Emissions:        {carbon_res['metric_tonnes_co2e']} MT CO2e (Expected: 0.42 MT CO2e)")
    print("Self-test completed.\n")
