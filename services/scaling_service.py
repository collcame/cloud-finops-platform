import json
import math

from pathlib import Path

import numpy as np
import pandas as pd

from services.estimation_service import (
    load_pricing_assumptions,
    load_pricing_data,
    find_floci_price,
    resolve_price
)

from services.workload_service import (
    load_workload_scenarios,
    generate_workload_demand
)


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

ASSUMPTIONS_PATH = Path(
    "data/scaling_assumptions.json"
)

SUPPORTED_STRATEGIES = [
    "Fixed Capacity",
    "Reactive Auto Scaling",
    "Scheduled Scaling"
]


# ---------------------------------------------------------
# Numeric Validation
# ---------------------------------------------------------

def validate_numeric(
    value,
    name,
    minimum=None,
    maximum=None,
    integer=False
):

    if isinstance(value, (bool, np.bool_)):

        raise ValueError(
            f"{name} must be numeric."
        )

    if not isinstance(
        value,
        (int, float, np.integer, np.floating)
    ):

        raise ValueError(
            f"{name} must be numeric."
        )

    if not math.isfinite(value):

        raise ValueError(
            f"{name} must be finite."
        )

    if integer and value != int(value):

        raise ValueError(
            f"{name} must be an integer."
        )

    if minimum is not None and value < minimum:

        raise ValueError(
            f"{name} must be at least {minimum}."
        )

    if maximum is not None and value > maximum:

        raise ValueError(
            f"{name} cannot exceed {maximum}."
        )

    return int(value) if integer else float(value)


# ---------------------------------------------------------
# Scaling Assumption Validation
# ---------------------------------------------------------

