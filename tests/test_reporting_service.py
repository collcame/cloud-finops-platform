
import pandas as pd
import pytest

from services.reporting_service import (
    prepare_reporting_data,
    filter_reporting_data,
    calculate_cost_summary,
    calculate_daily_costs,
    calculate_monthly_costs,
    calculate_cost_breakdown,
    compare_reporting_periods,
    generate_historical_report,
    generate_infrastructure_report,
    generate_configuration_breakdown,
    generate_optimization_report,
    generate_management_report,
)

from services.configuration_service import (
    initialize_database,
    create_configuration,
    add_resource,
)

from services.pdf_report_service import (
    generate_pdf_report,
)


# ---------------------------------------------------------
# Test Fixtures
# ---------------------------------------------------------

@pytest.fixture(autouse=True)
def initialize_test_databases(tmp_path):

    for filename in [
        "test_finops.db",
        "empty.db",
        "empty_configuration.db",
        "test.db",
    ]:

        initialize_database(
            db_path=tmp_path / filename
        )

@pytest.fixture
def billing_data():

    records = []

    for date in pd.date_range(
        "2026-09-01",
        periods=61,
        freq="D",
    ):

        records.extend([
            {
                "Date": date,
                "Service": "AmazonEC2",
                "Region": "us-east-1",
                "Department": "Development",
                "Project": "Application",
                "ResourceId": "ec2-001",
                "CostUSD": 10.0,
                "Source": "Simulated Billing Data",
            },
            {
                "Date": date,
                "Service": "AmazonS3",
                "Region": "us-west-2",
                "Department": "Analytics",
                "Project": "Storage",
                "ResourceId": "s3-001",
                "CostUSD": 5.0,
                "Source": "Simulated Billing Data",
            },
        ])

    return pd.DataFrame(records)


@pytest.fixture
def empty_billing_data(billing_data):

    return billing_data.iloc[0:0].copy()


@pytest.fixture
def configuration_database(tmp_path):

    db_path = tmp_path / "test_finops.db"

    configuration_id = create_configuration(
        name="Reporting Test Configuration",
        description="Temporary test configuration",
        db_path=db_path,
    )

    add_resource(
        configuration_id=configuration_id,
        service="AmazonEC2",
        region="us-east-1",
        resource_type="m5.large",
        quantity=2,
        parameters={
            "hours_per_month": 730,
            "operating_system": "Linux",
        },
        db_path=db_path,
    )

    return db_path, configuration_id


@pytest.fixture(scope="module")
def medium_optimization():

    return generate_optimization_report(
        maximum_implementation_risk="Medium",
        monthly_budget=5000,
    )


# ---------------------------------------------------------
# Historical Data Preparation
# ---------------------------------------------------------

def test_prepare_reporting_data(billing_data):

    result = prepare_reporting_data(billing_data)

    assert len(result) == 122

    assert pd.api.types.is_datetime64_any_dtype(
        result["Date"]
    )

    assert result["CostUSD"].sum() == pytest.approx(
        915.0
    )


def test_prepare_does_not_modify_original(billing_data):

    original = billing_data.copy(deep=True)

    prepare_reporting_data(billing_data)

    pd.testing.assert_frame_equal(
        billing_data,
        original,
    )


@pytest.mark.parametrize(
    "column",
    [
        "Date",
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "CostUSD",
        "Source",
    ],
)
def test_missing_required_column(
    billing_data,
    column,
):

    invalid = billing_data.drop(
        columns=[column]
    )

    with pytest.raises(ValueError):

        prepare_reporting_data(invalid)


@pytest.mark.parametrize(
    "invalid_cost",
    [
        -1,
        float("inf"),
        float("-inf"),
        float("nan"),
        "invalid",
    ],
)
def test_invalid_billing_cost(
    billing_data,
    invalid_cost,
):

    invalid = billing_data.copy()

    invalid["CostUSD"] = invalid[
        "CostUSD"
    ].astype(object)

    invalid.loc[0, "CostUSD"] = invalid_cost

    with pytest.raises(ValueError):

        prepare_reporting_data(invalid)


def test_invalid_billing_date(billing_data):

    invalid = billing_data.copy()

    invalid["Date"] = invalid[
        "Date"
    ].astype(object)

    invalid.loc[0, "Date"] = "invalid-date"

    with pytest.raises(ValueError):

        prepare_reporting_data(invalid)


def test_missing_department_is_unallocated(
    billing_data,
):

    billing_data.loc[0, "Department"] = None

    result = prepare_reporting_data(
        billing_data
    )

    assert "Unallocated" in result[
        "Department"
    ].values


