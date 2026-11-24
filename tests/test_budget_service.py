import math
import sqlite3

import pandas as pd
import pytest

from services.budget_service import (
    load_budget_assumptions,
    initialize_budget_database,
    create_budget,
    list_budgets,
    get_budget,
    update_budget,
    delete_budget,
    seed_default_budgets,
    classify_budget_status,
    calculate_budget_utilization,
    calculate_monthly_spending,
    forecast_monthly_spending,
    assess_projected_budget,
    generate_budget_monitoring_report,
    calculate_aggregate_budget_summary,
)


# ---------------------------------------------------------
# Test Fixtures
# ---------------------------------------------------------

@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "test_finops.db"

    initialize_budget_database(db_path=path)

    return path


@pytest.fixture
def seeded_db(db_path):

    seed_default_budgets(db_path=db_path)

    return db_path


@pytest.fixture
def billing_data():

    departments = {
        "Development": 40.0,
        "E-commerce": 120.0,
        "Analytics": 60.0,
        "Customer Services": 32.0,
        "IT Operations": 28.0,
    }

    records = []

    dates = pd.date_range(
        "2026-10-01",
        "2026-11-23",
        freq="D",
    )

    for date in dates:

        for department, daily_cost in departments.items():

            records.append({
                "Date": date,
                "Service": "AmazonEC2",
                "Region": "us-east-1",
                "Department": department,
                "Project": "Test Project",
                "ResourceId": f"resource-{department}",
                "CostUSD": daily_cost,
                "Source": "Simulated Billing Data",
            })

    return pd.DataFrame(records)


# =========================================================
# SECTION 1: BUDGET ASSUMPTIONS
# =========================================================

def test_budget_assumptions():

    assumptions = load_budget_assumptions()

    assert assumptions["currency"] == "USD"

    assert assumptions["organization_monthly_budget"] == 5000

    assert assumptions["default_budget_period"] == "Monthly"

    assert len(assumptions["department_budgets"]) == 5


def test_default_departmental_allocation():

    assumptions = load_budget_assumptions()

    total = sum(
        item["monthly_budget"]
        for item in assumptions["department_budgets"]
    )

    assert total == 7000


def test_alert_thresholds():

    thresholds = load_budget_assumptions()[
        "alert_thresholds"
    ]

    assert thresholds["warning_percentage"] == 50

    assert thresholds["high_percentage"] == 80

    assert thresholds["critical_percentage"] == 100


# =========================================================
# SECTION 2: DATABASE AND CRUD OPERATIONS
# =========================================================

def test_database_initialization(db_path):

    assert db_path.exists()

    assert list_budgets(db_path=db_path) == []


def test_repeated_database_initialization(db_path):

    initialize_budget_database(db_path=db_path)

    initialize_budget_database(db_path=db_path)

    assert list_budgets(db_path=db_path) == []


def test_create_department_budget(db_path):

    budget_id = create_budget(
        name="Development Budget",
        scope="Department",
        monthly_budget=1000,
        department="Development",
        description="Test budget",
        db_path=db_path,
    )

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget["name"] == "Development Budget"

    assert budget["scope"] == "Department"

    assert budget["department"] == "Development"

    assert budget["monthly_budget"] == 1000

    assert budget["description"] == "Test budget"


