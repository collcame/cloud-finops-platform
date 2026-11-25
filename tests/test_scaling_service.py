import copy

import numpy as np
import pandas as pd
import pytest

from services.scaling_service import (
    load_scaling_assumptions,
    validate_scaling_assumptions,
    validate_numeric,
    get_hourly_workload_profile,
    distribute_daily_requests,
    generate_hourly_workload,
    summarize_hourly_workload,
    calculate_required_instances,
    calculate_hourly_capacity_metrics,
    calculate_peak_fixed_capacity,
    simulate_fixed_capacity,
    simulate_reactive_scaling,
    simulate_scheduled_scaling,
    get_scaling_ec2_price,
    calculate_load_balancer_cost,
    calculate_scaling_costs,
    summarize_scaling_results,
    evaluate_scaling_performance,
    compare_scaling_strategies,
    generate_scaling_forecast,
    generate_daily_scaling_summary,
    generate_scaling_report
)


# ---------------------------------------------------------
# Test Fixtures
# ---------------------------------------------------------

SCENARIOS = [
    "Normal Demand",
    "Peak Demand",
    "Seasonal Demand",
    "Sudden Traffic Spike"
]

PROFILES = [
    "Uniform",
    "Business Hours",
    "Evening Peak"
]

STRATEGIES = [
    "Fixed Capacity",
    "Reactive Auto Scaling",
    "Scheduled Scaling"
]


@pytest.fixture(scope="module")
def assumptions():

    return load_scaling_assumptions()


@pytest.fixture(scope="module")
def demand():

    return generate_hourly_workload()


@pytest.fixture(scope="module")
def spike_demand():

    return generate_hourly_workload(
        scenario_name="Sudden Traffic Spike"
    )


@pytest.fixture(scope="module")
def fixed(demand):

    return simulate_fixed_capacity(demand)


@pytest.fixture(scope="module")
def reactive(demand):

    return simulate_reactive_scaling(demand)


@pytest.fixture(scope="module")
def scheduled(demand):

    return simulate_scheduled_scaling(demand)


@pytest.fixture(scope="module")
def report():

    return generate_scaling_report()


@pytest.fixture(scope="module")
def summaries(report):

    return report["summaries"]


# ---------------------------------------------------------
# Scaling Assumptions
# ---------------------------------------------------------

def test_load_scaling_assumptions(assumptions):

    assert assumptions["currency"] == "USD"
    assert assumptions["hours_per_day"] == 24
    assert assumptions["hours_per_month"] == 730
    assert assumptions["months_per_year"] == 12


def test_default_workload_assumptions(assumptions):

    defaults = assumptions["default_workload"]

    assert defaults["daily_requests"] == 100000
    assert defaults["simulation_days"] == 30
    assert defaults["instance_type"] == "m5.large"
    assert defaults["requests_per_instance_per_hour"] == 5000


def test_default_scaling_policy(assumptions):

    policies = assumptions["scaling_policies"]

    assert policies["minimum_instances"] == 2
    assert policies["maximum_instances"] == 20
    assert policies["target_utilization_percentage"] == 70


def test_supported_strategies(assumptions):

    assert assumptions["supported_strategies"] == STRATEGIES


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        None,
        "100",
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_invalid_numeric_values(value):

    with pytest.raises(ValueError):

        validate_numeric(value, "Test value")


@pytest.mark.parametrize(
    "value",
    [-1, -100, 101, 1000]
)
def test_numeric_bounds(value):

    with pytest.raises(ValueError):

        validate_numeric(
            value,
            "Test value",
            minimum=0,
            maximum=100
        )


def test_integer_validation():

    with pytest.raises(ValueError):

        validate_numeric(
            2.5,
            "Integer value",
            integer=True
        )


def test_invalid_scaling_assumptions(assumptions):

    invalid = copy.deepcopy(assumptions)

    invalid["scaling_policies"]["maximum_instances"] = 1

    with pytest.raises(ValueError):

        validate_scaling_assumptions(invalid)


# ---------------------------------------------------------
# Hourly Workload Generation
# ---------------------------------------------------------

