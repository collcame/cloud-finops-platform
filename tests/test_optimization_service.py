
import copy

import pytest

from services.optimization_service import (
    load_optimization_assumptions,
    calculate_savings,
    determine_priority,
    create_recommendation,
    recommend_ec2_rightsizing,
    recommend_ec2_pricing_models,
    recommend_s3_storage_optimization,
    recommend_lambda_optimization,
    recommend_scaling_optimization,
    aggregate_recommendations,
)

from services.optimization_engine import (
    load_optimization_resources,
    run_optimization_analysis,
)

from services.workload_service import (
    simulate_workload,
)


# ---------------------------------------------------------
# Fixtures
# ---------------------------------------------------------

@pytest.fixture
def rightsizing_parameters():

    return {
        "resource_id": "ec2-test",
        "current_instance_type": "m5.large",
        "candidate_instance_type": "c5.large",
        "current_vcpu": 2,
        "current_memory_gb": 8,
        "candidate_vcpu": 2,
        "candidate_memory_gb": 4,
        "cpu_utilization": 20,
        "memory_utilization": 25,
        "observation_days": 30,
        "current_hourly_rate": 0.096,
        "candidate_hourly_rate": 0.085,
        "quantity": 10,
        "monthly_hours": 730,
    }


@pytest.fixture
def pricing_parameters():

    return {
        "resource_id": "ec2-test",
        "instance_type": "m5.large",
        "hourly_rate": 0.096,
        "quantity": 4,
        "monthly_hours": 730,
        "expected_workload_months": 12,
        "predictable_workload": True,
        "interruption_tolerant": False,
    }


@pytest.fixture
def storage_parameters():

    return {
        "resource_id": "s3-test",
        "total_storage_gb": 10000,
        "infrequent_storage_percentage": 70,
        "minimum_object_age_days": 120,
        "monthly_retrieval_gb": 100,
        "immediate_access_required": False,
        "expected_retention_days": 360,
        "transition_cost_usd": 25,
    }


@pytest.fixture
def lambda_parameters():

    return {
        "resource_id": "lambda-test",
        "monthly_invocations": 10000000,
        "current_memory_mb": 1024,
        "current_duration_ms": 200,
        "candidate_memory_mb": 512,
        "candidate_duration_ms": 210,
        "benchmark_validated": True,
    }


@pytest.fixture(scope="module")
def optimization_dataset():

    return load_optimization_resources()


@pytest.fixture(scope="module")
def integrated_results(optimization_dataset):

    return {
        risk: run_optimization_analysis(
            maximum_implementation_risk=risk,
            dataset=optimization_dataset,
        )
        for risk in ["Low", "Medium", "High"]
    }


# ---------------------------------------------------------
# Optimization Assumptions
# ---------------------------------------------------------

def test_load_optimization_assumptions():

    assumptions = load_optimization_assumptions()

    assert assumptions["currency"] == "USD"

    assert assumptions[
        "optimization_target_percentage"
    ] == 15

    assert assumptions["months_per_year"] == 12

    assert assumptions["hours_per_month"] == 730

    assert assumptions["verified_live_pricing"] is False


# ---------------------------------------------------------
# Financial Calculations
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "current,optimized,monthly,annual,percentage",
    [
        (500, 350, 150, 1800, 30),
        (100, 100, 0, 0, 0),
        (100, 150, -50, -600, -50),
        (100, 0, 100, 1200, 100),
        (0, 0, 0, 0, None),
    ],
)
def test_calculate_savings(
    current,
    optimized,
    monthly,
    annual,
    percentage,
):

    result = calculate_savings(
        current,
        optimized,
    )

    assert result["monthly_savings"] == pytest.approx(
        monthly
    )

    assert result["annual_savings"] == pytest.approx(
        annual
    )

    if percentage is None:

        assert result["savings_percentage"] is None

    else:

        assert result[
            "savings_percentage"
        ] == pytest.approx(percentage)