def test_create_organization_budget(db_path):

    budget_id = create_budget(
        name="Organization Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget["scope"] == "Organization"

    assert budget["department"] is None

    assert budget["monthly_budget"] == 5000


def test_budget_persistence(db_path):

    budget_id = create_budget(
        name="Persistent Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    initialize_budget_database(db_path=db_path)

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget is not None

    assert budget["monthly_budget"] == 5000


def test_list_multiple_budgets(seeded_db):

    budgets = list_budgets(
        db_path=seeded_db,
    )

    assert len(budgets) == 5


def test_get_nonexistent_budget(db_path):

    assert get_budget(
        99999,
        db_path=db_path,
    ) is None


def test_update_budget(db_path):

    budget_id = create_budget(
        name="Original Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    updated = update_budget(
        budget_id=budget_id,
        name="Updated Budget",
        scope="Organization",
        monthly_budget=8000,
        description="Updated description",
        db_path=db_path,
    )

    assert updated is True

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget["name"] == "Updated Budget"

    assert budget["monthly_budget"] == 8000

    assert budget["description"] == "Updated description"


def test_update_nonexistent_budget(db_path):

    updated = update_budget(
        budget_id=99999,
        name="Missing Budget",
        scope="Organization",
        monthly_budget=1000,
        db_path=db_path,
    )

    assert updated is False


def test_delete_budget(db_path):

    budget_id = create_budget(
        name="Temporary Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    assert delete_budget(
        budget_id,
        db_path=db_path,
    ) is True

    assert get_budget(
        budget_id,
        db_path=db_path,
    ) is None


def test_delete_nonexistent_budget(db_path):

    assert delete_budget(
        99999,
        db_path=db_path,
    ) is False


def test_delete_does_not_affect_other_budgets(seeded_db):

    budget_id = create_budget(
        name="Organization Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=seeded_db,
    )

    delete_budget(
        budget_id,
        db_path=seeded_db,
    )

    budgets = list_budgets(
        db_path=seeded_db,
    )

    assert len(budgets) == 5

    assert sum(
        budget["monthly_budget"]
        for budget in budgets
    ) == 7000


# =========================================================
# SECTION 3: INPUT VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "invalid_amount",
    [
        0,
        -100,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        "1000",
        None,
    ],
)
def test_invalid_budget_amount(db_path, invalid_amount):

    with pytest.raises(ValueError):

        create_budget(
            name="Invalid Budget",
            scope="Organization",
            monthly_budget=invalid_amount,
            db_path=db_path,
        )


@pytest.mark.parametrize(
    "invalid_name",
    [
        "",
        "   ",
        None,
    ],
)
def test_invalid_budget_name(db_path, invalid_name):

    with pytest.raises(ValueError):

        create_budget(
            name=invalid_name,
            scope="Organization",
            monthly_budget=1000,
            db_path=db_path,
        )


@pytest.mark.parametrize(
    "invalid_scope",
    [
        "",
        "Project",
        "Invalid",
        None,
    ],
)
def test_invalid_budget_scope(db_path, invalid_scope):

    with pytest.raises(ValueError):

        create_budget(
            name="Test Budget",
            scope=invalid_scope,
            monthly_budget=1000,
            db_path=db_path,
        )


@pytest.mark.parametrize(
    "invalid_department",
    [
        None,
        "",
        "   ",
    ],
)
def test_missing_department(db_path, invalid_department):

    with pytest.raises(ValueError):

        create_budget(
            name="Department Budget",
            scope="Department",
            monthly_budget=1000,
            department=invalid_department,
            db_path=db_path,
        )


def test_budget_name_whitespace_trimmed(db_path):

    budget_id = create_budget(
        name="  Test Budget  ",
        scope="Department",
        monthly_budget=1000,
        department="  Development  ",
        db_path=db_path,
    )

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget["name"] == "Test Budget"

    assert budget["department"] == "Development"


# =========================================================
# SECTION 4: DUPLICATE PREVENTION
# =========================================================

@pytest.mark.parametrize(
    "department",
    [
        "Development",
        "development",
        "DEVELOPMENT",
    ],
)
def test_duplicate_department_budget(
    seeded_db,
    department,
):

    with pytest.raises(sqlite3.IntegrityError):

        create_budget(
            name="Duplicate Budget",
            scope="Department",
            monthly_budget=2000,
            department=department,
            db_path=seeded_db,
        )

    assert len(
        list_budgets(db_path=seeded_db)
    ) == 5


def test_duplicate_organization_budget(db_path):

    create_budget(
        name="First Organization Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    with pytest.raises(sqlite3.IntegrityError):

        create_budget(
            name="Second Organization Budget",
            scope="Organization",
            monthly_budget=8000,
            db_path=db_path,
        )


def test_conflicting_update_rolls_back(seeded_db):

    budgets = list_budgets(
        db_path=seeded_db,
    )

    development = next(
        budget
        for budget in budgets
        if budget["department"] == "Development"
    )

    with pytest.raises(sqlite3.IntegrityError):

        update_budget(
            budget_id=development["id"],
            name="Conflicting Budget",
            scope="Department",
            monthly_budget=2000,
            department="Analytics",
            db_path=seeded_db,
        )

    original = get_budget(
        development["id"],
        db_path=seeded_db,
    )

    assert original["department"] == "Development"

    assert original["monthly_budget"] == 1000


# =========================================================
# SECTION 5: DEFAULT BUDGET PROVISIONING
# =========================================================

def test_seed_default_budgets(db_path):

    result = seed_default_budgets(
        db_path=db_path,
    )

    assert result["created_count"] == 5

    assert result["skipped_count"] == 0

    assert result["default_departmental_allocation"] == 7000


def test_seed_is_idempotent(seeded_db):

    result = seed_default_budgets(
        db_path=seeded_db,
    )

    assert result["created_count"] == 0

    assert result["skipped_count"] == 5


def test_seed_preserves_customized_budget(db_path):

    budget_id = create_budget(
        name="Custom Development Budget",
        scope="Department",
        monthly_budget=1500,
        department="Development",
        db_path=db_path,
    )

    result = seed_default_budgets(
        db_path=db_path,
    )

    assert result["created_count"] == 4

    assert result["skipped_count"] == 1

    budget = get_budget(
        budget_id,
        db_path=db_path,
    )

    assert budget["monthly_budget"] == 1500


def test_seed_preserves_organization_budget(db_path):

    budget_id = create_budget(
        name="Organization Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=db_path,
    )

    seed_default_budgets(
        db_path=db_path,
    )

    assert len(
        list_budgets(db_path=db_path)
    ) == 6

    assert get_budget(
        budget_id,
        db_path=db_path,
    )["monthly_budget"] == 5000


# =========================================================
# SECTION 6: BUDGET STATUS CLASSIFICATION
# =========================================================

@pytest.mark.parametrize(
    "utilization,expected_status",
    [
        (0, "Normal"),
        (25, "Normal"),
        (49.99, "Normal"),
        (50, "Warning"),
        (65, "Warning"),
        (79.99, "Warning"),
        (80, "High"),
        (90, "High"),
        (99.99, "High"),
        (100, "Critical"),
        (100.01, "Over Budget"),
        (150, "Over Budget"),
        (500, "Over Budget"),
    ],
)
def test_budget_status_thresholds(
    utilization,
    expected_status,
):

    assert classify_budget_status(
        utilization
    ) == expected_status


@pytest.mark.parametrize(
    "invalid_utilization",
    [
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        "50",
        None,
    ],
)
def test_invalid_budget_status_input(
    invalid_utilization,
):

    with pytest.raises(ValueError):

        classify_budget_status(
            invalid_utilization
        )


# =========================================================
# SECTION 7: BUDGET UTILIZATION
# =========================================================

@pytest.mark.parametrize(
    "spending,utilization,status",
    [
        (0, 0, "Normal"),
        (250, 25, "Normal"),
        (500, 50, "Warning"),
        (800, 80, "High"),
        (1000, 100, "Critical"),
        (1200, 120, "Over Budget"),
    ],
)
def test_budget_utilization(
    spending,
    utilization,
    status,
):

    result = calculate_budget_utilization(
        monthly_budget=1000,
        actual_spending=spending,
    )

    assert result["utilization_percentage"] == utilization

    assert result["remaining_budget"] == 1000 - spending

    assert result["status"] == status

    assert result["over_budget_amount"] == max(
        0,
        spending - 1000,
    )

    assert result["is_over_budget"] == (
        spending > 1000
    )


@pytest.mark.parametrize(
    "invalid_budget",
    [
        0,
        -1,
        float("nan"),
        float("inf"),
        True,
        None,
        "1000",
    ],
)
def test_invalid_utilization_budget(invalid_budget):

    with pytest.raises(ValueError):

        calculate_budget_utilization(
            monthly_budget=invalid_budget,
            actual_spending=100,
        )


@pytest.mark.parametrize(
    "invalid_spending",
    [
        -1,
        float("nan"),
        float("inf"),
        True,
        None,
        "100",
    ],
)
def test_invalid_actual_spending(invalid_spending):

    with pytest.raises(ValueError):

        calculate_budget_utilization(
            monthly_budget=1000,
            actual_spending=invalid_spending,
        )


def test_remaining_budget_percentage():

    result = calculate_budget_utilization(
        monthly_budget=1000,
        actual_spending=750,
    )

    assert result["remaining_percentage"] == 25


# =========================================================
# SECTION 8: MONTHLY SPENDING CALCULATIONS
# =========================================================

def test_completed_month_spending(billing_data):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=10,
        as_of_date="2026-11-23",
    )

    assert result["actual_spending"] == 8680

    assert result["calendar_days"] == 31

    assert result["observed_days"] == 31

    assert result["remaining_days"] == 0

    assert result["complete_month"] is True

    assert result["record_count"] == 155


def test_partial_month_spending(billing_data):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    assert result["actual_spending"] == 6440

    assert result["calendar_days"] == 30

    assert result["elapsed_days"] == 23

    assert result["observed_days"] == 23

    assert result["remaining_days"] == 7

    assert result["record_count"] == 115

    assert result["complete_month"] is False


@pytest.mark.parametrize(
    "department,expected_spending",
    [
        ("Development", 920),
        ("E-commerce", 2760),
        ("Analytics", 1380),
        ("Customer Services", 736),
        ("IT Operations", 644),
    ],
)
def test_department_monthly_spending(
    billing_data,
    department,
    expected_spending,
):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        scope="Department",
        department=department,
        as_of_date="2026-11-23",
    )

    assert result["actual_spending"] == expected_spending

    assert result["record_count"] == 23