def validate_scaling_assumptions(assumptions):

    if not isinstance(assumptions, dict):

        raise ValueError(
            "Scaling assumptions must be a dictionary."
        )

    required_fields = [
        "currency",
        "source",
        "verified_live_pricing",
        "reference_region",
        "hours_per_day",
        "hours_per_month",
        "days_per_month",
        "months_per_year",
        "default_workload",
        "scaling_policies",
        "load_balancer",
        "additional_costs",
        "optimization_constraints",
        "supported_strategies"
    ]

    for field in required_fields:

        if field not in assumptions:

            raise ValueError(
                f"Missing scaling assumption: {field}"
            )

    for field in [
        "currency",
        "source",
        "reference_region"
    ]:

        if (
            not isinstance(assumptions[field], str)
            or not assumptions[field].strip()
        ):

            raise ValueError(
                f"{field} must be a nonempty string."
            )

    if not isinstance(
        assumptions["verified_live_pricing"],
        bool
    ):

        raise ValueError(
            "verified_live_pricing must be Boolean."
        )

    for field in [
        "hours_per_day",
        "hours_per_month",
        "days_per_month",
        "months_per_year"
    ]:

        validate_numeric(
            assumptions[field],
            field,
            minimum=1,
            integer=True
        )

    if assumptions["hours_per_day"] != 24:

        raise ValueError(
            "Hourly simulations require 24 hours per day."
        )

    required_sections = {
        "default_workload": [
            "daily_requests",
            "simulation_days",
            "requests_per_instance_per_hour",
            "instance_type",
            "operating_system",
            "region"
        ],
        "scaling_policies": [
            "minimum_instances",
            "maximum_instances",
            "target_utilization_percentage",
            "scale_out_threshold_percentage",
            "scale_in_threshold_percentage",
            "scale_out_increment",
            "scale_in_increment",
            "cooldown_hours",
            "scheduled_capacity_buffer_percentage",
            "minimum_request_success_percentage"
        ],
        "load_balancer": [
            "enabled",
            "type",
            "hourly_rate_usd",
            "lcu_hourly_rate_usd",
            "estimated_lcus_per_hour",
            "pricing_source"
        ],
        "additional_costs": [
            "monitoring_monthly_cost_usd",
            "autoscaling_service_monthly_cost_usd"
        ],
        "optimization_constraints": [
            "minimum_savings_percentage",
            "maximum_unmet_requests",
            "maximum_peak_utilization_percentage",
            "require_performance_validation"
        ]
    }

    for section, fields in required_sections.items():

        if not isinstance(assumptions[section], dict):

            raise ValueError(
                f"{section} must be a dictionary."
            )

        for field in fields:

            if field not in assumptions[section]:

                raise ValueError(
                    f"Missing assumption: {section}.{field}"
                )

    # -----------------------------------------------------
    # Default Workload
    # -----------------------------------------------------

    workload = assumptions["default_workload"]

    validate_numeric(
        workload["daily_requests"],
        "Daily requests",
        minimum=0,
        integer=True
    )

    validate_numeric(
        workload["simulation_days"],
        "Simulation days",
        minimum=1,
        integer=True
    )

    validate_numeric(
        workload["requests_per_instance_per_hour"],
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    for field in [
        "instance_type",
        "operating_system",
        "region"
    ]:

        if (
            not isinstance(workload[field], str)
            or not workload[field].strip()
        ):

            raise ValueError(
                f"Workload {field} must be a nonempty string."
            )

    if workload["operating_system"] not in [
        "Linux",
        "Windows"
    ]:

        raise ValueError(
            "Unsupported operating system."
        )

    # -----------------------------------------------------
    # Scaling Policies
    # -----------------------------------------------------

    policies = assumptions["scaling_policies"]

    minimum_instances = validate_numeric(
        policies["minimum_instances"],
        "Minimum instances",
        minimum=1,
        integer=True
    )

    maximum_instances = validate_numeric(
        policies["maximum_instances"],
        "Maximum instances",
        minimum=1,
        integer=True
    )

    if maximum_instances < minimum_instances:

        raise ValueError(
            "Maximum instances cannot be below "
            "minimum instances."
        )

    target = validate_numeric(
        policies["target_utilization_percentage"],
        "Target utilization",
        minimum=1,
        maximum=100
    )

    scale_out = validate_numeric(
        policies["scale_out_threshold_percentage"],
        "Scale-out threshold",
        minimum=1,
        maximum=100
    )

    scale_in = validate_numeric(
        policies["scale_in_threshold_percentage"],
        "Scale-in threshold",
        minimum=0,
        maximum=100
    )

    if not scale_in < target <= scale_out:

        raise ValueError(
            "Scaling thresholds must satisfy: "
            "scale-in threshold < target utilization "
            "<= scale-out threshold."
        )

    for field in [
        "scale_out_increment",
        "scale_in_increment"
    ]:

        validate_numeric(
            policies[field],
            field,
            minimum=1,
            integer=True
        )

    validate_numeric(
        policies["cooldown_hours"],
        "Cooldown hours",
        minimum=0,
        integer=True
    )

    validate_numeric(
        policies["scheduled_capacity_buffer_percentage"],
        "Scheduled capacity buffer",
        minimum=0,
        maximum=100
    )

    validate_numeric(
        policies["minimum_request_success_percentage"],
        "Minimum request success percentage",
        minimum=0,
        maximum=100
    )

    # -----------------------------------------------------
    # Load Balancer
    # -----------------------------------------------------

    load_balancer = assumptions["load_balancer"]

    if not isinstance(
        load_balancer["enabled"],
        bool
    ):

        raise ValueError(
            "Load balancer enabled must be Boolean."
        )

    for field in [
        "hourly_rate_usd",
        "lcu_hourly_rate_usd",
        "estimated_lcus_per_hour"
    ]:

        validate_numeric(
            load_balancer[field],
            field,
            minimum=0
        )

    for field in [
        "type",
        "pricing_source"
    ]:

        if (
            not isinstance(load_balancer[field], str)
            or not load_balancer[field].strip()
        ):

            raise ValueError(
                f"Load balancer {field} must be "
                "a nonempty string."
            )

    # -----------------------------------------------------
    # Additional Costs
    # -----------------------------------------------------

    additional_costs = assumptions["additional_costs"]

    for field in [
        "monitoring_monthly_cost_usd",
        "autoscaling_service_monthly_cost_usd"
    ]:

        validate_numeric(
            additional_costs[field],
            field,
            minimum=0
        )

    # -----------------------------------------------------
    # Optimization Constraints
    # -----------------------------------------------------

    constraints = assumptions[
        "optimization_constraints"
    ]

    validate_numeric(
        constraints["minimum_savings_percentage"],
        "Minimum savings percentage",
        minimum=0,
        maximum=100
    )

    validate_numeric(
        constraints["maximum_unmet_requests"],
        "Maximum unmet requests",
        minimum=0,
        integer=True
    )

    validate_numeric(
        constraints["maximum_peak_utilization_percentage"],
        "Maximum peak utilization",
        minimum=1,
        maximum=100
    )

    if not isinstance(
        constraints["require_performance_validation"],
        bool
    ):

        raise ValueError(
            "Performance validation requirement "
            "must be Boolean."
        )

    # -----------------------------------------------------
    # Supported Strategies
    # -----------------------------------------------------

    strategies = assumptions["supported_strategies"]

    if not isinstance(strategies, list):

        raise ValueError(
            "Supported strategies must be a list."
        )

    if strategies != SUPPORTED_STRATEGIES:

        raise ValueError(
            "Supported scaling strategies do not match "
            "the implemented strategy definitions."
        )

    return assumptions


# ---------------------------------------------------------
# Load Scaling Assumptions
# ---------------------------------------------------------

def load_scaling_assumptions(
    path=ASSUMPTIONS_PATH
):

    path = Path(path)

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        assumptions = json.load(file)

    return validate_scaling_assumptions(
        assumptions
    )

# ---------------------------------------------------------
# Hourly Workload Profiles
# ---------------------------------------------------------

HOURLY_WORKLOAD_PROFILES = {
    "Uniform": [
        1.0
    ] * 24,

    "Business Hours": [
        0.20,  # 00:00
        0.15,  # 01:00
        0.10,  # 02:00
        0.10,  # 03:00
        0.15,  # 04:00
        0.25,  # 05:00
        0.50,  # 06:00
        0.80,  # 07:00
        1.20,  # 08:00
        1.60,  # 09:00
        1.80,  # 10:00
        1.90,  # 11:00
        1.70,  # 12:00
        1.80,  # 13:00
        2.00,  # 14:00
        2.10,  # 15:00
        1.90,  # 16:00
        1.60,  # 17:00
        1.20,  # 18:00
        0.90,  # 19:00
        0.70,  # 20:00
        0.50,  # 21:00
        0.35,  # 22:00
        0.25   # 23:00
    ],

    "Evening Peak": [
        0.50,
        0.35,
        0.25,
        0.20,
        0.20,
        0.25,
        0.35,
        0.50,
        0.65,
        0.80,
        0.90,
        1.00,
        1.10,
        1.20,
        1.30,
        1.50,
        1.70,
        2.00,
        2.30,
        2.50,
        2.40,
        2.00,
        1.40,
        0.90
    ]
}


# ---------------------------------------------------------
# Load Hourly Workload Profile
# ---------------------------------------------------------

def get_hourly_workload_profile(
    profile_name="Business Hours"
):

    if profile_name not in HOURLY_WORKLOAD_PROFILES:

        raise ValueError(
            f"Unsupported hourly workload profile: "
            f"{profile_name}"
        )

    weights = np.array(
        HOURLY_WORKLOAD_PROFILES[profile_name],
        dtype=float
    )

    normalized_weights = weights / weights.sum()

    return normalized_weights


# ---------------------------------------------------------
# Distribute Daily Requests Across Hours
# ---------------------------------------------------------

def distribute_daily_requests(
    daily_requests,
    profile_name="Business Hours"
):

    daily_requests = validate_numeric(
        daily_requests,
        "Daily requests",
        minimum=0,
        integer=True
    )

    weights = get_hourly_workload_profile(
        profile_name
    )

    exact_requests = daily_requests * weights

    hourly_requests = np.floor(
        exact_requests
    ).astype(np.int64)

    remaining_requests = (
        daily_requests
        - int(hourly_requests.sum())
    )

    fractional_remainders = (
        exact_requests - hourly_requests
    )

    remainder_order = np.argsort(
        -fractional_remainders,
        kind="stable"
    )

    for index in remainder_order[:remaining_requests]:

        hourly_requests[index] += 1

    if int(hourly_requests.sum()) != daily_requests:

        raise RuntimeError(
            "Hourly request distribution failed "
            "to preserve total daily demand."
        )

    return hourly_requests


# ---------------------------------------------------------
# Generate Hourly Workload Demand
# ---------------------------------------------------------

def generate_hourly_workload(
    scenario_name="Normal Demand",
    daily_requests=None,
    simulation_days=None,
    profile_name="Business Hours",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(
            assumptions
        )

    defaults = assumptions["default_workload"]

    if daily_requests is None:

        daily_requests = defaults[
            "daily_requests"
        ]

    if simulation_days is None:

        simulation_days = defaults[
            "simulation_days"
        ]

    daily_requests = validate_numeric(
        daily_requests,
        "Daily requests",
        minimum=0,
        integer=True
    )

    simulation_days = validate_numeric(
        simulation_days,
        "Simulation days",
        minimum=1,
        integer=True
    )

    get_hourly_workload_profile(
        profile_name
    )

    # Reuse the existing Module 6 workload simulator.
    # Module 6 requires positive baseline demand, so use
    # a positive baseline to generate the scenario structure.

    daily_demand = generate_workload_demand(
        scenario_name=scenario_name,
        daily_requests=max(1, daily_requests),
        simulation_days=simulation_days
    )

    # Support zero-demand scenarios without modifying
    # the existing workload simulation service.

    if daily_requests == 0:

        daily_demand = daily_demand.copy()

        daily_demand["Baseline Daily Requests"] = 0
        daily_demand["Daily Requests"] = 0
        daily_demand["Average Requests per Hour"] = 0.0
        daily_demand["Cumulative Requests"] = 0

    hourly_records = []

    for day_index, (_, day) in enumerate(
        daily_demand.iterrows()
    ):

        total_daily_requests = validate_numeric(
            day["Daily Requests"],
            "Generated daily requests",
            minimum=0,
            integer=True
        )

        hourly_requests = distribute_daily_requests(
            total_daily_requests,
            profile_name=profile_name
        )

        for hour, requests in enumerate(
            hourly_requests
        ):

            hourly_records.append({
                "Simulation Hour": (
                    day_index * 24 + hour + 1
                ),
                "Day": int(day["Day"]),
                "Hour of Day": hour,
                "Scenario": scenario_name,
                "Hourly Profile": profile_name,
                "Demand Multiplier": float(
                    day["Demand Multiplier"]
                ),
                "Daily Requests": total_daily_requests,
                "Hourly Requests": int(requests),
                "Average Requests per Second": (
                    int(requests) / 3600
                ),
                "Demand Source": (
                    "Synthetic Hourly Workload Simulation"
                )
            })

    hourly_demand = pd.DataFrame(
        hourly_records
    )

    hourly_demand["Cumulative Requests"] = (
        hourly_demand["Hourly Requests"].cumsum()
    )

    expected_total = int(
        daily_demand["Daily Requests"].sum()
    )

    actual_total = int(
        hourly_demand["Hourly Requests"].sum()
    )

    if actual_total != expected_total:

        raise RuntimeError(
            "Hourly workload demand does not reconcile "
            "with the original daily workload demand."
        )

    expected_hours = simulation_days * 24

    if len(hourly_demand) != expected_hours:

        raise RuntimeError(
            "Generated hourly workload does not contain "
            "the expected number of simulation hours."
        )

    return hourly_demand


# ---------------------------------------------------------
# Summarize Hourly Workload
# ---------------------------------------------------------

def summarize_hourly_workload(
    hourly_demand
):

    if not isinstance(
        hourly_demand,
        pd.DataFrame
    ):

        raise ValueError(
            "Hourly demand must be a DataFrame."
        )

    required_columns = [
        "Simulation Hour",
        "Day",
        "Hour of Day",
        "Scenario",
        "Hourly Profile",
        "Hourly Requests"
    ]

    for column in required_columns:

        if column not in hourly_demand.columns:

            raise ValueError(
                f"Missing hourly demand column: {column}"
            )

    if hourly_demand.empty:

        raise ValueError(
            "Hourly demand cannot be empty."
        )

    requests = hourly_demand[
        "Hourly Requests"
    ]

    for value in requests:

        validate_numeric(
            value,
            "Hourly requests",
            minimum=0,
            integer=True
        )

    total_requests = int(
        requests.sum()
    )

    average_hourly_requests = float(
        requests.mean()
    )

    peak_hourly_requests = int(
        requests.max()
    )

    minimum_hourly_requests = int(
        requests.min()
    )

    peak_index = requests.idxmax()

    peak_record = hourly_demand.loc[
        peak_index
    ]

    peak_to_average_ratio = (
        peak_hourly_requests
        / average_hourly_requests
        if average_hourly_requests > 0
        else 0
    )

    daily_totals = (
        hourly_demand
        .groupby("Day")["Hourly Requests"]
        .sum()
    )

    return {
        "scenario": hourly_demand[
            "Scenario"
        ].iloc[0],

        "hourly_profile": hourly_demand[
            "Hourly Profile"
        ].iloc[0],

        "simulation_days": int(
            hourly_demand["Day"].nunique()
        ),

        "simulation_hours": len(
            hourly_demand
        ),

        "total_requests": total_requests,

        "average_daily_requests": float(
            daily_totals.mean()
        ),

        "peak_daily_requests": int(
            daily_totals.max()
        ),

        "average_hourly_requests": (
            average_hourly_requests
        ),

        "minimum_hourly_requests": (
            minimum_hourly_requests
        ),

        "peak_hourly_requests": (
            peak_hourly_requests
        ),

        "p95_hourly_requests": float(
            requests.quantile(0.95)
        ),

        "peak_to_average_ratio": (
            peak_to_average_ratio
        ),

        "peak_simulation_hour": int(
            peak_record["Simulation Hour"]
        ),

        "peak_day": int(
            peak_record["Day"]
        ),

        "peak_hour_of_day": int(
            peak_record["Hour of Day"]
        ),

        "zero_demand_hours": int(
            (requests == 0).sum()
        ),

        "demand_source": (
            "Synthetic Hourly Workload Simulation"
        )
    }

# ---------------------------------------------------------
# Validate Hourly Demand
# ---------------------------------------------------------

def validate_hourly_demand(hourly_demand):

    if not isinstance(hourly_demand, pd.DataFrame):

        raise ValueError(
            "Hourly demand must be a DataFrame."
        )

    if hourly_demand.empty:

        raise ValueError(
            "Hourly demand cannot be empty."
        )

    required_columns = [
        "Simulation Hour",
        "Day",
        "Hour of Day",
        "Scenario",
        "Hourly Profile",
        "Hourly Requests"
    ]

    for column in required_columns:

        if column not in hourly_demand.columns:

            raise ValueError(
                f"Missing hourly demand column: {column}"
            )

    for value in hourly_demand["Hourly Requests"]:

        validate_numeric(
            value,
            "Hourly requests",
            minimum=0,
            integer=True
        )

    for value in hourly_demand["Simulation Hour"]:

        validate_numeric(
            value,
            "Simulation hour",
            minimum=1,
            integer=True
        )

    expected_hours = list(
        range(1, len(hourly_demand) + 1)
    )

    if (
        hourly_demand["Simulation Hour"].tolist()
        != expected_hours
    ):

        raise ValueError(
            "Simulation hours must be consecutive "
            "and start at 1."
        )

    return hourly_demand.copy().reset_index(drop=True)


# ---------------------------------------------------------
# Calculate Required Instance Capacity
# ---------------------------------------------------------

def calculate_required_instances(
    hourly_requests,
    requests_per_instance_per_hour,
    target_utilization_percentage=70,
    minimum_instances=1
):

    hourly_requests = validate_numeric(
        hourly_requests,
        "Hourly requests",
        minimum=0,
        integer=True
    )

    instance_capacity = validate_numeric(
        requests_per_instance_per_hour,
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    target_utilization = validate_numeric(
        target_utilization_percentage,
        "Target utilization",
        minimum=1,
        maximum=100
    ) / 100

    minimum_instances = validate_numeric(
        minimum_instances,
        "Minimum instances",
        minimum=1,
        integer=True
    )

    effective_capacity = (
        instance_capacity * target_utilization
    )

    required_instances = math.ceil(
        hourly_requests / effective_capacity
    )

    return max(
        minimum_instances,
        required_instances
    )


# ---------------------------------------------------------
# Calculate Hourly Capacity Metrics
# ---------------------------------------------------------

def calculate_hourly_capacity_metrics(
    hourly_requests,
    provisioned_instances,
    requests_per_instance_per_hour,
    target_utilization_percentage=70
):

    hourly_requests = validate_numeric(
        hourly_requests,
        "Hourly requests",
        minimum=0,
        integer=True
    )

    provisioned_instances = validate_numeric(
        provisioned_instances,
        "Provisioned instances",
        minimum=1,
        integer=True
    )

    instance_capacity = validate_numeric(
        requests_per_instance_per_hour,
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    target_utilization = validate_numeric(
        target_utilization_percentage,
        "Target utilization",
        minimum=1,
        maximum=100
    )

    maximum_capacity = (
        provisioned_instances * instance_capacity
    )

    target_capacity = math.floor(
        maximum_capacity * target_utilization / 100
    )

    served_requests = min(
        hourly_requests,
        maximum_capacity
    )

    unmet_requests = (
        hourly_requests - served_requests
    )

    unused_capacity = (
        maximum_capacity - served_requests
    )

    target_capacity_shortfall = max(
        0,
        hourly_requests - target_capacity
    )

    utilization_percentage = (
        served_requests / maximum_capacity * 100
    )

    demand_pressure_percentage = (
        hourly_requests / maximum_capacity * 100
    )

    request_success_percentage = (
        served_requests / hourly_requests * 100
        if hourly_requests > 0
        else 100.0
    )

    return {
        "Provisioned Instances": provisioned_instances,

        "Instance Hours": provisioned_instances,

        "Maximum Hourly Capacity": maximum_capacity,

        "Target Hourly Capacity": target_capacity,

        "Served Requests": served_requests,

        "Unmet Requests": unmet_requests,

        "Unused Capacity": unused_capacity,

        "Target Capacity Shortfall": (
            target_capacity_shortfall
        ),

        "Estimated Utilization (%)": (
            utilization_percentage
        ),

        "Demand Pressure (%)": (
            demand_pressure_percentage
        ),

        "Request Success (%)": (
            request_success_percentage
        ),

        "Target Utilization Exceeded": (
            demand_pressure_percentage
            > target_utilization
        ),

        "Capacity Exhausted": (
            hourly_requests >= maximum_capacity
        ),

        "Overloaded": (
            unmet_requests > 0
        )
    }


# ---------------------------------------------------------
# Calculate Peak-Based Fixed Capacity
# ---------------------------------------------------------

def calculate_peak_fixed_capacity(
    hourly_demand,
    requests_per_instance_per_hour=None,
    target_utilization_percentage=None,
    minimum_instances=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    demand = validate_hourly_demand(
        hourly_demand
    )

    defaults = assumptions["default_workload"]
    policies = assumptions["scaling_policies"]

    if requests_per_instance_per_hour is None:

        requests_per_instance_per_hour = defaults[
            "requests_per_instance_per_hour"
        ]

    if target_utilization_percentage is None:

        target_utilization_percentage = policies[
            "target_utilization_percentage"
        ]

    if minimum_instances is None:

        minimum_instances = policies[
            "minimum_instances"
        ]

    peak_hourly_requests = int(
        demand["Hourly Requests"].max()
    )

    return calculate_required_instances(
        hourly_requests=peak_hourly_requests,
        requests_per_instance_per_hour=(
            requests_per_instance_per_hour
        ),
        target_utilization_percentage=(
            target_utilization_percentage
        ),
        minimum_instances=minimum_instances
    )


# ---------------------------------------------------------
# Simulate Fixed-Capacity Infrastructure
# ---------------------------------------------------------

def simulate_fixed_capacity(
    hourly_demand,
    fixed_instances=None,
    requests_per_instance_per_hour=None,
    target_utilization_percentage=None,
    minimum_instances=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    demand = validate_hourly_demand(
        hourly_demand
    )

    defaults = assumptions["default_workload"]
    policies = assumptions["scaling_policies"]

    if requests_per_instance_per_hour is None:

        requests_per_instance_per_hour = defaults[
            "requests_per_instance_per_hour"
        ]

    if target_utilization_percentage is None:

        target_utilization_percentage = policies[
            "target_utilization_percentage"
        ]

    if minimum_instances is None:

        minimum_instances = policies[
            "minimum_instances"
        ]

    requests_per_instance_per_hour = validate_numeric(
        requests_per_instance_per_hour,
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    target_utilization_percentage = validate_numeric(
        target_utilization_percentage,
        "Target utilization",
        minimum=1,
        maximum=100
    )

    minimum_instances = validate_numeric(
        minimum_instances,
        "Minimum instances",
        minimum=1,
        integer=True
    )

    recommended_fixed_instances = (
        calculate_peak_fixed_capacity(
            hourly_demand=demand,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            ),
            minimum_instances=minimum_instances,
            assumptions=assumptions
        )
    )

    if fixed_instances is None:

        fixed_instances = recommended_fixed_instances

    fixed_instances = validate_numeric(
        fixed_instances,
        "Fixed instances",
        minimum=minimum_instances,
        integer=True
    )

    records = []

    for _, hour in demand.iterrows():

        hourly_requests = int(
            hour["Hourly Requests"]
        )

        required_instances = calculate_required_instances(
            hourly_requests=hourly_requests,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            ),
            minimum_instances=minimum_instances
        )

        metrics = calculate_hourly_capacity_metrics(
            hourly_requests=hourly_requests,
            provisioned_instances=fixed_instances,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            )
        )

        record = hour.to_dict()

        record.update({
            "Scaling Strategy": "Fixed Capacity",

            "Required Instances": required_instances,

            "Recommended Fixed Instances": (
                recommended_fixed_instances
            ),

            "Target Utilization (%)": (
                target_utilization_percentage
            ),

            "Requests per Instance per Hour": (
                requests_per_instance_per_hour
            ),

            "Scaling Action": "None",

            "Instances Added": 0,

            "Instances Removed": 0,

            "Scaling Limit Reached": False,

            "Capacity Below Requirement": (
                fixed_instances < required_instances
            )
        })

        record.update(metrics)

        records.append(record)

    results = pd.DataFrame(records)

    results["Cumulative Served Requests"] = (
        results["Served Requests"].cumsum()
    )

    results["Cumulative Unmet Requests"] = (
        results["Unmet Requests"].cumsum()
    )

    results["Cumulative Instance Hours"] = (
        results["Instance Hours"].cumsum()
    )

    if not (
        results["Hourly Requests"]
        == (
            results["Served Requests"]
            + results["Unmet Requests"]
        )
    ).all():

        raise RuntimeError(
            "Fixed-capacity request reconciliation failed."
        )

    return results

# ---------------------------------------------------------
# Simulate Reactive Auto Scaling
# ---------------------------------------------------------

def simulate_reactive_scaling(
    hourly_demand,
    initial_instances=None,
    requests_per_instance_per_hour=None,
    target_utilization_percentage=None,
    minimum_instances=None,
    maximum_instances=None,
    scale_out_threshold_percentage=None,
    scale_in_threshold_percentage=None,
    scale_out_increment=None,
    scale_in_increment=None,
    cooldown_hours=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    demand = validate_hourly_demand(
        hourly_demand
    )

    defaults = assumptions["default_workload"]
    policies = assumptions["scaling_policies"]

    # -----------------------------------------------------
    # Resolve Default Parameters
    # -----------------------------------------------------

    if requests_per_instance_per_hour is None:

        requests_per_instance_per_hour = defaults[
            "requests_per_instance_per_hour"
        ]

    if target_utilization_percentage is None:

        target_utilization_percentage = policies[
            "target_utilization_percentage"
        ]

    if minimum_instances is None:

        minimum_instances = policies[
            "minimum_instances"
        ]

    if maximum_instances is None:

        maximum_instances = policies[
            "maximum_instances"
        ]

    if scale_out_threshold_percentage is None:

        scale_out_threshold_percentage = policies[
            "scale_out_threshold_percentage"
        ]

    if scale_in_threshold_percentage is None:

        scale_in_threshold_percentage = policies[
            "scale_in_threshold_percentage"
        ]

    if scale_out_increment is None:

        scale_out_increment = policies[
            "scale_out_increment"
        ]

    if scale_in_increment is None:

        scale_in_increment = policies[
            "scale_in_increment"
        ]

    if cooldown_hours is None:

        cooldown_hours = policies[
            "cooldown_hours"
        ]

    if initial_instances is None:

        initial_instances = minimum_instances

    # -----------------------------------------------------
    # Validate Scaling Parameters
    # -----------------------------------------------------

    requests_per_instance_per_hour = validate_numeric(
        requests_per_instance_per_hour,
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    minimum_instances = validate_numeric(
        minimum_instances,
        "Minimum instances",
        minimum=1,
        integer=True
    )

    maximum_instances = validate_numeric(
        maximum_instances,
        "Maximum instances",
        minimum=minimum_instances,
        integer=True
    )

    initial_instances = validate_numeric(
        initial_instances,
        "Initial instances",
        minimum=minimum_instances,
        maximum=maximum_instances,
        integer=True
    )

    target_utilization_percentage = validate_numeric(
        target_utilization_percentage,
        "Target utilization",
        minimum=1,
        maximum=100
    )

    scale_out_threshold_percentage = validate_numeric(
        scale_out_threshold_percentage,
        "Scale-out threshold",
        minimum=1,
        maximum=100
    )

    scale_in_threshold_percentage = validate_numeric(
        scale_in_threshold_percentage,
        "Scale-in threshold",
        minimum=0,
        maximum=100
    )

    if not (
        scale_in_threshold_percentage
        < target_utilization_percentage
        <= scale_out_threshold_percentage
    ):

        raise ValueError(
            "Scaling thresholds must satisfy: "
            "scale-in threshold < target utilization "
            "<= scale-out threshold."
        )

    scale_out_increment = validate_numeric(
        scale_out_increment,
        "Scale-out increment",
        minimum=1,
        integer=True
    )

    scale_in_increment = validate_numeric(
        scale_in_increment,
        "Scale-in increment",
        minimum=1,
        integer=True
    )

    cooldown_hours = validate_numeric(
        cooldown_hours,
        "Cooldown hours",
        minimum=0,
        integer=True
    )

    # -----------------------------------------------------
    # Initialize Simulation State
    # -----------------------------------------------------

    current_instances = initial_instances

    previous_demand_pressure = None
    previous_hourly_requests = None

    last_scaling_hour = None

    records = []

    recommended_fixed_instances = (
        calculate_peak_fixed_capacity(
            hourly_demand=demand,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            ),
            minimum_instances=minimum_instances,
            assumptions=assumptions
        )
    )

    # -----------------------------------------------------
    # Execute Hourly Simulation
    # -----------------------------------------------------

    for _, hour in demand.iterrows():

        simulation_hour = int(
            hour["Simulation Hour"]
        )

        hourly_requests = int(
            hour["Hourly Requests"]
        )

        previous_instances = current_instances

        scaling_action = "None"
        scaling_reason = "No scaling required"

        cooldown_remaining = 0

        if last_scaling_hour is not None:

            cooldown_remaining = max(
                0,
                cooldown_hours
                - (
                    simulation_hour
                    - last_scaling_hour
                    - 1
                )
            )

        cooldown_active = (
            cooldown_remaining > 0
        )

        # -------------------------------------------------
        # Evaluate Previously Observed Demand
        # -------------------------------------------------

        if previous_demand_pressure is None:

            scaling_reason = (
                "Initial capacity; no previous "
                "workload observation"
            )

        elif cooldown_active:

            scaling_reason = (
                "Scaling cooldown active"
            )

        elif (
            previous_demand_pressure
            > scale_out_threshold_percentage
        ):

            proposed_instances = min(
                maximum_instances,
                current_instances
                + scale_out_increment
            )

            if proposed_instances > current_instances:

                current_instances = proposed_instances

                scaling_action = "Scale Out"

                scaling_reason = (
                    "Previous demand pressure exceeded "
                    "the scale-out threshold"
                )

            else:

                scaling_reason = (
                    "Maximum instance capacity reached"
                )

        elif (
            previous_demand_pressure
            < scale_in_threshold_percentage
        ):

            proposed_instances = max(
                minimum_instances,
                current_instances
                - scale_in_increment
            )

            projected_previous_pressure = (
                previous_hourly_requests
                / (
                    proposed_instances
                    * requests_per_instance_per_hour
                )
                * 100
            )

            if (
                proposed_instances < current_instances
                and projected_previous_pressure
                <= target_utilization_percentage
            ):

                current_instances = proposed_instances

                scaling_action = "Scale In"

                scaling_reason = (
                    "Previous demand pressure was below "
                    "the scale-in threshold"
                )

            elif proposed_instances == current_instances:

                scaling_reason = (
                    "Minimum instance capacity reached"
                )

            else:

                scaling_reason = (
                    "Scale-in prevented by projected "
                    "utilization constraint"
                )

        # -------------------------------------------------
        # Record Scaling Changes
        # -------------------------------------------------

        instances_added = max(
            0,
            current_instances - previous_instances
        )

        instances_removed = max(
            0,
            previous_instances - current_instances
        )

        if instances_added > 0 or instances_removed > 0:

            last_scaling_hour = simulation_hour

        # -------------------------------------------------
        # Evaluate Current Hour Capacity
        # -------------------------------------------------

        required_instances = calculate_required_instances(
            hourly_requests=hourly_requests,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            ),
            minimum_instances=minimum_instances
        )

        metrics = calculate_hourly_capacity_metrics(
            hourly_requests=hourly_requests,
            provisioned_instances=current_instances,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            )
        )

        record = hour.to_dict()

        record.update({

            "Scaling Strategy": (
                "Reactive Auto Scaling"
            ),

            "Required Instances": required_instances,

            "Recommended Fixed Instances": (
                recommended_fixed_instances
            ),

            "Target Utilization (%)": (
                target_utilization_percentage
            ),

            "Requests per Instance per Hour": (
                requests_per_instance_per_hour
            ),

            "Previous Provisioned Instances": (
                previous_instances
            ),

            "Previous Demand Pressure (%)": (
                previous_demand_pressure
            ),

            "Minimum Instances": minimum_instances,

            "Maximum Instances": maximum_instances,

            "Scale-Out Threshold (%)": (
                scale_out_threshold_percentage
            ),

            "Scale-In Threshold (%)": (
                scale_in_threshold_percentage
            ),

            "Scaling Action": scaling_action,

            "Scaling Reason": scaling_reason,

            "Instances Added": instances_added,

            "Instances Removed": instances_removed,

            "Cooldown Active": cooldown_active,

            "Cooldown Remaining Hours": (
                cooldown_remaining
            ),

            "Scaling Limit Reached": (
                current_instances == maximum_instances
                and required_instances > maximum_instances
            ),

            "Capacity Below Requirement": (
                current_instances < required_instances
            )
        })

        record.update(metrics)

        records.append(record)

        # Current observations become available
        # for the next hourly scaling decision.

        previous_demand_pressure = metrics[
            "Demand Pressure (%)"
        ]

        previous_hourly_requests = hourly_requests

    # -----------------------------------------------------
    # Consolidate Results
    # -----------------------------------------------------

    results = pd.DataFrame(records)

    results["Cumulative Served Requests"] = (
        results["Served Requests"].cumsum()
    )

    results["Cumulative Unmet Requests"] = (
        results["Unmet Requests"].cumsum()
    )

    results["Cumulative Instance Hours"] = (
        results["Instance Hours"].cumsum()
    )

    results["Cumulative Scaling Events"] = (
        (
            results["Instances Added"]
            + results["Instances Removed"]
        ) > 0
    ).cumsum()

    # -----------------------------------------------------
    # Verify Simulation Integrity
    # -----------------------------------------------------

    if not (
        results["Hourly Requests"]
        == (
            results["Served Requests"]
            + results["Unmet Requests"]
        )
    ).all():

        raise RuntimeError(
            "Reactive scaling request reconciliation failed."
        )

    if not results["Provisioned Instances"].between(
        minimum_instances,
        maximum_instances
    ).all():

        raise RuntimeError(
            "Reactive scaling exceeded capacity limits."
        )

    expected_final_instances = (
        initial_instances
        + results["Instances Added"].sum()
        - results["Instances Removed"].sum()
    )

    if (
        results["Provisioned Instances"].iloc[-1]
        != expected_final_instances
    ):

        raise RuntimeError(
            "Reactive scaling instance reconciliation failed."
        )

    return results

# ---------------------------------------------------------
# Simulate Scheduled Scaling
# ---------------------------------------------------------

def simulate_scheduled_scaling(
    hourly_demand,
    forecast_demand=None,
    requests_per_instance_per_hour=None,
    target_utilization_percentage=None,
    minimum_instances=None,
    maximum_instances=None,
    capacity_buffer_percentage=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    demand = validate_hourly_demand(
        hourly_demand
    )

    defaults = assumptions["default_workload"]
    policies = assumptions["scaling_policies"]

    # -----------------------------------------------------
    # Resolve Default Parameters
    # -----------------------------------------------------

    if requests_per_instance_per_hour is None:

        requests_per_instance_per_hour = defaults[
            "requests_per_instance_per_hour"
        ]

    if target_utilization_percentage is None:

        target_utilization_percentage = policies[
            "target_utilization_percentage"
        ]

    if minimum_instances is None:

        minimum_instances = policies[
            "minimum_instances"
        ]

    if maximum_instances is None:

        maximum_instances = policies[
            "maximum_instances"
        ]

    if capacity_buffer_percentage is None:

        capacity_buffer_percentage = policies[
            "scheduled_capacity_buffer_percentage"
        ]

    # -----------------------------------------------------
    # Validate Parameters
    # -----------------------------------------------------

    requests_per_instance_per_hour = validate_numeric(
        requests_per_instance_per_hour,
        "Requests per instance per hour",
        minimum=1,
        integer=True
    )

    target_utilization_percentage = validate_numeric(
        target_utilization_percentage,
        "Target utilization",
        minimum=1,
        maximum=100
    )

    minimum_instances = validate_numeric(
        minimum_instances,
        "Minimum instances",
        minimum=1,
        integer=True
    )

    maximum_instances = validate_numeric(
        maximum_instances,
        "Maximum instances",
        minimum=minimum_instances,
        integer=True
    )

    capacity_buffer_percentage = validate_numeric(
        capacity_buffer_percentage,
        "Scheduled capacity buffer",
        minimum=0,
        maximum=100
    )

    # -----------------------------------------------------
    # Prepare Forecast Demand
    # -----------------------------------------------------

    if forecast_demand is None:

        forecast = demand.copy()

        forecast_source = (
            "Perfect-forecast theoretical benchmark"
        )

    else:

        forecast = validate_hourly_demand(
            forecast_demand
        )

        forecast_source = (
            "User-supplied workload forecast"
        )

    if len(forecast) != len(demand):

        raise ValueError(
            "Forecast demand must contain the same "
            "number of hours as actual demand."
        )

    alignment_columns = [
        "Simulation Hour",
        "Day",
        "Hour of Day"
    ]

    for column in alignment_columns:

        if not np.array_equal(
            forecast[column].to_numpy(),
            demand[column].to_numpy()
        ):

            raise ValueError(
                f"Forecast demand is not aligned "
                f"with actual demand: {column}"
            )

    # -----------------------------------------------------
    # Initialize Simulation State
    # -----------------------------------------------------

    current_instances = minimum_instances

    records = []

    recommended_fixed_instances = (
        calculate_peak_fixed_capacity(
            hourly_demand=demand,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            ),
            minimum_instances=minimum_instances,
            assumptions=assumptions
        )
    )

    # -----------------------------------------------------
    # Execute Scheduled Scaling
    # -----------------------------------------------------

    for index, hour in demand.iterrows():

        hourly_requests = int(
            hour["Hourly Requests"]
        )

        forecast_requests = int(
            forecast.iloc[index]["Hourly Requests"]
        )

        buffered_forecast_requests = math.ceil(
            forecast_requests
            * (
                1 + capacity_buffer_percentage / 100
            )
        )

        previous_instances = current_instances

        scheduled_required_instances = (
            calculate_required_instances(
                hourly_requests=buffered_forecast_requests,
                requests_per_instance_per_hour=(
                    requests_per_instance_per_hour
                ),
                target_utilization_percentage=(
                    target_utilization_percentage
                ),
                minimum_instances=minimum_instances
            )
        )

        current_instances = min(
            maximum_instances,
            scheduled_required_instances
        )

        actual_required_instances = (
            calculate_required_instances(
                hourly_requests=hourly_requests,
                requests_per_instance_per_hour=(
                    requests_per_instance_per_hour
                ),
                target_utilization_percentage=(
                    target_utilization_percentage
                ),
                minimum_instances=minimum_instances
            )
        )

        # -------------------------------------------------
        # Record Scheduled Capacity Changes
        # -------------------------------------------------

        instances_added = max(
            0,
            current_instances - previous_instances
        )

        instances_removed = max(
            0,
            previous_instances - current_instances
        )

        if instances_added > 0:

            scaling_action = "Scale Out"

            scaling_reason = (
                "Scheduled capacity increased "
                "based on forecast demand"
            )

        elif instances_removed > 0:

            scaling_action = "Scale In"

            scaling_reason = (
                "Scheduled capacity decreased "
                "based on forecast demand"
            )

        else:

            scaling_action = "None"

            scaling_reason = (
                "Existing capacity satisfies "
                "scheduled requirements"
            )

        # -------------------------------------------------
        # Calculate Forecast Accuracy
        # -------------------------------------------------

        forecast_error = (
            hourly_requests - forecast_requests
        )

        absolute_forecast_error = abs(
            forecast_error
        )

        forecast_error_percentage = (
            absolute_forecast_error
            / hourly_requests * 100
            if hourly_requests > 0
            else (
                0.0
                if forecast_requests == 0
                else np.nan
            )
        )

        # -------------------------------------------------
        # Evaluate Actual Capacity
        # -------------------------------------------------

        metrics = calculate_hourly_capacity_metrics(
            hourly_requests=hourly_requests,
            provisioned_instances=current_instances,
            requests_per_instance_per_hour=(
                requests_per_instance_per_hour
            ),
            target_utilization_percentage=(
                target_utilization_percentage
            )
        )

        record = hour.to_dict()

        record.update({

            "Scaling Strategy": "Scheduled Scaling",

            "Required Instances": (
                actual_required_instances
            ),

            "Scheduled Required Instances": (
                scheduled_required_instances
            ),

            "Recommended Fixed Instances": (
                recommended_fixed_instances
            ),

            "Forecast Hourly Requests": (
                forecast_requests
            ),

            "Buffered Forecast Requests": (
                buffered_forecast_requests
            ),

            "Forecast Error": forecast_error,

            "Absolute Forecast Error": (
                absolute_forecast_error
            ),

            "Absolute Forecast Error (%)": (
                forecast_error_percentage
            ),

            "Forecast Underestimated Demand": (
                forecast_requests < hourly_requests
            ),

            "Forecast Overestimated Demand": (
                forecast_requests > hourly_requests
            ),

            "Forecast Source": forecast_source,

            "Capacity Buffer (%)": (
                capacity_buffer_percentage
            ),

            "Target Utilization (%)": (
                target_utilization_percentage
            ),

            "Requests per Instance per Hour": (
                requests_per_instance_per_hour
            ),

            "Previous Provisioned Instances": (
                previous_instances
            ),

            "Minimum Instances": minimum_instances,

            "Maximum Instances": maximum_instances,

            "Scaling Action": scaling_action,

            "Scaling Reason": scaling_reason,

            "Instances Added": instances_added,

            "Instances Removed": instances_removed,

            "Cooldown Active": False,

            "Cooldown Remaining Hours": 0,

            "Scaling Limit Reached": (
                current_instances == maximum_instances
                and (
                    scheduled_required_instances
                    > maximum_instances
                    or actual_required_instances
                    > maximum_instances
                )
            ),

            "Capacity Below Requirement": (
                current_instances
                < actual_required_instances
            )
        })

        record.update(metrics)

        records.append(record)

    # -----------------------------------------------------
    # Consolidate Results
    # -----------------------------------------------------

    results = pd.DataFrame(records)

    results["Cumulative Served Requests"] = (
        results["Served Requests"].cumsum()
    )

    results["Cumulative Unmet Requests"] = (
        results["Unmet Requests"].cumsum()
    )

    results["Cumulative Instance Hours"] = (
        results["Instance Hours"].cumsum()
    )

    results["Cumulative Scaling Events"] = (
        (
            results["Instances Added"]
            + results["Instances Removed"]
        ) > 0
    ).cumsum()

    # -----------------------------------------------------
    # Verify Simulation Integrity
    # -----------------------------------------------------

    if not (
        results["Hourly Requests"]
        == (
            results["Served Requests"]
            + results["Unmet Requests"]
        )
    ).all():

        raise RuntimeError(
            "Scheduled scaling request reconciliation failed."
        )

    if not results["Provisioned Instances"].between(
        minimum_instances,
        maximum_instances
    ).all():

        raise RuntimeError(
            "Scheduled scaling exceeded capacity limits."
        )

    expected_final_instances = (
        minimum_instances
        + results["Instances Added"].sum()
        - results["Instances Removed"].sum()
    )

    if (
        results["Provisioned Instances"].iloc[-1]
        != expected_final_instances
    ):

        raise RuntimeError(
            "Scheduled scaling instance reconciliation failed."
        )

    return results

# ---------------------------------------------------------
# Resolve EC2 Scaling Price
# ---------------------------------------------------------

def get_scaling_ec2_price(
    instance_type=None,
    operating_system=None,
    region=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    defaults = assumptions["default_workload"]

    if instance_type is None:

        instance_type = defaults["instance_type"]

    if operating_system is None:

        operating_system = defaults["operating_system"]

    if region is None:

        region = defaults["region"]

    for name, value in [
        ("Instance type", instance_type),
        ("Operating system", operating_system),
        ("Region", region)
    ]:

        if not isinstance(value, str) or not value.strip():

            raise ValueError(
                f"{name} must be a nonempty string."
            )

    if operating_system not in ["Linux", "Windows"]:

        raise ValueError(
            "Unsupported operating system."
        )

    if pricing_data is None:

        pricing_data = load_pricing_data()

    if not isinstance(pricing_data, pd.DataFrame):

        raise ValueError(
            "Pricing data must be a DataFrame."
        )

    pricing_assumptions = load_pricing_assumptions()

    rate_key = (
        "linux_hourly"
        if operating_system == "Linux"
        else "windows_hourly"
    )

    assumed_rates = pricing_assumptions[
        "ec2"
    ][rate_key]

    assumed_rate = assumed_rates.get(
        instance_type
    )

    floci_rate = None

    if not pricing_data.empty:

        floci_rate = find_floci_price(
            pricing=pricing_data,
            service="AmazonEC2",
            region=region,
            unit="Hrs",
            instance_type=instance_type,
            operating_system=operating_system
        )

    if floci_rate is None and assumed_rate is None:

        raise ValueError(
            f"No pricing available for "
            f"{instance_type} ({operating_system})."
        )

    resolved = resolve_price(
        floci_rate,
        assumed_rate
    )

    hourly_rate = validate_numeric(
        resolved["rate"],
        "EC2 hourly rate",
        minimum=0
    )

    warnings = []

    if floci_rate is None:

        warnings.append(
            "EC2 pricing uses an illustrative "
            "pricing assumption."
        )

        if region != assumptions["reference_region"]:

            warnings.append(
                "The illustrative EC2 price is based "
                "on the reference region and may not "
                "represent the selected region."
            )

    return {
        "instance_type": instance_type,
        "operating_system": operating_system,
        "region": region,
        "hourly_rate": hourly_rate,
        "pricing_source": resolved["source"],
        "warnings": warnings
    }


# ---------------------------------------------------------
# Calculate Load Balancer Costs
# ---------------------------------------------------------

def calculate_load_balancer_cost(
    simulation_hours,
    enabled=None,
    hourly_rate=None,
    lcu_hourly_rate=None,
    estimated_lcus_per_hour=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    settings = assumptions["load_balancer"]

    simulation_hours = validate_numeric(
        simulation_hours,
        "Simulation hours",
        minimum=1,
        integer=True
    )

    if enabled is None:

        enabled = settings["enabled"]

    if not isinstance(enabled, (bool, np.bool_)):

        raise ValueError(
            "Load balancer enabled must be Boolean."
        )

    if hourly_rate is None:

        hourly_rate = settings["hourly_rate_usd"]

    if lcu_hourly_rate is None:

        lcu_hourly_rate = settings[
            "lcu_hourly_rate_usd"
        ]

    if estimated_lcus_per_hour is None:

        estimated_lcus_per_hour = settings[
            "estimated_lcus_per_hour"
        ]

    hourly_rate = validate_numeric(
        hourly_rate,
        "Load balancer hourly rate",
        minimum=0
    )

    lcu_hourly_rate = validate_numeric(
        lcu_hourly_rate,
        "LCU hourly rate",
        minimum=0
    )

    estimated_lcus_per_hour = validate_numeric(
        estimated_lcus_per_hour,
        "Estimated LCUs per hour",
        minimum=0
    )

    active_hours = (
        simulation_hours
        if enabled
        else 0
    )

    total_lcu_hours = (
        active_hours
        * estimated_lcus_per_hour
    )

    base_cost = (
        active_hours
        * hourly_rate
    )

    lcu_cost = (
        total_lcu_hours
        * lcu_hourly_rate
    )

    return {
        "enabled": bool(enabled),
        "load_balancer_type": settings["type"],
        "active_hours": active_hours,
        "hourly_rate": hourly_rate,
        "lcu_hourly_rate": lcu_hourly_rate,
        "estimated_lcus_per_hour": (
            estimated_lcus_per_hour
        ),
        "total_lcu_hours": total_lcu_hours,
        "base_cost": base_cost,
        "lcu_cost": lcu_cost,
        "total_cost": base_cost + lcu_cost,
        "pricing_source": settings["pricing_source"]
    }


# ---------------------------------------------------------
# Validate Scaling Simulation Results
# ---------------------------------------------------------

def validate_scaling_results(results):

    results = validate_hourly_demand(results)

    required_columns = [
        "Scaling Strategy",
        "Provisioned Instances",
        "Instance Hours",
        "Served Requests",
        "Unmet Requests",
        "Instances Added",
        "Instances Removed"
    ]

    for column in required_columns:

        if column not in results.columns:

            raise ValueError(
                f"Missing scaling result column: {column}"
            )

    strategies = results[
        "Scaling Strategy"
    ].unique()

    if len(strategies) != 1:

        raise ValueError(
            "Scaling results must contain exactly "
            "one scaling strategy."
        )

    if strategies[0] not in SUPPORTED_STRATEGIES:

        raise ValueError(
            "Unsupported scaling strategy."
        )

    for column in [
        "Provisioned Instances",
        "Instance Hours",
        "Served Requests",
        "Unmet Requests",
        "Instances Added",
        "Instances Removed"
    ]:

        minimum = (
            1
            if column in [
                "Provisioned Instances",
                "Instance Hours"
            ]
            else 0
        )

        for value in results[column]:

            validate_numeric(
                value,
                column,
                minimum=minimum,
                integer=True
            )

    if not (
        results["Provisioned Instances"]
        == results["Instance Hours"]
    ).all():

        raise ValueError(
            "Instance hours must match provisioned "
            "instances for each hourly interval."
        )

    if not (
        results["Hourly Requests"]
        == (
            results["Served Requests"]
            + results["Unmet Requests"]
        )
    ).all():

        raise ValueError(
            "Scaling request totals do not reconcile."
        )

    return results


# ---------------------------------------------------------
# Calculate Hourly Scaling Costs
# ---------------------------------------------------------

def calculate_scaling_costs(
    scaling_results,
    instance_type=None,
    operating_system=None,
    region=None,
    load_balancer_enabled=None,
    load_balancer_hourly_rate=None,
    lcu_hourly_rate=None,
    estimated_lcus_per_hour=None,
    monitoring_monthly_cost=None,
    autoscaling_monthly_cost=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_scaling_assumptions()

    else:

        validate_scaling_assumptions(assumptions)

    results = validate_scaling_results(
        scaling_results
    )

    strategy = results[
        "Scaling Strategy"
    ].iloc[0]

    simulation_hours = len(results)

    hours_per_month = assumptions[
        "hours_per_month"
    ]

    additional_costs = assumptions[
        "additional_costs"
    ]

    # -----------------------------------------------------
    # Resolve EC2 Pricing
    # -----------------------------------------------------

    ec2_price = get_scaling_ec2_price(
        instance_type=instance_type,
        operating_system=operating_system,
        region=region,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Resolve Load Balancer Pricing
    # -----------------------------------------------------

    load_balancer = calculate_load_balancer_cost(
        simulation_hours=simulation_hours,
        enabled=load_balancer_enabled,
        hourly_rate=load_balancer_hourly_rate,
        lcu_hourly_rate=lcu_hourly_rate,
        estimated_lcus_per_hour=(
            estimated_lcus_per_hour
        ),
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Resolve Additional Costs
    # -----------------------------------------------------

    if monitoring_monthly_cost is None:

        monitoring_monthly_cost = additional_costs[
            "monitoring_monthly_cost_usd"
        ]

    if autoscaling_monthly_cost is None:

        autoscaling_monthly_cost = additional_costs[
            "autoscaling_service_monthly_cost_usd"
        ]

    monitoring_monthly_cost = validate_numeric(
        monitoring_monthly_cost,
        "Monthly monitoring cost",
        minimum=0
    )

    autoscaling_monthly_cost = validate_numeric(
        autoscaling_monthly_cost,
        "Monthly auto scaling cost",
        minimum=0
    )

    monitoring_hourly_cost = (
        monitoring_monthly_cost
        / hours_per_month
    )

    autoscaling_hourly_cost = (
        autoscaling_monthly_cost
        / hours_per_month
        if strategy != "Fixed Capacity"
        else 0
    )

    # -----------------------------------------------------
    # Calculate Hourly Cost Components
    # -----------------------------------------------------

    results["Instance Type"] = (
        ec2_price["instance_type"]
    )

    results["Operating System"] = (
        ec2_price["operating_system"]
    )

    results["Region"] = (
        ec2_price["region"]
    )

    results["EC2 Hourly Rate (USD)"] = (
        ec2_price["hourly_rate"]
    )

    results["EC2 Pricing Source"] = (
        ec2_price["pricing_source"]
    )

    results["EC2 Cost (USD)"] = (
        results["Instance Hours"]
        * ec2_price["hourly_rate"]
    )

    results["Load Balancer Enabled"] = (
        load_balancer["enabled"]
    )

    results["Load Balancer Base Cost (USD)"] = (
        load_balancer["hourly_rate"]
        if load_balancer["enabled"]
        else 0.0
    )

    results["Estimated LCU Hours"] = (
        load_balancer["estimated_lcus_per_hour"]
        if load_balancer["enabled"]
        else 0.0
    )

    results["Load Balancer LCU Cost (USD)"] = (
        results["Estimated LCU Hours"]
        * load_balancer["lcu_hourly_rate"]
    )

    results["Load Balancer Cost (USD)"] = (
        results["Load Balancer Base Cost (USD)"]
        + results["Load Balancer LCU Cost (USD)"]
    )

    results["Load Balancer Pricing Source"] = (
        load_balancer["pricing_source"]
        if load_balancer["enabled"]
        else "Not applicable"
    )

    results["Monitoring Cost (USD)"] = (
        monitoring_hourly_cost
    )

    results["Auto Scaling Cost (USD)"] = (
        autoscaling_hourly_cost
    )

    results["Additional Cost Pricing Source"] = (
        "Illustrative Pricing Assumption"
    )

    # -----------------------------------------------------
    # Calculate Total Costs
    # -----------------------------------------------------

    results["Total Cost (USD)"] = (
        results["EC2 Cost (USD)"]
        + results["Load Balancer Cost (USD)"]
        + results["Monitoring Cost (USD)"]
        + results["Auto Scaling Cost (USD)"]
    )

    results["Cumulative Cost (USD)"] = (
        results["Total Cost (USD)"].cumsum()
    )

    results["Cost per 1000 Served Requests (USD)"] = (
        results["Total Cost (USD)"]
        .div(
            results["Served Requests"].replace(
                0,
                np.nan
            )
        )
        * 1000
    )

    # -----------------------------------------------------
    # Verify Financial Reconciliation
    # -----------------------------------------------------

    expected_ec2_cost = (
        results["Instance Hours"].sum()
        * ec2_price["hourly_rate"]
    )

    if not math.isclose(
        results["EC2 Cost (USD)"].sum(),
        expected_ec2_cost,
        rel_tol=1e-9,
        abs_tol=1e-9
    ):

        raise RuntimeError(
            "EC2 cost reconciliation failed."
        )

    if not math.isclose(
        results["Load Balancer Cost (USD)"].sum(),
        load_balancer["total_cost"],
        rel_tol=1e-9,
        abs_tol=1e-9
    ):

        raise RuntimeError(
            "Load balancer cost reconciliation failed."
        )

    expected_total = (
        expected_ec2_cost
        + load_balancer["total_cost"]
        + monitoring_hourly_cost * simulation_hours
        + autoscaling_hourly_cost * simulation_hours
    )

    if not math.isclose(
        results["Total Cost (USD)"].sum(),
        expected_total,
        rel_tol=1e-9,
        abs_tol=1e-9
    ):

        raise RuntimeError(
            "Total scaling cost reconciliation failed."
        )

    # -----------------------------------------------------
    # Preserve Pricing Metadata
    # -----------------------------------------------------

    warnings = list(
        ec2_price["warnings"]
    )

    if load_balancer["enabled"]:

        warnings.append(
            "Load balancer charges use illustrative "
            "rates and constant estimated LCU consumption."
        )

    warnings.append(
        "Monitoring and additional auto scaling "
        "costs use illustrative assumptions."
    )

    warnings.append(
        "The estimate excludes EBS, data transfer, "
        "taxes and other infrastructure charges."
    )

    results.attrs["pricing_metadata"] = {
        "ec2": ec2_price,
        "load_balancer": load_balancer,
        "monitoring_monthly_cost": (
            monitoring_monthly_cost
        ),
        "autoscaling_monthly_cost": (
            autoscaling_monthly_cost
            if strategy != "Fixed Capacity"
            else 0.0
        ),
        "hours_per_month": hours_per_month,
        "currency": assumptions["currency"],
        "warnings": warnings
    }

    return results

# ---------------------------------------------------------
# Generate Scaling Strategy Summary
# ---------------------------------------------------------

def summarize_scaling_results(
    scaling_results,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_scaling_assumptions()
    else:
        validate_scaling_assumptions(assumptions)

    results = validate_scaling_results(
        scaling_results
    )

    required_columns = [
        "EC2 Cost (USD)",
        "Load Balancer Base Cost (USD)",
        "Load Balancer LCU Cost (USD)",
        "Load Balancer Cost (USD)",
        "Monitoring Cost (USD)",
        "Auto Scaling Cost (USD)",
        "Total Cost (USD)",
        "Maximum Hourly Capacity",
        "Unused Capacity",
        "Required Instances",
        "Estimated Utilization (%)",
        "Demand Pressure (%)",
        "Target Utilization Exceeded",
        "Scaling Limit Reached",
        "Capacity Below Requirement",
        "Overloaded",
        "Scaling Action"
    ]

    for column in required_columns:

        if column not in results.columns:

            raise ValueError(
                f"Missing summary column: {column}"
            )

    metadata = scaling_results.attrs.get(
        "pricing_metadata"
    )

    if metadata is None:

        raise ValueError(
            "Scaling results must include pricing metadata. "
            "Run calculate_scaling_costs first."
        )

    # -----------------------------------------------------
    # Simulation Duration
    # -----------------------------------------------------

    strategy = results[
        "Scaling Strategy"
    ].iloc[0]

    simulation_hours = len(results)

    simulation_days = (
        simulation_hours
        / assumptions["hours_per_day"]
    )

    hours_per_month = metadata[
        "hours_per_month"
    ]

    months_per_year = assumptions[
        "months_per_year"
    ]

    monthly_projection_factor = (
        hours_per_month / simulation_hours
    )

    # -----------------------------------------------------
    # Workload Performance
    # -----------------------------------------------------

    total_requests = int(
        results["Hourly Requests"].sum()
    )

    served_requests = int(
        results["Served Requests"].sum()
    )

    unmet_requests = int(
        results["Unmet Requests"].sum()
    )

    request_success_percentage = (
        served_requests / total_requests * 100
        if total_requests > 0
        else 100.0
    )

    total_capacity = int(
        results["Maximum Hourly Capacity"].sum()
    )

    unused_capacity = int(
        results["Unused Capacity"].sum()
    )

    capacity_efficiency = (
        served_requests / total_capacity * 100
        if total_capacity > 0
        else 0.0
    )

    # -----------------------------------------------------
    # Infrastructure Consumption
    # -----------------------------------------------------

    total_instance_hours = int(
        results["Instance Hours"].sum()
    )

    scale_out_events = int(
        (
            results["Scaling Action"] == "Scale Out"
        ).sum()
    )

    scale_in_events = int(
        (
            results["Scaling Action"] == "Scale In"
        ).sum()
    )

    # -----------------------------------------------------
    # Financial Summary
    # -----------------------------------------------------

    ec2_cost = float(
        results["EC2 Cost (USD)"].sum()
    )

    load_balancer_base_cost = float(
        results["Load Balancer Base Cost (USD)"].sum()
    )

    load_balancer_lcu_cost = float(
        results["Load Balancer LCU Cost (USD)"].sum()
    )

    load_balancer_cost = float(
        results["Load Balancer Cost (USD)"].sum()
    )

    monitoring_cost = float(
        results["Monitoring Cost (USD)"].sum()
    )

    autoscaling_cost = float(
        results["Auto Scaling Cost (USD)"].sum()
    )

    total_cost = float(
        results["Total Cost (USD)"].sum()
    )

    monthly_cost = (
        total_cost * monthly_projection_factor
    )

    annual_cost = (
        monthly_cost * months_per_year
    )

    cost_per_1000_served_requests = (
        total_cost / served_requests * 1000
        if served_requests > 0
        else None
    )

    # -----------------------------------------------------
    # Cost Component Breakdown
    # -----------------------------------------------------

    components = [
        ("EC2 Compute", ec2_cost),
        ("Load Balancer Base", load_balancer_base_cost),
        ("Load Balancer LCU", load_balancer_lcu_cost),
        ("Monitoring", monitoring_cost),
        ("Auto Scaling", autoscaling_cost)
    ]

    breakdown_records = []

    for component, cost in components:

        breakdown_records.append({

            "Cost Component": component,

            "Simulation Cost (USD)": cost,

            "Monthly Cost (USD)": (
                cost * monthly_projection_factor
            ),

            "Annual Cost (USD)": (
                cost
                * monthly_projection_factor
                * months_per_year
            ),

            "Cost Share (%)": (
                cost / total_cost * 100
                if total_cost > 0
                else 0.0
            )
        })

    cost_breakdown = pd.DataFrame(
        breakdown_records
    )

    # -----------------------------------------------------
    # Forecast Summary
    # -----------------------------------------------------

    forecast_source = "Not applicable"

    total_absolute_forecast_error = None

    weighted_absolute_percentage_error = None

    if "Forecast Hourly Requests" in results.columns:

        forecast_source = results[
            "Forecast Source"
        ].iloc[0]

        total_absolute_forecast_error = int(
            results["Absolute Forecast Error"].sum()
        )

        if total_requests > 0:

            weighted_absolute_percentage_error = (
                total_absolute_forecast_error
                / total_requests
                * 100
            )

    # -----------------------------------------------------
    # Verify Financial Integrity
    # -----------------------------------------------------

    if not math.isclose(
        cost_breakdown["Simulation Cost (USD)"].sum(),
        total_cost,
        rel_tol=1e-9,
        abs_tol=1e-9
    ):

        raise RuntimeError(
            "Scaling summary cost reconciliation failed."
        )

    # -----------------------------------------------------
    # Return Consolidated Summary
    # -----------------------------------------------------

    return {

        "strategy": strategy,

        "scenario": results["Scenario"].iloc[0],

        "hourly_profile": results[
            "Hourly Profile"
        ].iloc[0],

        "simulation_hours": simulation_hours,

        "simulation_days": simulation_days,

        "total_requests": total_requests,

        "served_requests": served_requests,

        "unmet_requests": unmet_requests,

        "request_success_percentage": (
            request_success_percentage
        ),

        "minimum_instances": int(
            results["Provisioned Instances"].min()
        ),

        "maximum_instances": int(
            results["Provisioned Instances"].max()
        ),

        "average_instances": float(
            results["Provisioned Instances"].mean()
        ),

        "peak_required_instances": int(
            results["Required Instances"].max()
        ),

        "total_instance_hours": total_instance_hours,

        "monthly_instance_hours": (
            total_instance_hours
            * monthly_projection_factor
        ),

        "total_capacity": total_capacity,

        "unused_capacity": unused_capacity,

        "capacity_efficiency_percentage": (
            capacity_efficiency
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

        "target_exceeded_hours": int(
            results["Target Utilization Exceeded"].sum()
        ),

        "capacity_shortfall_hours": int(
            results["Capacity Below Requirement"].sum()
        ),

        "overloaded_hours": int(
            results["Overloaded"].sum()
        ),

        "scaling_limit_hours": int(
            results["Scaling Limit Reached"].sum()
        ),

        "scale_out_events": scale_out_events,

        "scale_in_events": scale_in_events,

        "total_scaling_events": (
            scale_out_events + scale_in_events
        ),

        "instances_added": int(
            results["Instances Added"].sum()
        ),

        "instances_removed": int(
            results["Instances Removed"].sum()
        ),

        "ec2_cost": ec2_cost,

        "load_balancer_cost": load_balancer_cost,

        "monitoring_cost": monitoring_cost,

        "autoscaling_cost": autoscaling_cost,

        "total_cost": total_cost,

        "average_hourly_cost": (
            total_cost / simulation_hours
        ),

        "average_daily_cost": (
            total_cost / simulation_days
        ),

        "monthly_cost": monthly_cost,

        "annual_cost": annual_cost,

        "cost_per_1000_served_requests": (
            cost_per_1000_served_requests
        ),

        "forecast_source": forecast_source,

        "total_absolute_forecast_error": (
            total_absolute_forecast_error
        ),

        "weighted_absolute_percentage_error": (
            weighted_absolute_percentage_error
        ),

        "instance_type": metadata["ec2"][
            "instance_type"
        ],

        "operating_system": metadata["ec2"][
            "operating_system"
        ],

        "region": metadata["ec2"]["region"],

        "ec2_hourly_rate": metadata["ec2"][
            "hourly_rate"
        ],

        "ec2_pricing_source": metadata["ec2"][
            "pricing_source"
        ],

        "currency": metadata["currency"],

        "cost_breakdown": cost_breakdown,

        "pricing_metadata": metadata,

        "warnings": list(metadata["warnings"])
    }


# ---------------------------------------------------------
# Evaluate Scaling Strategy Performance
# ---------------------------------------------------------

def evaluate_scaling_performance(
    summary,
    require_target_utilization=True,
    minimum_request_success_percentage=None,
    maximum_unmet_requests=None,
    maximum_peak_utilization_percentage=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_scaling_assumptions()
    else:
        validate_scaling_assumptions(assumptions)

    policies = assumptions["scaling_policies"]

    constraints = assumptions[
        "optimization_constraints"
    ]

    if not isinstance(
        require_target_utilization,
        (bool, np.bool_)
    ):

        raise ValueError(
            "Require target utilization must be Boolean."
        )

    if minimum_request_success_percentage is None:

        minimum_request_success_percentage = policies[
            "minimum_request_success_percentage"
        ]

    if maximum_unmet_requests is None:

        maximum_unmet_requests = constraints[
            "maximum_unmet_requests"
        ]

    if maximum_peak_utilization_percentage is None:

        maximum_peak_utilization_percentage = constraints[
            "maximum_peak_utilization_percentage"
        ]

    minimum_request_success_percentage = validate_numeric(
        minimum_request_success_percentage,
        "Minimum request success percentage",
        minimum=0,
        maximum=100
    )

    maximum_unmet_requests = validate_numeric(
        maximum_unmet_requests,
        "Maximum unmet requests",
        minimum=0,
        integer=True
    )

    maximum_peak_utilization_percentage = validate_numeric(
        maximum_peak_utilization_percentage,
        "Maximum peak utilization",
        minimum=1,
        maximum=100
    )

    failures = []

    warnings = []

    if summary["total_requests"] == 0:

        failures.append(
            "Zero-demand simulation cannot establish "
            "workload performance."
        )

    if (
        summary["request_success_percentage"]
        < minimum_request_success_percentage
    ):

        failures.append(
            "Request success is below the required threshold."
        )

    if (
        summary["unmet_requests"]
        > maximum_unmet_requests
    ):

        failures.append(
            "Unmet requests exceed the permitted limit."
        )

    if (
        summary["peak_utilization"]
        > maximum_peak_utilization_percentage
    ):

        failures.append(
            "Peak utilization exceeds the permitted limit."
        )

    if summary["target_exceeded_hours"] > 0:

        message = (
            f"Target utilization exceeded during "
            f"{summary['target_exceeded_hours']} hours."
        )

        if require_target_utilization:

            failures.append(message)

        else:

            warnings.append(message)

    if summary["scaling_limit_hours"] > 0:

        warnings.append(
            "Maximum scaling capacity constrained "
            "the required infrastructure."
        )

    if summary["overloaded_hours"] > 0:

        warnings.append(
            "Infrastructure experienced overloaded "
            "hourly intervals."
        )

    if summary["strategy"] == "Scheduled Scaling":

        if summary["forecast_source"] == (
            "Perfect-forecast theoretical benchmark"
        ):

            warnings.append(
                "Scheduled scaling assumes perfect "
                "forecast knowledge and requires "
                "real-world forecast validation."
            )

    if constraints["require_performance_validation"]:

        warnings.append(
            "Production load testing and availability "
            "validation are required before implementation."
        )

    return {

        "performance_eligible": (
            len(failures) == 0
        ),

        "performance_status": (
            "Pass"
            if not failures
            else "Fail"
        ),

        "failure_reasons": failures,

        "warnings": warnings,

        "require_target_utilization": (
            require_target_utilization
        ),

        "minimum_request_success_percentage": (
            minimum_request_success_percentage
        ),

        "maximum_unmet_requests": (
            maximum_unmet_requests
        ),

        "maximum_peak_utilization_percentage": (
            maximum_peak_utilization_percentage
        )
    }


# ---------------------------------------------------------
# Compare Scaling Strategy Summaries
# ---------------------------------------------------------

def compare_scaling_strategies(
    summaries,
    require_target_utilization=True,
    minimum_savings_percentage=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_scaling_assumptions()
    else:
        validate_scaling_assumptions(assumptions)

    constraints = assumptions[
        "optimization_constraints"
    ]

    if minimum_savings_percentage is None:

        minimum_savings_percentage = constraints[
            "minimum_savings_percentage"
        ]

    minimum_savings_percentage = validate_numeric(
        minimum_savings_percentage,
        "Minimum savings percentage",
        minimum=0,
        maximum=100
    )

    if not isinstance(summaries, dict):

        raise ValueError(
            "Scaling summaries must be a dictionary."
        )

    if set(summaries) != set(SUPPORTED_STRATEGIES):

        raise ValueError(
            "Comparison requires all three "
            "supported scaling strategies."
        )

    baseline = summaries["Fixed Capacity"]

    # -----------------------------------------------------
    # Verify Comparable Workloads
    # -----------------------------------------------------

    comparison_fields = [
        "scenario",
        "hourly_profile",
        "simulation_hours",
        "total_requests",
        "instance_type",
        "operating_system",
        "region",
        "ec2_hourly_rate",
        "currency"
    ]

    for strategy, summary in summaries.items():

        if summary["strategy"] != strategy:

            raise ValueError(
                "Summary strategy does not match its key."
            )

        for field in comparison_fields:

            if summary[field] != baseline[field]:

                raise ValueError(
                    f"Inconsistent comparison field: {field}"
                )

        for field in [
            "load_balancer_cost",
            "monitoring_cost"
        ]:

            if not math.isclose(
                summary[field],
                baseline[field],
                rel_tol=1e-9,
                abs_tol=1e-9
            ):

                raise ValueError(
                    f"Inconsistent shared cost: {field}"
                )

    baseline_monthly_cost = baseline[
        "monthly_cost"
    ]

    baseline_instance_hours = baseline[
        "total_instance_hours"
    ]

    comparison_records = []

    performance_results = {}

    # -----------------------------------------------------
    # Evaluate Each Strategy
    # -----------------------------------------------------

    for strategy in SUPPORTED_STRATEGIES:

        summary = summaries[strategy]

        performance = evaluate_scaling_performance(
            summary,
            require_target_utilization=(
                require_target_utilization
            ),
            assumptions=assumptions
        )

        performance_results[strategy] = performance

        monthly_savings = (
            baseline_monthly_cost
            - summary["monthly_cost"]
        )

        annual_savings = (
            baseline["annual_cost"]
            - summary["annual_cost"]
        )

        savings_percentage = (
            monthly_savings
            / baseline_monthly_cost
            * 100
            if baseline_monthly_cost > 0
            else 0.0
        )

        instance_hour_reduction = (
            baseline_instance_hours
            - summary["total_instance_hours"]
        )

        instance_hour_reduction_percentage = (
            instance_hour_reduction
            / baseline_instance_hours
            * 100
            if baseline_instance_hours > 0
            else 0.0
        )

        optimization_eligible = (
            strategy != "Fixed Capacity"
            and performance["performance_eligible"]
            and monthly_savings > 0
            and savings_percentage
            >= minimum_savings_percentage
        )

        if strategy == "Fixed Capacity":

            status = "Baseline"

        elif not performance["performance_eligible"]:

            status = "Performance Constraints Failed"

        elif monthly_savings <= 0:

            status = "No Cost Savings"

        elif savings_percentage < minimum_savings_percentage:

            status = "Below Savings Threshold"

        else:

            status = "Eligible"

        comparison_records.append({

            "Scaling Strategy": strategy,

            "Simulation Cost (USD)": (
                summary["total_cost"]
            ),

            "Monthly Cost (USD)": (
                summary["monthly_cost"]
            ),

            "Annual Cost (USD)": (
                summary["annual_cost"]
            ),

            "Monthly Savings (USD)": monthly_savings,

            "Annual Savings (USD)": annual_savings,

            "Savings (%)": savings_percentage,

            "Instance Hours": (
                summary["total_instance_hours"]
            ),

            "Instance Hour Reduction (%)": (
                instance_hour_reduction_percentage
            ),

            "Average Instances": (
                summary["average_instances"]
            ),

            "Peak Instances": (
                summary["maximum_instances"]
            ),

            "Average Utilization (%)": (
                summary["average_utilization"]
            ),

            "Peak Utilization (%)": (
                summary["peak_utilization"]
            ),

            "Capacity Efficiency (%)": (
                summary["capacity_efficiency_percentage"]
            ),

            "Served Requests": (
                summary["served_requests"]
            ),

            "Unmet Requests": (
                summary["unmet_requests"]
            ),

            "Request Success (%)": (
                summary["request_success_percentage"]
            ),

            "Target Exceeded Hours": (
                summary["target_exceeded_hours"]
            ),

            "Overloaded Hours": (
                summary["overloaded_hours"]
            ),

            "Scaling Limit Hours": (
                summary["scaling_limit_hours"]
            ),

            "Scaling Events": (
                summary["total_scaling_events"]
            ),

            "Cost per 1000 Served Requests (USD)": (
                summary["cost_per_1000_served_requests"]
            ),

            "Forecast Source": (
                summary["forecast_source"]
            ),

            "Performance Status": (
                performance["performance_status"]
            ),

            "Performance Eligible": (
                performance["performance_eligible"]
            ),

            "Optimization Eligible": (
                optimization_eligible
            ),

            "Recommendation Status": status,

            "Performance Considerations": "; ".join(
                performance["failure_reasons"]
                + performance["warnings"]
            )
        })

    comparison = pd.DataFrame(
        comparison_records
    )

    # -----------------------------------------------------
    # Identify Cheapest Strategy
    # -----------------------------------------------------

    cheapest = comparison.sort_values(
        [
            "Monthly Cost (USD)",
            "Scaling Strategy"
        ]
    ).iloc[0]

    # -----------------------------------------------------
    # Identify Best Eligible Optimization
    # -----------------------------------------------------

    eligible = comparison[
        comparison["Optimization Eligible"]
    ].sort_values(
        [
            "Monthly Cost (USD)",
            "Scaling Strategy"
        ]
    )

    recommended_strategy = None

    recommended_monthly_cost = None

    recommended_monthly_savings = 0.0

    recommended_annual_savings = 0.0

    recommended_savings_percentage = 0.0

    if not eligible.empty:

        selected = eligible.iloc[0]

        recommended_strategy = selected[
            "Scaling Strategy"
        ]

        recommended_monthly_cost = float(
            selected["Monthly Cost (USD)"]
        )

        recommended_monthly_savings = float(
            selected["Monthly Savings (USD)"]
        )

        recommended_annual_savings = float(
            selected["Annual Savings (USD)"]
        )

        recommended_savings_percentage = float(
            selected["Savings (%)"]
        )

        comparison.loc[
            comparison["Scaling Strategy"]
            == recommended_strategy,
            "Recommendation Status"
        ] = "Recommended"

        comparison.loc[
            comparison["Optimization Eligible"]
            & (
                comparison["Scaling Strategy"]
                != recommended_strategy
            ),
            "Recommendation Status"
        ] = "Eligible Alternative"

    elif performance_results[
        "Fixed Capacity"
    ]["performance_eligible"]:

        recommended_strategy = "Fixed Capacity"

        recommended_monthly_cost = (
            baseline_monthly_cost
        )

        comparison.loc[
            comparison["Scaling Strategy"]
            == "Fixed Capacity",
            "Recommendation Status"
        ] = "Retain Baseline"

    # -----------------------------------------------------
    # Return Comparison
    # -----------------------------------------------------

    return {

        "comparison": comparison,

        "performance_results": performance_results,

        "baseline_strategy": "Fixed Capacity",

        "baseline_monthly_cost": (
            baseline_monthly_cost
        ),

        "baseline_annual_cost": (
            baseline["annual_cost"]
        ),

        "cheapest_strategy": cheapest[
            "Scaling Strategy"
        ],

        "cheapest_monthly_cost": float(
            cheapest["Monthly Cost (USD)"]
        ),

        "recommended_strategy": (
            recommended_strategy
        ),

        "recommended_monthly_cost": (
            recommended_monthly_cost
        ),

        "recommended_monthly_savings": (
            recommended_monthly_savings
        ),

        "recommended_annual_savings": (
            recommended_annual_savings
        ),

        "recommended_savings_percentage": (
            recommended_savings_percentage
        ),

        "minimum_savings_percentage": (
            minimum_savings_percentage
        ),

        "require_target_utilization": (
            require_target_utilization
        ),

        "eligible_optimization_count": len(
            eligible
        ),

        "recommendation_requires_validation": (
            constraints["require_performance_validation"]
        ),

        "currency": baseline["currency"]
    }

# ---------------------------------------------------------
# Supported Forecast Modes
# ---------------------------------------------------------

SUPPORTED_FORECAST_MODES = [
    "Perfect Forecast",
    "Underestimated Demand",
    "Overestimated Demand",
    "Normal Demand Forecast"
]


# ---------------------------------------------------------
# Generate Scheduled Scaling Forecast
# ---------------------------------------------------------

def generate_scaling_forecast(
    hourly_demand,
    forecast_mode="Perfect Forecast",
    forecast_error_percentage=25,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_scaling_assumptions()
    else:
        validate_scaling_assumptions(assumptions)

    demand = validate_hourly_demand(
        hourly_demand
    )

    if forecast_mode not in SUPPORTED_FORECAST_MODES:

        raise ValueError(
            f"Unsupported forecast mode: {forecast_mode}"
        )

    forecast_error_percentage = validate_numeric(
        forecast_error_percentage,
        "Forecast error percentage",
        minimum=0,
        maximum=100
    )

    # None instructs the scheduled scaling simulator
    # to use its theoretical perfect-forecast benchmark.

    if forecast_mode == "Perfect Forecast":

        return None

    forecast = demand.copy()

    if forecast_mode == "Underestimated Demand":

        multiplier = (
            1 - forecast_error_percentage / 100
        )

        forecast["Hourly Requests"] = np.floor(
            demand["Hourly Requests"] * multiplier
        ).astype("int64")

    elif forecast_mode == "Overestimated Demand":

        multiplier = (
            1 + forecast_error_percentage / 100
        )

        forecast["Hourly Requests"] = np.ceil(
            demand["Hourly Requests"] * multiplier
        ).astype("int64")

    elif forecast_mode == "Normal Demand Forecast":

        if "Baseline Daily Requests" in demand.columns:

            baseline_daily_requests = int(
                demand["Baseline Daily Requests"].iloc[0]
            )

        else:

            baseline_daily_requests = int(
                demand.groupby("Day")[
                    "Hourly Requests"
                ].sum().iloc[0]
            )

        forecast = generate_hourly_workload(
            scenario_name="Normal Demand",
            daily_requests=baseline_daily_requests,
            simulation_days=int(
                demand["Day"].nunique()
            ),
            profile_name=demand[
                "Hourly Profile"
            ].iloc[0],
            assumptions=assumptions
        )

    # Recalculate derived workload fields so that
    # forecast data remains internally consistent.

    forecast["Daily Requests"] = (
        forecast.groupby("Day")[
            "Hourly Requests"
        ].transform("sum")
    )

    forecast["Average Requests per Second"] = (
        forecast["Hourly Requests"] / 3600
    )

    forecast["Cumulative Requests"] = (
        forecast["Hourly Requests"].cumsum()
    )

    forecast["Demand Source"] = (
        f"Synthetic Forecast: {forecast_mode}"
    )

    return forecast


# ---------------------------------------------------------
# Generate Daily Scaling Summary
# ---------------------------------------------------------

def generate_daily_scaling_summary(
    scaling_results
):

    results = validate_scaling_results(
        scaling_results
    )

    required_columns = [
        "Estimated Utilization (%)",
        "Demand Pressure (%)",
        "Total Cost (USD)",
        "EC2 Cost (USD)",
        "Load Balancer Cost (USD)",
        "Monitoring Cost (USD)",
        "Auto Scaling Cost (USD)",
        "Target Utilization Exceeded",
        "Overloaded"
    ]

    for column in required_columns:

        if column not in results.columns:

            raise ValueError(
                f"Missing daily summary column: {column}"
            )

    daily = results.groupby(
        ["Scaling Strategy", "Day"],
        as_index=False
    ).agg(

        **{
            "Daily Requests": (
                "Hourly Requests",
                "sum"
            ),

            "Served Requests": (
                "Served Requests",
                "sum"
            ),

            "Unmet Requests": (
                "Unmet Requests",
                "sum"
            ),

            "Minimum Instances": (
                "Provisioned Instances",
                "min"
            ),

            "Maximum Instances": (
                "Provisioned Instances",
                "max"
            ),

            "Average Instances": (
                "Provisioned Instances",
                "mean"
            ),

            "Instance Hours": (
                "Instance Hours",
                "sum"
            ),

            "Average Utilization (%)": (
                "Estimated Utilization (%)",
                "mean"
            ),

            "Peak Utilization (%)": (
                "Estimated Utilization (%)",
                "max"
            ),

            "Peak Demand Pressure (%)": (
                "Demand Pressure (%)",
                "max"
            ),

            "Target Exceeded Hours": (
                "Target Utilization Exceeded",
                "sum"
            ),

            "Overloaded Hours": (
                "Overloaded",
                "sum"
            ),

            "Instances Added": (
                "Instances Added",
                "sum"
            ),

            "Instances Removed": (
                "Instances Removed",
                "sum"
            ),

            "EC2 Cost (USD)": (
                "EC2 Cost (USD)",
                "sum"
            ),

            "Load Balancer Cost (USD)": (
                "Load Balancer Cost (USD)",
                "sum"
            ),

            "Monitoring Cost (USD)": (
                "Monitoring Cost (USD)",
                "sum"
            ),

            "Auto Scaling Cost (USD)": (
                "Auto Scaling Cost (USD)",
                "sum"
            ),

            "Daily Cost (USD)": (
                "Total Cost (USD)",
                "sum"
            )
        }
    )

    daily["Request Success (%)"] = np.where(

        daily["Daily Requests"] > 0,

        daily["Served Requests"]
        .div(
            daily["Daily Requests"].replace(
                0,
                np.nan
            )
        ) * 100,

        100.0
    )

    daily["Cumulative Cost (USD)"] = (
        daily["Daily Cost (USD)"].cumsum()
    )

    daily["Cumulative Unmet Requests"] = (
        daily["Unmet Requests"].cumsum()
    )

    return daily


# ---------------------------------------------------------
# Generate Consolidated Scaling Analysis Report
# ---------------------------------------------------------

def generate_scaling_report(
    scenario_name="Normal Demand",
    daily_requests=None,
    simulation_days=None,
    profile_name="Business Hours",
    requests_per_instance_per_hour=None,
    target_utilization_percentage=None,
    minimum_instances=None,
    maximum_instances=None,
    fixed_instances=None,
    initial_instances=None,
    scale_out_threshold_percentage=None,
    scale_in_threshold_percentage=None,
    scale_out_increment=None,
    scale_in_increment=None,
    cooldown_hours=None,
    capacity_buffer_percentage=None,
    forecast_mode="Perfect Forecast",
    forecast_error_percentage=25,
    instance_type=None,
    operating_system=None,
    region=None,
    load_balancer_enabled=None,
    load_balancer_hourly_rate=None,
    lcu_hourly_rate=None,
    estimated_lcus_per_hour=None,
    monitoring_monthly_cost=None,
    autoscaling_monthly_cost=None,
    require_target_utilization=True,
    minimum_savings_percentage=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_scaling_assumptions()
    else:
        validate_scaling_assumptions(assumptions)

    # -----------------------------------------------------
    # Generate Shared Workload
    # -----------------------------------------------------

    demand = generate_hourly_workload(
        scenario_name=scenario_name,
        daily_requests=daily_requests,
        simulation_days=simulation_days,
        profile_name=profile_name,
        assumptions=assumptions
    )

    workload_summary = summarize_hourly_workload(
        demand
    )

    # Preserve the original baseline demand for
    # normal-demand forecast generation.

    baseline_daily_requests = (
        daily_requests
        if daily_requests is not None
        else assumptions["default_workload"][
            "daily_requests"
        ]
    )

    demand["Baseline Daily Requests"] = (
        baseline_daily_requests
    )

    forecast = generate_scaling_forecast(
        hourly_demand=demand,
        forecast_mode=forecast_mode,
        forecast_error_percentage=(
            forecast_error_percentage
        ),
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Shared Simulation Parameters
    # -----------------------------------------------------

    shared_parameters = {

        "requests_per_instance_per_hour": (
            requests_per_instance_per_hour
        ),

        "target_utilization_percentage": (
            target_utilization_percentage
        ),

        "minimum_instances": minimum_instances,

        "assumptions": assumptions
    }

    # -----------------------------------------------------
    # Simulate All Three Scaling Strategies
    # -----------------------------------------------------

    fixed = simulate_fixed_capacity(
        hourly_demand=demand,
        fixed_instances=fixed_instances,
        **shared_parameters
    )

    reactive = simulate_reactive_scaling(
        hourly_demand=demand,
        initial_instances=initial_instances,
        maximum_instances=maximum_instances,
        scale_out_threshold_percentage=(
            scale_out_threshold_percentage
        ),
        scale_in_threshold_percentage=(
            scale_in_threshold_percentage
        ),
        scale_out_increment=scale_out_increment,
        scale_in_increment=scale_in_increment,
        cooldown_hours=cooldown_hours,
        **shared_parameters
    )

    scheduled = simulate_scheduled_scaling(
        hourly_demand=demand,
        forecast_demand=forecast,
        maximum_instances=maximum_instances,
        capacity_buffer_percentage=(
            capacity_buffer_percentage
        ),
        **shared_parameters
    )

    simulations = {

        "Fixed Capacity": fixed,

        "Reactive Auto Scaling": reactive,

        "Scheduled Scaling": scheduled
    }

    # -----------------------------------------------------
    # Verify Identical Workload Demand
    # -----------------------------------------------------

    for strategy, simulation in simulations.items():

        if not np.array_equal(

            simulation["Hourly Requests"].to_numpy(),

            demand["Hourly Requests"].to_numpy()
        ):

            raise RuntimeError(
                f"Workload mismatch for {strategy}."
            )

    # -----------------------------------------------------
    # Load Pricing Data Once
    # -----------------------------------------------------

    if pricing_data is None:

        pricing_data = load_pricing_data()

    pricing_parameters = {

        "instance_type": instance_type,

        "operating_system": operating_system,

        "region": region,

        "load_balancer_enabled": (
            load_balancer_enabled
        ),

        "load_balancer_hourly_rate": (
            load_balancer_hourly_rate
        ),

        "lcu_hourly_rate": lcu_hourly_rate,

        "estimated_lcus_per_hour": (
            estimated_lcus_per_hour
        ),

        "monitoring_monthly_cost": (
            monitoring_monthly_cost
        ),

        "autoscaling_monthly_cost": (
            autoscaling_monthly_cost
        ),

        "pricing_data": pricing_data,

        "assumptions": assumptions
    }

    # -----------------------------------------------------
    # Generate Financial and Operational Summaries
    # -----------------------------------------------------

    hourly_results = {}

    daily_results = {}

    summaries = {}

    cost_breakdowns = []

    for strategy, simulation in simulations.items():

        costed = calculate_scaling_costs(
            simulation,
            **pricing_parameters
        )

        summary = summarize_scaling_results(
            costed,
            assumptions=assumptions
        )

        daily = generate_daily_scaling_summary(
            costed
        )

        hourly_results[strategy] = costed

        daily_results[strategy] = daily

        summaries[strategy] = summary

        breakdown = summary[
            "cost_breakdown"
        ].copy()

        breakdown.insert(
            0,
            "Scaling Strategy",
            strategy
        )

        cost_breakdowns.append(breakdown)

    # -----------------------------------------------------
    # Generate Performance-Aware Comparison
    # -----------------------------------------------------

    comparison = compare_scaling_strategies(
        summaries=summaries,
        require_target_utilization=(
            require_target_utilization
        ),
        minimum_savings_percentage=(
            minimum_savings_percentage
        ),
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Consolidate Data for Dashboard Charts
    # -----------------------------------------------------

    combined_hourly = pd.concat(
        list(hourly_results.values()),
        ignore_index=True,
        sort=False
    )

    combined_hourly.attrs = {}

    combined_daily = pd.concat(
        list(daily_results.values()),
        ignore_index=True,
        sort=False
    )

    combined_cost_breakdown = pd.concat(
        cost_breakdowns,
        ignore_index=True
    )

    # -----------------------------------------------------
    # Generate Scaling Event History
    # -----------------------------------------------------

    event_columns = [
        "Scaling Strategy",
        "Simulation Hour",
        "Day",
        "Hour of Day",
        "Hourly Requests",
        "Required Instances",
        "Provisioned Instances",
        "Scaling Action",
        "Instances Added",
        "Instances Removed"
    ]

    scaling_events = combined_hourly.loc[

        combined_hourly["Scaling Action"] != "None",

        event_columns

    ].copy()

    # -----------------------------------------------------
    # Generate Performance Violation History
    # -----------------------------------------------------

    violation_columns = [
        "Scaling Strategy",
        "Simulation Hour",
        "Day",
        "Hour of Day",
        "Hourly Requests",
        "Served Requests",
        "Unmet Requests",
        "Required Instances",
        "Provisioned Instances",
        "Estimated Utilization (%)",
        "Demand Pressure (%)",
        "Target Utilization Exceeded",
        "Overloaded",
        "Scaling Limit Reached"
    ]

    performance_violations = combined_hourly.loc[

        combined_hourly["Target Utilization Exceeded"]

        | combined_hourly["Overloaded"]

        | combined_hourly["Scaling Limit Reached"],

        violation_columns

    ].copy()

    # -----------------------------------------------------
    # Generate Forecast Analysis
    # -----------------------------------------------------

    forecast_columns = [
        "Simulation Hour",
        "Day",
        "Hour of Day",
        "Hourly Requests",
        "Forecast Hourly Requests",
        "Buffered Forecast Requests",
        "Forecast Error",
        "Absolute Forecast Error",
        "Absolute Forecast Error (%)",
        "Forecast Underestimated Demand",
        "Forecast Overestimated Demand",
        "Scheduled Required Instances",
        "Required Instances",
        "Provisioned Instances",
        "Unmet Requests"
    ]

    forecast_analysis = hourly_results[
        "Scheduled Scaling"
    ][forecast_columns].copy()

    # -----------------------------------------------------
    # Consolidate Warnings
    # -----------------------------------------------------

    warnings = []

    for strategy, summary in summaries.items():

        warnings.extend(
            summary["warnings"]
        )

        warnings.extend(
            comparison["performance_results"][
                strategy
            ]["warnings"]
        )

    warnings.append(
        "All workload demand and infrastructure "
        "capacity measurements are simulated."
    )

    warnings.append(
        "Monthly and annual projections assume "
        "the simulated workload pattern repeats."
    )

    warnings.append(
        "Scaling savings are scenario-specific and "
        "must not be added directly to savings from "
        "other optimization modules."
    )

    warnings = list(
        dict.fromkeys(warnings)
    )

    # -----------------------------------------------------
    # Verify Report Integrity
    # -----------------------------------------------------

    for strategy, summary in summaries.items():

        daily = daily_results[strategy]

        if not math.isclose(

            daily["Daily Cost (USD)"].sum(),

            summary["total_cost"],

            rel_tol=1e-9,

            abs_tol=1e-9
        ):

            raise RuntimeError(
                f"Daily cost reconciliation failed "
                f"for {strategy}."
            )

        if (
            daily["Daily Requests"].sum()
            != summary["total_requests"]
        ):

            raise RuntimeError(
                f"Daily demand reconciliation failed "
                f"for {strategy}."
            )

        if (
            daily["Instance Hours"].sum()
            != summary["total_instance_hours"]
        ):

            raise RuntimeError(
                f"Daily instance-hour reconciliation "
                f"failed for {strategy}."
            )

    # -----------------------------------------------------
    # Return Complete Scaling Analysis Report
    # -----------------------------------------------------

    return {

        "scenario": scenario_name,

        "hourly_profile": profile_name,

        "forecast_mode": forecast_mode,

        "forecast_error_percentage": (
            forecast_error_percentage
        ),

        "currency": assumptions["currency"],

        "workload_summary": workload_summary,

        "hourly_demand": demand,

        "forecast_demand": (
            forecast
            if forecast is not None
            else demand.copy()
        ),

        "summaries": summaries,

        "hourly_results": hourly_results,

        "daily_results": daily_results,

        "combined_hourly_results": (
            combined_hourly
        ),

        "combined_daily_results": (
            combined_daily
        ),

        "cost_breakdown": (
            combined_cost_breakdown
        ),

        "comparison": comparison["comparison"],

        "recommendation": comparison,

        "scaling_events": scaling_events,

        "performance_violations": (
            performance_violations
        ),

        "forecast_analysis": forecast_analysis,

        "warnings": warnings,

        "assumptions": assumptions,

        "financial_integrity_verified": True,

        "workload_integrity_verified": True
    }