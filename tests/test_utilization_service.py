import math

import numpy as np
import pandas as pd
import pytest

from services.estimation_service import load_pricing_data

from services.utilization_service import (
    load_utilization_assumptions,
    load_utilization_resources,
    load_utilization_data,
    prepare_utilization_data,
    calculate_utilization_statistics,
    calculate_telemetry_coverage,
    calculate_resource_statistics,
    classify_resource_utilization,
    get_utilization_instance_price,
    calculate_instance_cost,
    calculate_resource_cost,
    calculate_projected_utilization,
    evaluate_rightsizing_candidate,
    generate_resource_rightsizing_recommendation,
    generate_utilization_report
)


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture(scope="module")
def assumptions():
    return load_utilization_assumptions()


@pytest.fixture(scope="module")
def inventory():
    return load_utilization_resources()


@pytest.fixture(scope="module")
def telemetry():
    return load_utilization_data()


@pytest.fixture(scope="module")
def pricing():
    return load_pricing_data()


@pytest.fixture(scope="module")
def resource_statistics(telemetry):

    return {
        resource_id: calculate_resource_statistics(group)
        for resource_id, group in telemetry.groupby("ResourceId")
    }


@pytest.fixture(scope="module")
def report(telemetry, pricing):

    return generate_utilization_report(
        utilization_data=telemetry,
        pricing_data=pricing
    )


@pytest.fixture(scope="module")
def conditional_report(telemetry, pricing):

    return generate_utilization_report(
        utilization_data=telemetry,
        pricing_data=pricing,
        allow_burstable=True
    )


# =========================================================
# DATA LOADING
# =========================================================

def test_load_assumptions(assumptions):

    assert assumptions["currency"] == "USD"
    assert assumptions["hours_per_month"] == 730
    assert assumptions["minimum_observation_days"] == 14
    assert assumptions["sampling_interval_minutes"] == 60


def test_instance_catalog(assumptions):

    assert len(assumptions["instance_catalog"]) == 7


def test_load_inventory(inventory):

    assert len(inventory["resources"]) == 8

    assert sum(
        resource["quantity"]
        for resource in inventory["resources"]
    ) == 64


def test_unique_inventory_ids(inventory):

    ids = [
        resource["resource_id"]
        for resource in inventory["resources"]
    ]

    assert len(ids) == len(set(ids))


def test_load_telemetry(telemetry):

    assert len(telemetry) == 5760
    assert telemetry["ResourceId"].nunique() == 8
    assert telemetry["Timestamp"].nunique() == 720


def test_telemetry_timezone(telemetry):

    assert str(telemetry["Timestamp"].dt.tz) == "UTC"


def test_no_duplicate_observations(telemetry):

    assert not telemetry.duplicated(
        subset=["ResourceId", "Timestamp"]
    ).any()


def test_valid_cpu_utilization(telemetry):

    assert telemetry["CPUUtilizationPct"].between(
        0, 100
    ).all()


def test_valid_memory_utilization(telemetry):

    assert telemetry["MemoryUtilizationPct"].between(
        0, 100
    ).all()


# =========================================================
# TELEMETRY VALIDATION
# =========================================================

def test_prepare_valid_telemetry(telemetry):

    result = prepare_utilization_data(telemetry)

    assert len(result) == len(telemetry)


def test_prepare_does_not_modify_input(telemetry):

    original = telemetry.copy(deep=True)

    prepare_utilization_data(telemetry)

    pd.testing.assert_frame_equal(
        telemetry,
        original
    )


def test_reject_non_dataframe():

    with pytest.raises((ValueError, TypeError)):

        prepare_utilization_data([])


@pytest.mark.parametrize(
    "column",
    [
        "Timestamp",
        "ResourceId",
        "CPUUtilizationPct",
        "MemoryUtilizationPct",
        "Quantity",
        "InstanceType",
        "Source"
    ]
)
def test_reject_missing_columns(telemetry, column):

    invalid = telemetry.drop(columns=[column])

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