@pytest.mark.parametrize(
    "current,optimized",
    [
        (-100, 50),
        (100, -50),
        (float("inf"), 50),
        (100, float("nan")),
        (True, 50),
        ("100", 50),
    ],
)
def test_invalid_savings_inputs(
    current,
    optimized,
):

    with pytest.raises(ValueError):

        calculate_savings(
            current,
            optimized,
        )


@pytest.mark.parametrize(
    "savings,expected",
    [
        (-10, "None"),
        (0, "None"),
        (1, "Low"),
        (24.99, "Low"),
        (25, "Medium"),
        (99.99, "Medium"),
        (100, "High"),
        (500, "High"),
    ],
)
def test_recommendation_priority(
    savings,
    expected,
):

    assert determine_priority(savings) == expected


# ---------------------------------------------------------
# Recommendation Construction
# ---------------------------------------------------------

def make_recommendation(
    recommendation_id,
    resource_id="resource-001",
    current_cost=1000,
    optimized_cost=700,
    risk="Medium",
    eligible=True,
    conflict_group=None,
):

    return create_recommendation(
        recommendation_id=recommendation_id,
        category="Test Optimization",
        service="AmazonEC2",
        resource_id=resource_id,
        title="Test recommendation",
        current_monthly_cost=current_cost,
        optimized_monthly_cost=optimized_cost,
        justification="Synthetic test justification",
        performance_considerations=(
            "Synthetic performance considerations"
        ),
        implementation_risk=risk,
        pricing_source="Illustrative Pricing Assumption",
        evidence_source="Synthetic Test Data",
        eligible=eligible,
        conflict_group=conflict_group,
    )


def test_create_actionable_recommendation():

    recommendation = make_recommendation("REC-001")

    assert recommendation["Eligible"] is True

    assert recommendation["Actionable"] is True

    assert recommendation["Priority"] == "High"

    assert recommendation[
        "Monthly Savings (USD)"
    ] == pytest.approx(300)

    assert recommendation[
        "Annual Savings (USD)"
    ] == pytest.approx(3600)


def test_ineligible_recommendation_not_actionable():

    recommendation = make_recommendation(
        "REC-001",
        eligible=False,
    )

    assert recommendation["Eligible"] is False

    assert recommendation["Actionable"] is False


def test_negative_savings_not_actionable():

    recommendation = make_recommendation(
        "REC-001",
        optimized_cost=1200,
    )

    assert recommendation["Actionable"] is False


def test_invalid_recommendation_risk():

    with pytest.raises(ValueError):

        make_recommendation(
            "REC-001",
            risk="Extreme",
        )


# ---------------------------------------------------------
# EC2 Rightsizing
# ---------------------------------------------------------

def test_eligible_ec2_rightsizing(
    rightsizing_parameters,
):

    recommendation = recommend_ec2_rightsizing(
        **rightsizing_parameters
    )

    assert recommendation["Eligible"] is True

    assert recommendation["Actionable"] is True

    assert recommendation[
        "Current Monthly Cost (USD)"
    ] == pytest.approx(700.80)

    assert recommendation[
        "Optimized Monthly Cost (USD)"
    ] == pytest.approx(620.50)

    assert recommendation[
        "Monthly Savings (USD)"
    ] == pytest.approx(80.30)

    assert recommendation[
        "Projected CPU Utilization (%)"
    ] == pytest.approx(20)

    assert recommendation[
        "Projected Memory Utilization (%)"
    ] == pytest.approx(50)


@pytest.mark.parametrize(
    "overrides",
    [
        {"cpu_utilization": 65},
        {"memory_utilization": 60},
        {"observation_days": 7},
        {"candidate_memory_gb": 1},
        {"candidate_hourly_rate": 0.12},
        {
            "candidate_vcpu": 2,
            "candidate_memory_gb": 8,
        },
    ],
)
def test_ineligible_ec2_rightsizing(
    rightsizing_parameters,
    overrides,
):

    rightsizing_parameters.update(overrides)

    recommendation = recommend_ec2_rightsizing(
        **rightsizing_parameters
    )

    assert recommendation["Eligible"] is False

    assert recommendation["Actionable"] is False

    assert recommendation["Eligibility Restrictions"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"cpu_utilization": 110},
        {"memory_utilization": -1},
        {"quantity": 0},
        {"current_hourly_rate": -1},
        {"candidate_memory_gb": 0},
        {"observation_days": -1},
    ],
)
def test_invalid_rightsizing_inputs(
    rightsizing_parameters,
    overrides,
):

    rightsizing_parameters.update(overrides)

    with pytest.raises(ValueError):

        recommend_ec2_rightsizing(
            **rightsizing_parameters
        )