@pytest.mark.parametrize("profile", PROFILES)
def test_hourly_profile_normalization(profile):

    weights = get_hourly_workload_profile(profile)

    assert len(weights) == 24
    assert np.isclose(weights.sum(), 1)
    assert (weights >= 0).all()


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    "requests",
    [0, 1, 100, 100000, 1000000]
)
def test_daily_request_distribution(profile, requests):

    hourly = distribute_daily_requests(
        requests,
        profile_name=profile
    )

    assert len(hourly) == 24
    assert hourly.sum() == requests
    assert (hourly >= 0).all()


def test_invalid_hourly_profile():

    with pytest.raises(ValueError):

        get_hourly_workload_profile("Invalid Profile")


def test_default_hourly_workload(demand):

    assert len(demand) == 720
    assert demand["Hourly Requests"].sum() == 3000000
    assert demand["Hourly Requests"].max() == 8842
    assert demand["Hourly Requests"].min() == 421


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("profile", PROFILES)
def test_workload_combinations(scenario, profile):

    hourly = generate_hourly_workload(
        scenario_name=scenario,
        profile_name=profile
    )

    assert len(hourly) == 720

    daily = hourly.groupby("Day")[
        "Hourly Requests"
    ].sum()

    expected = hourly.groupby("Day")[
        "Daily Requests"
    ].first()

    assert np.array_equal(
        daily.to_numpy(),
        expected.to_numpy()
    )


def test_zero_workload():

    hourly = generate_hourly_workload(
        daily_requests=0
    )

    assert len(hourly) == 720
    assert hourly["Hourly Requests"].sum() == 0


def test_custom_workload():

    hourly = generate_hourly_workload(
        daily_requests=50000,
        simulation_days=7,
        profile_name="Evening Peak"
    )

    assert len(hourly) == 168
    assert hourly["Hourly Requests"].sum() == 350000


def test_hourly_workload_summary(demand):

    summary = summarize_hourly_workload(demand)

    assert summary["simulation_hours"] == 720
    assert summary["total_requests"] == 3000000
    assert summary["peak_hourly_requests"] == 8842
    assert summary["peak_hour_of_day"] == 15


@pytest.mark.parametrize(
    "parameters",
    [
        {"daily_requests": -1},
        {"daily_requests": 1.5},
        {"daily_requests": True},
        {"simulation_days": 0},
        {"simulation_days": -1},
        {"simulation_days": 2.5},
        {"scenario_name": "Invalid"},
        {"profile_name": "Invalid"}
    ]
)
def test_invalid_workload_parameters(parameters):

    with pytest.raises(ValueError):

        generate_hourly_workload(**parameters)


# ---------------------------------------------------------
# Capacity Calculations
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "requests, expected",
    [
        (0, 2),
        (1000, 2),
        (7000, 2),
        (7001, 3),
        (10000, 3),
        (10500, 3),
        (10501, 4),
        (35000, 10)
    ]
)
def test_required_instances(requests, expected):

    result = calculate_required_instances(
        hourly_requests=requests,
        requests_per_instance_per_hour=5000,
        target_utilization_percentage=70,
        minimum_instances=2
    )

    assert result == expected


def test_hourly_capacity_metrics():

    result = calculate_hourly_capacity_metrics(
        hourly_requests=7000,
        provisioned_instances=2,
        requests_per_instance_per_hour=5000
    )

    assert result["Maximum Hourly Capacity"] == 10000
    assert result["Target Hourly Capacity"] == 7000
    assert result["Served Requests"] == 7000
    assert result["Unmet Requests"] == 0
    assert result["Unused Capacity"] == 3000
    assert result["Estimated Utilization (%)"] == 70


def test_overloaded_capacity():

    result = calculate_hourly_capacity_metrics(
        hourly_requests=15000,
        provisioned_instances=2,
        requests_per_instance_per_hour=5000
    )

    assert result["Served Requests"] == 10000
    assert result["Unmet Requests"] == 5000
    assert result["Estimated Utilization (%)"] == 100
    assert result["Demand Pressure (%)"] == 150
    assert result["Overloaded"]


