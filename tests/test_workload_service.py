
import pandas as pd
import pytest

from services.workload_service import (
    load_workload_scenarios,
    generate_workload_demand,
    calculate_infrastructure_capacity,
    calculate_workload_costs,
    simulate_workload,
)


# ---------------------------------------------------------
# Fixtures
# ---------------------------------------------------------

@pytest.fixture
def normal_demand():
    return generate_workload_demand("Normal Demand")


@pytest.fixture
def normal_capacity(normal_demand):
    return calculate_infrastructure_capacity(normal_demand)


@pytest.fixture
def normal_simulation():
    return simulate_workload("Normal Demand")


# ---------------------------------------------------------
# Workload Assumptions Tests
# ---------------------------------------------------------

def test_load_workload_scenarios():

    assumptions = load_workload_scenarios()

    assert assumptions["simulation_days"] == 30
    assert assumptions["hours_per_day"] == 24
    assert len(assumptions["scenarios"]) == 4
    assert assumptions["default_workload"]["daily_requests"] == 100000


def test_supported_scenarios():

    assumptions = load_workload_scenarios()

    assert set(assumptions["scenarios"]) == {
        "Normal Demand",
        "Peak Demand",
        "Seasonal Demand",
        "Sudden Traffic Spike",
    }


# ---------------------------------------------------------
# Demand Generation Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "scenario,expected_total,expected_min,expected_max",
    [
        ("Normal Demand", 3000000, 100000, 100000),
        ("Peak Demand", 7500000, 250000, 250000),
        ("Seasonal Demand", 3985002, 70000, 199619),
        ("Sudden Traffic Spike", 3900000, 100000, 400000),
    ],
)
def test_workload_demand(
    scenario,
    expected_total,
    expected_min,
    expected_max,
):

    df = generate_workload_demand(scenario)

    assert len(df) == 30
    assert df["Daily Requests"].sum() == expected_total
    assert df["Daily Requests"].min() == expected_min
    assert df["Daily Requests"].max() == expected_max
    assert df["Cumulative Requests"].iloc[-1] == expected_total


def test_custom_daily_requests():

    df = generate_workload_demand(
        "Normal Demand",
        daily_requests=200000,
    )

    assert df["Daily Requests"].sum() == 6000000


def test_custom_simulation_duration():

    df = generate_workload_demand(
        "Normal Demand",
        simulation_days=10,
    )

    assert len(df) == 10
    assert df["Daily Requests"].sum() == 1000000


def test_traffic_spike_days():

    df = generate_workload_demand(
        "Sudden Traffic Spike"
    )

    spike_days = df.loc[
        df["Demand Multiplier"] == 4.0,
        "Day",
    ].tolist()

    assert spike_days == [14, 15, 16]


def test_short_simulation_before_spike():

    df = generate_workload_demand(
        "Sudden Traffic Spike",
        simulation_days=10,
    )

    assert df["Daily Requests"].sum() == 1000000
    assert df["Demand Multiplier"].max() == 1.0


def test_single_day_seasonal_simulation():

    df = generate_workload_demand(
        "Seasonal Demand",
        simulation_days=1,
    )

    assert len(df) == 1
    assert df["Daily Requests"].iloc[0] == 70000


def test_invalid_scenario():

    with pytest.raises(ValueError):

        generate_workload_demand(
            "Unsupported Scenario"
        )


@pytest.mark.parametrize(
    "daily_requests",
    [0, -100, 100.5, True],
)
def test_invalid_daily_requests(daily_requests):

    with pytest.raises(ValueError):

        generate_workload_demand(
            "Normal Demand",
            daily_requests=daily_requests,
        )


@pytest.mark.parametrize(
    "simulation_days",
    [0, -1, 366, 10.5, True],
)
def test_invalid_simulation_duration(simulation_days):

    with pytest.raises(ValueError):

        generate_workload_demand(
            "Normal Demand",
            simulation_days=simulation_days,
        )