@pytest.mark.parametrize(
    "column,value",
    [
        ("CPUUtilizationPct", -1),
        ("CPUUtilizationPct", 101),
        ("CPUUtilizationPct", np.nan),
        ("CPUUtilizationPct", np.inf),
        ("MemoryUtilizationPct", -1),
        ("MemoryUtilizationPct", 101),
        ("MemoryUtilizationPct", np.nan),
        ("MemoryUtilizationPct", np.inf),
        ("Quantity", 0),
        ("Quantity", -1),
        ("Quantity", 1.5),
        ("vCPU", 0),
        ("vCPU", 1.5),
        ("MemoryGB", 0),
        ("UsedVCPU", -1),
        ("UsedVCPU", 1000),
        ("UsedMemoryGB", -1),
        ("UsedMemoryGB", 1000)
    ]
)
def test_reject_invalid_numeric_values(
    telemetry,
    column,
    value
):

    invalid = telemetry.head(10).copy()

    invalid[column] = invalid[column].astype(float)

    invalid.loc[invalid.index[0], column] = value

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_invalid_timestamp(telemetry):

    invalid = telemetry.head(10).copy()

    invalid["Timestamp"] = "invalid-timestamp"

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_duplicate_observation(telemetry):

    invalid = pd.concat(
        [
            telemetry.head(10),
            telemetry.head(1)
        ],
        ignore_index=True
    )

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_empty_resource_id(telemetry):

    invalid = telemetry.head(10).copy()

    invalid["ResourceId"] = ""

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_inconsistent_resource_metadata(telemetry):

    invalid = telemetry.head(10).copy()

    invalid.loc[
        invalid.index[0],
        "Department"
    ] = "Different Department"

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_inconsistent_used_cpu(telemetry):

    invalid = telemetry.head(10).copy()

    invalid.loc[
        invalid.index[0],
        "UsedVCPU"
    ] = 0

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


def test_reject_inconsistent_used_memory(telemetry):

    invalid = telemetry.head(10).copy()

    invalid.loc[
        invalid.index[0],
        "UsedMemoryGB"
    ] = 0

    with pytest.raises(ValueError):

        prepare_utilization_data(invalid)


# =========================================================
# UTILIZATION STATISTICS
# =========================================================

@pytest.mark.parametrize(
    "field,expected",
    [
        ("sample_count", 5),
        ("minimum", 10),
        ("maximum", 50),
        ("average", 30),
        ("median", 30),
        ("p95", 48),
        ("p99", 49.6),
        ("standard_deviation", math.sqrt(200))
    ]
)
def test_utilization_statistics(field, expected):

    result = calculate_utilization_statistics(
        [10, 20, 30, 40, 50]
    )

    assert result[field] == pytest.approx(expected)


def test_constant_utilization():

    result = calculate_utilization_statistics(
        [25, 25, 25, 25]
    )

    assert result["average"] == 25
    assert result["p95"] == 25
    assert result["standard_deviation"] == 0


@pytest.mark.parametrize(
    "values",
    [
        [],
        [-1, 20],
        [101, 20],
        [np.nan, 20],
        [np.inf, 20],
        ["invalid", 20]
    ]
)
def test_reject_invalid_statistics(values):

    with pytest.raises(ValueError):

        calculate_utilization_statistics(values)


# =========================================================
# TELEMETRY COVERAGE
# =========================================================

@pytest.fixture
def development_telemetry(telemetry):

    return telemetry[
        telemetry["ResourceId"] == "ec2-development-001"
    ].sort_values("Timestamp").copy()


def test_complete_telemetry_coverage(
    development_telemetry
):

    result = calculate_telemetry_coverage(
        development_telemetry
    )

    assert result["expected_samples"] == 720
    assert result["actual_samples"] == 720
    assert result["missing_samples"] == 0
    assert result["coverage_percentage"] == 100
    assert result["observation_days"] == 30
    assert result["sufficient_data"]


def test_acceptable_missing_observations(
    development_telemetry
):

    incomplete = development_telemetry.drop(
        development_telemetry.index[100:110]
    )

    result = calculate_telemetry_coverage(incomplete)

    assert result["missing_samples"] == 10

    assert result["coverage_percentage"] == pytest.approx(
        710 / 720 * 100
    )

    assert result["sufficient_data"]