# ---------------------------------------------------------
# EC2 Pricing Model Optimization
# ---------------------------------------------------------

def test_pricing_model_recommendation_count(
    pricing_parameters,
):

    recommendations = recommend_ec2_pricing_models(
        **pricing_parameters
    )

    assert len(recommendations) == 5

    assert len({
        item["Conflict Group"]
        for item in recommendations
    }) == 1


def test_predictable_production_pricing(
    pricing_parameters,
):

    recommendations = recommend_ec2_pricing_models(
        **pricing_parameters
    )

    eligible = {
        item["Pricing Model"]
        for item in recommendations
        if item["Eligible"]
    }

    assert eligible == {
        "Reserved Instance (1 Year)",
        "Savings Plan (1 Year)",
    }


def test_long_term_commitment_pricing(
    pricing_parameters,
):

    pricing_parameters[
        "expected_workload_months"
    ] = 36

    recommendations = recommend_ec2_pricing_models(
        **pricing_parameters
    )

    eligible = [
        item
        for item in recommendations
        if item["Eligible"]
    ]

    assert len(eligible) == 4

    best = max(
        eligible,
        key=lambda item: item["Monthly Savings (USD)"],
    )

    assert best["Pricing Model"] == (
        "Reserved Instance (3 Years)"
    )

    assert best[
        "Monthly Savings (USD)"
    ] == pytest.approx(154.176)


def test_spot_batch_workload(
    pricing_parameters,
):

    pricing_parameters.update({
        "predictable_workload": False,
        "interruption_tolerant": True,
    })

    recommendations = recommend_ec2_pricing_models(
        **pricing_parameters
    )

    eligible = [
        item
        for item in recommendations
        if item["Eligible"]
    ]

    assert len(eligible) == 1

    assert eligible[0]["Pricing Model"] == "Spot"

    assert eligible[0][
        "Monthly Savings (USD)"
    ] == pytest.approx(196.224)


@pytest.mark.parametrize(
    "overrides",
    [
        {"predictable_workload": False},
        {"expected_workload_months": 3},
        {"monthly_hours": 200},
    ],
)
def test_ineligible_commitment_pricing(
    pricing_parameters,
    overrides,
):

    pricing_parameters.update(overrides)

    recommendations = recommend_ec2_pricing_models(
        **pricing_parameters
    )

    assert not any(
        item["Eligible"]
        for item in recommendations
    )


def test_invalid_expected_workload_duration(
    pricing_parameters,
):

    pricing_parameters[
        "expected_workload_months"
    ] = -1

    with pytest.raises(ValueError):

        recommend_ec2_pricing_models(
            **pricing_parameters
        )


# ---------------------------------------------------------
# S3 Storage Optimization
# ---------------------------------------------------------

def test_storage_optimization_financials(
    storage_parameters,
):

    recommendations = (
        recommend_s3_storage_optimization(
            **storage_parameters
        )
    )

    assert len(recommendations) == 2

    by_class = {
        item["Candidate Storage Class"]: item
        for item in recommendations
    }

    standard_ia = by_class["STANDARD_IA"]

    glacier = by_class["GLACIER"]

    assert standard_ia["Eligible"] is True

    assert glacier["Eligible"] is True

    assert standard_ia[
        "Monthly Savings (USD)"
    ] == pytest.approx(72.50)

    assert glacier[
        "Monthly Savings (USD)"
    ] == pytest.approx(133.80)

    assert glacier[
        "First Year Savings (USD)"
    ] == pytest.approx(1580.60)

    assert glacier[
        "Payback Period (Months)"
    ] == pytest.approx(25 / 133.80)