def test_reporting_cutoff_excludes_later_records(
    billing_data,
):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-10",
    )

    assert result["actual_spending"] == 2800

    assert result["elapsed_days"] == 10

    assert result["observed_days"] == 10

    assert result["remaining_days"] == 20


def test_future_month_spending(billing_data):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=12,
        as_of_date="2026-11-23",
    )

    assert result["actual_spending"] == 0

    assert result["observed_days"] == 0

    assert result["elapsed_days"] == 0

    assert result["has_billing_data"] is False


def test_unknown_department(billing_data):

    result = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        scope="Department",
        department="Unknown Department",
        as_of_date="2026-11-23",
    )

    assert result["record_count"] == 0

    assert result["has_billing_data"] is False


@pytest.mark.parametrize(
    "invalid_month",
    [
        0,
        13,
        -1,
        True,
        "11",
    ],
)
def test_invalid_reporting_month(
    billing_data,
    invalid_month,
):

    with pytest.raises(ValueError):

        calculate_monthly_spending(
            billing_data,
            year=2026,
            month=invalid_month,
        )


@pytest.mark.parametrize(
    "invalid_year",
    [
        0,
        1899,
        9999,
        True,
        "2026",
    ],
)
def test_invalid_reporting_year(
    billing_data,
    invalid_year,
):

    with pytest.raises(ValueError):

        calculate_monthly_spending(
            billing_data,
            year=invalid_year,
            month=11,
        )


