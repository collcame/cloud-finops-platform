import json
import math

from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing

from services.configuration_service import get_connection


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

ASSUMPTIONS_PATH = Path("data/budget_assumptions.json")

SUPPORTED_SCOPES = {
    "Organization",
    "Department",
}


# ---------------------------------------------------------
# Budget Assumptions
# ---------------------------------------------------------

def load_budget_assumptions():

    with open(ASSUMPTIONS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# ---------------------------------------------------------
# Database Initialization
# ---------------------------------------------------------

def initialize_budget_database(db_path=None):

    with closing(get_connection(db_path)) as connection:

        with connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    department TEXT,
                    monthly_budget REAL NOT NULL
                        CHECK (monthly_budget > 0),
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,

                    CHECK (
                        scope IN ('Organization', 'Department')
                    ),

                    CHECK (
                        (scope = 'Organization'
                            AND department IS NULL)
                        OR
                        (scope = 'Department'
                            AND department IS NOT NULL)
                    )
                )
                """
            )

            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS
                    unique_department_budget
                ON budgets (department COLLATE NOCASE)
                WHERE scope = 'Department'
                """
            )

            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS
                    unique_organization_budget
                ON budgets (scope)
                WHERE scope = 'Organization'
                """
            )

# ---------------------------------------------------------
# Utility Functions
# ---------------------------------------------------------

def current_timestamp():

    return datetime.now(timezone.utc).isoformat()


def validate_budget(
    name,
    scope,
    monthly_budget,
    department=None,
):

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Budget name cannot be empty.")

    if scope not in SUPPORTED_SCOPES:
        raise ValueError("Unsupported budget scope.")

    if (
        isinstance(monthly_budget, bool)
        or not isinstance(monthly_budget, (int, float))
        or not math.isfinite(monthly_budget)
        or monthly_budget <= 0
    ):
        raise ValueError(
            "Monthly budget must be a positive finite number."
        )

    if scope == "Department":

        if (
            not isinstance(department, str)
            or not department.strip()
        ):
            raise ValueError(
                "A department is required for departmental budgets."
            )

        department = department.strip()

    elif department is not None:

        raise ValueError(
            "Organization budgets cannot specify a department."
        )

    return name.strip(), department


# ---------------------------------------------------------
# Create Budget
# ---------------------------------------------------------

def create_budget(
    name,
    scope,
    monthly_budget,
    department=None,
    description="",
    db_path=None,
):

    name, department = validate_budget(
        name,
        scope,
        monthly_budget,
        department,
    )

    initialize_budget_database(db_path)

    timestamp = current_timestamp()

    with closing(get_connection(db_path)) as connection:

        with connection:

            cursor = connection.execute(
                """
                INSERT INTO budgets (
                    name,
                    scope,
                    department,
                    monthly_budget,
                    description,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    scope,
                    department,
                    float(monthly_budget),
                    description,
                    timestamp,
                    timestamp,
                ),
            )

            return cursor.lastrowid


# ---------------------------------------------------------
# Retrieve Budgets
# ---------------------------------------------------------

def list_budgets(db_path=None):

    initialize_budget_database(db_path)

    with closing(get_connection(db_path)) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM budgets
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def get_budget(budget_id, db_path=None):

    initialize_budget_database(db_path)

    with closing(get_connection(db_path)) as connection:

        row = connection.execute(
            """
            SELECT *
            FROM budgets
            WHERE id = ?
            """,
            (budget_id,),
        ).fetchone()

        return dict(row) if row is not None else None


# ---------------------------------------------------------
# Update Budget
# ---------------------------------------------------------