def test_insufficient_telemetry_coverage(
    development_telemetry
):

    incomplete = development_telemetry.drop(
        development_telemetry.index[100:200]
    )

    result = calculate_telemetry_coverage(incomplete)

    assert result["missing_samples"] == 100
    assert not result["sufficient_coverage"]
    assert not result["sufficient_data"]


@pytest.mark.parametrize(
    "days,expected",
    [
        (7, False),
        (13, False),
        (14, True),
        (30, True)
    ]
)
def test_observation_duration(
    development_telemetry,
    days,
    expected
):

    subset = development_telemetry.head(days * 24)

    result = calculate_telemetry_coverage(subset)

    assert result["observation_days"] == days

    assert result["sufficient_duration"] == expected

    assert result["sufficient_data"] == expected


def test_explicit_observation_boundaries(
    development_telemetry
):

    start = development_telemetry["Timestamp"].min()

    end = development_telemetry["Timestamp"].max()

    trimmed = development_telemetry.iloc[24:-24]

    result = calculate_telemetry_coverage(
        trimmed,
        observation_start=start,
        observation_end=end
    )

    assert result["expected_samples"] == 720
    assert result["actual_samples"] == 672
    assert result["missing_samples"] == 48
    assert not result["sufficient_data"]


@pytest.mark.parametrize(
    "interval",
    [0, -60, 1.5, True]
)
def test_invalid_sampling_interval(
    development_telemetry,
    interval
):

    with pytest.raises(ValueError):

        calculate_telemetry_coverage(
            development_telemetry,
            sampling_interval_minutes=interval
        )


def test_reject_reversed_observation_period(
    development_telemetry
):

    with pytest.raises(ValueError):

        calculate_telemetry_coverage(
            development_telemetry,
            observation_start=(
                development_telemetry["Timestamp"].max()
            ),
            observation_end=(
                development_telemetry["Timestamp"].min()
            )
        )


def test_reject_misaligned_timestamp(
    development_telemetry
):

    invalid = development_telemetry.copy()

    invalid.loc[
        invalid.index[10],
        "Timestamp"
    ] += pd.Timedelta(minutes=15)

    with pytest.raises(ValueError):

        calculate_telemetry_coverage(invalid)


# =========================================================
# RESOURCE STATISTICS AND CLASSIFICATION
# =========================================================

def test_resource_statistics_count(resource_statistics):

    assert len(resource_statistics) == 8


def test_resource_capacity(resource_statistics):

    result = resource_statistics["ec2-development-001"]

    assert result["quantity"] == 10
    assert result["vcpu"] == 2
    assert result["memory_gb"] == 8
    assert result["total_vcpu"] == 20
    assert result["total_memory_gb"] == 80


def test_reject_multiple_resource_groups(telemetry):

    with pytest.raises(ValueError):

        calculate_resource_statistics(telemetry)


@pytest.mark.parametrize(
    "resource_id,expected",
    [
        ("ec2-development-001", "Underutilized"),
        ("ec2-staging-001", "Underutilized"),
        ("ec2-monitoring-001", "Underutilized"),
        ("ec2-production-001", "Appropriately Sized"),
        ("ec2-support-001", "Appropriately Sized"),
        ("ec2-web-001", "Appropriately Sized"),
        ("ec2-analytics-001", "Overutilized"),
        ("ec2-memory-001", "Overutilized")
    ]
)
def test_resource_classification(
    resource_statistics,
    resource_id,
    expected
):

    result = classify_resource_utilization(
        resource_statistics[resource_id]
    )

    assert result["classification"] == expected


@pytest.mark.parametrize(
    "resource_id,bottleneck",
    [
        ("ec2-analytics-001", "CPU"),
        ("ec2-memory-001", "Memory")
    ]
)
def test_bottleneck_detection(
    resource_statistics,
    resource_id,
    bottleneck
):

    result = classify_resource_utilization(
        resource_statistics[resource_id]
    )

    assert result["bottleneck"] == bottleneck
    assert result["requires_capacity_review"]