# ---------------------------------------------------------
# Historical Filters
# ---------------------------------------------------------

def test_date_filter(billing_data):

    result = filter_reporting_data(
        billing_data,
        start_date="2026-09-01",
        end_date="2026-09-10",
    )

    assert len(result) == 20

    assert result["CostUSD"].sum() == pytest.approx(
        150.0
    )


@pytest.mark.parametrize(
    "filters, expected_cost",
    [
        (
            {"services": ["AmazonEC2"]},
            610.0,
        ),
        (
            {"services": ["AmazonS3"]},
            305.0,
        ),
        (
            {"regions": ["us-east-1"]},
            610.0,
        ),
        (
            {"departments": ["Analytics"]},
            305.0,
        ),
        (
            {"projects": ["Application"]},
            610.0,
        ),
        (
            {"departments": []},
            0.0,
        ),
        (
            {"services": ["UnknownService"]},
            0.0,
        ),
    ],
)
def test_category_filters(
    billing_data,
    filters,
    expected_cost,
):

    result = filter_reporting_data(
        billing_data,
        **filters,
    )

    assert result["CostUSD"].sum() == pytest.approx(
        expected_cost
    )


def test_combined_filters(billing_data):

    result = filter_reporting_data(
        billing_data,
        start_date="2026-09-01",
        end_date="2026-09-10",
        services=["AmazonEC2"],
        departments=["Development"],
    )

    assert len(result) == 10

    assert result["CostUSD"].sum() == pytest.approx(
        100.0
    )


def test_invalid_date_range(billing_data):

    with pytest.raises(ValueError):

        filter_reporting_data(
            billing_data,
            start_date="2026-10-01",
            end_date="2026-09-01",
        )


# ---------------------------------------------------------
# Historical Cost Summary
# ---------------------------------------------------------

def test_cost_summary(billing_data):

    summary = calculate_cost_summary(
        billing_data
    )

    assert summary["total_cost"] == pytest.approx(
        915.0
    )

    assert summary["average_daily_cost"] == pytest.approx(
        15.0
    )

    assert summary["projected_monthly_cost"] == pytest.approx(
        450.0
    )

    assert summary["annualized_cost"] == pytest.approx(
        5475.0
    )

    assert summary["peak_daily_cost"] == pytest.approx(
        15.0
    )

    assert summary["reporting_days"] == 61

    assert summary["record_count"] == 122

    assert summary["service_count"] == 2

    assert summary["region_count"] == 2

    assert summary["department_count"] == 2

    assert summary["resource_count"] == 2


def test_empty_cost_summary(empty_billing_data):

    summary = calculate_cost_summary(
        empty_billing_data
    )

    assert summary["total_cost"] == 0

    assert summary["record_count"] == 0

    assert summary["reporting_days"] == 0


def test_unallocated_metadata_excluded(
    billing_data,
):

    billing_data["Department"] = "Unallocated"

    billing_data["Region"] = "Not provided"

    billing_data["ResourceId"] = ""

    summary = calculate_cost_summary(
        billing_data
    )

    assert summary["department_count"] == 0

    assert summary["region_count"] == 0

    assert summary["resource_count"] == 0


# ---------------------------------------------------------
# Daily and Monthly Trends
# ---------------------------------------------------------

def test_daily_costs(billing_data):

    result = calculate_daily_costs(
        billing_data
    )

    assert len(result) == 61

    assert result["Cost (USD)"].sum() == pytest.approx(
        915.0
    )

    assert result[
        "Cumulative Cost (USD)"
    ].iloc[-1] == pytest.approx(915.0)

    assert result[
        "7-Day Moving Average (USD)"
    ].iloc[-1] == pytest.approx(15.0)


def test_monthly_costs(billing_data):

    result = calculate_monthly_costs(
        billing_data
    )

    assert len(result) == 2

    assert result["Cost (USD)"].sum() == pytest.approx(
        915.0
    )

    september = result.loc[
        result["Month"] == "2026-09"
    ].iloc[0]

    october = result.loc[
        result["Month"] == "2026-10"
    ].iloc[0]

    assert september["Cost (USD)"] == pytest.approx(
        450.0
    )

    assert october["Cost (USD)"] == pytest.approx(
        465.0
    )

    assert bool(september["Complete Month"])

    assert bool(october["Complete Month"])

    assert october[
        "Month-over-Month Change (%)"
    ] == pytest.approx(
        (465 - 450) / 450 * 100
    )