def update_budget(
    budget_id,
    name,
    scope,
    monthly_budget,
    department=None,
    description="",
    db_path=None,
):

    name, department = validate_budget(
        name,
        scope,
        monthly_budget,
        department,
    )

    initialize_budget_database(db_path)

    with closing(get_connection(db_path)) as connection:

        with connection:

            cursor = connection.execute(
                """
                UPDATE budgets
                SET
                    name = ?,
                    scope = ?,
                    department = ?,
                    monthly_budget = ?,
                    description = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    name,
                    scope,
                    department,
                    float(monthly_budget),
                    description,
                    current_timestamp(),
                    budget_id,
                ),
            )

            return cursor.rowcount > 0


# ---------------------------------------------------------
# Delete Budget
# ---------------------------------------------------------

def delete_budget(budget_id, db_path=None):

    initialize_budget_database(db_path)

    with closing(get_connection(db_path)) as connection:

        with connection:

            cursor = connection.execute(
                """
                DELETE FROM budgets
                WHERE id = ?
                """,
                (budget_id,),
            )

            return cursor.rowcount > 0

# ---------------------------------------------------------
# Budget Threshold Classification
# ---------------------------------------------------------

def classify_budget_status(utilization_percentage):

    if (
        isinstance(utilization_percentage, bool)
        or not isinstance(utilization_percentage, (int, float))
        or not math.isfinite(utilization_percentage)
        or utilization_percentage < 0
    ):
        raise ValueError(
            "Budget utilization must be a non-negative finite number."
        )

    thresholds = load_budget_assumptions()["alert_thresholds"]

    warning = thresholds["warning_percentage"]
    high = thresholds["high_percentage"]
    critical = thresholds["critical_percentage"]

    if utilization_percentage > critical:
        return "Over Budget"

    if utilization_percentage == critical:
        return "Critical"

    if utilization_percentage >= high:
        return "High"

    if utilization_percentage >= warning:
        return "Warning"

    return "Normal"


def calculate_budget_utilization(
    monthly_budget,
    actual_spending,
):

    if (
        isinstance(monthly_budget, bool)
        or not isinstance(monthly_budget, (int, float))
        or not math.isfinite(monthly_budget)
        or monthly_budget <= 0
    ):
        raise ValueError(
            "Monthly budget must be a positive finite number."
        )

    if (
        isinstance(actual_spending, bool)
        or not isinstance(actual_spending, (int, float))
        or not math.isfinite(actual_spending)
        or actual_spending < 0
    ):
        raise ValueError(
            "Actual spending must be a non-negative finite number."
        )

    utilization = (actual_spending / monthly_budget) * 100

    remaining_budget = monthly_budget - actual_spending

    return {
        "monthly_budget": float(monthly_budget),
        "actual_spending": float(actual_spending),
        "remaining_budget": remaining_budget,
        "utilization_percentage": utilization,
        "remaining_percentage": 100 - utilization,
        "over_budget_amount": max(0, -remaining_budget),
        "status": classify_budget_status(utilization),
        "is_over_budget": actual_spending > monthly_budget,
    }

# ---------------------------------------------------------
# Historical Billing Integration
# ---------------------------------------------------------

import pandas as pd

from services.reporting_service import (
    load_reporting_data,
    prepare_reporting_data,
)


def calculate_monthly_spending(
    billing_data,
    year,
    month,
    scope="Organization",
    department=None,
    as_of_date=None,
):

    if (
        isinstance(year, bool)
        or not isinstance(year, int)
        or not 1900 <= year <= 9998
    ):
        raise ValueError("Invalid reporting year.")

    if (
        isinstance(month, bool)
        or not isinstance(month, int)
        or not 1 <= month <= 12
    ):
        raise ValueError("Month must be between 1 and 12.")

    if scope not in SUPPORTED_SCOPES:
        raise ValueError("Unsupported budget scope.")

    if scope == "Department":

        if (
            not isinstance(department, str)
            or not department.strip()
        ):
            raise ValueError(
                "A department is required."
            )

        department = department.strip()

    elif department is not None:

        raise ValueError(
            "Organization scope cannot specify a department."
        )

    prepared = prepare_reporting_data(billing_data)

    month_start = pd.Timestamp(
        year=year,
        month=month,
        day=1,
    )

    month_end = month_start + pd.offsets.MonthEnd(0)

    if as_of_date is None:

        reporting_date = pd.Timestamp.today().normalize()

    else:

        reporting_date = pd.Timestamp(
            as_of_date
        ).normalize()

    if pd.isna(reporting_date):
        raise ValueError("Invalid reporting date.")

    reporting_end = min(month_end, reporting_date)

    monthly_data = prepared[
        (prepared["Date"] >= month_start)
        & (prepared["Date"] <= reporting_end)
    ].copy()

    if scope == "Department":

        monthly_data = monthly_data[
            monthly_data["Department"] == department
        ].copy()

    actual_spending = float(
        monthly_data["CostUSD"].sum()
    )

    calendar_days = month_end.day

    elapsed_days = max(
        0,
        (reporting_end - month_start).days + 1,
    )

    observed_days = int(
        monthly_data["Date"].nunique()
    )

    return {
        "year": year,
        "month": month,
        "scope": scope,
        "department": department,
        "month_start": month_start,
        "month_end": month_end,
        "reporting_end": reporting_end,
        "actual_spending": actual_spending,
        "calendar_days": calendar_days,
        "elapsed_days": elapsed_days,
        "observed_days": observed_days,
        "remaining_days": calendar_days - elapsed_days,
        "record_count": len(monthly_data),
        "has_billing_data": not monthly_data.empty,
        "complete_month": observed_days == calendar_days,
        "data_sources": sorted(
            monthly_data["Source"].unique().tolist()
        ),
        "billing_records": monthly_data.reset_index(
            drop=True
        ),
    }

# ---------------------------------------------------------
# Monthly Spending Forecast
# ---------------------------------------------------------

def forecast_monthly_spending(spending_result):

    actual_spending = spending_result["actual_spending"]
    calendar_days = spending_result["calendar_days"]
    elapsed_days = spending_result["elapsed_days"]
    observed_days = spending_result["observed_days"]

    missing_days = max(
        0,
        elapsed_days - observed_days,
    )

    result = {
        "actual_spending": actual_spending,
        "calendar_days": calendar_days,
        "elapsed_days": elapsed_days,
        "observed_days": observed_days,
        "missing_days": missing_days,
        "average_daily_spending": None,
        "projected_remaining_spending": None,
        "projected_monthly_spending": None,
        "forecast_available": False,
        "forecast_method": "Linear daily spending projection",
        "forecast_status": None,
        "warning": None,
    }

    # No billing data available
    if observed_days == 0:

        result["forecast_status"] = "Unavailable"

        result["warning"] = (
            "No billing records are available for this period."
        )

        return result

    # Incomplete billing coverage
    if missing_days > 0:

        result["forecast_status"] = "Incomplete Data"

        result["warning"] = (
            f"Billing records are missing for {missing_days} "
            "elapsed day(s). A reliable monthly forecast "
            "cannot be calculated."
        )

        return result

    average_daily_spending = (
        actual_spending / observed_days
    )

    remaining_days = max(
        0,
        calendar_days - elapsed_days,
    )

    projected_remaining_spending = (
        average_daily_spending * remaining_days
    )

    projected_monthly_spending = (
        actual_spending + projected_remaining_spending
    )

    result.update({
        "average_daily_spending": average_daily_spending,
        "projected_remaining_spending": projected_remaining_spending,
        "projected_monthly_spending": projected_monthly_spending,
        "forecast_available": True,
        "forecast_status": (
            "Completed Month"
            if remaining_days == 0
            else "Projected"
        ),
    })

    return result


# ---------------------------------------------------------
# Projected Budget Assessment
# ---------------------------------------------------------

def assess_projected_budget(
    monthly_budget,
    spending_result,
):

    actual_assessment = calculate_budget_utilization(
        monthly_budget,
        spending_result["actual_spending"],
    )

    forecast = forecast_monthly_spending(
        spending_result
    )

    result = {
        "actual_assessment": actual_assessment,
        "actual_assessment_available": (
            spending_result["has_billing_data"]
        ),
        "forecast": forecast,
        "projected_assessment": None,
        "projected_over_budget": None,
        "projected_overrun_amount": None,
        "forecast_alert": None,
    }

    if not forecast["forecast_available"]:

        result["forecast_alert"] = "Forecast Unavailable"

        return result

    projected_assessment = calculate_budget_utilization(
        monthly_budget,
        forecast["projected_monthly_spending"],
    )

    result.update({
        "projected_assessment": projected_assessment,
        "projected_over_budget": (
            projected_assessment["is_over_budget"]
        ),
        "projected_overrun_amount": (
            projected_assessment["over_budget_amount"]
        ),
    })

    if actual_assessment["is_over_budget"]:

        result["forecast_alert"] = "Already Over Budget"

    elif projected_assessment["is_over_budget"]:

        result["forecast_alert"] = "Projected Budget Overrun"

    elif projected_assessment["status"] == "Critical":

        result["forecast_alert"] = "Projected Budget Exhaustion"

    elif projected_assessment["status"] == "High":

        result["forecast_alert"] = "Projected High Utilization"

    elif projected_assessment["status"] == "Warning":

        result["forecast_alert"] = "Projected Warning"

    else:

        result["forecast_alert"] = "Within Budget"

    return result

# ---------------------------------------------------------
# Default Budget Provisioning
# ---------------------------------------------------------

def seed_default_budgets(db_path=None):

    initialize_budget_database(db_path)

    assumptions = load_budget_assumptions()

    created_budgets = []
    skipped_budgets = []

    with closing(get_connection(db_path)) as connection:

        with connection:

            connection.execute("BEGIN IMMEDIATE")

            for item in assumptions["department_budgets"]:

                department = item["department"]
                monthly_budget = item["monthly_budget"]

                name, department = validate_budget(
                    name=f"{department} Monthly Budget",
                    scope="Department",
                    monthly_budget=monthly_budget,
                    department=department,
                )

                existing = connection.execute(
                    """
                    SELECT id
                    FROM budgets
                    WHERE scope = 'Department'
                    AND department = ? COLLATE NOCASE
                    LIMIT 1
                    """,
                    (department,),
                ).fetchone()

                if existing is not None:

                    skipped_budgets.append({
                        "id": existing["id"],
                        "department": department,
                        "reason": "Department budget already exists",
                    })

                    continue

                timestamp = current_timestamp()

                cursor = connection.execute(
                    """
                    INSERT INTO budgets (
                        name,
                        scope,
                        department,
                        monthly_budget,
                        description,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        "Department",
                        department,
                        float(monthly_budget),
                        "Default departmental budget for "
                        "the simulated billing scenario.",
                        timestamp,
                        timestamp,
                    ),
                )

                created_budgets.append({
                    "id": cursor.lastrowid,
                    "name": name,
                    "department": department,
                    "monthly_budget": float(monthly_budget),
                })

    return {
        "created_count": len(created_budgets),
        "skipped_count": len(skipped_budgets),
        "created_budgets": created_budgets,
        "skipped_budgets": skipped_budgets,
        "default_departmental_allocation": sum(
            item["monthly_budget"]
            for item in assumptions["department_budgets"]
        ),
        "currency": assumptions["currency"],
    }