# ---------------------------------------------------------
# Infrastructure Capacity Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "scenario,expected_min,expected_peak,expected_hours",
    [
        ("Normal Demand", 2, 2, 1440),
        ("Peak Demand", 3, 3, 2160),
        ("Seasonal Demand", 1, 3, 1488),
        ("Sudden Traffic Spike", 2, 5, 1656),
    ],
)
def test_infrastructure_capacity(
    scenario,
    expected_min,
    expected_peak,
    expected_hours,
):

    demand = generate_workload_demand(scenario)

    df = calculate_infrastructure_capacity(demand)

    assert df["Provisioned Instances"].min() == expected_min
    assert df["Provisioned Instances"].max() == expected_peak
    assert df["Instance Hours"].sum() == expected_hours
    assert df["Unmet Requests"].sum() == 0
    assert df["Scaling Limit Reached"].sum() == 0

    assert (
        df["Estimated Utilization (%)"].max()
        <= 70.000001
    )


def test_normal_capacity_utilization(normal_capacity):

    assert normal_capacity[
        "Estimated Utilization (%)"
    ].mean() == pytest.approx(41.6666667)


def test_constrained_traffic_spike():

    demand = generate_workload_demand(
        "Sudden Traffic Spike"
    )

    df = calculate_infrastructure_capacity(
        demand,
        maximum_instances=2,
    )

    assert df["Required Instances"].max() == 5
    assert df["Provisioned Instances"].max() == 2
    assert df["Unmet Requests"].sum() == 480000
    assert df["Served Requests"].sum() == 3420000
    assert df["Scaling Limit Reached"].sum() == 3
    assert df["Target Utilization Exceeded"].sum() == 3

    assert df["Demand Pressure (%)"].max() == pytest.approx(
        166.6666667
    )

    assert df["Estimated Utilization (%)"].max() == 100


def test_target_exceeded_without_unmet_requests():

    demand = generate_workload_demand(
        "Normal Demand"
    )

    df = calculate_infrastructure_capacity(
        demand,
        maximum_instances=1,
    )

    assert df["Unmet Requests"].sum() == 0
    assert df["Scaling Limit Reached"].sum() == 30
    assert df["Target Utilization Exceeded"].sum() == 30
    assert df["Target Capacity Shortfall"].sum() == 480000


def test_minimum_instance_requirement(normal_demand):

    df = calculate_infrastructure_capacity(
        normal_demand,
        minimum_instances=4,
    )

    assert df["Provisioned Instances"].min() == 4
    assert df["Instance Hours"].sum() == 2880


def test_custom_instance_capacity(normal_demand):

    df = calculate_infrastructure_capacity(
        normal_demand,
        requests_per_instance_per_hour=10000,
    )

    assert df["Provisioned Instances"].max() == 1


def test_empty_demand():

    with pytest.raises(ValueError):

        calculate_infrastructure_capacity(
            pd.DataFrame()
        )


def test_missing_demand_column():

    with pytest.raises(ValueError):

        calculate_infrastructure_capacity(
            pd.DataFrame({"Day": [1]})
        )


@pytest.mark.parametrize(
    "options",
    [
        {"requests_per_instance_per_hour": 0},
        {"requests_per_instance_per_hour": -100},
        {"target_utilization": 0},
        {"target_utilization": 1.5},
        {"minimum_instances": 0},
        {"minimum_instances": 1.5},
        {"minimum_instances": True},
        {"maximum_instances": 0},
        {"maximum_instances": 2.5},
        {"minimum_instances": 5, "maximum_instances": 2},
    ],
)
def test_invalid_capacity_parameters(
    normal_demand,
    options,
):

    with pytest.raises(ValueError):

        calculate_infrastructure_capacity(
            normal_demand,
            **options,
        )