def test_insufficient_data_classification(
    development_telemetry
):

    statistics = calculate_resource_statistics(
        development_telemetry.head(168)
    )

    result = classify_resource_utilization(statistics)

    assert result["classification"] == "Insufficient Data"

    assert not result["downsizing_candidate"]


def test_memory_bottleneck_prevents_downsizing(
    resource_statistics
):

    result = classify_resource_utilization(
        resource_statistics["ec2-memory-001"]
    )

    assert result["cpu_underutilized"]
    assert result["memory_overutilized"]
    assert not result["downsizing_candidate"]


# =========================================================
# INSTANCE PRICING AND COST ESTIMATION
# =========================================================

@pytest.mark.parametrize(
    "instance_type,expected",
    [
        ("t3.micro", 0.0104),
        ("c5.large", 0.085),
        ("m5.large", 0.096),
        ("m5.xlarge", 0.192),
        ("c5.xlarge", 0.17),
        ("r5.large", 0.126),
        ("r5.xlarge", 0.252)
    ]
)
def test_instance_hourly_rates(
    pricing,
    instance_type,
    expected
):

    result = get_utilization_instance_price(
        instance_type,
        pricing_data=pricing
    )

    assert result["hourly_rate"] == pytest.approx(expected)


def test_cached_floci_pricing(pricing):

    result = get_utilization_instance_price(
        "m5.large",
        pricing_data=pricing
    )

    assert result["pricing_source"] == (
        "Floci Pricing API (cached)"
    )


def test_illustrative_pricing_fallback(pricing):

    result = get_utilization_instance_price(
        "r5.xlarge",
        pricing_data=pricing
    )

    assert result["pricing_source"] == (
        "Illustrative Pricing Assumption"
    )


def test_reject_unsupported_instance(pricing):

    with pytest.raises(ValueError):

        get_utilization_instance_price(
            "invalid.instance",
            pricing_data=pricing
        )


def test_instance_cost_calculation():

    result = calculate_instance_cost(
        hourly_rate=0.096,
        quantity=10,
        monthly_hours=730
    )

    assert result["monthly_cost"] == pytest.approx(700.80)

    assert result["annual_cost"] == pytest.approx(8409.60)

    assert result["total_monthly_instance_hours"] == 7300


def test_zero_usage_cost():

    result = calculate_instance_cost(
        hourly_rate=0.096,
        quantity=10,
        monthly_hours=0
    )

    assert result["monthly_cost"] == 0


@pytest.mark.parametrize(
    "rate,quantity,hours",
    [
        (0, 1, 730),
        (-0.096, 1, 730),
        (np.inf, 1, 730),
        (np.nan, 1, 730),
        (True, 1, 730),
        (0.096, 0, 730),
        (0.096, -1, 730),
        (0.096, 1.5, 730),
        (0.096, True, 730),
        (0.096, 1, -1),
        (0.096, 1, 745),
        (0.096, 1, np.inf),
        (0.096, 1, np.nan),
        (0.096, 1, True)
    ]
)
def test_invalid_instance_cost_inputs(
    rate,
    quantity,
    hours
):

    with pytest.raises(ValueError):

        calculate_instance_cost(
            hourly_rate=rate,
            quantity=quantity,
            monthly_hours=hours
        )


@pytest.mark.parametrize(
    "resource_id,expected",
    [
        ("ec2-development-001", 700.80),
        ("ec2-production-001", 1401.60),
        ("ec2-analytics-001", 255.00),
        ("ec2-web-001", 700.80),
        ("ec2-staging-001", 560.64),
        ("ec2-memory-001", 551.88),
        ("ec2-support-001", 350.40),
        ("ec2-monitoring-001", 124.10)
    ]
)
def test_resource_monthly_cost(
    resource_statistics,
    pricing,
    resource_id,
    expected
):

    result = calculate_resource_cost(
        resource_statistics[resource_id],
        pricing_data=pricing
    )

    assert result["monthly_cost"] == pytest.approx(expected)


# =========================================================
# PROJECTED UTILIZATION
# =========================================================