# ---------------------------------------------------------
# Consolidated Budget Monitoring
# ---------------------------------------------------------

def generate_budget_monitoring_report(
    billing_data,
    year,
    month,
    as_of_date=None,
    db_path=None,
):

    prepared = prepare_reporting_data(billing_data)

    budgets = list_budgets(db_path=db_path)

    if as_of_date is None:

        as_of_date = (
            prepared["Date"].max()
            if not prepared.empty
            else pd.Timestamp.today().normalize()
        )

    reporting_date = pd.Timestamp(
        as_of_date
    ).normalize()

    if pd.isna(reporting_date):
        raise ValueError("Invalid reporting date.")

    results = []
    warnings = []

    # Normalize department names for consistent matching.
    department_lookup = {
        department.casefold(): department
        for department in prepared["Department"].unique()
    }

    for budget in budgets:

        department = budget["department"]

        if budget["scope"] == "Department":

            department = department_lookup.get(
                department.casefold(),
                department,
            )

        spending = calculate_monthly_spending(
            billing_data=prepared,
            year=year,
            month=month,
            scope=budget["scope"],
            department=department,
            as_of_date=reporting_date,
        )

        assessment = assess_projected_budget(
            monthly_budget=budget["monthly_budget"],
            spending_result=spending,
        )

        actual = assessment["actual_assessment"]
        forecast = assessment["forecast"]
        projected = assessment["projected_assessment"]

        actual_available = assessment[
            "actual_assessment_available"
        ]

        if not actual_available:

            warnings.append(
                f"{budget['name']}: No matching billing "
                "records are available."
            )

        elif forecast["missing_days"] > 0:

            warnings.append(
                f"{budget['name']}: Actual spending may "
                "be incomplete because billing days are missing."
            )

        if forecast["warning"]:

            warnings.append(
                f"{budget['name']}: {forecast['warning']}"
            )

        results.append({
            "Budget ID": budget["id"],
            "Budget Name": budget["name"],
            "Scope": budget["scope"],
            "Department": (
                budget["department"]
                if budget["department"] is not None
                else "All Departments"
            ),
            "Monthly Budget (USD)": budget["monthly_budget"],
            "Annual Budget (USD)": budget["monthly_budget"] * 12,
            "Actual Spending (USD)": (
                actual["actual_spending"]
                if actual_available
                else None
            ),
            "Remaining Budget (USD)": (
                actual["remaining_budget"]
                if actual_available
                else None
            ),
            "Budget Utilization (%)": (
                actual["utilization_percentage"]
                if actual_available
                else None
            ),
            "Actual Overrun (USD)": (
                actual["over_budget_amount"]
                if actual_available
                else None
            ),
            "Status": (
                actual["status"]
                if actual_available
                else "Unavailable"
            ),
            "Average Daily Spending (USD)": (
                forecast["average_daily_spending"]
            ),
            "Projected Monthly Spending (USD)": (
                forecast["projected_monthly_spending"]
            ),
            "Projected Utilization (%)": (
                projected["utilization_percentage"]
                if projected is not None
                else None
            ),
            "Projected Remaining Budget (USD)": (
                projected["remaining_budget"]
                if projected is not None
                else None
            ),
            "Projected Overrun (USD)": (
                assessment["projected_overrun_amount"]
            ),
            "Forecast Alert": assessment["forecast_alert"],
            "Forecast Available": forecast["forecast_available"],
            "Forecast Status": forecast["forecast_status"],
            "Actual Data Available": actual_available,
            "Calendar Days": spending["calendar_days"],
            "Elapsed Days": spending["elapsed_days"],
            "Observed Days": spending["observed_days"],
            "Missing Days": forecast["missing_days"],
            "Remaining Days": spending["remaining_days"],
            "Billing Records": spending["record_count"],
            "Data Source": ", ".join(
                spending["data_sources"]
            ) or "Unavailable",
        })

    columns = [
        "Budget ID",
        "Budget Name",
        "Scope",
        "Department",
        "Monthly Budget (USD)",
        "Annual Budget (USD)",
        "Actual Spending (USD)",
        "Remaining Budget (USD)",
        "Budget Utilization (%)",
        "Actual Overrun (USD)",
        "Status",
        "Average Daily Spending (USD)",
        "Projected Monthly Spending (USD)",
        "Projected Utilization (%)",
        "Projected Remaining Budget (USD)",
        "Projected Overrun (USD)",
        "Forecast Alert",
        "Forecast Available",
        "Forecast Status",
        "Actual Data Available",
        "Calendar Days",
        "Elapsed Days",
        "Observed Days",
        "Missing Days",
        "Remaining Days",
        "Billing Records",
        "Data Source",
    ]

    monitoring = pd.DataFrame(
        results,
        columns=columns,
    )

    department_budgets = monitoring[
        monitoring["Scope"] == "Department"
    ].copy()

    organization_budgets = monitoring[
        monitoring["Scope"] == "Organization"
    ].copy()

    # Keep organizational and departmental allocations separate.
    departmental_allocation = float(
        department_budgets["Monthly Budget (USD)"].sum()
    )

    organization_allocation = (
        float(
            organization_budgets["Monthly Budget (USD)"].sum()
        )
        if not organization_budgets.empty
        else None
    )

    status_order = [
        "Normal",
        "Warning",
        "High",
        "Critical",
        "Over Budget",
        "Unavailable",
    ]

    status_summary = pd.DataFrame([
        {
            "Status": status,
            "Budget Count": int(
                (monitoring["Status"] == status).sum()
            ),
        }
        for status in status_order
    ])

    alerts = monitoring[
        monitoring["Status"].isin([
            "Warning",
            "High",
            "Critical",
            "Over Budget",
            "Unavailable",
        ])
        | monitoring["Forecast Alert"].isin([
            "Projected Budget Overrun",
            "Projected Budget Exhaustion",
            "Projected High Utilization",
            "Projected Warning",
            "Already Over Budget",
            "Forecast Unavailable",
        ])
    ].copy()

    return {
        "year": year,
        "month": month,
        "reporting_date": reporting_date,
        "currency": load_budget_assumptions()["currency"],
        "budget_count": len(monitoring),
        "department_budget_count": len(department_budgets),
        "organization_budget_count": len(organization_budgets),
        "departmental_allocation": departmental_allocation,
        "organization_allocation": organization_allocation,
        "over_budget_count": int(
            (monitoring["Status"] == "Over Budget").sum()
        ),
        "projected_overrun_count": int(
            (monitoring["Projected Overrun (USD)"] > 0).sum()
        ),
        "forecast_available_count": int(
            monitoring["Forecast Available"].sum()
        ),
        "unavailable_budget_count": int(
            (monitoring["Status"] == "Unavailable").sum()
        ),
        "alert_count": len(alerts),
        "budget_details": monitoring,
        "department_budgets": department_budgets,
        "organization_budgets": organization_budgets,
        "status_summary": status_summary,
        "alerts": alerts,
        "warnings": warnings,
        "data_sources": sorted(
            prepared["Source"].unique().tolist()
        ),
    }