def test_storage_immediate_access_requirement(
    storage_parameters,
):

    storage_parameters[
        "immediate_access_required"
    ] = True

    recommendations = (
        recommend_s3_storage_optimization(
            **storage_parameters
        )
    )

    eligible = [
        item["Candidate Storage Class"]
        for item in recommendations
        if item["Eligible"]
    ]

    assert eligible == ["STANDARD_IA"]


def test_storage_object_age_requirement(
    storage_parameters,
):

    storage_parameters[
        "minimum_object_age_days"
    ] = 45

    recommendations = (
        recommend_s3_storage_optimization(
            **storage_parameters
        )
    )

    eligible = [
        item["Candidate Storage Class"]
        for item in recommendations
        if item["Eligible"]
    ]

    assert eligible == ["STANDARD_IA"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"minimum_object_age_days": 15},
        {"infrequent_storage_percentage": 10},
        {"monthly_retrieval_gb": 10000},
        {"expected_retention_days": 15},
        {"transition_cost_usd": 5000},
    ],
)
def test_ineligible_storage_optimization(
    storage_parameters,
    overrides,
):

    storage_parameters.update(overrides)

    recommendations = (
        recommend_s3_storage_optimization(
            **storage_parameters
        )
    )

    assert not any(
        item["Eligible"]
        for item in recommendations
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"total_storage_gb": 0},
        {"infrequent_storage_percentage": 110},
        {"monthly_retrieval_gb": -1},
        {"minimum_object_age_days": -1},
        {"transition_cost_usd": -10},
    ],
)
def test_invalid_storage_inputs(
    storage_parameters,
    overrides,
):

    storage_parameters.update(overrides)

    with pytest.raises(ValueError):

        recommend_s3_storage_optimization(
            **storage_parameters
        )


# ---------------------------------------------------------
# Lambda Optimization
# ---------------------------------------------------------

def test_lambda_memory_optimization(
    lambda_parameters,
):

    recommendation = recommend_lambda_optimization(
        **lambda_parameters
    )

    assert recommendation["Eligible"] is True

    assert recommendation[
        "Current Monthly Cost (USD)"
    ] == pytest.approx(35.3334)

    assert recommendation[
        "Optimized Monthly Cost (USD)"
    ] == pytest.approx(19.500035)

    assert recommendation[
        "Monthly Savings (USD)"
    ] == pytest.approx(15.833365)

    assert recommendation[
        "Duration Change (%)"
    ] == pytest.approx(5)


def test_lambda_higher_memory_faster_execution(
    lambda_parameters,
):

    lambda_parameters.update({
        "candidate_memory_mb": 2048,
        "candidate_duration_ms": 75,
    })

    recommendation = recommend_lambda_optimization(
        **lambda_parameters
    )

    assert recommendation["Eligible"] is True

    assert recommendation[
        "Monthly Savings (USD)"
    ] > 0


def test_lambda_billed_duration_rounding(
    lambda_parameters,
):

    lambda_parameters[
        "candidate_duration_ms"
    ] = 210.4

    recommendation = recommend_lambda_optimization(
        **lambda_parameters
    )

    assert recommendation[
        "Candidate Billed Duration (ms)"
    ] == 211


@pytest.mark.parametrize(
    "overrides",
    [
        {"benchmark_validated": False},
        {"candidate_duration_ms": 300},
        {
            "candidate_memory_mb": 2048,
            "candidate_duration_ms": 200,
        },
        {
            "candidate_memory_mb": 1024,
            "candidate_duration_ms": 200,
        },
        {
            "candidate_memory_mb": 1000,
            "candidate_duration_ms": 200,
        },
        {"monthly_invocations": 0},
    ],
)
def test_ineligible_lambda_optimization(
    lambda_parameters,
    overrides,
):

    lambda_parameters.update(overrides)

    recommendation = recommend_lambda_optimization(
        **lambda_parameters
    )

    assert recommendation["Eligible"] is False

    assert recommendation["Actionable"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"monthly_invocations": -1},
        {"candidate_memory_mb": 64},
        {"candidate_memory_mb": 20480},
        {"candidate_duration_ms": 0},
        {"candidate_duration_ms": 1000000},
        {"benchmark_validated": "yes"},
    ],
)
def test_invalid_lambda_inputs(
    lambda_parameters,
    overrides,
):

    lambda_parameters.update(overrides)

    with pytest.raises(ValueError):

        recommend_lambda_optimization(
            **lambda_parameters
        )