def test_zero_demand_capacity():

    result = calculate_hourly_capacity_metrics(
        hourly_requests=0,
        provisioned_instances=2,
        requests_per_instance_per_hour=5000
    )

    assert result["Served Requests"] == 0
    assert result["Estimated Utilization (%)"] == 0
    assert result["Request Success (%)"] == 100


@pytest.mark.parametrize(
    "parameters",
    [
        {"hourly_requests": -1},
        {"provisioned_instances": 0},
        {"requests_per_instance_per_hour": 0},
        {"target_utilization_percentage": 0},
        {"target_utilization_percentage": 101}
    ]
)
def test_invalid_capacity_parameters(parameters):

    defaults = {
        "hourly_requests": 1000,
        "provisioned_instances": 2,
        "requests_per_instance_per_hour": 5000
    }

    defaults.update(parameters)

    with pytest.raises(ValueError):

        calculate_hourly_capacity_metrics(**defaults)


# ---------------------------------------------------------
# Fixed Capacity
# ---------------------------------------------------------

def test_peak_fixed_capacity(demand):

    assert calculate_peak_fixed_capacity(demand) == 3


def test_default_fixed_capacity(fixed):

    assert len(fixed) == 720
    assert fixed["Provisioned Instances"].eq(3).all()
    assert fixed["Instance Hours"].sum() == 2160
    assert fixed["Unmet Requests"].sum() == 0


def test_fixed_capacity_no_scaling_events(fixed):

    assert fixed["Instances Added"].sum() == 0
    assert fixed["Instances Removed"].sum() == 0


def test_undersized_fixed_capacity(demand):

    result = simulate_fixed_capacity(
        demand,
        fixed_instances=2
    )

    assert result["Instance Hours"].sum() == 1440
    assert result["Unmet Requests"].sum() == 0
    assert result["Target Utilization Exceeded"].sum() == 210


def test_overloaded_fixed_capacity(spike_demand):

    result = simulate_fixed_capacity(
        spike_demand,
        fixed_instances=2
    )

    assert result["Unmet Requests"].sum() == 651159
    assert result["Overloaded"].sum() == 42


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("profile", PROFILES)
def test_peak_sized_fixed_capacity(scenario, profile):

    hourly = generate_hourly_workload(
        scenario_name=scenario,
        profile_name=profile
    )

    result = simulate_fixed_capacity(hourly)

    assert result["Unmet Requests"].sum() == 0
    assert result["Target Utilization Exceeded"].sum() == 0


@pytest.mark.parametrize(
    "parameters",
    [
        {"fixed_instances": 0},
        {"fixed_instances": 1},
        {"fixed_instances": 2.5},
        {"minimum_instances": 0},
        {"requests_per_instance_per_hour": 0}
    ]
)
def test_invalid_fixed_capacity(demand, parameters):

    with pytest.raises(ValueError):

        simulate_fixed_capacity(
            demand,
            **parameters
        )


# ---------------------------------------------------------
# Reactive Auto Scaling
# ---------------------------------------------------------

def test_default_reactive_scaling(reactive):

    assert len(reactive) == 720
    assert reactive["Instance Hours"].sum() == 1680
    assert reactive["Provisioned Instances"].min() == 2
    assert reactive["Provisioned Instances"].max() == 3
    assert reactive["Unmet Requests"].sum() == 0


def test_reactive_scaling_events(reactive):

    assert (
        reactive["Scaling Action"] == "Scale Out"
    ).sum() == 30

    assert (
        reactive["Scaling Action"] == "Scale In"
    ).sum() == 30


def test_reactive_target_violations(reactive):

    assert reactive["Target Utilization Exceeded"].sum() == 30


def test_reactive_cooldown(reactive):

    assert reactive["Cooldown Active"].sum() == 60


def test_reactive_spike(spike_demand):

    result = simulate_reactive_scaling(spike_demand)

    assert result["Unmet Requests"].sum() == 77790
    assert result["Provisioned Instances"].max() == 8


def test_reactive_capacity_limit(spike_demand):

    result = simulate_reactive_scaling(
        spike_demand,
        maximum_instances=3
    )

    assert result["Provisioned Instances"].max() == 3
    assert result["Unmet Requests"].sum() == 455370
    assert result["Scaling Limit Reached"].sum() > 0