# ---------------------------------------------------------
# Aggregate Budget Financial Summary
# ---------------------------------------------------------

def calculate_aggregate_budget_summary(
    monitoring_report,
    scope="Department",
):

    if scope not in SUPPORTED_SCOPES:
        raise ValueError("Unsupported budget scope.")

    details = monitoring_report["budget_details"]

    selected = details[
        details["Scope"] == scope
    ].copy()

    budget_count = len(selected)

    total_allocation = float(
        selected["Monthly Budget (USD)"].sum()
    )

    actual_available_count = int(
        selected["Actual Data Available"].sum()
    )

    forecast_available_count = int(
        selected["Forecast Available"].sum()
    )

    actual_complete = (
        budget_count > 0
        and actual_available_count == budget_count
        and (selected["Missing Days"] == 0).all()
    )

    forecast_complete = (
        budget_count > 0
        and forecast_available_count == budget_count
    )

    result = {
        "scope": scope,
        "budget_count": budget_count,
        "total_monthly_allocation": total_allocation,
        "total_annual_allocation": total_allocation * 12,
        "actual_available_count": actual_available_count,
        "forecast_available_count": forecast_available_count,
        "actual_complete": bool(actual_complete),
        "forecast_complete": bool(forecast_complete),
        "total_actual_spending": None,
        "total_remaining_budget": None,
        "aggregate_utilization_percentage": None,
        "aggregate_status": "Unavailable",
        "net_actual_overrun": None,
        "combined_individual_actual_overruns": None,
        "total_projected_spending": None,
        "projected_remaining_budget": None,
        "projected_utilization_percentage": None,
        "projected_status": "Unavailable",
        "net_projected_overrun": None,
        "combined_individual_projected_overruns": None,
        "projected_over_budget": None,
        "over_budget_count": int(
            (selected["Status"] == "Over Budget").sum()
        ),
        "projected_overrun_count": int(
            (selected["Projected Overrun (USD)"] > 0).sum()
        ),
        "warnings": [],
    }

    if budget_count == 0:

        result["warnings"].append(
            f"No {scope.lower()} budgets are configured."
        )

        return result

    # Aggregate actual spending only when all budgets
    # have complete billing coverage.

    if actual_complete:

        total_actual = float(
            selected["Actual Spending (USD)"].sum()
        )

        actual = calculate_budget_utilization(
            total_allocation,
            total_actual,
        )

        result.update({
            "total_actual_spending": total_actual,
            "total_remaining_budget": (
                actual["remaining_budget"]
            ),
            "aggregate_utilization_percentage": (
                actual["utilization_percentage"]
            ),
            "aggregate_status": actual["status"],
            "net_actual_overrun": (
                actual["over_budget_amount"]
            ),
            "combined_individual_actual_overruns": float(
                selected["Actual Overrun (USD)"].sum()
            ),
        })

    else:

        result["warnings"].append(
            "Aggregate actual spending is unavailable "
            "because one or more budgets have missing "
            "or incomplete billing data."
        )

    # Aggregate projected spending only when every
    # selected budget has an available forecast.

    if forecast_complete:

        total_projected = float(
            selected["Projected Monthly Spending (USD)"].sum()
        )

        projected = calculate_budget_utilization(
            total_allocation,
            total_projected,
        )

        result.update({
            "total_projected_spending": total_projected,
            "projected_remaining_budget": (
                projected["remaining_budget"]
            ),
            "projected_utilization_percentage": (
                projected["utilization_percentage"]
            ),
            "projected_status": projected["status"],
            "net_projected_overrun": (
                projected["over_budget_amount"]
            ),
            "combined_individual_projected_overruns": float(
                selected["Projected Overrun (USD)"].sum()
            ),
            "projected_over_budget": (
                projected["is_over_budget"]
            ),
        })

    else:

        result["warnings"].append(
            "Aggregate projected spending is unavailable "
            "because one or more budget forecasts "
            "are unavailable."
        )

    return result