def test_projected_cpu_utilization(resource_statistics):

    statistics = resource_statistics["ec2-development-001"]

    result = calculate_projected_utilization(
        statistics,
        "c5.large"
    )

    assert result["projected_cpu_p95"] == pytest.approx(
        statistics["cpu_statistics"]["p95"]
    )


def test_projected_memory_utilization(resource_statistics):

    statistics = resource_statistics["ec2-development-001"]

    result = calculate_projected_utilization(
        statistics,
        "c5.large"
    )

    assert result["projected_memory_p95"] == pytest.approx(
        statistics["memory_statistics"]["p95"] * 2
    )

    assert result["capacity_constraints_satisfied"]


def test_unsafe_memory_projection(resource_statistics):

    result = calculate_projected_utilization(
        resource_statistics["ec2-development-001"],
        "t3.micro"
    )

    assert result["projected_memory_p95"] > 100

    assert result["capacity_exceeded"]

    assert not result["capacity_constraints_satisfied"]


def test_cpu_capacity_improvement(resource_statistics):

    statistics = resource_statistics["ec2-analytics-001"]

    result = calculate_projected_utilization(
        statistics,
        "c5.xlarge"
    )

    assert result["projected_cpu_p95"] == pytest.approx(
        statistics["cpu_statistics"]["p95"] / 2
    )

    assert result["capacity_constraints_satisfied"]


def test_projection_not_clipped(resource_statistics):

    result = calculate_projected_utilization(
        resource_statistics["ec2-memory-001"],
        "t3.micro"
    )

    assert result["projected_memory_peak"] > 100


# =========================================================
# RIGHTSIZING CANDIDATE EVALUATION
# =========================================================

@pytest.mark.parametrize(
    "resource_id,candidate,eligible,savings",
    [
        (
            "ec2-development-001",
            "c5.large",
            True,
            80.30
        ),
        (
            "ec2-development-001",
            "t3.micro",
            False,
            624.88
        ),
        (
            "ec2-staging-001",
            "m5.large",
            True,
            280.32
        ),
        (
            "ec2-staging-001",
            "c5.large",
            False,
            312.44
        ),
        (
            "ec2-monitoring-001",
            "t3.micro",
            False,
            108.916
        ),
        (
            "ec2-analytics-001",
            "c5.xlarge",
            True,
            -255.00
        ),
        (
            "ec2-memory-001",
            "r5.large",
            False,
            275.94
        )
    ]
)
def test_candidate_evaluation(
    resource_statistics,
    pricing,
    resource_id,
    candidate,
    eligible,
    savings
):

    result = evaluate_rightsizing_candidate(
        resource_statistics[resource_id],
        candidate,
        pricing_data=pricing
    )

    assert result["eligible"] == eligible

    assert result["monthly_savings"] == pytest.approx(
        savings
    )


def test_conditional_burstable_candidate(
    resource_statistics,
    pricing
):

    result = evaluate_rightsizing_candidate(
        resource_statistics["ec2-monitoring-001"],
        "t3.micro",
        pricing_data=pricing,
        allow_burstable=True
    )

    assert result["eligible"]

    assert result["requires_cpu_credit_review"]

    assert result["requires_performance_validation"]

    assert result["status"] == (
        "Conditional - CPU Credit Review"
    )


def test_current_instance_not_recommended(
    resource_statistics,
    pricing
):

    result = evaluate_rightsizing_candidate(
        resource_statistics["ec2-development-001"],
        "m5.large",
        pricing_data=pricing
    )

    assert not result["eligible"]

    assert result["status"] == "Current Configuration"


def test_appropriate_resource_not_downsized(
    resource_statistics,
    pricing
):

    result = evaluate_rightsizing_candidate(
        resource_statistics["ec2-production-001"],
        "c5.large",
        pricing_data=pricing
    )

    assert not result["eligible"]


def test_capacity_increase_additional_cost(
    resource_statistics,
    pricing
):

    result = evaluate_rightsizing_candidate(
        resource_statistics["ec2-analytics-001"],
        "c5.xlarge",
        pricing_data=pricing
    )

    assert result["recommendation_type"] == (
        "Capacity Improvement"
    )

    assert result["monthly_additional_cost"] == pytest.approx(
        255.00
    )

    assert result["annual_additional_cost"] == pytest.approx(
        3060.00
    )