def test_reactive_idle_scale_in():

    hourly = generate_hourly_workload(
        daily_requests=0
    )

    result = simulate_reactive_scaling(
        hourly,
        initial_instances=5
    )

    assert result["Provisioned Instances"].iloc[-1] == 2
    assert result["Instances Removed"].sum() == 3


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("profile", PROFILES)
def test_reactive_request_reconciliation(scenario, profile):

    hourly = generate_hourly_workload(
        scenario_name=scenario,
        profile_name=profile
    )

    result = simulate_reactive_scaling(hourly)

    assert (
        result["Hourly Requests"]
        == result["Served Requests"]
        + result["Unmet Requests"]
    ).all()

    assert result["Provisioned Instances"].between(
        2, 20
    ).all()


@pytest.mark.parametrize(
    "parameters",
    [
        {"minimum_instances": 0},
        {"maximum_instances": 1},
        {"initial_instances": 1},
        {"initial_instances": 21},
        {"scale_out_increment": 0},
        {"scale_in_increment": 0},
        {"cooldown_hours": -1},
        {"scale_out_threshold_percentage": 101},
        {"scale_in_threshold_percentage": -1},
        {"scale_in_threshold_percentage": 80},
        {"target_utilization_percentage": 0},
        {"requests_per_instance_per_hour": 0}
    ]
)
def test_invalid_reactive_scaling(demand, parameters):

    with pytest.raises(ValueError):

        simulate_reactive_scaling(
            demand,
            **parameters
        )


# ---------------------------------------------------------
# Scheduled Scaling
# ---------------------------------------------------------

def test_default_scheduled_scaling(scheduled):

    assert len(scheduled) == 720
    assert scheduled["Instance Hours"].sum() == 1710
    assert scheduled["Unmet Requests"].sum() == 0
    assert scheduled["Target Utilization Exceeded"].sum() == 0


def test_perfect_forecast(scheduled):

    assert scheduled["Absolute Forecast Error"].sum() == 0

    assert scheduled["Forecast Source"].iloc[0] == (
        "Perfect-forecast theoretical benchmark"
    )


@pytest.mark.parametrize(
    "buffer, expected_hours",
    [
        (0, 1650),
        (10, 1710),
        (25, 1770),
        (50, 1980),
        (100, 2310)
    ]
)
def test_scheduled_capacity_buffers(
    demand,
    buffer,
    expected_hours
):

    result = simulate_scheduled_scaling(
        demand,
        capacity_buffer_percentage=buffer
    )

    assert result["Instance Hours"].sum() == expected_hours
    assert result["Unmet Requests"].sum() == 0


def test_scheduled_unexpected_spike(
    demand,
    spike_demand
):

    result = simulate_scheduled_scaling(
        spike_demand,
        forecast_demand=demand
    )

    assert result["Unmet Requests"].sum() == 516159
    assert result["Absolute Forecast Error"].sum() == 900000


def test_scheduled_perfect_spike(spike_demand):

    result = simulate_scheduled_scaling(spike_demand)

    assert result["Unmet Requests"].sum() == 0
    assert result["Provisioned Instances"].max() == 12
    assert result["Instance Hours"].sum() == 1965


def test_scheduled_capacity_limit(spike_demand):

    result = simulate_scheduled_scaling(
        spike_demand,
        maximum_instances=3
    )

    assert result["Provisioned Instances"].max() == 3
    assert result["Unmet Requests"].sum() == 455370


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("profile", PROFILES)
def test_scheduled_workload_combinations(scenario, profile):

    hourly = generate_hourly_workload(
        scenario_name=scenario,
        profile_name=profile
    )

    result = simulate_scheduled_scaling(hourly)

    assert result["Unmet Requests"].sum() == 0
    assert result["Target Utilization Exceeded"].sum() == 0

    assert result["Provisioned Instances"].between(
        2, 20
    ).all()


def test_scheduled_forecast_length(demand):

    with pytest.raises(ValueError):

        simulate_scheduled_scaling(
            demand,
            forecast_demand=demand.iloc[:-1]
        )