# ---------------------------------------------------------
# Infrastructure Scaling Optimization
# ---------------------------------------------------------

@pytest.fixture(scope="module")
def spike_simulation():

    return simulate_workload(
        scenario_name="Sudden Traffic Spike",
        maximum_instances=20,
    )


@pytest.fixture(scope="module")
def constrained_simulation():

    return simulate_workload(
        scenario_name="Sudden Traffic Spike",
        maximum_instances=2,
    )


def test_eligible_scaling_optimization(
    spike_simulation,
):

    recommendation = recommend_scaling_optimization(
        resource_id="ec2-scaling",
        fixed_instance_count=5,
        hourly_rate=0.096,
        simulation_result=spike_simulation,
        additional_monthly_scaling_cost=25,
    )

    assert recommendation["Eligible"] is True

    assert recommendation[
        "Current Monthly Cost (USD)"
    ] == pytest.approx(350.40)

    assert recommendation[
        "Optimized Monthly Cost (USD)"
    ] == pytest.approx(186.184)

    assert recommendation[
        "Monthly Savings (USD)"
    ] == pytest.approx(164.216)

    assert recommendation["Unmet Requests"] == 0

    assert recommendation[
        "Request Success Rate (%)"
    ] == pytest.approx(100)


def test_scaling_rejects_unmet_demand(
    constrained_simulation,
):

    recommendation = recommend_scaling_optimization(
        resource_id="ec2-scaling",
        fixed_instance_count=5,
        hourly_rate=0.096,
        simulation_result=constrained_simulation,
        additional_monthly_scaling_cost=25,
    )

    assert recommendation["Eligible"] is False

    assert recommendation["Unmet Requests"] > 0

    assert recommendation[
        "Request Success Rate (%)"
    ] < 100


def test_scaling_rejects_insufficient_baseline(
    spike_simulation,
):

    recommendation = recommend_scaling_optimization(
        resource_id="ec2-scaling",
        fixed_instance_count=2,
        hourly_rate=0.096,
        simulation_result=spike_simulation,
        additional_monthly_scaling_cost=25,
    )

    assert recommendation["Eligible"] is False


def test_scaling_rejects_excessive_overhead(
    spike_simulation,
):

    recommendation = recommend_scaling_optimization(
        resource_id="ec2-scaling",
        fixed_instance_count=5,
        hourly_rate=0.096,
        simulation_result=spike_simulation,
        additional_monthly_scaling_cost=250,
    )

    assert recommendation["Eligible"] is False

    assert recommendation[
        "Monthly Savings (USD)"
    ] < 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"fixed_instance_count": 0},
        {"hourly_rate": -1},
        {"additional_monthly_scaling_cost": -1},
        {"simulation_result": {}},
    ],
)
def test_invalid_scaling_inputs(
    spike_simulation,
    overrides,
):

    parameters = {
        "resource_id": "ec2-scaling",
        "fixed_instance_count": 5,
        "hourly_rate": 0.096,
        "simulation_result": spike_simulation,
        "additional_monthly_scaling_cost": 25,
    }

    parameters.update(overrides)

    with pytest.raises(ValueError):

        recommend_scaling_optimization(
            **parameters
        )


# ---------------------------------------------------------
# Recommendation Aggregation
# ---------------------------------------------------------