# ---------------------------------------------------------
# Workload Cost Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "scenario,expected_ec2,expected_lambda,expected_s3,expected_total",
    [
        (
            "Normal Demand",
            138.2400,
            5.6000,
            17.6450,
            161.4850,
        ),
        (
            "Peak Demand",
            207.3600,
            14.0000,
            40.6625,
            262.0225,
        ),
        (
            "Seasonal Demand",
            142.8480,
            7.4387,
            22.6833,
            172.9700,
        ),
        (
            "Sudden Traffic Spike",
            158.9760,
            7.2800,
            22.25195,
            188.5080,
        ),
    ],
)
def test_workload_costs(
    scenario,
    expected_ec2,
    expected_lambda,
    expected_s3,
    expected_total,
):

    demand = generate_workload_demand(scenario)

    capacity = calculate_infrastructure_capacity(
        demand
    )

    df = calculate_workload_costs(capacity)

    assert df["EC2 Cost (USD)"].sum() == pytest.approx(
        expected_ec2,
        abs=0.001,
    )

    assert df["Lambda Cost (USD)"].sum() == pytest.approx(
        expected_lambda,
        abs=0.001,
    )

    assert df["S3 Cost (USD)"].sum() == pytest.approx(
        expected_s3,
        abs=0.001,
    )

    assert df["Daily Cost (USD)"].sum() == pytest.approx(
        expected_total,
        abs=0.001,
    )


def test_cumulative_cost(normal_capacity):

    df = calculate_workload_costs(normal_capacity)

    assert df["Cumulative Cost (USD)"].iloc[-1] == pytest.approx(
        df["Daily Cost (USD)"].sum()
    )

    assert df[
        "Cumulative Cost (USD)"
    ].is_monotonic_increasing


def test_daily_cost_components(normal_capacity):

    df = calculate_workload_costs(normal_capacity)

    expected = (
        df["EC2 Cost (USD)"]
        + df["Lambda Cost (USD)"]
        + df["S3 Cost (USD)"]
    )

    assert df["Daily Cost (USD)"].tolist() == pytest.approx(
        expected.tolist()
    )


def test_storage_growth(normal_capacity):

    df = calculate_workload_costs(normal_capacity)

    assert df["S3 Storage Growth (GB)"].sum() == pytest.approx(
        30.0
    )

    assert df["S3 Total Storage (GB)"].iloc[-1] == pytest.approx(
        130.0
    )

    assert df[
        "S3 Total Storage (GB)"
    ].is_monotonic_increasing


def test_zero_storage_growth(normal_capacity):

    df = calculate_workload_costs(
        normal_capacity,
        s3_storage_growth_gb_per_1000_requests=0,
    )

    assert df["S3 Total Storage (GB)"].iloc[-1] == 100


def test_zero_lambda_invocations(normal_capacity):

    df = calculate_workload_costs(
        normal_capacity,
        lambda_invocations_per_request=0,
    )

    assert df["Lambda Invocations"].sum() == 0
    assert df["Lambda Cost (USD)"].sum() == 0


def test_floci_pricing_sources(normal_capacity):

    df = calculate_workload_costs(normal_capacity)

    for column in [
        "EC2 Pricing Source",
        "Lambda Request Pricing Source",
        "S3 Storage Pricing Source",
    ]:

        assert (
            df[column] == "Floci Pricing API (cached)"
        ).all()


def test_illustrative_pricing_sources(normal_capacity):

    df = calculate_workload_costs(normal_capacity)

    for column in [
        "Lambda Execution Pricing Source",
        "S3 Request Pricing Source",
    ]:

        assert (
            df[column] == "Illustrative Pricing Assumption"
        ).all()


def test_regional_pricing_fallback(normal_capacity):

    df = calculate_workload_costs(
        normal_capacity,
        region="eu-west-1",
    )

    assert (
        df["EC2 Pricing Source"]
        == "Illustrative Pricing Assumption"
    ).all()