def test_insufficient_data_candidate_rejected(
    development_telemetry,
    pricing
):

    statistics = calculate_resource_statistics(
        development_telemetry.head(168)
    )

    result = evaluate_rightsizing_candidate(
        statistics,
        "c5.large",
        pricing_data=pricing
    )

    assert not result["eligible"]

    assert not result["sufficient_data"]


# =========================================================
# RESOURCE RECOMMENDATIONS
# =========================================================

@pytest.mark.parametrize(
    "resource_id,status",
    [
        (
            "ec2-development-001",
            "Rightsizing Recommended"
        ),
        (
            "ec2-staging-001",
            "Rightsizing Recommended"
        ),
        (
            "ec2-monitoring-001",
            "No Suitable Candidate"
        ),
        (
            "ec2-analytics-001",
            "Capacity Increase Recommended"
        ),
        (
            "ec2-memory-001",
            "Capacity Review Required"
        ),
        (
            "ec2-production-001",
            "Maintain Current Configuration"
        ),
        (
            "ec2-support-001",
            "Maintain Current Configuration"
        ),
        (
            "ec2-web-001",
            "Maintain Current Configuration"
        )
    ]
)
def test_resource_recommendation_status(
    resource_statistics,
    pricing,
    resource_id,
    status
):

    result = generate_resource_rightsizing_recommendation(
        resource_statistics[resource_id],
        pricing_data=pricing
    )

    assert result["recommendation_status"] == status

    assert result["candidate_count"] == 7


@pytest.mark.parametrize(
    "resource_id,expected",
    [
        ("ec2-development-001", "c5.large"),
        ("ec2-staging-001", "m5.large"),
        ("ec2-analytics-001", "c5.xlarge")
    ]
)
def test_selected_instance(
    resource_statistics,
    pricing,
    resource_id,
    expected
):

    result = generate_resource_rightsizing_recommendation(
        resource_statistics[resource_id],
        pricing_data=pricing
    )

    assert result["recommended_instance_type"] == expected

    assert result["selected_candidate"] is not None


def test_conditional_candidate_not_selected(
    resource_statistics,
    pricing
):

    result = generate_resource_rightsizing_recommendation(
        resource_statistics["ec2-monitoring-001"],
        pricing_data=pricing,
        allow_burstable=True
    )

    assert result["conditional_candidate_count"] == 1

    assert result["selected_candidate"] is None

    assert result["monthly_savings"] == 0

    assert result["recommendation_status"] == (
        "Conditional Candidate Available"
    )


# =========================================================
# CONSOLIDATED REPORT
# =========================================================

@pytest.mark.parametrize(
    "field,expected",
    [
        ("resource_count", 8),
        ("inventory_resource_count", 8),
        ("missing_resource_count", 0),
        ("total_instances", 64),
        ("total_vcpu", 142),
        ("total_memory_gb", 568),
        ("total_expected_samples", 5760),
        ("total_actual_samples", 5760),
        ("total_missing_samples", 0),
        ("overall_coverage_percentage", 100),
        ("sufficient_data_resource_count", 8),
        ("underutilized_resource_count", 3),
        ("appropriately_sized_resource_count", 3),
        ("overutilized_resource_count", 2),
        ("insufficient_data_resource_count", 0),
        ("candidate_count", 56),
        ("selected_candidate_count", 3),
        ("conditional_candidate_count", 0),
        ("rightsizing_recommendation_count", 2),
        ("capacity_improvement_count", 1),
        ("unresolved_capacity_count", 1),
        ("rightsizing_instance_count", 14),
        ("capacity_improvement_instance_count", 10)
    ]
)
def test_report_summary(report, field, expected):

    assert report[field] == expected