@pytest.fixture
def aggregation_recommendations():

    return [
        make_recommendation(
            "RIGHTSIZE-001",
            resource_id="ec2-001",
            current_cost=1000,
            optimized_cost=700,
            risk="Medium",
            conflict_group="ec2-001-compute",
        ),
        make_recommendation(
            "RESERVED-001",
            resource_id="ec2-001",
            current_cost=1000,
            optimized_cost=650,
            risk="Medium",
            conflict_group="ec2-001-compute",
        ),
        make_recommendation(
            "SPOT-001",
            resource_id="ec2-001",
            current_cost=1000,
            optimized_cost=300,
            risk="High",
            eligible=False,
            conflict_group="ec2-001-compute",
        ),
        make_recommendation(
            "STORAGE-001",
            resource_id="s3-001",
            current_cost=800,
            optimized_cost=600,
            risk="Low",
            conflict_group="s3-001-storage",
        ),
        make_recommendation(
            "BATCH-001",
            resource_id="ec2-002",
            current_cost=500,
            optimized_cost=150,
            risk="High",
            conflict_group="ec2-002-compute",
        ),
    ]


@pytest.mark.parametrize(
    "risk,savings,count",
    [
        ("Low", 200, 1),
        ("Medium", 550, 2),
        ("High", 900, 3),
    ],
)
def test_aggregation_risk_filtering(
    aggregation_recommendations,
    risk,
    savings,
    count,
):

    result = aggregate_recommendations(
        recommendations=aggregation_recommendations,
        baseline_monthly_cost=5000,
        maximum_implementation_risk=risk,
    )

    assert result["monthly_savings"] == pytest.approx(
        savings
    )

    assert result["selected_count"] == count

    assert result[
        "optimized_monthly_cost"
    ] == pytest.approx(5000 - savings)

    assert result[
        "selected_recommendations"
    ]["Conflict Group"].is_unique


def test_aggregation_conflict_resolution(
    aggregation_recommendations,
):

    result = aggregate_recommendations(
        recommendations=aggregation_recommendations,
        baseline_monthly_cost=5000,
    )

    selected_ids = set(
        result["selected_recommendations"][
            "Recommendation ID"
        ]
    )

    assert "RESERVED-001" in selected_ids

    assert "RIGHTSIZE-001" not in selected_ids

    assert "SPOT-001" not in selected_ids

    assert result["alternative_count"] == 1

    assert result["ineligible_count"] == 1


def test_aggregation_target_calculations(
    aggregation_recommendations,
):

    result = aggregate_recommendations(
        recommendations=aggregation_recommendations,
        baseline_monthly_cost=5000,
    )

    assert result["target_percentage"] == 15

    assert result[
        "target_monthly_savings"
    ] == pytest.approx(750)

    assert result[
        "savings_percentage"
    ] == pytest.approx(18)

    assert result["target_achieved"] is True

    assert result[
        "remaining_target_savings"
    ] == pytest.approx(0)


def test_aggregation_baseline_coverage(
    aggregation_recommendations,
):

    result = aggregate_recommendations(
        recommendations=aggregation_recommendations,
        baseline_monthly_cost=5000,
    )

    assert result[
        "analyzed_baseline_cost"
    ] == pytest.approx(2300)

    assert result[
        "unanalyzed_baseline_cost"
    ] == pytest.approx(2700)


def test_empty_recommendations():

    result = aggregate_recommendations(
        recommendations=[],
        baseline_monthly_cost=5000,
    )

    assert result["selected_count"] == 0

    assert result["monthly_savings"] == 0

    assert result["optimized_monthly_cost"] == 5000

    assert result["target_achieved"] is False


def test_aggregation_preserves_original_data(
    aggregation_recommendations,
):

    original = copy.deepcopy(
        aggregation_recommendations
    )

    aggregate_recommendations(
        recommendations=aggregation_recommendations,
        baseline_monthly_cost=5000,
    )

    assert aggregation_recommendations == original


def test_aggregation_prefers_lower_risk_on_tie():

    recommendations = [
        make_recommendation(
            "HIGH-RISK",
            risk="High",
            conflict_group="same-resource",
        ),
        make_recommendation(
            "LOW-RISK",
            risk="Low",
            conflict_group="same-resource",
        ),
    ]

    result = aggregate_recommendations(
        recommendations=recommendations,
        baseline_monthly_cost=1000,
    )

    selected = result["selected_recommendations"]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Recommendation ID"
    ] == "LOW-RISK"


@pytest.mark.parametrize(
    "baseline",
    [
        0,
        -100,
        float("inf"),
        float("nan"),
        True,
    ],
)
def test_invalid_aggregation_baseline(
    baseline,
):

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=[],
            baseline_monthly_cost=baseline,
        )