def test_incomplete_month(billing_data):

    filtered = filter_reporting_data(
        billing_data,
        end_date="2026-10-15",
    )

    result = calculate_monthly_costs(
        filtered
    )

    october = result.loc[
        result["Month"] == "2026-10"
    ].iloc[0]

    assert not bool(
        october["Complete Month"]
    )

    assert pd.isna(
        october["Month-over-Month Change (%)"]
    )


@pytest.mark.parametrize(
    "calculation",
    [
        calculate_daily_costs,
        calculate_monthly_costs,
    ],
)
def test_empty_cost_trends(
    empty_billing_data,
    calculation,
):

    assert calculation(
        empty_billing_data
    ).empty


# ---------------------------------------------------------
# Cost Breakdowns
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "group_by",
    [
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "Source",
    ],
)
def test_cost_breakdown_reconciliation(
    billing_data,
    group_by,
):

    result = calculate_cost_breakdown(
        billing_data,
        group_by=group_by,
    )

    assert result["Cost (USD)"].sum() == pytest.approx(
        915.0
    )

    assert result["Cost Share (%)"].sum() == pytest.approx(
        100.0
    )


def test_invalid_breakdown_group(billing_data):

    with pytest.raises(ValueError):

        calculate_cost_breakdown(
            billing_data,
            group_by="InvalidColumn",
        )


def test_zero_cost_breakdown(billing_data):

    billing_data["CostUSD"] = 0.0

    result = calculate_cost_breakdown(
        billing_data,
        group_by="Service",
    )

    assert result["Cost (USD)"].sum() == 0

    assert result["Cost Share (%)"].sum() == 0


# ---------------------------------------------------------
# Historical Period Comparisons
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "period_days",
    [7, 14, 30],
)
def test_period_comparison(
    billing_data,
    period_days,
):

    result = compare_reporting_periods(
        billing_data,
        period_days=period_days,
    )

    expected_cost = period_days * 15

    assert result["current_cost"] == pytest.approx(
        expected_cost
    )

    assert result["previous_cost"] == pytest.approx(
        expected_cost
    )

    assert result["cost_change"] == pytest.approx(
        0
    )

    assert result["percentage_change"] == pytest.approx(
        0
    )

    assert result["comparison_complete"]


def test_incomplete_period_comparison(
    billing_data,
):

    filtered = filter_reporting_data(
        billing_data,
        start_date="2026-10-20",
    )

    result = compare_reporting_periods(
        filtered,
        period_days=30,
    )

    assert not result["comparison_complete"]

    assert result["percentage_change"] is None


@pytest.mark.parametrize(
    "period_days",
    [0, -1, 1.5, True],
)
def test_invalid_comparison_period(
    billing_data,
    period_days,
):

    with pytest.raises(ValueError):

        compare_reporting_periods(
            billing_data,
            period_days=period_days,
        )


def test_zero_previous_period_cost(
    billing_data,
):

    billing_data.loc[
        billing_data["Date"] < "2026-10-02",
        "CostUSD",
    ] = 0.0

    result = compare_reporting_periods(
        billing_data,
        period_days=30,
    )

    assert result["previous_cost"] == 0

    assert result["percentage_change"] is None


# ---------------------------------------------------------
# Historical Report Integration
# ---------------------------------------------------------

def test_historical_report_reconciliation(
    billing_data,
):

    report = generate_historical_report(
        billing_data
    )

    expected = report["summary"]["total_cost"]

    assert expected == pytest.approx(915.0)

    for key in [
        "daily_costs",
        "monthly_costs",
        "service_breakdown",
        "region_breakdown",
        "department_breakdown",
        "project_breakdown",
        "resource_breakdown",
        "source_breakdown",
    ]:

        assert report[key][
            "Cost (USD)"
        ].sum() == pytest.approx(expected)


def test_filtered_historical_report(
    billing_data,
):

    report = generate_historical_report(
        billing_data,
        departments=["Analytics"],
    )

    assert report["summary"][
        "total_cost"
    ] == pytest.approx(305.0)

    assert report["summary"][
        "department_count"
    ] == 1


def test_empty_historical_report(
    empty_billing_data,
):

    report = generate_historical_report(
        empty_billing_data
    )

    assert report["summary"]["total_cost"] == 0

    assert report["billing_records"].empty


# ---------------------------------------------------------
# Infrastructure Reporting
# ---------------------------------------------------------