def test_constrained_workload_costs():

    demand = generate_workload_demand(
        "Sudden Traffic Spike"
    )

    capacity = calculate_infrastructure_capacity(
        demand,
        maximum_instances=2,
    )

    df = calculate_workload_costs(capacity)

    assert df["Lambda Invocations"].sum() == 3420000
    assert df["S3 Requests"].sum() == 3420000

    assert df["Daily Cost (USD)"].sum() == pytest.approx(
        164.4189,
        abs=0.001,
    )


@pytest.mark.parametrize(
    "options",
    [
        {"lambda_memory_mb": 64},
        {"lambda_memory_mb": 20480},
        {"lambda_duration_ms": 0},
        {"lambda_duration_ms": 900001},
        {"lambda_invocations_per_request": -1},
        {"s3_baseline_storage_gb": -100},
        {"s3_storage_growth_gb_per_1000_requests": -0.01},
        {"operating_system": "Unsupported OS"},
    ],
)
def test_invalid_cost_parameters(
    normal_capacity,
    options,
):

    with pytest.raises(ValueError):

        calculate_workload_costs(
            normal_capacity,
            **options,
        )


# ---------------------------------------------------------
# Unified Simulation Tests
# ---------------------------------------------------------

def test_complete_normal_simulation(normal_simulation):

    result = normal_simulation

    assert result["scenario"] == "Normal Demand"
    assert result["simulation_days"] == 30
    assert result["total_requests"] == 3000000
    assert result["served_requests"] == 3000000
    assert result["unmet_requests"] == 0
    assert result["request_success_rate"] == 100
    assert result["peak_instances"] == 2
    assert result["total_instance_hours"] == 1440
    assert result["warnings"] == []

    assert result["total_cost"] == pytest.approx(
        161.4850,
        abs=0.001,
    )


def test_simulation_cost_breakdown(normal_simulation):

    result = normal_simulation

    breakdown = result["cost_breakdown"]

    assert len(breakdown) == 3

    assert breakdown["Cost (USD)"].sum() == pytest.approx(
        result["total_cost"]
    )

    assert breakdown["Cost Share (%)"].sum() == pytest.approx(
        100.0
    )


def test_simulation_annualized_cost(normal_simulation):

    result = normal_simulation

    expected = (
        result["total_cost"]
        / result["simulation_days"]
        * 365
    )

    assert result["annualized_cost"] == pytest.approx(
        expected
    )


def test_cost_per_served_requests(normal_simulation):

    result = normal_simulation

    expected = (
        result["total_cost"]
        / result["served_requests"]
        * 1000
    )

    assert result[
        "cost_per_1000_served_requests"
    ] == pytest.approx(expected)


def test_simulation_capacity_warnings():

    result = simulate_workload(
        "Sudden Traffic Spike",
        maximum_instances=2,
    )

    assert result["unmet_requests"] == 480000
    assert result["scaling_limit_days"] == 3
    assert result["target_exceeded_days"] == 3
    assert len(result["warnings"]) == 3

    assert result["request_success_rate"] == pytest.approx(
        87.6923077
    )

    assert any(
        "480,000 unmet requests" in warning
        for warning in result["warnings"]
    )


def test_storage_tier_warning():

    result = simulate_workload(
        "Normal Demand",
        s3_baseline_storage_gb=52000,
    )

    assert any(
        "50 TB" in warning
        for warning in result["warnings"]
    )

    assert (
        result["daily_results"]["S3 Storage Pricing Source"]
        == "Illustrative Pricing Assumption"
    ).all()


@pytest.mark.parametrize(
    "scenario",
    [
        "Normal Demand",
        "Peak Demand",
        "Seasonal Demand",
        "Sudden Traffic Spike",
    ],
)
def test_request_accounting(scenario):

    result = simulate_workload(
        scenario,
        maximum_instances=2,
    )

    assert (
        result["served_requests"]
        + result["unmet_requests"]
        == result["total_requests"]
    )


def test_simulation_demand_source(normal_simulation):

    assert normal_simulation["demand_source"] == (
        "Synthetic Workload Simulation"
    )