def test_scheduled_forecast_alignment(demand):

    forecast = demand.copy()

    forecast.loc[0, "Hour of Day"] = 5

    with pytest.raises(ValueError):

        simulate_scheduled_scaling(
            demand,
            forecast_demand=forecast
        )


@pytest.mark.parametrize(
    "parameters",
    [
        {"minimum_instances": 0},
        {"maximum_instances": 1},
        {"maximum_instances": 2.5},
        {"capacity_buffer_percentage": -1},
        {"capacity_buffer_percentage": 101},
        {"capacity_buffer_percentage": True},
        {"target_utilization_percentage": 0},
        {"requests_per_instance_per_hour": 0}
    ]
)
def test_invalid_scheduled_scaling(demand, parameters):

    with pytest.raises(ValueError):

        simulate_scheduled_scaling(
            demand,
            **parameters
        )


# ---------------------------------------------------------
# Pricing and Financial Calculations
# ---------------------------------------------------------

def test_cached_ec2_price():

    result = get_scaling_ec2_price()

    assert result["hourly_rate"] == pytest.approx(0.096)

    assert result["pricing_source"] == (
        "Floci Pricing API (cached)"
    )


def test_ec2_pricing_fallback():

    result = get_scaling_ec2_price(
        pricing_data=pd.DataFrame()
    )

    assert result["hourly_rate"] == pytest.approx(0.096)

    assert result["pricing_source"] == (
        "Illustrative Pricing Assumption"
    )


def test_regional_pricing_warning():

    result = get_scaling_ec2_price(
        region="eu-west-1",
        pricing_data=pd.DataFrame()
    )

    assert len(result["warnings"]) >= 2


def test_default_load_balancer_cost():

    result = calculate_load_balancer_cost(720)

    assert result["base_cost"] == pytest.approx(16.20)
    assert result["lcu_cost"] == pytest.approx(5.76)
    assert result["total_cost"] == pytest.approx(21.96)


def test_custom_load_balancer_cost():

    result = calculate_load_balancer_cost(
        720,
        estimated_lcus_per_hour=3
    )

    assert result["total_cost"] == pytest.approx(33.48)


def test_disabled_load_balancer():

    result = calculate_load_balancer_cost(
        720,
        enabled=False
    )

    assert result["total_cost"] == 0
    assert result["active_hours"] == 0


@pytest.mark.parametrize(
    "strategy, expected",
    [
        ("Fixed Capacity", 207.36),
        ("Reactive Auto Scaling", 161.28),
        ("Scheduled Scaling", 164.16)
    ]
)
def test_strategy_compute_cost(report, strategy, expected):

    summary = report["summaries"][strategy]

    assert summary["ec2_cost"] == pytest.approx(expected)


@pytest.mark.parametrize(
    "strategy, expected",
    [
        ("Fixed Capacity", 234.2515068493),
        ("Reactive Auto Scaling", 188.1715068493),
        ("Scheduled Scaling", 191.0515068493)
    ]
)
def test_strategy_total_cost(report, strategy, expected):

    summary = report["summaries"][strategy]

    assert summary["total_cost"] == pytest.approx(expected)


def test_additional_autoscaling_cost(fixed, reactive):

    fixed_cost = calculate_scaling_costs(
        fixed,
        autoscaling_monthly_cost=20
    )

    reactive_cost = calculate_scaling_costs(
        reactive,
        autoscaling_monthly_cost=20
    )

    assert fixed_cost["Auto Scaling Cost (USD)"].sum() == 0

    assert reactive_cost[
        "Auto Scaling Cost (USD)"
    ].sum() == pytest.approx(
        20 * 720 / 730
    )


def test_compute_only_cost(fixed):

    result = calculate_scaling_costs(
        fixed,
        load_balancer_enabled=False,
        monitoring_monthly_cost=0
    )

    assert result["Total Cost (USD)"].sum() == pytest.approx(
        207.36
    )


