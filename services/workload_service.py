
import json
import math
from pathlib import Path

import pandas as pd


SCENARIOS_PATH = Path("data/workload_scenarios.json")


# ---------------------------------------------------------
# Load Workload Assumptions
# ---------------------------------------------------------

def load_workload_scenarios():
    """Load synthetic workload simulation assumptions."""

    with open(SCENARIOS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# ---------------------------------------------------------
# Generate Workload Demand
# ---------------------------------------------------------

def generate_workload_demand(
    scenario_name,
    daily_requests=None,
    simulation_days=None,
):
    """
    Generate daily workload demand for a selected scenario.

    Returns a DataFrame containing daily demand multipliers,
    estimated request volumes, and cumulative requests.
    """

    assumptions = load_workload_scenarios()
    scenarios = assumptions["scenarios"]
    defaults = assumptions["default_workload"]

    if scenario_name not in scenarios:
        raise ValueError(
            f"Unsupported workload scenario: {scenario_name}"
        )

    if daily_requests is None:
        daily_requests = defaults["daily_requests"]

    if simulation_days is None:
        simulation_days = assumptions["simulation_days"]

    if (
        isinstance(daily_requests, bool)
        or not isinstance(daily_requests, int)
        or daily_requests <= 0
    ):
        raise ValueError(
            "Baseline daily requests must be a positive integer."
        )

    if (
        isinstance(simulation_days, bool)
        or not isinstance(simulation_days, int)
        or not 1 <= simulation_days <= 365
    ):
        raise ValueError(
            "Simulation days must be an integer between 1 and 365."
        )

    scenario = scenarios[scenario_name]
    pattern = scenario["pattern"]

    results = []
    cumulative_requests = 0

    for day in range(1, simulation_days + 1):

        # Constant demand
        if pattern == "constant":

            multiplier = scenario["demand_multiplier"]

        # Seasonal demand
        elif pattern == "seasonal":

            minimum = scenario["minimum_multiplier"]
            maximum = scenario["maximum_multiplier"]
            cycles = scenario["cycles"]

            midpoint = (minimum + maximum) / 2
            amplitude = (maximum - minimum) / 2

            progress = (
                (day - 1) / max(simulation_days - 1, 1)
            )

            multiplier = midpoint - amplitude * math.cos(
                2 * math.pi * cycles * progress
            )

        # Sudden traffic spike
        elif pattern == "spike":

            spike_start = scenario["spike_start_day"]

            spike_end = (
                spike_start
                + scenario["spike_duration_days"]
            )

            if spike_start <= day < spike_end:

                multiplier = scenario["spike_multiplier"]

            else:

                multiplier = scenario["baseline_multiplier"]

        else:

            raise ValueError(
                f"Unsupported demand pattern: {pattern}"
            )

        estimated_requests = round(
            daily_requests * multiplier
        )

        cumulative_requests += estimated_requests

        results.append({
            "Day": day,
            "Scenario": scenario_name,
            "Baseline Daily Requests": daily_requests,
            "Demand Multiplier": multiplier,
            "Daily Requests": estimated_requests,
            "Average Requests per Hour": (
                estimated_requests
                / assumptions["hours_per_day"]
            ),
            "Cumulative Requests": cumulative_requests,
            "Demand Source": "Synthetic Workload Simulation",
        })

    return pd.DataFrame(results)


# ---------------------------------------------------------
# Calculate Infrastructure Capacity
# ---------------------------------------------------------

def calculate_infrastructure_capacity(
    demand,
    requests_per_instance_per_hour=None,
    target_utilization=None,
    minimum_instances=None,
    maximum_instances=None,
):
    """
    Calculate daily EC2 capacity requirements based on
    synthetic workload demand.

    Assumes demand is distributed evenly throughout
    each simulation day.
    """

    assumptions = load_workload_scenarios()
    defaults = assumptions["default_workload"]

    hours_per_day = assumptions["hours_per_day"]

    if requests_per_instance_per_hour is None:
        requests_per_instance_per_hour = (
            defaults["requests_per_instance_per_hour"]
        )

    if target_utilization is None:
        target_utilization = defaults["target_utilization"]

    if minimum_instances is None:
        minimum_instances = defaults["minimum_instances"]

    if maximum_instances is None:
        maximum_instances = defaults["maximum_instances"]

    # Validate capacity assumptions

    if (
        not math.isfinite(requests_per_instance_per_hour)
        or requests_per_instance_per_hour <= 0
    ):
        raise ValueError(
            "Instance request capacity must be positive."
        )

    if not 0 < target_utilization <= 1:
        raise ValueError(
            "Target utilization must be between 0 and 1."
        )

    if (
        isinstance(minimum_instances, bool)
        or not isinstance(minimum_instances, int)
        or minimum_instances < 1
    ):
        raise ValueError(
            "Minimum instances must be a positive integer."
        )

    if (
        isinstance(maximum_instances, bool)
        or not isinstance(maximum_instances, int)
        or maximum_instances < minimum_instances
    ):
        raise ValueError(
            "Maximum instances must be an integer greater "
            "than or equal to minimum instances."
        )

    if demand.empty:
        raise ValueError("Workload demand cannot be empty.")

    if "Daily Requests" not in demand.columns:
        raise ValueError(
            "Workload demand must contain Daily Requests."
        )

    if (
        demand["Daily Requests"].isna().any()
        or not demand["Daily Requests"].map(math.isfinite).all()
        or (demand["Daily Requests"] < 0).any()
    ):
        raise ValueError(
            "Daily request volumes must be finite and non-negative."
        )

    # Calculate per-instance capacity

    maximum_daily_capacity = (
        requests_per_instance_per_hour
        * hours_per_day
    )

    target_daily_capacity = (
        maximum_daily_capacity
        * target_utilization
    )

    results = []

    for _, row in demand.iterrows():

        daily_requests = row["Daily Requests"]

        # Instances required to maintain target utilization

        required_instances = max(
            minimum_instances,
            math.ceil(
                daily_requests / target_daily_capacity
            ),
        )

        # Apply infrastructure scaling limits

        provisioned_instances = min(
            required_instances,
            maximum_instances,
        )

        provisioned_capacity = (
            provisioned_instances
            * maximum_daily_capacity
        )

        provisioned_target_capacity = (
            provisioned_instances
            * target_daily_capacity
        )

        # Estimate served and unmet demand

        served_requests = min(
            daily_requests,
            provisioned_capacity,
        )

        unmet_requests = max(
            0,
            daily_requests - provisioned_capacity,
        )

        target_capacity_shortfall = max(
            0,
            daily_requests - provisioned_target_capacity,
        )

        estimated_utilization = (
            served_requests
            / provisioned_capacity
            * 100
        )

        demand_pressure = (
            daily_requests
            / provisioned_capacity
            * 100
        )

        instance_hours = (
            provisioned_instances
            * hours_per_day
        )

        result = row.to_dict()

        result.update({
            "Required Instances": required_instances,
            "Provisioned Instances": provisioned_instances,
            "Instance Hours": instance_hours,
            "Maximum Daily Capacity": provisioned_capacity,
            "Target Daily Capacity": provisioned_target_capacity,
            "Target Utilization (%)": (
                target_utilization * 100
            ),
            "Estimated Utilization (%)": estimated_utilization,
            "Demand Pressure (%)": demand_pressure,
            "Served Requests": served_requests,
            "Unmet Requests": unmet_requests,
            "Target Capacity Shortfall": target_capacity_shortfall,
            "Scaling Limit Reached": (
                required_instances > maximum_instances
            ),
            "Target Utilization Exceeded": (
                demand_pressure > target_utilization * 100
            ),
        })

        results.append(result)

    return pd.DataFrame(results)


# ---------------------------------------------------------
# Calculate Workload Costs
# ---------------------------------------------------------

def calculate_workload_costs(
    capacity,
    instance_type=None,
    operating_system=None,
    region=None,
    lambda_memory_mb=None,
    lambda_duration_ms=None,
    lambda_invocations_per_request=None,
    s3_baseline_storage_gb=None,
    s3_storage_growth_gb_per_1000_requests=None,
):
    """
    Estimate daily and cumulative cloud costs for a
    simulated workload using EC2, Lambda, and S3.

    Lambda invocations and S3 activity are based on
    successfully served requests.
    """

    from services.estimation_service import (
        load_pricing_data,
        load_pricing_assumptions,
        find_floci_price,
        resolve_price,
    )

    workload_assumptions = load_workload_scenarios()
    defaults = workload_assumptions["default_workload"]

    pricing = load_pricing_data()
    pricing_assumptions = load_pricing_assumptions()

    if instance_type is None:
        instance_type = defaults["instance_type"]

    if operating_system is None:
        operating_system = defaults["operating_system"]

    if region is None:
        region = defaults["region"]

    if lambda_memory_mb is None:
        lambda_memory_mb = defaults["lambda_memory_mb"]

    if lambda_duration_ms is None:
        lambda_duration_ms = defaults["lambda_duration_ms"]

    if lambda_invocations_per_request is None:
        lambda_invocations_per_request = (
            defaults["lambda_invocations_per_request"]
        )

    if s3_baseline_storage_gb is None:
        s3_baseline_storage_gb = (
            defaults["s3_baseline_storage_gb"]
        )

    if s3_storage_growth_gb_per_1000_requests is None:
        s3_storage_growth_gb_per_1000_requests = (
            defaults[
                "s3_storage_growth_gb_per_1000_requests"
            ]
        )

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    if capacity.empty:
        raise ValueError(
            "Infrastructure capacity data cannot be empty."
        )

    required_columns = {
        "Day",
        "Instance Hours",
        "Served Requests",
    }

    if not required_columns.issubset(capacity.columns):
        raise ValueError(
            "Infrastructure capacity data is missing "
            "required columns."
        )

    for column in ["Instance Hours", "Served Requests"]:

        if (
            capacity[column].isna().any()
            or not capacity[column].map(math.isfinite).all()
            or (capacity[column] < 0).any()
        ):
            raise ValueError(
                f"{column} must contain finite, "
                "non-negative values."
            )

    if (
        not math.isfinite(lambda_memory_mb)
        or not 128 <= lambda_memory_mb <= 10240
    ):
        raise ValueError("Invalid Lambda memory allocation.")

    if (
        not math.isfinite(lambda_duration_ms)
        or not 1 <= lambda_duration_ms <= 900000
    ):
        raise ValueError("Invalid Lambda execution duration.")

    non_negative_parameters = {
        "Lambda invocations per request":
            lambda_invocations_per_request,
        "S3 baseline storage":
            s3_baseline_storage_gb,
        "S3 storage growth":
            s3_storage_growth_gb_per_1000_requests,
    }

    for name, value in non_negative_parameters.items():

        if not math.isfinite(value) or value < 0:
            raise ValueError(
                f"{name} must be finite and non-negative."
            )

    # -----------------------------------------------------
    # Resolve EC2 Pricing
    # -----------------------------------------------------

    os_pricing_keys = {
        "Linux": "linux_hourly",
        "Windows": "windows_hourly",
    }

    if operating_system not in os_pricing_keys:
        raise ValueError("Unsupported operating system.")

    ec2_floci_rate = find_floci_price(
        pricing,
        service="AmazonEC2",
        region=region,
        unit="Hrs",
        instance_type=instance_type,
        operating_system=operating_system,
    )

    ec2_assumed_rate = pricing_assumptions["ec2"][
        os_pricing_keys[operating_system]
    ].get(instance_type)

    ec2_price = resolve_price(
        ec2_floci_rate,
        ec2_assumed_rate,
    )

    # -----------------------------------------------------
    # Resolve Lambda Pricing
    # -----------------------------------------------------

    lambda_floci_rate = find_floci_price(
        pricing,
        service="AWSLambda",
        region=region,
        unit="Requests",
    )

    lambda_request_price = resolve_price(
        lambda_floci_rate,
        pricing_assumptions["lambda"]["cost_per_request"],
    )

    lambda_execution_rate = pricing_assumptions[
        "lambda"
    ]["cost_per_gb_second"]

    # -----------------------------------------------------
    # Resolve S3 Pricing
    # -----------------------------------------------------

    s3_floci_rate = find_floci_price(
        pricing,
        service="AmazonS3",
        region=region,
        unit="GB-Mo",
        description_contains="first 50 TB",
    )

    s3_assumed_rate = pricing_assumptions[
        "s3"
    ]["storage_per_gb_month"]["STANDARD"]

    s3_request_rate = pricing_assumptions[
        "s3"
    ]["blended_request_cost_per_1000"]

    days_per_month = pricing_assumptions[
        "days_per_month"
    ]

    # -----------------------------------------------------
    # Calculate Daily Costs
    # -----------------------------------------------------

    results = []

    current_storage = float(s3_baseline_storage_gb)
    cumulative_cost = 0.0

    for _, row in capacity.sort_values("Day").iterrows():

        served_requests = row["Served Requests"]
        instance_hours = row["Instance Hours"]

        # EC2 compute

        ec2_cost = (
            instance_hours * ec2_price["rate"]
        )

        # Lambda requests and execution

        lambda_invocations = (
            served_requests
            * lambda_invocations_per_request
        )

        lambda_gb_seconds = (
            lambda_invocations
            * (lambda_memory_mb / 1024)
            * (lambda_duration_ms / 1000)
        )

        lambda_request_cost = (
            lambda_invocations
            * lambda_request_price["rate"]
        )

        lambda_execution_cost = (
            lambda_gb_seconds
            * lambda_execution_rate
        )

        lambda_cost = (
            lambda_request_cost
            + lambda_execution_cost
        )

        # S3 accumulated storage

        daily_storage_growth = (
            served_requests / 1000
            * s3_storage_growth_gb_per_1000_requests
        )

        starting_storage = current_storage

        current_storage += daily_storage_growth

        average_daily_storage = (
            starting_storage + current_storage
        ) / 2

        # Use cached first-tier pricing only when
        # storage remains within that tier.

        s3_storage_price = resolve_price(
            s3_floci_rate
            if current_storage <= 51200
            else None,
            s3_assumed_rate,
        )

        s3_storage_cost = (
            average_daily_storage
            * s3_storage_price["rate"]
            / days_per_month
        )

        # Assume one S3 request per served request.

        s3_requests = served_requests

        s3_request_cost = (
            s3_requests / 1000
            * s3_request_rate
        )

        s3_cost = (
            s3_storage_cost
            + s3_request_cost
        )

        # Total daily and cumulative costs

        daily_cost = (
            ec2_cost
            + lambda_cost
            + s3_cost
        )

        cumulative_cost += daily_cost

        result = row.to_dict()

        result.update({
            "Region": region,
            "Instance Type": instance_type,
            "Operating System": operating_system,

            "EC2 Hourly Rate (USD)": ec2_price["rate"],
            "EC2 Cost (USD)": ec2_cost,
            "EC2 Pricing Source": ec2_price["source"],

            "Lambda Invocations": lambda_invocations,
            "Lambda GB-Seconds": lambda_gb_seconds,
            "Lambda Request Cost (USD)": lambda_request_cost,
            "Lambda Execution Cost (USD)": lambda_execution_cost,
            "Lambda Cost (USD)": lambda_cost,

            "Lambda Request Pricing Source":
                lambda_request_price["source"],

            "Lambda Execution Pricing Source":
                "Illustrative Pricing Assumption",

            "S3 Storage Growth (GB)": daily_storage_growth,
            "S3 Total Storage (GB)": current_storage,
            "S3 Average Daily Storage (GB)":
                average_daily_storage,

            "S3 Requests": s3_requests,
            "S3 Storage Cost (USD)": s3_storage_cost,
            "S3 Request Cost (USD)": s3_request_cost,
            "S3 Cost (USD)": s3_cost,

            "S3 Storage Pricing Source":
                s3_storage_price["source"],

            "S3 Request Pricing Source":
                "Illustrative Pricing Assumption",

            "Daily Cost (USD)": daily_cost,
            "Cumulative Cost (USD)": cumulative_cost,

            "Cost per 1000 Served Requests (USD)": (
                daily_cost / served_requests * 1000
                if served_requests > 0
                else None
            ),
        })

        results.append(result)

    return pd.DataFrame(results)


# ---------------------------------------------------------
# Run Complete Workload Simulation
# ---------------------------------------------------------

def simulate_workload(
    scenario_name,
    daily_requests=None,
    simulation_days=None,
    requests_per_instance_per_hour=None,
    target_utilization=None,
    minimum_instances=None,
    maximum_instances=None,
    instance_type=None,
    operating_system=None,
    region=None,
    lambda_memory_mb=None,
    lambda_duration_ms=None,
    lambda_invocations_per_request=None,
    s3_baseline_storage_gb=None,
    s3_storage_growth_gb_per_1000_requests=None,
):
    """
    Run a complete workload simulation and return
    summary metrics, daily results, and cost breakdown.
    """

    # Generate workload demand

    demand = generate_workload_demand(
        scenario_name=scenario_name,
        daily_requests=daily_requests,
        simulation_days=simulation_days,
    )

    # Calculate infrastructure requirements

    capacity = calculate_infrastructure_capacity(
        demand=demand,
        requests_per_instance_per_hour=(
            requests_per_instance_per_hour
        ),
        target_utilization=target_utilization,
        minimum_instances=minimum_instances,
        maximum_instances=maximum_instances,
    )

    # Estimate cloud costs

    results = calculate_workload_costs(
        capacity=capacity,
        instance_type=instance_type,
        operating_system=operating_system,
        region=region,
        lambda_memory_mb=lambda_memory_mb,
        lambda_duration_ms=lambda_duration_ms,
        lambda_invocations_per_request=(
            lambda_invocations_per_request
        ),
        s3_baseline_storage_gb=s3_baseline_storage_gb,
        s3_storage_growth_gb_per_1000_requests=(
            s3_storage_growth_gb_per_1000_requests
        ),
    )

    # -----------------------------------------------------
    # Calculate Summary Metrics
    # -----------------------------------------------------

    total_requests = int(
        results["Daily Requests"].sum()
    )

    served_requests = int(
        results["Served Requests"].sum()
    )

    unmet_requests = int(
        results["Unmet Requests"].sum()
    )

    total_cost = float(
        results["Daily Cost (USD)"].sum()
    )

    request_success_rate = (
        served_requests / total_requests * 100
        if total_requests > 0
        else 100.0
    )

    cost_per_1000_requests = (
        total_cost / served_requests * 1000
        if served_requests > 0
        else None
    )

    # -----------------------------------------------------
    # Service-Level Cost Breakdown
    # -----------------------------------------------------

    cost_breakdown = pd.DataFrame([
        {
            "Service": "Amazon EC2",
            "Cost (USD)": float(
                results["EC2 Cost (USD)"].sum()
            ),
        },
        {
            "Service": "AWS Lambda",
            "Cost (USD)": float(
                results["Lambda Cost (USD)"].sum()
            ),
        },
        {
            "Service": "Amazon S3",
            "Cost (USD)": float(
                results["S3 Cost (USD)"].sum()
            ),
        },
    ])

    cost_breakdown["Cost Share (%)"] = (
        cost_breakdown["Cost (USD)"] / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    # -----------------------------------------------------
    # Generate Capacity and Performance Warnings
    # -----------------------------------------------------

    warnings = []

    scaling_limit_days = int(
        results["Scaling Limit Reached"].sum()
    )

    target_exceeded_days = int(
        results["Target Utilization Exceeded"].sum()
    )

    if scaling_limit_days > 0:
        warnings.append(
            f"Infrastructure scaling limits were reached "
            f"on {scaling_limit_days} simulation day(s)."
        )

    if target_exceeded_days > 0:
        warnings.append(
            f"Target utilization was exceeded on "
            f"{target_exceeded_days} simulation day(s)."
        )

    if unmet_requests > 0:
        warnings.append(
            f"Insufficient infrastructure capacity resulted "
            f"in {unmet_requests:,} unmet requests."
        )

    if results["S3 Total Storage (GB)"].max() > 51200:
        warnings.append(
            "S3 storage exceeded the first 50 TB pricing "
            "tier. Volume-based pricing is not modeled."
        )

    # -----------------------------------------------------
    # Return Complete Simulation
    # -----------------------------------------------------

    return {
        "scenario": scenario_name,
        "simulation_days": len(results),

        "total_requests": total_requests,
        "served_requests": served_requests,
        "unmet_requests": unmet_requests,
        "request_success_rate": request_success_rate,

        "minimum_instances": int(
            results["Provisioned Instances"].min()
        ),
        "peak_instances": int(
            results["Provisioned Instances"].max()
        ),
        "peak_required_instances": int(
            results["Required Instances"].max()
        ),
        "average_instances": float(
            results["Provisioned Instances"].mean()
        ),
        "total_instance_hours": int(
            results["Instance Hours"].sum()
        ),

        "average_utilization": float(
            results["Estimated Utilization (%)"].mean()
        ),
        "peak_utilization": float(
            results["Estimated Utilization (%)"].max()
        ),
        "peak_demand_pressure": float(
            results["Demand Pressure (%)"].max()
        ),

        "scaling_limit_days": scaling_limit_days,
        "target_exceeded_days": target_exceeded_days,

        "total_cost": total_cost,
        "average_daily_cost": float(
            results["Daily Cost (USD)"].mean()
        ),
        "peak_daily_cost": float(
            results["Daily Cost (USD)"].max()
        ),
        "annualized_cost": (
            total_cost / len(results) * 365
        ),
        "cost_per_1000_served_requests": (
            cost_per_1000_requests
        ),

        "final_storage_gb": float(
            results["S3 Total Storage (GB)"].iloc[-1]
        ),
        "total_lambda_invocations": float(
            results["Lambda Invocations"].sum()
        ),

        "region": results["Region"].iloc[0],
        "instance_type": results["Instance Type"].iloc[0],
        "operating_system": (
            results["Operating System"].iloc[0]
        ),

        "cost_breakdown": cost_breakdown,
        "daily_results": results,
        "warnings": warnings,

        "demand_source": "Synthetic Workload Simulation",
    }