@pytest.mark.parametrize(
    "field,expected",
    [
        ("current_monthly_cost", 4645.22),
        ("current_annual_cost", 55742.64),
        ("gross_monthly_savings", 360.62),
        ("gross_annual_savings", 4327.44),
        ("additional_monthly_capacity_cost", 255.00),
        ("additional_annual_capacity_cost", 3060.00),
        ("downsizing_only_monthly_cost", 4284.60),
        ("recommended_monthly_cost", 4539.60),
        ("recommended_annual_cost", 54475.20),
        ("net_monthly_savings", 105.62),
        ("net_annual_savings", 1267.44)
    ]
)
def test_report_financial_values(
    report,
    field,
    expected
):

    assert report[field] == pytest.approx(expected)


def test_report_gross_savings_percentage(report):

    assert report["gross_savings_percentage"] == pytest.approx(
        360.62 / 4645.22 * 100
    )


def test_report_net_savings_percentage(report):

    assert report["net_savings_percentage"] == pytest.approx(
        105.62 / 4645.22 * 100
    )


def test_report_financial_reconciliation(report):

    expected = (
        report["current_monthly_cost"]
        - report["gross_monthly_savings"]
        + report["additional_monthly_capacity_cost"]
    )

    assert report["recommended_monthly_cost"] == pytest.approx(
        expected
    )


def test_report_net_savings_reconciliation(report):

    expected = (
        report["gross_monthly_savings"]
        - report["additional_monthly_capacity_cost"]
    )

    assert report["net_monthly_savings"] == pytest.approx(
        expected
    )


def test_weighted_cpu_utilization(report):

    resources = report["resource_summary"]

    expected = np.average(
        resources["CPU Average (%)"],
        weights=resources["Total vCPU"]
    )

    assert report["weighted_cpu_utilization"] == pytest.approx(
        expected
    )


def test_weighted_memory_utilization(report):

    resources = report["resource_summary"]

    expected = np.average(
        resources["Memory Average (%)"],
        weights=resources["Total Memory GB"]
    )

    assert report["weighted_memory_utilization"] == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "field,expected",
    [
        ("resource_summary", 8),
        ("recommendations", 8),
        ("candidate_evaluations", 56),
        ("selected_candidates", 3),
        ("conditional_candidates", 0),
        ("cost_optimization", 2),
        ("capacity_improvements", 1),
        ("unresolved_capacity", 1),
        ("classification_summary", 3),
        ("recommendation_summary", 5),
        ("department_summary", 5),
        ("pricing_summary", 2),
        ("telemetry", 5760)
    ]
)
def test_report_dataframe_lengths(
    report,
    field,
    expected
):

    assert len(report[field]) == expected


def test_no_duplicate_selected_candidates(report):

    assert not report["selected_candidates"][
        "Resource ID"
    ].duplicated().any()


def test_classification_instance_reconciliation(report):

    assert report["classification_summary"][
        "Instances"
    ].sum() == report["total_instances"]


@pytest.mark.parametrize(
    "column,field",
    [
        (
            "CurrentMonthlyCostUSD",
            "current_monthly_cost"
        ),
        (
            "RecommendedMonthlyCostUSD",
            "recommended_monthly_cost"
        ),
        (
            "MonthlySavingsUSD",
            "gross_monthly_savings"
        ),
        (
            "AdditionalMonthlyCostUSD",
            "additional_monthly_capacity_cost"
        ),
        (
            "NetMonthlySavingsUSD",
            "net_monthly_savings"
        ),
        (
            "NetAnnualSavingsUSD",
            "net_annual_savings"
        )
    ]
)
def test_department_reconciliation(
    report,
    column,
    field
):

    assert report["department_summary"][
        column
    ].sum() == pytest.approx(report[field])


@pytest.mark.parametrize(
    "source,expected",
    [
        ("Floci Pricing API (cached)", 3532.70),
        ("Illustrative Pricing Assumption", 1112.52)
    ]
)
def test_pricing_source_reconciliation(
    report,
    source,
    expected
):

    summary = report["pricing_summary"].set_index(
        "Pricing Source"
    )

    assert summary.loc[
        source,
        "MonthlyCostUSD"
    ] == pytest.approx(expected)