def test_idle_infrastructure_cost():

    hourly = generate_hourly_workload(
        daily_requests=0
    )

    result = calculate_scaling_costs(
        simulate_fixed_capacity(hourly)
    )

    assert result["Total Cost (USD)"].sum() > 0

    assert result[
        "Cost per 1000 Served Requests (USD)"
    ].isna().all()


@pytest.mark.parametrize(
    "parameters",
    [
        {"instance_type": "invalid-instance"},
        {"operating_system": "InvalidOS"},
        {"load_balancer_enabled": "yes"},
        {"load_balancer_hourly_rate": -1},
        {"lcu_hourly_rate": -1},
        {"estimated_lcus_per_hour": -1},
        {"monitoring_monthly_cost": -1},
        {"autoscaling_monthly_cost": -1},
        {"monitoring_monthly_cost": float("nan")},
        {"pricing_data": "invalid"}
    ]
)
def test_invalid_cost_parameters(fixed, parameters):

    with pytest.raises(ValueError):

        calculate_scaling_costs(
            fixed,
            **parameters
        )


def test_invalid_instance_hours(fixed):

    invalid = fixed.copy()

    invalid.loc[0, "Instance Hours"] = 999

    with pytest.raises(ValueError):

        calculate_scaling_costs(invalid)


def test_invalid_request_reconciliation(fixed):

    invalid = fixed.copy()

    invalid.loc[0, "Served Requests"] = 999999

    with pytest.raises(ValueError):

        calculate_scaling_costs(invalid)


# ---------------------------------------------------------
# Consolidated Scaling Summaries
# ---------------------------------------------------------

@pytest.mark.parametrize("strategy", STRATEGIES)
def test_monthly_projection(summaries, strategy):

    summary = summaries[strategy]

    assert summary["monthly_cost"] == pytest.approx(
        summary["total_cost"] * 730 / 720
    )


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_annual_projection(summaries, strategy):

    summary = summaries[strategy]

    assert summary["annual_cost"] == pytest.approx(
        summary["monthly_cost"] * 12
    )


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_cost_breakdown_reconciliation(summaries, strategy):

    summary = summaries[strategy]

    breakdown = summary["cost_breakdown"]

    assert breakdown[
        "Simulation Cost (USD)"
    ].sum() == pytest.approx(
        summary["total_cost"]
    )

    assert breakdown[
        "Monthly Cost (USD)"
    ].sum() == pytest.approx(
        summary["monthly_cost"]
    )

    assert breakdown[
        "Annual Cost (USD)"
    ].sum() == pytest.approx(
        summary["annual_cost"]
    )


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_capacity_reconciliation(summaries, strategy):

    summary = summaries[strategy]

    assert (
        summary["served_requests"]
        + summary["unused_capacity"]
        == summary["total_capacity"]
    )


def test_unpriced_summary_rejected(fixed):

    with pytest.raises(ValueError):

        summarize_scaling_results(fixed)


# ---------------------------------------------------------
# Performance-Aware Recommendations
# ---------------------------------------------------------

def test_strict_reactive_performance(summaries):

    result = evaluate_scaling_performance(
        summaries["Reactive Auto Scaling"]
    )

    assert not result["performance_eligible"]
    assert result["performance_status"] == "Fail"


def test_relaxed_reactive_performance(summaries):

    result = evaluate_scaling_performance(
        summaries["Reactive Auto Scaling"],
        require_target_utilization=False
    )

    assert result["performance_eligible"]


def test_scheduled_performance(summaries):

    result = evaluate_scaling_performance(
        summaries["Scheduled Scaling"]
    )

    assert result["performance_eligible"]
    assert result["performance_status"] == "Pass"


def test_strict_recommendation(summaries):

    result = compare_scaling_strategies(summaries)

    assert result["cheapest_strategy"] == "Reactive Auto Scaling"
    assert result["recommended_strategy"] == "Scheduled Scaling"
    assert result["eligible_optimization_count"] == 1

    assert result["recommended_monthly_savings"] == pytest.approx(
        43.80
    )

    assert result["recommended_annual_savings"] == pytest.approx(
        525.60
    )