def test_infrastructure_report(
    configuration_database,
):

    db_path, _ = configuration_database

    report = generate_infrastructure_report(
        db_path=db_path
    )

    assert report["configuration_count"] == 1

    assert report[
        "complete_configuration_count"
    ] == 1

    assert report[
        "incomplete_configuration_count"
    ] == 0

    assert report["configuration_summary"][
        "Monthly Cost (USD)"
    ].iloc[0] == pytest.approx(140.16)


@pytest.mark.parametrize(
    "group_by",
    [
        "Service",
        "Region",
        "Resource Type",
        "Cost Component",
        "Pricing Source",
    ],
)
def test_configuration_breakdown(
    configuration_database,
    group_by,
):

    db_path, configuration_id = (
        configuration_database
    )

    report = generate_infrastructure_report(
        db_path=db_path
    )

    breakdown = generate_configuration_breakdown(
        report,
        configuration_id,
        group_by=group_by,
    )

    assert breakdown[
        "Monthly Cost (USD)"
    ].sum() == pytest.approx(140.16)

    assert breakdown[
        "Annual Cost (USD)"
    ].sum() == pytest.approx(
        140.16 * 12
    )

    assert breakdown[
        "Cost Share (%)"
    ].sum() == pytest.approx(100.0)


def test_empty_infrastructure_report(tmp_path):

    report = generate_infrastructure_report(
        db_path=tmp_path / "empty.db"
    )

    assert report["configuration_count"] == 0

    assert report["configuration_summary"].empty

    assert report["cost_components"].empty


def test_empty_configuration_is_incomplete(
    tmp_path,
):

    db_path = tmp_path / "empty_configuration.db"

    create_configuration(
        name="Empty Configuration",
        db_path=db_path,
    )

    report = generate_infrastructure_report(
        db_path=db_path
    )

    assert report["configuration_count"] == 1

    assert report[
        "incomplete_configuration_count"
    ] == 1


def test_invalid_configuration_identifier(
    configuration_database,
):

    db_path, _ = configuration_database

    report = generate_infrastructure_report(
        db_path=db_path
    )

    with pytest.raises(ValueError):

        generate_configuration_breakdown(
            report,
            configuration_id=999999,
        )


# ---------------------------------------------------------
# Optimization Reporting
# ---------------------------------------------------------

def test_optimization_financial_reconciliation(
    medium_optimization,
):

    summary = medium_optimization["summary"]

    assert summary[
        "baseline_monthly_cost"
    ] - summary[
        "monthly_savings"
    ] == pytest.approx(
        summary["optimized_monthly_cost"]
    )

    assert summary[
        "monthly_savings"
    ] * 12 == pytest.approx(
        summary["annual_savings"]
    )

    assert summary[
        "annual_savings"
    ] - summary[
        "transition_costs"
    ] == pytest.approx(
        summary["first_year_net_savings"]
    )


def test_optimization_category_reconciliation(
    medium_optimization,
):

    summary = medium_optimization["summary"]

    categories = medium_optimization[
        "category_savings"
    ]

    assert categories[
        "Monthly Savings (USD)"
    ].sum() == pytest.approx(
        summary["monthly_savings"]
    )

    assert categories[
        "Annual Savings (USD)"
    ].sum() == pytest.approx(
        summary["annual_savings"]
    )

    assert categories[
        "Savings Share (%)"
    ].sum() == pytest.approx(100.0)


def test_recommendation_status_reconciliation(
    medium_optimization,
):

    summary = medium_optimization["summary"]

    status = medium_optimization[
        "recommendation_status"
    ]

    assert status["Count"].sum() == summary[
        "total_recommendations"
    ]

    assert len(
        medium_optimization[
            "selected_recommendations"
        ]
    ) == summary["selected_count"]


def test_medium_risk_restriction(
    medium_optimization,
):

    selected = medium_optimization[
        "selected_recommendations"
    ]

    assert set(
        selected["Implementation Risk"]
    ).issubset({
        "Low",
        "Medium",
    })


def test_selected_recommendations_do_not_overlap(
    medium_optimization,
):

    selected = medium_optimization[
        "selected_recommendations"
    ]

    conflict_groups = selected[
        "Conflict Group"
    ].dropna()

    assert conflict_groups.is_unique


def test_budget_override():

    report = generate_optimization_report(
        maximum_implementation_risk="Medium",
        monthly_budget=3000,
    )

    summary = report["summary"]

    assert summary["monthly_budget"] == 3000

    assert not summary["optimized_within_budget"]

    assert summary[
        "optimized_budget_variance"
    ] == pytest.approx(
        3000 - summary["optimized_monthly_cost"]
    )