def test_pricing_source_total(report):

    assert report["pricing_summary"][
        "MonthlyCostUSD"
    ].sum() == pytest.approx(
        report["current_monthly_cost"]
    )


def test_report_warnings(report):

    assert len(report["warnings"]) > 0

    warnings = " ".join(report["warnings"]).lower()

    assert "synthetic" in warnings
    assert "performance validation" in warnings
    assert "unresolved" in warnings


# =========================================================
# REPORT EDGE CASES
# =========================================================

def test_conditional_report(conditional_report):

    assert conditional_report[
        "conditional_candidate_count"
    ] == 1

    assert conditional_report[
        "selected_candidate_count"
    ] == 3


@pytest.mark.parametrize(
    "field",
    [
        "gross_monthly_savings",
        "net_monthly_savings",
        "recommended_monthly_cost",
        "additional_monthly_capacity_cost"
    ]
)
def test_conditional_savings_not_double_counted(
    report,
    conditional_report,
    field
):

    assert conditional_report[field] == pytest.approx(
        report[field]
    )


def test_short_observation_report(telemetry, pricing):

    start = telemetry["Timestamp"].min()

    end = start + pd.Timedelta(
        days=7,
        hours=-1
    )

    result = generate_utilization_report(
        utilization_data=telemetry,
        observation_start=start,
        observation_end=end,
        pricing_data=pricing
    )

    assert result["resource_count"] == 8

    assert result["insufficient_data_resource_count"] == 8

    assert result["selected_candidate_count"] == 0

    assert result["gross_monthly_savings"] == 0

    assert result["net_monthly_savings"] == 0


def test_missing_resource_report(telemetry, pricing):

    partial = telemetry[
        telemetry["ResourceId"] != "ec2-development-001"
    ]

    result = generate_utilization_report(
        utilization_data=partial,
        pricing_data=pricing
    )

    assert result["resource_count"] == 7

    assert result["missing_resource_count"] == 1

    assert "ec2-development-001" in result[
        "missing_resource_ids"
    ]

    assert result["current_monthly_cost"] == pytest.approx(
        3944.42
    )


def test_missing_resource_coverage_scope(
    telemetry,
    pricing
):

    partial = telemetry[
        telemetry["ResourceId"] != "ec2-development-001"
    ]

    result = generate_utilization_report(
        utilization_data=partial,
        pricing_data=pricing
    )

    assert result["missing_resource_count"] == 1

    assert result["total_expected_samples"] == 5040

    assert result["overall_coverage_percentage"] == 100


def test_incomplete_resource_telemetry(
    telemetry,
    pricing
):

    development = telemetry[
        telemetry["ResourceId"] == "ec2-development-001"
    ]

    partial = telemetry.drop(
        development.index[100:200]
    )

    result = generate_utilization_report(
        utilization_data=partial,
        pricing_data=pricing
    )

    assert result["total_missing_samples"] == 100

    assert result["insufficient_data_resource_count"] == 1

    assert result["resource_details"][
        "ec2-development-001"
    ]["classification"]["classification"] == (
        "Insufficient Data"
    )


def test_inventory_quantity_mismatch(
    telemetry,
    pricing
):

    invalid = telemetry.copy()

    invalid.loc[
        invalid["ResourceId"] == "ec2-development-001",
        "Quantity"
    ] = 11

    with pytest.raises(ValueError):

        generate_utilization_report(
            utilization_data=invalid,
            pricing_data=pricing
        )


def test_empty_report_data(telemetry, pricing):

    with pytest.raises(ValueError):

        generate_utilization_report(
            utilization_data=telemetry.iloc[0:0],
            pricing_data=pricing
        )


def test_reversed_report_period(telemetry, pricing):

    with pytest.raises(ValueError):

        generate_utilization_report(
            utilization_data=telemetry,
            observation_start=telemetry["Timestamp"].max(),
            observation_end=telemetry["Timestamp"].min(),
            pricing_data=pricing
        )


def test_invalid_burstable_setting(telemetry, pricing):

    with pytest.raises(ValueError):

        generate_utilization_report(
            utilization_data=telemetry,
            pricing_data=pricing,
            allow_burstable="yes"
        )