def test_invalid_aggregation_risk():

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=[],
            baseline_monthly_cost=5000,
            maximum_implementation_risk="Extreme",
        )


def test_duplicate_recommendation_id(
    aggregation_recommendations,
):

    aggregation_recommendations.append(
        copy.deepcopy(
            aggregation_recommendations[0]
        )
    )

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=aggregation_recommendations,
            baseline_monthly_cost=5000,
        )


def test_inconsistent_recommendation_savings(
    aggregation_recommendations,
):

    aggregation_recommendations[0][
        "Monthly Savings (USD)"
    ] = 9999

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=aggregation_recommendations,
            baseline_monthly_cost=5000,
        )


def test_insufficient_aggregation_baseline(
    aggregation_recommendations,
):

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=aggregation_recommendations,
            baseline_monthly_cost=1000,
        )


def test_inconsistent_conflict_group_baseline(
    aggregation_recommendations,
):

    aggregation_recommendations.append(
        make_recommendation(
            "INCONSISTENT-BASELINE",
            resource_id="ec2-001",
            current_cost=2000,
            optimized_cost=1500,
            conflict_group="ec2-001-compute",
        )
    )

    with pytest.raises(ValueError):

        aggregate_recommendations(
            recommendations=aggregation_recommendations,
            baseline_monthly_cost=5000,
        )


# ---------------------------------------------------------
# Integrated Optimization Engine
# ---------------------------------------------------------

def test_demonstration_dataset(
    optimization_dataset,
):

    assert optimization_dataset["monthly_budget"] == 5000

    assert len(
        optimization_dataset["resources"]
    ) == 8

    assert len(
        optimization_dataset["additional_monthly_costs"]
    ) == 4


def test_integrated_recommendation_categories(
    integrated_results,
):

    result = integrated_results["High"]

    counts = (
        result["recommendations"]["Category"]
        .value_counts()
        .to_dict()
    )

    assert counts == {
        "EC2 Rightsizing": 3,
        "Reserved Instances": 8,
        "Savings Plans": 8,
        "Spot Instances": 4,
        "S3 Storage Optimization": 4,
        "Lambda Optimization": 5,
        "Infrastructure Scaling": 1,
    }

    assert result["total_recommendations"] == 33


@pytest.mark.parametrize(
    "risk,count,savings,percentage",
    [
        ("Low", 2, 401.25, 7.58),
        ("Medium", 7, 1769.98, 33.46),
        ("High", 8, 1948.48, 36.83),
    ],
)
def test_integrated_risk_results(
    integrated_results,
    risk,
    count,
    savings,
    percentage,
):

    result = integrated_results[risk]

    assert result["selected_count"] == count

    assert result["monthly_savings"] == pytest.approx(
        savings,
        abs=0.01,
    )

    assert result[
        "savings_percentage"
    ] == pytest.approx(
        percentage,
        abs=0.01,
    )


@pytest.mark.parametrize(
    "risk",
    ["Low", "Medium", "High"],
)
def test_integrated_financial_reconciliation(
    integrated_results,
    risk,
):

    result = integrated_results[risk]

    inventory = result["resource_inventory"]

    selected = result["selected_recommendations"]

    assert result[
        "baseline_monthly_cost"
    ] == pytest.approx(
        inventory["Monthly Cost (USD)"].sum()
    )

    assert result[
        "monthly_savings"
    ] == pytest.approx(
        selected["Monthly Savings (USD)"].sum()
    )

    assert result[
        "monthly_savings"
    ] == pytest.approx(
        inventory["Monthly Savings (USD)"].sum()
    )

    assert result[
        "optimized_monthly_cost"
    ] == pytest.approx(
        inventory["Optimized Monthly Cost (USD)"].sum()
    )

    assert result[
        "annual_savings"
    ] == pytest.approx(
        result["monthly_savings"] * 12
    )

    assert result[
        "first_year_net_savings"
    ] == pytest.approx(
        result["annual_savings"]
        - result["transition_costs"]
    )