@pytest.mark.parametrize(
    "budget",
    [
        0,
        -100,
        float("inf"),
        float("nan"),
        True,
    ],
)
def test_invalid_budget(budget):

    with pytest.raises(ValueError):

        generate_optimization_report(
            monthly_budget=budget
        )


def test_invalid_risk():

    with pytest.raises(ValueError):

        generate_optimization_report(
            maximum_implementation_risk="Invalid"
        )


def test_risk_savings_order():

    low = generate_optimization_report(
        maximum_implementation_risk="Low"
    )["summary"]

    medium = generate_optimization_report(
        maximum_implementation_risk="Medium"
    )["summary"]

    high = generate_optimization_report(
        maximum_implementation_risk="High"
    )["summary"]

    assert (
        low["monthly_savings"]
        <= medium["monthly_savings"]
        <= high["monthly_savings"]
    )


# ---------------------------------------------------------
# Consolidated Management Report
# ---------------------------------------------------------

def test_management_report_structure(
    billing_data,
    configuration_database,
):

    db_path, _ = configuration_database

    report = generate_management_report(
        billing_data=billing_data,
        db_path=db_path,
        monthly_budget=5000,
    )

    assert set(report.keys()) == {
        "metadata",
        "historical",
        "infrastructure",
        "optimization",
    }

    assert report["metadata"]["currency"] == "USD"

    assert report["historical"]["summary"][
        "total_cost"
    ] == pytest.approx(915.0)

    assert report["infrastructure"][
        "configuration_count"
    ] == 1

    assert report["optimization"]["summary"][
        "monthly_budget"
    ] == 5000


def test_historical_filters_do_not_change_optimization(
    billing_data,
    configuration_database,
):

    db_path, _ = configuration_database

    full_report = generate_management_report(
        billing_data=billing_data,
        db_path=db_path,
    )

    filtered_report = generate_management_report(
        billing_data=billing_data,
        departments=["Analytics"],
        db_path=db_path,
    )

    assert filtered_report["historical"]["summary"][
        "total_cost"
    ] == pytest.approx(305.0)

    assert filtered_report["optimization"]["summary"][
        "monthly_savings"
    ] == pytest.approx(
        full_report["optimization"]["summary"][
            "monthly_savings"
        ]
    )

    pd.testing.assert_frame_equal(
        full_report["infrastructure"][
            "configuration_summary"
        ],
        filtered_report["infrastructure"][
            "configuration_summary"
        ],
    )


def test_management_comparison_outside_window(
    billing_data,
    tmp_path,
):

    report = generate_management_report(
        billing_data=billing_data,
        start_date="2026-10-25",
        end_date="2026-10-31",
        comparison_days=30,
        db_path=tmp_path / "test.db",
    )

    assert report["historical"]["summary"][
        "total_cost"
    ] == pytest.approx(105.0)

    comparison = report["historical"][
        "period_comparison"
    ]

    assert comparison[
        "current_cost"
    ] == pytest.approx(450.0)

    assert comparison[
        "previous_cost"
    ] == pytest.approx(450.0)

    assert comparison["comparison_complete"]


def test_management_report_empty_filter(
    billing_data,
    tmp_path,
):

    report = generate_management_report(
        billing_data=billing_data,
        departments=[],
        db_path=tmp_path / "test.db",
    )

    assert report["historical"]["summary"][
        "total_cost"
    ] == 0

    assert report["historical"][
        "billing_records"
    ].empty

    assert report["optimization"]["summary"][
        "monthly_savings"
    ] > 0


# ---------------------------------------------------------
# PDF Report Generation
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "risk",
    ["Low", "Medium", "High"],
)
def test_pdf_generation(
    billing_data,
    configuration_database,
    risk,
):

    db_path, _ = configuration_database

    report = generate_management_report(
        billing_data=billing_data,
        db_path=db_path,
        maximum_implementation_risk=risk,
    )

    pdf_bytes = generate_pdf_report(report)

    assert isinstance(pdf_bytes, bytes)

    assert pdf_bytes.startswith(b"%PDF-")

    assert pdf_bytes.rstrip().endswith(b"%%EOF")

    assert len(pdf_bytes) > 1000


def test_pdf_with_empty_historical_data(
    empty_billing_data,
    tmp_path,
):

    report = generate_management_report(
        billing_data=empty_billing_data,
        db_path=tmp_path / "empty.db",
    )

    pdf_bytes = generate_pdf_report(report)

    assert pdf_bytes.startswith(b"%PDF-")

    assert pdf_bytes.rstrip().endswith(b"%%EOF")


def test_pdf_with_invalid_report():

    with pytest.raises(ValueError):

        generate_pdf_report({})