def test_relaxed_recommendation(summaries):

    result = compare_scaling_strategies(
        summaries,
        require_target_utilization=False
    )

    assert result["recommended_strategy"] == "Reactive Auto Scaling"
    assert result["eligible_optimization_count"] == 2

    assert result["recommended_monthly_savings"] == pytest.approx(
        46.72
    )


def test_minimum_savings_threshold(summaries):

    result = compare_scaling_strategies(
        summaries,
        minimum_savings_percentage=50
    )

    assert result["recommended_strategy"] == "Fixed Capacity"
    assert result["eligible_optimization_count"] == 0


def test_missing_comparison_strategy(summaries):

    invalid = summaries.copy()

    invalid.pop("Scheduled Scaling")

    with pytest.raises(ValueError):

        compare_scaling_strategies(invalid)


def test_inconsistent_comparison_workload(summaries):

    invalid = {
        name: summary.copy()
        for name, summary in summaries.items()
    }

    invalid["Scheduled Scaling"]["total_requests"] += 1

    with pytest.raises(ValueError):

        compare_scaling_strategies(invalid)


def test_inconsistent_shared_cost(summaries):

    invalid = {
        name: summary.copy()
        for name, summary in summaries.items()
    }

    invalid["Scheduled Scaling"]["load_balancer_cost"] += 10

    with pytest.raises(ValueError):

        compare_scaling_strategies(invalid)


@pytest.mark.parametrize(
    "parameters",
    [
        {"minimum_savings_percentage": -1},
        {"minimum_savings_percentage": 101},
        {"minimum_savings_percentage": True},
        {"require_target_utilization": "yes"}
    ]
)
def test_invalid_comparison_parameters(summaries, parameters):

    with pytest.raises(ValueError):

        compare_scaling_strategies(
            summaries,
            **parameters
        )


# ---------------------------------------------------------
# Forecast Generation
# ---------------------------------------------------------

def test_perfect_forecast_generation(demand):

    assert generate_scaling_forecast(demand) is None


def test_underestimated_forecast(demand):

    forecast = generate_scaling_forecast(
        demand,
        forecast_mode="Underestimated Demand",
        forecast_error_percentage=25
    )

    assert forecast["Hourly Requests"].sum() == 2249640

    assert (
        forecast["Hourly Requests"]
        <= demand["Hourly Requests"]
    ).all()


def test_overestimated_forecast(demand):

    forecast = generate_scaling_forecast(
        demand,
        forecast_mode="Overestimated Demand",
        forecast_error_percentage=25
    )

    assert forecast["Hourly Requests"].sum() == 3750360

    assert (
        forecast["Hourly Requests"]
        >= demand["Hourly Requests"]
    ).all()


def test_normal_demand_forecast(demand):

    forecast = generate_scaling_forecast(
        demand,
        forecast_mode="Normal Demand Forecast"
    )

    assert np.array_equal(
        forecast["Hourly Requests"].to_numpy(),
        demand["Hourly Requests"].to_numpy()
    )


@pytest.mark.parametrize(
    "parameters",
    [
        {"forecast_mode": "Invalid"},
        {"forecast_error_percentage": -1},
        {"forecast_error_percentage": 101},
        {"forecast_error_percentage": True}
    ]
)
def test_invalid_forecast_parameters(demand, parameters):

    with pytest.raises(ValueError):

        generate_scaling_forecast(
            demand,
            **parameters
        )


# ---------------------------------------------------------
# Daily Scaling Summaries
# ---------------------------------------------------------

@pytest.mark.parametrize("strategy", STRATEGIES)
def test_daily_summary(report, strategy):

    hourly = report["hourly_results"][strategy]

    daily = generate_daily_scaling_summary(hourly)

    assert len(daily) == 30

    assert daily["Daily Requests"].sum() == (
        hourly["Hourly Requests"].sum()
    )

    assert daily["Instance Hours"].sum() == (
        hourly["Instance Hours"].sum()
    )

    assert daily["Daily Cost (USD)"].sum() == pytest.approx(
        hourly["Total Cost (USD)"].sum()
    )


# ---------------------------------------------------------
# Consolidated Report Integration
# ---------------------------------------------------------

def test_default_report_integrity(report):

    assert report["financial_integrity_verified"]
    assert report["workload_integrity_verified"]
    assert report["currency"] == "USD"