def test_leap_year_calendar_days(billing_data):

    result = calculate_monthly_spending(
        billing_data,
        year=2024,
        month=2,
        as_of_date="2024-02-29",
    )

    assert result["calendar_days"] == 29


# =========================================================
# SECTION 9: SPENDING FORECASTS
# =========================================================

def test_monthly_spending_forecast(billing_data):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    forecast = forecast_monthly_spending(
        spending
    )

    assert forecast["forecast_available"] is True

    assert forecast["average_daily_spending"] == 280

    assert forecast["projected_remaining_spending"] == 1960

    assert forecast["projected_monthly_spending"] == 8400

    assert forecast["forecast_status"] == "Projected"


def test_completed_month_forecast(billing_data):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=10,
        as_of_date="2026-11-23",
    )

    forecast = forecast_monthly_spending(
        spending
    )

    assert forecast["forecast_available"] is True

    assert forecast["projected_monthly_spending"] == 8680

    assert forecast["projected_remaining_spending"] == 0

    assert forecast["forecast_status"] == "Completed Month"


def test_missing_billing_day_withholds_forecast(
    billing_data,
):

    incomplete = billing_data[
        billing_data["Date"] != pd.Timestamp(
            "2026-11-10"
        )
    ]

    spending = calculate_monthly_spending(
        incomplete,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    forecast = forecast_monthly_spending(
        spending
    )

    assert forecast["missing_days"] == 1

    assert forecast["forecast_available"] is False

    assert forecast["projected_monthly_spending"] is None

    assert forecast["forecast_status"] == "Incomplete Data"


def test_future_month_forecast_unavailable(
    billing_data,
):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=12,
        as_of_date="2026-11-23",
    )

    forecast = forecast_monthly_spending(
        spending
    )

    assert forecast["forecast_available"] is False

    assert forecast["projected_monthly_spending"] is None

    assert forecast["forecast_status"] == "Unavailable"