@pytest.mark.parametrize(
    "risk",
    ["Low", "Medium", "High"],
)
def test_integrated_selected_recommendations(
    integrated_results,
    risk,
):

    selected = integrated_results[risk][
        "selected_recommendations"
    ]

    assert selected["Eligible"].all()

    assert selected["Actionable"].all()

    assert selected["Selected"].all()

    assert selected["Conflict Group"].is_unique

    assert (
        selected["Monthly Savings (USD)"] > 0
    ).all()

    allowed_risks = {
        "Low": ["Low"],
        "Medium": ["Low", "Medium"],
        "High": ["Low", "Medium", "High"],
    }

    assert selected[
        "Implementation Risk"
    ].isin(
        allowed_risks[risk]
    ).all()


def test_integrated_resource_inventory(
    integrated_results,
):

    result = integrated_results["High"]

    inventory = result["resource_inventory"]

    assert len(inventory) == 12

    assert inventory["Resource ID"].is_unique

    assert (
        inventory["Optimized Monthly Cost (USD)"] >= 0
    ).all()

    unchanged = inventory[
        ~inventory["Optimization Analyzed"]
    ]

    assert len(unchanged) == 4

    assert (
        unchanged["Monthly Savings (USD)"] == 0
    ).all()

    assert result[
        "unanalyzed_baseline_cost"
    ] == pytest.approx(700)


@pytest.mark.parametrize(
    "summary_name",
    [
        "service_summary",
        "department_summary",
    ],
)
def test_integrated_summary_reconciliation(
    integrated_results,
    summary_name,
):

    result = integrated_results["High"]

    summary = result[summary_name]

    assert summary[
        "Monthly Cost (USD)"
    ].sum() == pytest.approx(
        result["baseline_monthly_cost"]
    )

    assert summary[
        "Monthly Savings (USD)"
    ].sum() == pytest.approx(
        result["monthly_savings"]
    )

    assert summary[
        "Optimized Monthly Cost (USD)"
    ].sum() == pytest.approx(
        result["optimized_monthly_cost"]
    )


def test_integrated_budget_compliance(
    integrated_results,
):

    result = integrated_results["High"]

    assert result["currently_over_budget"] is True

    assert result["optimized_within_budget"] is True

    assert result[
        "current_budget_variance"
    ] == pytest.approx(-290.53, abs=0.01)

    assert result[
        "optimized_budget_variance"
    ] == pytest.approx(1657.95, abs=0.01)


def test_integrated_demonstration_objectives(
    integrated_results,
):

    low = integrated_results["Low"]

    medium = integrated_results["Medium"]

    high = integrated_results["High"]

    assert low["target_achieved"] is False

    assert medium["target_achieved"] is True

    assert high["target_achieved"] is True

    assert medium["optimized_within_budget"] is True

    assert high["selected_count"] >= 5

    assert (
        low["monthly_savings"]
        <= medium["monthly_savings"]
        <= high["monthly_savings"]
    )


def test_medium_risk_excludes_spot(
    integrated_results,
):

    selected = integrated_results["Medium"][
        "selected_recommendations"
    ]

    assert "Spot Instances" not in set(
        selected["Category"]
    )


def test_engine_rejects_duplicate_resource(
    optimization_dataset,
):

    dataset = copy.deepcopy(
        optimization_dataset
    )

    dataset["resources"].append(
        copy.deepcopy(dataset["resources"][0])
    )

    with pytest.raises(ValueError):

        run_optimization_analysis(
            dataset=dataset
        )


def test_engine_rejects_unsupported_service(
    optimization_dataset,
):

    dataset = copy.deepcopy(
        optimization_dataset
    )

    dataset["resources"][0]["service"] = (
        "UnsupportedService"
    )

    with pytest.raises(ValueError):

        run_optimization_analysis(
            dataset=dataset
        )


def test_engine_rejects_invalid_budget(
    optimization_dataset,
):

    dataset = copy.deepcopy(
        optimization_dataset
    )

    dataset["monthly_budget"] = 0

    with pytest.raises(ValueError):

        run_optimization_analysis(
            dataset=dataset
        )