@pytest.mark.parametrize(
    "dataset, expected",
    [
        ("hourly_demand", 720),
        ("forecast_demand", 720),
        ("combined_hourly_results", 2160),
        ("combined_daily_results", 90),
        ("comparison", 3),
        ("cost_breakdown", 15),
        ("scaling_events", 120),
        ("performance_violations", 30),
        ("forecast_analysis", 720)
    ]
)
def test_report_dataset_sizes(report, dataset, expected):

    assert len(report[dataset]) == expected


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_identical_report_workloads(report, strategy):

    assert np.array_equal(

        report["hourly_results"][strategy][
            "Hourly Requests"
        ].to_numpy(),

        report["hourly_demand"][
            "Hourly Requests"
        ].to_numpy()
    )


def test_report_warning_deduplication(report):

    warnings = report["warnings"]

    assert len(warnings) == len(set(warnings))


def test_unexpected_spike_report():

    result = generate_scaling_report(
        scenario_name="Sudden Traffic Spike",
        forecast_mode="Normal Demand Forecast"
    )

    assert result["recommendation"][
        "recommended_strategy"
    ] == "Fixed Capacity"

    assert result["summaries"][
        "Scheduled Scaling"
    ]["unmet_requests"] == 516159


def test_perfect_spike_report():

    result = generate_scaling_report(
        scenario_name="Sudden Traffic Spike"
    )

    assert result["recommendation"][
        "recommended_strategy"
    ] == "Scheduled Scaling"

    assert result["recommendation"][
        "recommended_savings_percentage"
    ] > 70


def test_relaxed_performance_report():

    result = generate_scaling_report(
        require_target_utilization=False
    )

    assert result["recommendation"][
        "recommended_strategy"
    ] == "Reactive Auto Scaling"


def test_zero_demand_report():

    result = generate_scaling_report(
        daily_requests=0
    )

    assert result["recommendation"][
        "recommended_strategy"
    ] is None

    assert result["scaling_events"].empty
    assert result["performance_violations"].empty

    for summary in result["summaries"].values():

        assert summary["total_cost"] > 0

        assert summary[
            "cost_per_1000_served_requests"
        ] is None


def test_custom_scaling_report():

    result = generate_scaling_report(
        scenario_name="Peak Demand",
        daily_requests=50000,
        simulation_days=7,
        profile_name="Evening Peak",
        minimum_instances=1,
        maximum_instances=10,
        capacity_buffer_percentage=20,
        load_balancer_enabled=False,
        monitoring_monthly_cost=10,
        autoscaling_monthly_cost=5
    )

    assert len(result["hourly_demand"]) == 168

    assert len(
        result["combined_hourly_results"]
    ) == 504

    assert len(
        result["combined_daily_results"]
    ) == 21

    for summary in result["summaries"].values():

        assert summary["load_balancer_cost"] == 0

        assert summary["monitoring_cost"] == pytest.approx(
            10 * 168 / 730
        )


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("profile", PROFILES)
def test_report_workload_combinations(scenario, profile):

    result = generate_scaling_report(
        scenario_name=scenario,
        profile_name=profile
    )

    assert result["financial_integrity_verified"]
    assert result["workload_integrity_verified"]

    assert len(result["comparison"]) == 3

    assert len(
        result["combined_hourly_results"]
    ) == 2160


@pytest.mark.parametrize(
    "parameters",
    [
        {"scenario_name": "Invalid"},
        {"profile_name": "Invalid"},
        {"forecast_mode": "Invalid"},
        {"forecast_error_percentage": -1},
        {"forecast_error_percentage": 101},
        {"daily_requests": -1},
        {"simulation_days": 0},
        {"minimum_instances": 0},
        {"maximum_instances": 1},
        {"capacity_buffer_percentage": -1},
        {"monitoring_monthly_cost": -1},
        {"minimum_savings_percentage": 101},
        {"require_target_utilization": "yes"}
    ]
)
def test_invalid_report_parameters(parameters):

    with pytest.raises(ValueError):

        generate_scaling_report(**parameters)