def test_zero_spending_with_complete_coverage(
    billing_data,
):

    zero_cost_data = billing_data.copy()

    zero_cost_data["CostUSD"] = 0.0

    spending = calculate_monthly_spending(
        zero_cost_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    forecast = forecast_monthly_spending(
        spending
    )

    assert forecast["forecast_available"] is True

    assert forecast["projected_monthly_spending"] == 0


# =========================================================
# SECTION 10: PROJECTED BUDGET ASSESSMENTS
# =========================================================

@pytest.mark.parametrize(
    "budget,expected_alert",
    [
        (5000, "Already Over Budget"),
        (7000, "Projected Budget Overrun"),
        (8400, "Projected Budget Exhaustion"),
        (10000, "Projected High Utilization"),
        (14000, "Projected Warning"),
        (20000, "Within Budget"),
    ],
)
def test_projected_budget_alerts(
    billing_data,
    budget,
    expected_alert,
):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    assessment = assess_projected_budget(
        budget,
        spending,
    )

    assert assessment["forecast_alert"] == expected_alert


def test_projected_overrun_amount(billing_data):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
    )

    assessment = assess_projected_budget(
        7000,
        spending,
    )

    assert assessment["projected_over_budget"] is True

    assert assessment["projected_overrun_amount"] == 1400


def test_unavailable_projected_assessment(
    billing_data,
):

    spending = calculate_monthly_spending(
        billing_data,
        year=2026,
        month=12,
        as_of_date="2026-11-23",
    )

    assessment = assess_projected_budget(
        7000,
        spending,
    )

    assert assessment["projected_assessment"] is None

    assert assessment["forecast_alert"] == (
        "Forecast Unavailable"
    )


# =========================================================
# SECTION 11: CONSOLIDATED BUDGET MONITORING
# =========================================================

def test_monitoring_report(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    assert report["budget_count"] == 5

    assert report["department_budget_count"] == 5

    assert report["organization_budget_count"] == 0

    assert report["departmental_allocation"] == 7000

    assert report["forecast_available_count"] == 5

    assert report["over_budget_count"] == 0

    assert report["projected_overrun_count"] == 5

    assert report["alert_count"] == 5


def test_monitoring_status_summary(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    status_counts = report[
        "status_summary"
    ].set_index("Status")["Budget Count"]

    assert status_counts["High"] == 5

    assert status_counts.sum() == 5


def test_monitoring_financial_reconciliation(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    details = report["budget_details"]

    assert details["Actual Spending (USD)"].sum() == 6440

    assert details["Projected Monthly Spending (USD)"].sum() == 8400

    assert details["Projected Overrun (USD)"].sum() == 1400


def test_monitoring_completed_month(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=10,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    assert report["over_budget_count"] == 5

    assert report["forecast_available_count"] == 5

    assert (
        report["budget_details"]["Forecast Status"]
        == "Completed Month"
    ).all()


def test_monitoring_future_month(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=12,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    assert report["unavailable_budget_count"] == 5

    assert report["forecast_available_count"] == 0

    assert report["projected_overrun_count"] == 0

    assert report["budget_details"][
        "Actual Spending (USD)"
    ].isna().all()


def test_monitoring_without_budgets(
    billing_data,
    db_path,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=db_path,
    )

    assert report["budget_count"] == 0

    assert report["budget_details"].empty

    assert report["alerts"].empty

    assert report["departmental_allocation"] == 0


def test_monitoring_case_insensitive_department(
    billing_data,
    db_path,
):

    create_budget(
        name="Development Budget",
        scope="Department",
        monthly_budget=1000,
        department="development",
        db_path=db_path,
    )

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=db_path,
    )

    assert report["forecast_available_count"] == 1

    assert report["budget_details"].iloc[0][
        "Actual Spending (USD)"
    ] == 920


def test_monitoring_missing_department_metadata(
    billing_data,
    seeded_db,
):

    unallocated_data = billing_data.copy()

    unallocated_data["Department"] = "Unallocated"

    report = generate_budget_monitoring_report(
        unallocated_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    assert report["unavailable_budget_count"] == 5

    assert report["forecast_available_count"] == 0


def test_monitoring_default_reporting_cutoff(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        db_path=seeded_db,
    )

    assert pd.Timestamp(
        report["reporting_date"]
    ) == pd.Timestamp("2026-11-23")


# =========================================================
# SECTION 12: AGGREGATE FINANCIAL SUMMARIES
# =========================================================

def test_aggregate_department_summary(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report,
        scope="Department",
    )

    assert summary["budget_count"] == 5

    assert summary["total_monthly_allocation"] == 7000

    assert summary["total_annual_allocation"] == 84000

    assert summary["total_actual_spending"] == 6440

    assert summary["total_remaining_budget"] == 560

    assert summary["aggregate_utilization_percentage"] == 92

    assert summary["aggregate_status"] == "High"

    assert summary["total_projected_spending"] == 8400

    assert summary["projected_utilization_percentage"] == 120

    assert summary["net_projected_overrun"] == 1400

    assert summary["projected_status"] == "Over Budget"


def test_aggregate_scope_separation(
    billing_data,
    seeded_db,
):

    create_budget(
        name="Organization Budget",
        scope="Organization",
        monthly_budget=5000,
        db_path=seeded_db,
    )

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    department = calculate_aggregate_budget_summary(
        report,
        scope="Department",
    )

    organization = calculate_aggregate_budget_summary(
        report,
        scope="Organization",
    )

    assert report["budget_count"] == 6

    assert department["budget_count"] == 5

    assert organization["budget_count"] == 1

    assert department["total_monthly_allocation"] == 7000

    assert organization["total_monthly_allocation"] == 5000

    assert department["total_actual_spending"] == 6440

    assert organization["total_actual_spending"] == 6440

    assert organization["net_actual_overrun"] == 1440

    assert organization["net_projected_overrun"] == 3400


def test_aggregate_empty_scope(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report,
        scope="Organization",
    )

    assert summary["budget_count"] == 0

    assert summary["total_monthly_allocation"] == 0

    assert summary["total_actual_spending"] is None

    assert summary["total_projected_spending"] is None


def test_aggregate_incomplete_data(
    billing_data,
    seeded_db,
):

    incomplete = billing_data[
        billing_data["Date"] != pd.Timestamp(
            "2026-11-10"
        )
    ]

    report = generate_budget_monitoring_report(
        incomplete,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report
    )

    assert summary["actual_complete"] is False

    assert summary["forecast_complete"] is False

    assert summary["total_actual_spending"] is None

    assert summary["total_projected_spending"] is None

    assert summary["total_monthly_allocation"] == 7000


def test_aggregate_missing_single_department(
    billing_data,
    seeded_db,
):

    incomplete = billing_data[
        billing_data["Department"] != "Development"
    ]

    report = generate_budget_monitoring_report(
        incomplete,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report
    )

    assert summary["actual_available_count"] == 4

    assert summary["forecast_available_count"] == 4

    assert summary["actual_complete"] is False

    assert summary["forecast_complete"] is False

    assert summary["total_actual_spending"] is None


def test_aggregate_future_month(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=12,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report
    )

    assert summary["total_monthly_allocation"] == 7000

    assert summary["total_actual_spending"] is None

    assert summary["total_projected_spending"] is None

    assert summary["aggregate_status"] == "Unavailable"


def test_aggregate_net_vs_individual_overruns(
    billing_data,
    seeded_db,
):

    budgets = list_budgets(
        db_path=seeded_db,
    )

    development = next(
        budget
        for budget in budgets
        if budget["department"] == "Development"
    )

    update_budget(
        budget_id=development["id"],
        name=development["name"],
        scope="Department",
        monthly_budget=2000,
        department="Development",
        db_path=seeded_db,
    )

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report
    )

    assert summary["total_monthly_allocation"] == 8000

    assert summary["total_projected_spending"] == 8400

    assert summary["net_projected_overrun"] == 400

    assert summary[
        "combined_individual_projected_overruns"
    ] == 1200


def test_aggregate_financial_balance(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    summary = calculate_aggregate_budget_summary(
        report
    )

    assert math.isclose(
        summary["total_actual_spending"]
        + summary["total_remaining_budget"],
        summary["total_monthly_allocation"],
        abs_tol=0.01,
    )

    assert math.isclose(
        summary["total_projected_spending"]
        + summary["projected_remaining_budget"],
        summary["total_monthly_allocation"],
        abs_tol=0.01,
    )


def test_invalid_aggregate_scope(
    billing_data,
    seeded_db,
):

    report = generate_budget_monitoring_report(
        billing_data,
        year=2026,
        month=11,
        as_of_date="2026-11-23",
        db_path=seeded_db,
    )

    with pytest.raises(ValueError):

        calculate_aggregate_budget_summary(
            report,
            scope="Invalid",
        )