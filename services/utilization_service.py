import json
import math
from pathlib import Path

import numpy as np
import pandas as pd


ASSUMPTIONS_PATH = Path("data/utilization_assumptions.json")
RESOURCES_PATH = Path("data/utilization_resources.json")
UTILIZATION_DATA_PATH = Path("data/sample_utilization.csv")


REQUIRED_COLUMNS = [
    "Timestamp",
    "ResourceId",
    "ResourceName",
    "Service",
    "Department",
    "Project",
    "Environment",
    "Region",
    "InstanceType",
    "OperatingSystem",
    "Quantity",
    "vCPU",
    "MemoryGB",
    "CPUUtilizationPct",
    "MemoryUtilizationPct",
    "UsedVCPU",
    "UsedMemoryGB",
    "WorkloadProfile",
    "Source"
]


def load_utilization_assumptions(path=ASSUMPTIONS_PATH):
    """Load resource utilization and rightsizing assumptions."""

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_utilization_resources(path=RESOURCES_PATH):
    """Load the synthetic resource inventory."""

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def prepare_utilization_data(data):
    """Validate and normalize resource utilization telemetry."""

    if not isinstance(data, pd.DataFrame):
        raise ValueError("Utilization data must be a DataFrame.")

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing_columns)
        )

    prepared = data.copy()

    # ---------------------------------------------------------
    # Validate timestamps
    # ---------------------------------------------------------

    prepared["Timestamp"] = pd.to_datetime(
        prepared["Timestamp"],
        errors="coerce",
        utc=True
    )

    if prepared["Timestamp"].isna().any():
        raise ValueError(
            "Utilization data contains invalid timestamps."
        )

    # ---------------------------------------------------------
    # Validate categorical columns
    # ---------------------------------------------------------

    categorical_columns = [
        "ResourceId",
        "ResourceName",
        "Service",
        "Department",
        "Project",
        "Environment",
        "Region",
        "InstanceType",
        "OperatingSystem",
        "WorkloadProfile",
        "Source"
    ]

    for column in categorical_columns:

        if prepared[column].isna().any():
            raise ValueError(
                f"{column} contains missing values."
            )

        prepared[column] = (
            prepared[column]
            .astype(str)
            .str.strip()
        )

        if prepared[column].eq("").any():
            raise ValueError(
                f"{column} contains empty values."
            )

    # ---------------------------------------------------------
    # Validate numeric columns
    # ---------------------------------------------------------

    numeric_columns = [
        "Quantity",
        "vCPU",
        "MemoryGB",
        "CPUUtilizationPct",
        "MemoryUtilizationPct",
        "UsedVCPU",
        "UsedMemoryGB"
    ]

    for column in numeric_columns:

        if prepared[column].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).any():
            raise ValueError(
                f"{column} contains invalid boolean values."
            )

        prepared[column] = pd.to_numeric(
            prepared[column],
            errors="coerce"
        )

        if prepared[column].isna().any():
            raise ValueError(
                f"{column} contains invalid or missing values."
            )

        if not np.isfinite(prepared[column]).all():
            raise ValueError(
                f"{column} contains non-finite values."
            )

    # ---------------------------------------------------------
    # Validate resource capacity
    # ---------------------------------------------------------

    for column in ["Quantity", "vCPU", "MemoryGB"]:

        if (prepared[column] <= 0).any():
            raise ValueError(
                f"{column} must be greater than zero."
            )

    for column in ["Quantity", "vCPU"]:

        if (prepared[column] % 1 != 0).any():
            raise ValueError(
                f"{column} must contain whole numbers."
            )

        prepared[column] = prepared[column].astype(int)

    # ---------------------------------------------------------
    # Validate utilization percentages
    # ---------------------------------------------------------

    for column in [
        "CPUUtilizationPct",
        "MemoryUtilizationPct"
    ]:

        if (
            (prepared[column] < 0)
            | (prepared[column] > 100)
        ).any():
            raise ValueError(
                f"{column} must be between 0 and 100."
            )

    # ---------------------------------------------------------
    # Validate consumed resource capacity
    # ---------------------------------------------------------

    if (
        (prepared["UsedVCPU"] < 0)
        | (prepared["UsedVCPU"] > prepared["vCPU"])
    ).any():
        raise ValueError(
            "Used vCPU exceeds valid resource capacity."
        )

    if (
        (prepared["UsedMemoryGB"] < 0)
        | (prepared["UsedMemoryGB"] > prepared["MemoryGB"])
    ).any():
        raise ValueError(
            "Used memory exceeds valid resource capacity."
        )

    # ---------------------------------------------------------
    # Validate consistency of calculated usage
    # ---------------------------------------------------------

    expected_cpu_usage = (
        prepared["vCPU"]
        * prepared["CPUUtilizationPct"]
        / 100
    )

    expected_memory_usage = (
        prepared["MemoryGB"]
        * prepared["MemoryUtilizationPct"]
        / 100
    )

    if not np.allclose(
        prepared["UsedVCPU"],
        expected_cpu_usage,
        rtol=0,
        atol=0.0001
    ):
        raise ValueError(
            "Used vCPU is inconsistent with CPU utilization."
        )

    if not np.allclose(
        prepared["UsedMemoryGB"],
        expected_memory_usage,
        rtol=0,
        atol=0.0001
    ):
        raise ValueError(
            "Used memory is inconsistent with memory utilization."
        )

    # ---------------------------------------------------------
    # Reject duplicate telemetry measurements
    # ---------------------------------------------------------

    duplicate_records = prepared.duplicated(
        subset=["ResourceId", "Timestamp"]
    )

    if duplicate_records.any():
        raise ValueError(
            "Duplicate resource telemetry measurements detected."
        )

    # ---------------------------------------------------------
    # Validate resource metadata consistency
    # ---------------------------------------------------------

    metadata_columns = [
        "ResourceName",
        "Service",
        "Department",
        "Project",
        "Environment",
        "Region",
        "InstanceType",
        "OperatingSystem",
        "Quantity",
        "vCPU",
        "MemoryGB",
        "WorkloadProfile",
        "Source"
    ]

    metadata_counts = (
        prepared.groupby("ResourceId")[metadata_columns]
        .nunique()
    )

    if (metadata_counts > 1).any().any():
        raise ValueError(
            "Inconsistent metadata detected within a resource group."
        )

    # ---------------------------------------------------------
    # Return normalized telemetry
    # ---------------------------------------------------------

    return (
        prepared.sort_values(
            ["ResourceId", "Timestamp"]
        )
        .reset_index(drop=True)
    )


def load_utilization_data(path=UTILIZATION_DATA_PATH):
    """Load and validate resource utilization telemetry."""

    data = pd.read_csv(path)

    return prepare_utilization_data(data)

def calculate_utilization_statistics(values):
    """Calculate descriptive statistics for utilization measurements."""

    if len(values) == 0:
        raise ValueError(
            "Cannot calculate statistics without measurements."
        )

    series = pd.to_numeric(
        pd.Series(values),
        errors="coerce"
    )

    if series.isna().any():
        raise ValueError(
            "Utilization measurements contain invalid values."
        )

    if not np.isfinite(series).all():
        raise ValueError(
            "Utilization measurements must be finite."
        )

    if ((series < 0) | (series > 100)).any():
        raise ValueError(
            "Utilization measurements must be between 0 and 100."
        )

    return {
        "sample_count": int(len(series)),
        "minimum": float(series.min()),
        "maximum": float(series.max()),
        "average": float(series.mean()),
        "median": float(series.median()),
        "p95": float(series.quantile(0.95)),
        "p99": float(series.quantile(0.99)),
        "standard_deviation": float(series.std(ddof=0))
    }


def calculate_telemetry_coverage(
    resource_data,
    sampling_interval_minutes=None,
    observation_start=None,
    observation_end=None
):
    """Calculate observation duration and telemetry completeness."""

    assumptions = load_utilization_assumptions()

    if sampling_interval_minutes is None:
        sampling_interval_minutes = assumptions[
            "sampling_interval_minutes"
        ]

    if (
        isinstance(sampling_interval_minutes, bool)
        or not isinstance(sampling_interval_minutes, int)
        or sampling_interval_minutes <= 0
    ):
        raise ValueError(
            "Sampling interval must be a positive integer."
        )

    if resource_data.empty:
        raise ValueError(
            "Cannot calculate coverage without telemetry."
        )

    if resource_data["ResourceId"].nunique() != 1:
        raise ValueError(
            "Coverage must be calculated for one resource group."
        )

    timestamps = pd.to_datetime(
        resource_data["Timestamp"],
        errors="coerce",
        utc=True
    )

    if timestamps.isna().any():
        raise ValueError(
            "Invalid telemetry timestamps."
        )

    if timestamps.duplicated().any():
        raise ValueError(
            "Duplicate telemetry timestamps."
        )

    interval = pd.Timedelta(
        minutes=sampling_interval_minutes
    )

    if observation_start is None:
        start = timestamps.min()
    else:
        start = pd.to_datetime(
            observation_start,
            utc=True
        )

    if observation_end is None:
        end = timestamps.max()
    else:
        end = pd.to_datetime(
            observation_end,
            utc=True
        )

    if pd.isna(start) or pd.isna(end):
        raise ValueError(
            "Invalid observation period."
        )

    if end < start:
        raise ValueError(
            "Observation end cannot precede observation start."
        )

    if (
        (timestamps < start)
        | (timestamps > end)
    ).any():
        raise ValueError(
            "Telemetry falls outside the observation period."
        )

    if (end - start) % interval != pd.Timedelta(0):
        raise ValueError(
            "Observation period is not aligned with the sampling interval."
        )

    expected_timestamps = pd.date_range(
        start=start,
        end=end,
        freq=interval
    )

    actual_timestamps = pd.DatetimeIndex(
        timestamps.unique()
    )

    if not actual_timestamps.isin(expected_timestamps).all():
        raise ValueError(
            "Telemetry timestamps are not aligned with the sampling interval."
        )

    expected_samples = len(expected_timestamps)

    actual_samples = len(actual_timestamps)

    missing_samples = (
        expected_samples - actual_samples
    )

    coverage_percentage = (
        actual_samples / expected_samples * 100
    )

    observation_hours = (
        expected_samples
        * sampling_interval_minutes
        / 60
    )

    observation_days = observation_hours / 24

    minimum_days = assumptions[
        "minimum_observation_days"
    ]

    minimum_coverage = assumptions[
        "rightsizing_constraints"
    ]["minimum_data_coverage_percentage"]

    sufficient_duration = (
        observation_days >= minimum_days
    )

    sufficient_coverage = (
        coverage_percentage >= minimum_coverage
    )

    warnings = []

    if not sufficient_duration:
        warnings.append(
            f"Observation period is below {minimum_days} days."
        )

    if not sufficient_coverage:
        warnings.append(
            f"Telemetry coverage is below {minimum_coverage}%."
        )

    return {
        "observation_start": start,
        "observation_end": end,
        "observation_hours": observation_hours,
        "observation_days": observation_days,
        "sampling_interval_minutes": sampling_interval_minutes,
        "expected_samples": expected_samples,
        "actual_samples": actual_samples,
        "missing_samples": missing_samples,
        "coverage_percentage": coverage_percentage,
        "sufficient_duration": sufficient_duration,
        "sufficient_coverage": sufficient_coverage,
        "sufficient_data": (
            sufficient_duration
            and sufficient_coverage
        ),
        "warnings": warnings
    }


def calculate_resource_statistics(
    resource_data,
    observation_start=None,
    observation_end=None
):
    """Calculate CPU, memory and coverage statistics for one resource."""

    prepared = prepare_utilization_data(resource_data)

    if prepared.empty:
        raise ValueError(
            "Resource telemetry cannot be empty."
        )

    if prepared["ResourceId"].nunique() != 1:
        raise ValueError(
            "Statistics must be calculated for one resource group."
        )

    metadata = prepared.iloc[0]

    cpu_statistics = calculate_utilization_statistics(
        prepared["CPUUtilizationPct"]
    )

    memory_statistics = calculate_utilization_statistics(
        prepared["MemoryUtilizationPct"]
    )

    coverage = calculate_telemetry_coverage(
        prepared,
        observation_start=observation_start,
        observation_end=observation_end
    )

    vcpu = int(metadata["vCPU"])

    memory_gb = float(metadata["MemoryGB"])

    quantity = int(metadata["Quantity"])

    return {
        "resource_id": metadata["ResourceId"],
        "resource_name": metadata["ResourceName"],
        "service": metadata["Service"],
        "department": metadata["Department"],
        "project": metadata["Project"],
        "environment": metadata["Environment"],
        "region": metadata["Region"],
        "instance_type": metadata["InstanceType"],
        "operating_system": metadata["OperatingSystem"],
        "quantity": quantity,
        "vcpu": vcpu,
        "memory_gb": memory_gb,
        "total_vcpu": vcpu * quantity,
        "total_memory_gb": memory_gb * quantity,
        "workload_profile": metadata["WorkloadProfile"],
        "data_source": metadata["Source"],

        "cpu_statistics": cpu_statistics,
        "memory_statistics": memory_statistics,

        "average_used_vcpu": (
            vcpu * cpu_statistics["average"] / 100
        ),
        "p95_used_vcpu": (
            vcpu * cpu_statistics["p95"] / 100
        ),
        "peak_used_vcpu": (
            vcpu * cpu_statistics["maximum"] / 100
        ),

        "average_used_memory_gb": (
            memory_gb * memory_statistics["average"] / 100
        ),
        "p95_used_memory_gb": (
            memory_gb * memory_statistics["p95"] / 100
        ),
        "peak_used_memory_gb": (
            memory_gb * memory_statistics["maximum"] / 100
        ),

        "coverage": coverage,
        "sufficient_data": coverage["sufficient_data"],
        "warnings": coverage["warnings"]
    }

def classify_resource_utilization(resource_statistics):
    """Classify a resource using CPU, memory and telemetry quality."""

    assumptions = load_utilization_assumptions()

    thresholds = assumptions["utilization_thresholds"]

    cpu = resource_statistics["cpu_statistics"]

    memory = resource_statistics["memory_statistics"]

    coverage = resource_statistics["coverage"]

    cpu_average = cpu["average"]
    cpu_p95 = cpu["p95"]

    memory_average = memory["average"]
    memory_p95 = memory["p95"]

    # ---------------------------------------------------------
    # Evaluate CPU and memory utilization independently
    # ---------------------------------------------------------

    cpu_underutilized = (
        cpu_average
        < thresholds["underutilized_cpu_average_percentage"]
    )

    memory_underutilized = (
        memory_average
        < thresholds["underutilized_memory_average_percentage"]
    )

    cpu_overutilized = (
        cpu_p95
        >= thresholds["overutilized_cpu_p95_percentage"]
    )

    memory_overutilized = (
        memory_p95
        >= thresholds["overutilized_memory_p95_percentage"]
    )

    # ---------------------------------------------------------
    # Determine the primary resource classification
    # ---------------------------------------------------------

    reasons = []

    if not resource_statistics["sufficient_data"]:

        classification = "Insufficient Data"

        severity = "Unknown"

        recommended_action = (
            "Collect additional telemetry before making "
            "rightsizing decisions."
        )

        reasons.extend(coverage["warnings"])

    elif cpu_overutilized or memory_overutilized:

        classification = "Overutilized"

        severity = "High"

        recommended_action = (
            "Investigate resource bottlenecks and evaluate "
            "increased capacity or workload scaling."
        )

        if cpu_overutilized:
            reasons.append(
                f"CPU P95 utilization is {cpu_p95:.2f}%, "
                "indicating high CPU demand."
            )

        if memory_overutilized:
            reasons.append(
                f"Memory P95 utilization is {memory_p95:.2f}%, "
                "indicating high memory demand."
            )

    elif cpu_underutilized and memory_underutilized:

        classification = "Underutilized"

        severity = "Medium"

        recommended_action = (
            "Evaluate smaller or lower-cost instance types "
            "while preserving CPU and memory headroom."
        )

        reasons.append(
            f"Average CPU utilization is {cpu_average:.2f}%."
        )

        reasons.append(
            f"Average memory utilization is {memory_average:.2f}%."
        )

        reasons.append(
            "Both average utilization metrics are below "
            "the underutilization thresholds."
        )

    else:

        classification = "Appropriately Sized"

        severity = "Low"

        recommended_action = (
            "Maintain the current configuration and "
            "continue monitoring utilization."
        )

        reasons.append(
            "The resource does not meet the combined "
            "underutilization or overutilization criteria."
        )

    # ---------------------------------------------------------
    # Identify potential resource bottlenecks
    # ---------------------------------------------------------

    if cpu_overutilized and memory_overutilized:
        bottleneck = "CPU and Memory"

    elif cpu_overutilized:
        bottleneck = "CPU"

    elif memory_overutilized:
        bottleneck = "Memory"

    else:
        bottleneck = "None Detected"

    if not resource_statistics["sufficient_data"]:
        bottleneck = "Unknown"

    # ---------------------------------------------------------
    # Identify peak utilization warnings
    # ---------------------------------------------------------

    peak_warnings = []

    constraints = assumptions["rightsizing_constraints"]

    if (
        cpu["maximum"]
        >= constraints["maximum_projected_cpu_peak_percentage"]
    ):
        peak_warnings.append(
            f"Peak CPU utilization reached "
            f"{cpu['maximum']:.2f}%."
        )

    if (
        memory["maximum"]
        >= constraints["maximum_projected_memory_peak_percentage"]
    ):
        peak_warnings.append(
            f"Peak memory utilization reached "
            f"{memory['maximum']:.2f}%."
        )

    # ---------------------------------------------------------
    # Return classification results
    # ---------------------------------------------------------

    return {
        "resource_id": resource_statistics["resource_id"],
        "resource_name": resource_statistics["resource_name"],
        "classification": classification,
        "severity": severity,
        "bottleneck": bottleneck,
        "cpu_underutilized": cpu_underutilized,
        "memory_underutilized": memory_underutilized,
        "cpu_overutilized": cpu_overutilized,
        "memory_overutilized": memory_overutilized,
        "cpu_average_percentage": cpu_average,
        "cpu_p95_percentage": cpu_p95,
        "memory_average_percentage": memory_average,
        "memory_p95_percentage": memory_p95,
        "downsizing_candidate": (
            classification == "Underutilized"
        ),
        "requires_capacity_review": (
            classification == "Overutilized"
        ),
        "sufficient_data": resource_statistics["sufficient_data"],
        "recommended_action": recommended_action,
        "reasons": reasons,
        "peak_warnings": peak_warnings
    }

from services.estimation_service import (
    load_pricing_data,
    find_floci_price,
    resolve_price
)


def get_utilization_instance_price(
    instance_type,
    region="us-east-1",
    operating_system="Linux",
    pricing_data=None
):
    """Resolve EC2 instance pricing for utilization analysis."""

    assumptions = load_utilization_assumptions()

    catalog = assumptions["instance_catalog"]

    if instance_type not in catalog:
        raise ValueError(
            f"Unsupported instance type: {instance_type}"
        )

    if operating_system != "Linux":
        raise ValueError(
            "Utilization pricing currently supports Linux instances only."
        )

    if not isinstance(region, str) or not region.strip():
        raise ValueError("A valid region is required.")

    if pricing_data is None:
        pricing_data = load_pricing_data()

    specification = catalog[instance_type]

    floci_price = find_floci_price(
        pricing_data,
        service="AmazonEC2",
        region=region,
        unit="Hrs",
        instance_type=instance_type,
        operating_system=operating_system
    )

    assumed_price = specification[
        "illustrative_linux_hourly_rate"
    ]

    resolved = resolve_price(
        floci_price,
        assumed_price
    )

    notes = []

    if resolved["source"] == "Illustrative Pricing Assumption":

        notes.append(
            "No matching cached Floci price was available. "
            "An illustrative hourly rate was used."
        )

        if region != assumptions["reference_region"]:
            notes.append(
                "The illustrative rate is based on the reference "
                "region and is not verified for the selected region."
            )

    return {
        "instance_type": instance_type,
        "region": region,
        "operating_system": operating_system,
        "family": specification["family"],
        "vcpu": specification["vcpu"],
        "memory_gb": specification["memory_gb"],
        "burstable": specification["burstable"],
        "hourly_rate": float(resolved["rate"]),
        "pricing_source": resolved["source"],
        "currency": assumptions["currency"],
        "notes": notes
    }


def calculate_instance_cost(
    hourly_rate,
    quantity=1,
    monthly_hours=730
):
    """Calculate estimated EC2 compute costs."""

    assumptions = load_utilization_assumptions()

    if (
        isinstance(hourly_rate, bool)
        or not isinstance(hourly_rate, (int, float))
        or not math.isfinite(hourly_rate)
        or hourly_rate <= 0
    ):
        raise ValueError(
            "Hourly rate must be a positive finite number."
        )

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, int)
        or quantity <= 0
    ):
        raise ValueError(
            "Quantity must be a positive integer."
        )

    if (
        isinstance(monthly_hours, bool)
        or not isinstance(monthly_hours, (int, float))
        or not math.isfinite(monthly_hours)
        or monthly_hours < 0
        or monthly_hours > 744
    ):
        raise ValueError(
            "Monthly hours must be between 0 and 744."
        )

    months_per_year = assumptions["months_per_year"]

    total_instance_hours = (
        quantity * monthly_hours
    )

    fleet_hourly_cost = (
        hourly_rate * quantity
    )

    monthly_cost = (
        hourly_rate * total_instance_hours
    )

    annual_cost = (
        monthly_cost * months_per_year
    )

    return {
        "hourly_rate": float(hourly_rate),
        "quantity": quantity,
        "monthly_hours_per_instance": float(monthly_hours),
        "total_monthly_instance_hours": float(total_instance_hours),
        "fleet_hourly_cost": float(fleet_hourly_cost),
        "monthly_cost": float(monthly_cost),
        "annual_cost": float(annual_cost),
        "currency": assumptions["currency"]
    }


def calculate_resource_cost(
    resource_statistics,
    monthly_hours=None,
    pricing_data=None
):
    """Calculate the current estimated compute cost of a resource."""

    assumptions = load_utilization_assumptions()

    if monthly_hours is None:

        inventory = load_utilization_resources()

        matching_resources = [
            resource
            for resource in inventory["resources"]
            if resource["resource_id"]
            == resource_statistics["resource_id"]
        ]

        if matching_resources:

            monthly_hours = matching_resources[0][
                "monthly_hours"
            ]

            usage_source = "Synthetic Resource Inventory"

        else:

            monthly_hours = assumptions["hours_per_month"]

            usage_source = "Default Monthly Usage Assumption"

    else:

        usage_source = "User-Provided Monthly Usage"

    pricing = get_utilization_instance_price(
        instance_type=resource_statistics["instance_type"],
        region=resource_statistics["region"],
        operating_system=resource_statistics["operating_system"],
        pricing_data=pricing_data
    )

    if (
        resource_statistics["vcpu"] != pricing["vcpu"]
        or resource_statistics["memory_gb"] != pricing["memory_gb"]
    ):
        raise ValueError(
            "Resource capacity does not match the instance catalog."
        )

    costs = calculate_instance_cost(
        hourly_rate=pricing["hourly_rate"],
        quantity=resource_statistics["quantity"],
        monthly_hours=monthly_hours
    )

    return {
        "resource_id": resource_statistics["resource_id"],
        "resource_name": resource_statistics["resource_name"],
        "department": resource_statistics["department"],
        "instance_type": resource_statistics["instance_type"],
        "region": resource_statistics["region"],
        "operating_system": resource_statistics["operating_system"],
        "quantity": resource_statistics["quantity"],
        "vcpu": resource_statistics["vcpu"],
        "memory_gb": resource_statistics["memory_gb"],
        "hourly_rate": pricing["hourly_rate"],
        "monthly_hours": float(monthly_hours),
        "total_monthly_instance_hours": costs[
            "total_monthly_instance_hours"
        ],
        "fleet_hourly_cost": costs["fleet_hourly_cost"],
        "monthly_cost": costs["monthly_cost"],
        "annual_cost": costs["annual_cost"],
        "pricing_source": pricing["pricing_source"],
        "usage_source": usage_source,
        "currency": assumptions["currency"],
        "notes": pricing["notes"]
    }

def calculate_projected_utilization(
    resource_statistics,
    candidate_instance_type
):
    """Estimate utilization after changing EC2 instance capacity."""

    assumptions = load_utilization_assumptions()

    catalog = assumptions["instance_catalog"]

    constraints = assumptions["rightsizing_constraints"]

    if candidate_instance_type not in catalog:
        raise ValueError(
            f"Unsupported candidate instance type: "
            f"{candidate_instance_type}"
        )

    candidate = catalog[candidate_instance_type]

    current_vcpu = resource_statistics["vcpu"]

    current_memory_gb = resource_statistics["memory_gb"]

    candidate_vcpu = candidate["vcpu"]

    candidate_memory_gb = candidate["memory_gb"]

    if current_vcpu <= 0 or current_memory_gb <= 0:
        raise ValueError(
            "Current resource capacity must be greater than zero."
        )

    # ---------------------------------------------------------
    # Calculate capacity ratios
    # ---------------------------------------------------------

    cpu_capacity_ratio = (
        current_vcpu / candidate_vcpu
    )

    memory_capacity_ratio = (
        current_memory_gb / candidate_memory_gb
    )

    cpu = resource_statistics["cpu_statistics"]

    memory = resource_statistics["memory_statistics"]

    # ---------------------------------------------------------
    # Project CPU utilization
    # ---------------------------------------------------------

    projected_cpu_average = (
        cpu["average"] * cpu_capacity_ratio
    )

    projected_cpu_p95 = (
        cpu["p95"] * cpu_capacity_ratio
    )

    projected_cpu_p99 = (
        cpu["p99"] * cpu_capacity_ratio
    )

    projected_cpu_peak = (
        cpu["maximum"] * cpu_capacity_ratio
    )

    # ---------------------------------------------------------
    # Project memory utilization
    # ---------------------------------------------------------

    projected_memory_average = (
        memory["average"] * memory_capacity_ratio
    )

    projected_memory_p95 = (
        memory["p95"] * memory_capacity_ratio
    )

    projected_memory_p99 = (
        memory["p99"] * memory_capacity_ratio
    )

    projected_memory_peak = (
        memory["maximum"] * memory_capacity_ratio
    )

    # ---------------------------------------------------------
    # Evaluate projected utilization constraints
    # ---------------------------------------------------------

    cpu_p95_safe = (
        projected_cpu_p95
        <= constraints[
            "maximum_projected_cpu_p95_percentage"
        ]
    )

    memory_p95_safe = (
        projected_memory_p95
        <= constraints[
            "maximum_projected_memory_p95_percentage"
        ]
    )

    cpu_peak_safe = (
        projected_cpu_peak
        <= constraints[
            "maximum_projected_cpu_peak_percentage"
        ]
    )

    memory_peak_safe = (
        projected_memory_peak
        <= constraints[
            "maximum_projected_memory_peak_percentage"
        ]
    )

    capacity_exceeded = (
        projected_cpu_peak > 100
        or projected_memory_peak > 100
    )

    capacity_constraints_satisfied = (
        cpu_p95_safe
        and memory_p95_safe
        and cpu_peak_safe
        and memory_peak_safe
        and not capacity_exceeded
    )

    # ---------------------------------------------------------
    # Identify capacity changes
    # ---------------------------------------------------------

    cpu_capacity_change_percentage = (
        (candidate_vcpu - current_vcpu)
        / current_vcpu
        * 100
    )

    memory_capacity_change_percentage = (
        (candidate_memory_gb - current_memory_gb)
        / current_memory_gb
        * 100
    )

    # ---------------------------------------------------------
    # Generate warnings
    # ---------------------------------------------------------

    warnings = []

    if not cpu_p95_safe:
        warnings.append(
            f"Projected CPU P95 utilization "
            f"({projected_cpu_p95:.2f}%) exceeds "
            "the configured safety threshold."
        )

    if not memory_p95_safe:
        warnings.append(
            f"Projected memory P95 utilization "
            f"({projected_memory_p95:.2f}%) exceeds "
            "the configured safety threshold."
        )

    if not cpu_peak_safe:
        warnings.append(
            f"Projected peak CPU utilization "
            f"({projected_cpu_peak:.2f}%) exceeds "
            "the configured safety threshold."
        )

    if not memory_peak_safe:
        warnings.append(
            f"Projected peak memory utilization "
            f"({projected_memory_peak:.2f}%) exceeds "
            "the configured safety threshold."
        )

    if capacity_exceeded:
        warnings.append(
            "Projected workload demand exceeds "
            "the candidate instance's physical capacity."
        )

    if candidate["burstable"]:
        warnings.append(
            "The candidate is a burstable instance. "
            "CPU credit behavior and sustained performance "
            "must be evaluated separately."
        )

    if not resource_statistics["sufficient_data"]:
        warnings.append(
            "The resource does not have sufficient telemetry "
            "for a reliable rightsizing assessment."
        )

    # ---------------------------------------------------------
    # Return projected utilization
    # ---------------------------------------------------------

    return {
        "resource_id": resource_statistics["resource_id"],
        "current_instance_type": resource_statistics[
            "instance_type"
        ],
        "candidate_instance_type": candidate_instance_type,

        "current_vcpu": current_vcpu,
        "candidate_vcpu": candidate_vcpu,

        "current_memory_gb": current_memory_gb,
        "candidate_memory_gb": candidate_memory_gb,

        "cpu_capacity_ratio": cpu_capacity_ratio,
        "memory_capacity_ratio": memory_capacity_ratio,

        "cpu_capacity_change_percentage": (
            cpu_capacity_change_percentage
        ),
        "memory_capacity_change_percentage": (
            memory_capacity_change_percentage
        ),

        "projected_cpu_average": projected_cpu_average,
        "projected_cpu_p95": projected_cpu_p95,
        "projected_cpu_p99": projected_cpu_p99,
        "projected_cpu_peak": projected_cpu_peak,

        "projected_memory_average": projected_memory_average,
        "projected_memory_p95": projected_memory_p95,
        "projected_memory_p99": projected_memory_p99,
        "projected_memory_peak": projected_memory_peak,

        "cpu_p95_safe": cpu_p95_safe,
        "memory_p95_safe": memory_p95_safe,
        "cpu_peak_safe": cpu_peak_safe,
        "memory_peak_safe": memory_peak_safe,

        "capacity_exceeded": capacity_exceeded,

        "capacity_constraints_satisfied": (
            capacity_constraints_satisfied
        ),

        "candidate_burstable": candidate["burstable"],

        "sufficient_data": resource_statistics[
            "sufficient_data"
        ],

        "requires_performance_validation": True,

        "warnings": warnings
    }

def evaluate_rightsizing_candidate(
    resource_statistics,
    candidate_instance_type,
    monthly_hours=None,
    pricing_data=None,
    allow_burstable=False
):
    """Evaluate the financial and technical suitability of an EC2 candidate."""

    assumptions = load_utilization_assumptions()

    constraints = assumptions["rightsizing_constraints"]

    if not isinstance(allow_burstable, bool):
        raise ValueError(
            "allow_burstable must be a boolean."
        )

    if pricing_data is None:
        pricing_data = load_pricing_data()

    # ---------------------------------------------------------
    # Retrieve existing resource analysis
    # ---------------------------------------------------------

    classification = classify_resource_utilization(
        resource_statistics
    )

    current_cost = calculate_resource_cost(
        resource_statistics,
        monthly_hours=monthly_hours,
        pricing_data=pricing_data
    )

    projection = calculate_projected_utilization(
        resource_statistics,
        candidate_instance_type
    )

    candidate_price = get_utilization_instance_price(
        instance_type=candidate_instance_type,
        region=resource_statistics["region"],
        operating_system=resource_statistics["operating_system"],
        pricing_data=pricing_data
    )

    candidate_cost = calculate_instance_cost(
        hourly_rate=candidate_price["hourly_rate"],
        quantity=current_cost["quantity"],
        monthly_hours=current_cost["monthly_hours"]
    )

    # ---------------------------------------------------------
    # Calculate financial impact
    # ---------------------------------------------------------

    current_monthly_cost = current_cost["monthly_cost"]

    candidate_monthly_cost = candidate_cost["monthly_cost"]

    monthly_savings = (
        current_monthly_cost
        - candidate_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    savings_percentage = (
        monthly_savings / current_monthly_cost * 100
        if current_monthly_cost > 0
        else 0.0
    )

    minimum_savings = constraints[
        "minimum_savings_percentage"
    ]

    financial_constraints_satisfied = (
        monthly_savings > 0
        and savings_percentage >= minimum_savings
    )

    # ---------------------------------------------------------
    # Determine the type of capacity change
    # ---------------------------------------------------------

    current_vcpu = projection["current_vcpu"]

    candidate_vcpu = projection["candidate_vcpu"]

    current_memory = projection["current_memory_gb"]

    candidate_memory = projection["candidate_memory_gb"]

    cpu_decreased = candidate_vcpu < current_vcpu

    memory_decreased = candidate_memory < current_memory

    cpu_increased = candidate_vcpu > current_vcpu

    memory_increased = candidate_memory > current_memory

    capacity_decreased = (
        cpu_decreased or memory_decreased
    )

    capacity_increased = (
        cpu_increased or memory_increased
    )

    same_instance = (
        candidate_instance_type
        == resource_statistics["instance_type"]
    )

    if same_instance:

        change_type = "No Change"

    elif capacity_decreased and capacity_increased:

        change_type = "Mixed Capacity Change"

    elif capacity_decreased:

        change_type = "Downsize"

    elif capacity_increased:

        change_type = "Upsize"

    else:

        change_type = "Equivalent Capacity"

    # ---------------------------------------------------------
    # Evaluate candidate eligibility
    # ---------------------------------------------------------

    rejection_reasons = []

    warnings = list(projection["warnings"])

    warnings.extend(current_cost["notes"])

    warnings.extend(candidate_price["notes"])

    if same_instance:
        rejection_reasons.append(
            "The candidate is the current instance type."
        )

    if not resource_statistics["sufficient_data"]:
        rejection_reasons.append(
            "Insufficient telemetry for rightsizing."
        )

    if not projection["capacity_constraints_satisfied"]:
        rejection_reasons.append(
            "Projected utilization exceeds configured "
            "capacity safety constraints."
        )

    if candidate_price["burstable"] and not allow_burstable:
        rejection_reasons.append(
            "Burstable instances are excluded unless "
            "explicitly enabled for assessment."
        )

    # ---------------------------------------------------------
    # Evaluate downsizing opportunities
    # ---------------------------------------------------------

    if classification["classification"] == "Underutilized":

        recommendation_type = "Cost Optimization"

        if change_type not in [
            "Downsize",
            "Equivalent Capacity"
        ]:
            rejection_reasons.append(
                "Candidate does not represent a supported "
                "cost optimization capacity change."
            )

        if not financial_constraints_satisfied:
            rejection_reasons.append(
                f"Candidate does not achieve the minimum "
                f"{minimum_savings}% cost savings requirement."
            )

    # ---------------------------------------------------------
    # Evaluate overutilized resources
    # ---------------------------------------------------------

    elif classification["classification"] == "Overutilized":

        recommendation_type = "Capacity Improvement"

        if change_type != "Upsize":
            rejection_reasons.append(
                "Overutilized resources require an increase "
                "in capacity without reducing existing capacity."
            )

        bottleneck = classification["bottleneck"]

        if bottleneck in ["CPU", "CPU and Memory"]:
            if not cpu_increased:
                rejection_reasons.append(
                    "Candidate does not increase CPU capacity."
                )

        if bottleneck in ["Memory", "CPU and Memory"]:
            if not memory_increased:
                rejection_reasons.append(
                    "Candidate does not increase memory capacity."
                )

        if monthly_savings < 0:
            warnings.append(
                "Capacity improvement increases monthly cost. "
                "The additional expense must be justified "
                "by workload performance requirements."
            )

    # ---------------------------------------------------------
    # Handle appropriately sized and insufficient-data resources
    # ---------------------------------------------------------

    elif classification["classification"] == "Appropriately Sized":

        recommendation_type = "Maintain Current Configuration"

        rejection_reasons.append(
            "The resource is appropriately sized under "
            "the current utilization classification policy."
        )

    else:

        recommendation_type = "Additional Monitoring"

        rejection_reasons.append(
            "Additional telemetry is required before "
            "evaluating infrastructure changes."
        )

    # ---------------------------------------------------------
    # Determine candidate status
    # ---------------------------------------------------------

    eligible = len(rejection_reasons) == 0

    if same_instance:

        status = "Current Configuration"

    elif not eligible:

        status = "Rejected"

    elif candidate_price["burstable"]:

        status = "Conditional - CPU Credit Review"

    else:

        status = "Eligible - Performance Validation Required"

    # ---------------------------------------------------------
    # Determine implementation risk
    # ---------------------------------------------------------

    if not eligible:

        implementation_risk = "Not Applicable"

    elif candidate_price["burstable"]:

        implementation_risk = "High"

    elif resource_statistics["environment"] == "Production":

        implementation_risk = "High"

    else:

        implementation_risk = "Medium"

    # ---------------------------------------------------------
    # Add general performance considerations
    # ---------------------------------------------------------

    warnings.append(
        "Validate application performance, latency, "
        "throughput, network capacity and storage performance "
        "before implementing an instance change."
    )

    if resource_statistics["environment"] == "Production":

        warnings.append(
            "Production changes require controlled testing, "
            "a deployment plan and a rollback strategy."
        )

    if (
        current_cost["pricing_source"]
        == "Illustrative Pricing Assumption"
        or candidate_price["pricing_source"]
        == "Illustrative Pricing Assumption"
    ):
        warnings.append(
            "Financial estimates include illustrative pricing "
            "and must be verified before implementation."
        )

    # ---------------------------------------------------------
    # Return complete candidate evaluation
    # ---------------------------------------------------------

    return {
        "resource_id": resource_statistics["resource_id"],
        "resource_name": resource_statistics["resource_name"],
        "department": resource_statistics["department"],
        "project": resource_statistics["project"],
        "environment": resource_statistics["environment"],
        "region": resource_statistics["region"],

        "classification": classification["classification"],
        "bottleneck": classification["bottleneck"],

        "current_instance_type": resource_statistics[
            "instance_type"
        ],

        "candidate_instance_type": candidate_instance_type,

        "quantity": current_cost["quantity"],
        "monthly_hours": current_cost["monthly_hours"],

        "current_vcpu": current_vcpu,
        "candidate_vcpu": candidate_vcpu,

        "current_memory_gb": current_memory,
        "candidate_memory_gb": candidate_memory,

        "change_type": change_type,
        "recommendation_type": recommendation_type,

        "current_cpu_p95": resource_statistics[
            "cpu_statistics"
        ]["p95"],

        "current_memory_p95": resource_statistics[
            "memory_statistics"
        ]["p95"],

        "projected_cpu_average": projection[
            "projected_cpu_average"
        ],

        "projected_memory_average": projection[
            "projected_memory_average"
        ],

        "projected_cpu_p95": projection[
            "projected_cpu_p95"
        ],

        "projected_memory_p95": projection[
            "projected_memory_p95"
        ],

        "projected_cpu_peak": projection[
            "projected_cpu_peak"
        ],

        "projected_memory_peak": projection[
            "projected_memory_peak"
        ],

        "current_hourly_rate": current_cost["hourly_rate"],

        "candidate_hourly_rate": candidate_price["hourly_rate"],

        "current_monthly_cost": current_monthly_cost,

        "candidate_monthly_cost": candidate_monthly_cost,

        "current_annual_cost": current_cost["annual_cost"],

        "candidate_annual_cost": candidate_cost["annual_cost"],

        "monthly_savings": monthly_savings,

        "annual_savings": annual_savings,

        "savings_percentage": savings_percentage,

        "monthly_additional_cost": max(
            0.0,
            -monthly_savings
        ),

        "annual_additional_cost": max(
            0.0,
            -annual_savings
        ),

        "current_pricing_source": current_cost["pricing_source"],

        "candidate_pricing_source": candidate_price["pricing_source"],

        "usage_source": current_cost["usage_source"],

        "data_source": resource_statistics["data_source"],

        "capacity_constraints_satisfied": projection[
            "capacity_constraints_satisfied"
        ],

        "financial_constraints_satisfied": (
            financial_constraints_satisfied
        ),

        "sufficient_data": resource_statistics["sufficient_data"],

        "candidate_burstable": candidate_price["burstable"],

        "requires_performance_validation": True,

        "requires_cpu_credit_review": candidate_price["burstable"],

        "eligible": eligible,

        "status": status,

        "implementation_risk": implementation_risk,

        "rejection_reasons": rejection_reasons,

        "warnings": list(dict.fromkeys(warnings)),

        "currency": assumptions["currency"]
    }

def generate_resource_rightsizing_recommendation(
    resource_statistics,
    monthly_hours=None,
    pricing_data=None,
    allow_burstable=False
):
    """Evaluate all supported instances and select the best candidate."""

    assumptions = load_utilization_assumptions()

    catalog = assumptions["instance_catalog"]

    if pricing_data is None:
        pricing_data = load_pricing_data()

    classification = classify_resource_utilization(
        resource_statistics
    )

    current_cost = calculate_resource_cost(
        resource_statistics,
        monthly_hours=monthly_hours,
        pricing_data=pricing_data
    )

    # ---------------------------------------------------------
    # Evaluate every supported instance type
    # ---------------------------------------------------------

    candidates = []

    for instance_type in catalog:

        evaluation = evaluate_rightsizing_candidate(
            resource_statistics,
            instance_type,
            monthly_hours=monthly_hours,
            pricing_data=pricing_data,
            allow_burstable=allow_burstable
        )

        candidates.append(evaluation)

    # ---------------------------------------------------------
    # Separate candidate categories
    # ---------------------------------------------------------

    eligible_candidates = [
        candidate
        for candidate in candidates
        if candidate["eligible"]
    ]

    cost_optimization_candidates = [
        candidate
        for candidate in eligible_candidates
        if (
            candidate["recommendation_type"]
            == "Cost Optimization"
            and not candidate["requires_cpu_credit_review"]
        )
    ]

    capacity_improvement_candidates = [
        candidate
        for candidate in eligible_candidates
        if (
            candidate["recommendation_type"]
            == "Capacity Improvement"
            and not candidate["requires_cpu_credit_review"]
        )
    ]

    conditional_candidates = [
        candidate
        for candidate in eligible_candidates
        if candidate["requires_cpu_credit_review"]
    ]

    rejected_candidates = [
        candidate
        for candidate in candidates
        if candidate["status"] == "Rejected"
    ]

    # ---------------------------------------------------------
    # Rank cost optimization candidates
    # ---------------------------------------------------------

    cost_optimization_candidates.sort(
        key=lambda candidate: (
            -candidate["monthly_savings"],
            candidate["projected_cpu_p95"],
            candidate["projected_memory_p95"],
            candidate["candidate_instance_type"]
        )
    )

    # ---------------------------------------------------------
    # Rank capacity improvement candidates
    # ---------------------------------------------------------

    capacity_improvement_candidates.sort(
        key=lambda candidate: (
            candidate["candidate_monthly_cost"],
            max(
                candidate["projected_cpu_p95"],
                candidate["projected_memory_p95"]
            ),
            candidate["candidate_instance_type"]
        )
    )

    conditional_candidates.sort(
        key=lambda candidate: (
            -candidate["monthly_savings"],
            candidate["candidate_instance_type"]
        )
    )

    # ---------------------------------------------------------
    # Select the preferred recommendation
    # ---------------------------------------------------------

    selected_candidate = None

    recommendation_status = None

    recommendation_message = None

    if classification["classification"] == "Underutilized":

        if cost_optimization_candidates:

            selected_candidate = (
                cost_optimization_candidates[0]
            )

            recommendation_status = "Rightsizing Recommended"

            recommendation_message = (
                f"Evaluate migration from "
                f"{resource_statistics['instance_type']} to "
                f"{selected_candidate['candidate_instance_type']} "
                "to reduce compute costs while maintaining "
                "projected CPU and memory headroom."
            )

        elif conditional_candidates:

            recommendation_status = "Conditional Candidate Available"

            recommendation_message = (
                "A burstable candidate is available, but "
                "CPU credit behavior must be validated before "
                "including it in recommended savings."
            )

        else:

            recommendation_status = "No Suitable Candidate"

            recommendation_message = (
                "The resource is underutilized, but no supported "
                "candidate satisfies all financial and technical "
                "requirements."
            )

    elif classification["classification"] == "Overutilized":

        if capacity_improvement_candidates:

            selected_candidate = (
                capacity_improvement_candidates[0]
            )

            recommendation_status = "Capacity Increase Recommended"

            recommendation_message = (
                f"Evaluate migration from "
                f"{resource_statistics['instance_type']} to "
                f"{selected_candidate['candidate_instance_type']} "
                "to address the identified resource bottleneck."
            )

        else:

            recommendation_status = "Capacity Review Required"

            recommendation_message = (
                "The resource requires additional capacity, "
                "but no supported candidate satisfies all "
                "projected utilization constraints. Evaluate "
                "additional instance types or workload scaling."
            )

    elif classification["classification"] == "Appropriately Sized":

        recommendation_status = "Maintain Current Configuration"

        recommendation_message = (
            "Maintain the current instance type and "
            "continue monitoring resource utilization."
        )

    else:

        recommendation_status = "Additional Monitoring Required"

        recommendation_message = (
            "Collect sufficient CPU and memory telemetry "
            "before recommending infrastructure changes."
        )

    # ---------------------------------------------------------
    # Calculate selected recommendation impact
    # ---------------------------------------------------------

    recommended_instance_type = (
        resource_statistics["instance_type"]
    )

    recommended_monthly_cost = current_cost["monthly_cost"]

    monthly_savings = 0.0

    annual_savings = 0.0

    monthly_additional_cost = 0.0

    annual_additional_cost = 0.0

    savings_percentage = 0.0

    if selected_candidate is not None:

        recommended_instance_type = selected_candidate[
            "candidate_instance_type"
        ]

        recommended_monthly_cost = selected_candidate[
            "candidate_monthly_cost"
        ]

        if (
            selected_candidate["recommendation_type"]
            == "Cost Optimization"
        ):

            monthly_savings = selected_candidate[
                "monthly_savings"
            ]

            annual_savings = selected_candidate[
                "annual_savings"
            ]

            savings_percentage = selected_candidate[
                "savings_percentage"
            ]

        elif (
            selected_candidate["recommendation_type"]
            == "Capacity Improvement"
        ):

            monthly_additional_cost = selected_candidate[
                "monthly_additional_cost"
            ]

            annual_additional_cost = selected_candidate[
                "annual_additional_cost"
            ]

    net_monthly_cost_change = (
        recommended_monthly_cost
        - current_cost["monthly_cost"]
    )

    # ---------------------------------------------------------
    # Mark candidate selection status
    # ---------------------------------------------------------

    for candidate in candidates:

        if candidate is selected_candidate:

            candidate["selection_status"] = "Selected"

        elif candidate["status"] == "Current Configuration":

            candidate["selection_status"] = "Current Configuration"

        elif candidate["requires_cpu_credit_review"] and candidate["eligible"]:

            candidate["selection_status"] = "Conditional - Not Selected"

        elif candidate["eligible"]:

            candidate["selection_status"] = "Alternative"

        else:

            candidate["selection_status"] = "Rejected"

    # ---------------------------------------------------------
    # Return resource-level recommendation
    # ---------------------------------------------------------

    return {
        "resource_id": resource_statistics["resource_id"],
        "resource_name": resource_statistics["resource_name"],
        "department": resource_statistics["department"],
        "project": resource_statistics["project"],
        "environment": resource_statistics["environment"],
        "region": resource_statistics["region"],

        "classification": classification["classification"],
        "severity": classification["severity"],
        "bottleneck": classification["bottleneck"],

        "quantity": current_cost["quantity"],
        "monthly_hours": current_cost["monthly_hours"],

        "current_instance_type": resource_statistics[
            "instance_type"
        ],

        "recommended_instance_type": recommended_instance_type,

        "current_monthly_cost": current_cost["monthly_cost"],
        "current_annual_cost": current_cost["annual_cost"],

        "recommended_monthly_cost": recommended_monthly_cost,

        "recommended_annual_cost": (
            recommended_monthly_cost
            * assumptions["months_per_year"]
        ),

        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "savings_percentage": savings_percentage,

        "monthly_additional_cost": monthly_additional_cost,
        "annual_additional_cost": annual_additional_cost,

        "net_monthly_cost_change": net_monthly_cost_change,

        "net_annual_cost_change": (
            net_monthly_cost_change
            * assumptions["months_per_year"]
        ),

        "recommendation_status": recommendation_status,
        "recommendation_message": recommendation_message,

        "selected_candidate": selected_candidate,

        "candidate_count": len(candidates),

        "eligible_candidate_count": len(
            eligible_candidates
        ),

        "rejected_candidate_count": len(
            rejected_candidates
        ),

        "conditional_candidate_count": len(
            conditional_candidates
        ),

        "cost_optimization_candidate_count": len(
            cost_optimization_candidates
        ),

        "capacity_improvement_candidate_count": len(
            capacity_improvement_candidates
        ),

        "candidates": candidates,

        "conditional_candidates": conditional_candidates,

        "sufficient_data": resource_statistics[
            "sufficient_data"
        ],

        "requires_performance_validation": (
            selected_candidate is not None
            or bool(conditional_candidates)
        ),

        "pricing_source": current_cost["pricing_source"],
        "data_source": resource_statistics["data_source"],
        "currency": assumptions["currency"]
    }

def generate_utilization_report(
    utilization_data=None,
    observation_start=None,
    observation_end=None,
    allow_burstable=False,
    pricing_data=None
):
    """Generate a consolidated utilization and rightsizing report."""

    assumptions = load_utilization_assumptions()

    inventory = load_utilization_resources()

    if not isinstance(allow_burstable, bool):
        raise ValueError(
            "allow_burstable must be a boolean."
        )

    if utilization_data is None:

        data = load_utilization_data()

    else:

        data = prepare_utilization_data(
            utilization_data
        )

    if data.empty:
        raise ValueError(
            "No utilization data is available for analysis."
        )

    if pricing_data is None:

        pricing_data = load_pricing_data()

    # ---------------------------------------------------------
    # Establish a common observation period
    # ---------------------------------------------------------

    start = (
        pd.to_datetime(observation_start, utc=True)
        if observation_start is not None
        else data["Timestamp"].min()
    )

    end = (
        pd.to_datetime(observation_end, utc=True)
        if observation_end is not None
        else data["Timestamp"].max()
    )

    if pd.isna(start) or pd.isna(end) or start > end:

        raise ValueError(
            "Invalid observation period."
        )

    filtered_data = data[
        (data["Timestamp"] >= start)
        & (data["Timestamp"] <= end)
    ].copy()

    if filtered_data.empty:

        raise ValueError(
            "No telemetry exists within the observation period."
        )

    # ---------------------------------------------------------
    # Prepare inventory lookup
    # ---------------------------------------------------------

    inventory_lookup = {
        resource["resource_id"]: resource
        for resource in inventory["resources"]
    }

    if len(inventory_lookup) != len(inventory["resources"]):

        raise ValueError(
            "Duplicate resource IDs exist in the inventory."
        )

    resource_rows = []

    recommendation_rows = []

    candidate_rows = []

    resource_details = {}

    warnings = []

    # ---------------------------------------------------------
    # Analyze every resource group
    # ---------------------------------------------------------

    for resource_id, resource_data in filtered_data.groupby(
        "ResourceId"
    ):

        statistics = calculate_resource_statistics(
            resource_data,
            observation_start=start,
            observation_end=end
        )

        classification = classify_resource_utilization(
            statistics
        )

        inventory_resource = inventory_lookup.get(
            resource_id
        )

        if inventory_resource is not None:

            for field in [
                "instance_type",
                "operating_system",
                "region",
                "quantity"
            ]:

                if statistics[field] != inventory_resource[field]:

                    raise ValueError(
                        f"Telemetry and inventory mismatch for "
                        f"{resource_id}: {field}"
                    )

        else:

            warnings.append(
                f"{resource_id} is not present in the resource "
                "inventory. Default operating hours may be used."
            )

        recommendation = (
            generate_resource_rightsizing_recommendation(
                statistics,
                pricing_data=pricing_data,
                allow_burstable=allow_burstable
            )
        )

        cpu = statistics["cpu_statistics"]

        memory = statistics["memory_statistics"]

        coverage = statistics["coverage"]

        # -----------------------------------------------------
        # Resource utilization summary
        # -----------------------------------------------------

        resource_rows.append({
            "Resource ID": resource_id,
            "Resource Name": statistics["resource_name"],
            "Service": statistics["service"],
            "Department": statistics["department"],
            "Project": statistics["project"],
            "Environment": statistics["environment"],
            "Region": statistics["region"],
            "Instance Type": statistics["instance_type"],
            "Quantity": statistics["quantity"],
            "vCPU per Instance": statistics["vcpu"],
            "Memory GB per Instance": statistics["memory_gb"],
            "Total vCPU": statistics["total_vcpu"],
            "Total Memory GB": statistics["total_memory_gb"],

            "CPU Average (%)": cpu["average"],
            "CPU Median (%)": cpu["median"],
            "CPU P95 (%)": cpu["p95"],
            "CPU P99 (%)": cpu["p99"],
            "CPU Peak (%)": cpu["maximum"],

            "Memory Average (%)": memory["average"],
            "Memory Median (%)": memory["median"],
            "Memory P95 (%)": memory["p95"],
            "Memory P99 (%)": memory["p99"],
            "Memory Peak (%)": memory["maximum"],

            "Average Used vCPU": statistics[
                "average_used_vcpu"
            ],

            "Average Used Memory GB": statistics[
                "average_used_memory_gb"
            ],

            "Observation Days": coverage["observation_days"],
            "Expected Samples": coverage["expected_samples"],
            "Actual Samples": coverage["actual_samples"],
            "Missing Samples": coverage["missing_samples"],
            "Coverage (%)": coverage["coverage_percentage"],
            "Sufficient Data": statistics["sufficient_data"],

            "Classification": classification["classification"],
            "Severity": classification["severity"],
            "Bottleneck": classification["bottleneck"],

            "Monthly Cost (USD)": recommendation[
                "current_monthly_cost"
            ],

            "Pricing Source": recommendation["pricing_source"],
            "Data Source": statistics["data_source"]
        })

        # -----------------------------------------------------
        # Resource recommendation summary
        # -----------------------------------------------------

        recommendation_rows.append({
            "Resource ID": resource_id,
            "Resource Name": recommendation["resource_name"],
            "Department": recommendation["department"],
            "Project": recommendation["project"],
            "Environment": recommendation["environment"],
            "Region": recommendation["region"],
            "Classification": recommendation["classification"],
            "Bottleneck": recommendation["bottleneck"],
            "Quantity": recommendation["quantity"],

            "Current Instance": recommendation[
                "current_instance_type"
            ],

            "Recommended Instance": recommendation[
                "recommended_instance_type"
            ],

            "Current Monthly Cost (USD)": recommendation[
                "current_monthly_cost"
            ],

            "Recommended Monthly Cost (USD)": recommendation[
                "recommended_monthly_cost"
            ],

            "Monthly Savings (USD)": recommendation[
                "monthly_savings"
            ],

            "Annual Savings (USD)": recommendation[
                "annual_savings"
            ],

            "Savings (%)": recommendation[
                "savings_percentage"
            ],

            "Monthly Additional Cost (USD)": recommendation[
                "monthly_additional_cost"
            ],

            "Annual Additional Cost (USD)": recommendation[
                "annual_additional_cost"
            ],

            "Net Monthly Cost Change (USD)": recommendation[
                "net_monthly_cost_change"
            ],

            "Recommendation Status": recommendation[
                "recommendation_status"
            ],

            "Recommendation": recommendation[
                "recommendation_message"
            ],

            "Candidates Evaluated": recommendation[
                "candidate_count"
            ],

            "Eligible Candidates": recommendation[
                "eligible_candidate_count"
            ],

            "Conditional Candidates": recommendation[
                "conditional_candidate_count"
            ],

            "Performance Validation Required": recommendation[
                "requires_performance_validation"
            ],

            "Pricing Source": recommendation["pricing_source"],
            "Data Source": recommendation["data_source"]
        })

        # -----------------------------------------------------
        # Detailed candidate evaluations
        # -----------------------------------------------------

        for candidate in recommendation["candidates"]:

            candidate_rows.append({
                "Resource ID": resource_id,
                "Resource Name": candidate["resource_name"],
                "Department": candidate["department"],
                "Environment": candidate["environment"],
                "Classification": candidate["classification"],

                "Current Instance": candidate[
                    "current_instance_type"
                ],

                "Candidate Instance": candidate[
                    "candidate_instance_type"
                ],

                "Change Type": candidate["change_type"],

                "Recommendation Type": candidate[
                    "recommendation_type"
                ],

                "Current vCPU": candidate["current_vcpu"],
                "Candidate vCPU": candidate["candidate_vcpu"],

                "Current Memory GB": candidate[
                    "current_memory_gb"
                ],

                "Candidate Memory GB": candidate[
                    "candidate_memory_gb"
                ],

                "Current CPU P95 (%)": candidate[
                    "current_cpu_p95"
                ],

                "Projected CPU P95 (%)": candidate[
                    "projected_cpu_p95"
                ],

                "Current Memory P95 (%)": candidate[
                    "current_memory_p95"
                ],

                "Projected Memory P95 (%)": candidate[
                    "projected_memory_p95"
                ],

                "Projected CPU Peak (%)": candidate[
                    "projected_cpu_peak"
                ],

                "Projected Memory Peak (%)": candidate[
                    "projected_memory_peak"
                ],

                "Current Monthly Cost (USD)": candidate[
                    "current_monthly_cost"
                ],

                "Candidate Monthly Cost (USD)": candidate[
                    "candidate_monthly_cost"
                ],

                "Monthly Savings (USD)": candidate[
                    "monthly_savings"
                ],

                "Annual Savings (USD)": candidate[
                    "annual_savings"
                ],

                "Savings (%)": candidate["savings_percentage"],

                "Monthly Additional Cost (USD)": candidate[
                    "monthly_additional_cost"
                ],

                "Capacity Safe": candidate[
                    "capacity_constraints_satisfied"
                ],

                "Financial Constraints Satisfied": candidate[
                    "financial_constraints_satisfied"
                ],

                "Burstable": candidate["candidate_burstable"],

                "CPU Credit Review Required": candidate[
                    "requires_cpu_credit_review"
                ],

                "Performance Validation Required": candidate[
                    "requires_performance_validation"
                ],

                "Eligible": candidate["eligible"],
                "Status": candidate["status"],

                "Selection Status": candidate[
                    "selection_status"
                ],

                "Implementation Risk": candidate[
                    "implementation_risk"
                ],

                "Current Pricing Source": candidate[
                    "current_pricing_source"
                ],

                "Candidate Pricing Source": candidate[
                    "candidate_pricing_source"
                ],

                "Rejection Reasons": " | ".join(
                    candidate["rejection_reasons"]
                ),

                "Warnings": " | ".join(
                    candidate["warnings"]
                )
            })

        resource_details[resource_id] = {
            "statistics": statistics,
            "classification": classification,
            "recommendation": recommendation
        }

        for warning in statistics["warnings"]:

            warnings.append(
                f"{statistics['resource_name']}: {warning}"
            )

        for warning in classification["peak_warnings"]:

            warnings.append(
                f"{statistics['resource_name']}: {warning}"
            )

    # ---------------------------------------------------------
    # Identify inventory resources without observations
    # ---------------------------------------------------------

    missing_resource_ids = sorted(
        set(inventory_lookup)
        - set(resource_details)
    )

    for resource_id in missing_resource_ids:

        warnings.append(
            f"{resource_id} has no telemetry in the selected "
            "period and is excluded from financial totals."
        )

    # ---------------------------------------------------------
    # Create consolidated DataFrames
    # ---------------------------------------------------------

    resource_summary = pd.DataFrame(resource_rows)

    recommendations = pd.DataFrame(recommendation_rows)

    candidate_evaluations = pd.DataFrame(candidate_rows)

    selected_candidates = candidate_evaluations[
        candidate_evaluations["Selection Status"] == "Selected"
    ].copy()

    conditional_candidates = candidate_evaluations[
        candidate_evaluations["Selection Status"]
        == "Conditional - Not Selected"
    ].copy()

    cost_optimization = recommendations[
        recommendations["Recommendation Status"]
        == "Rightsizing Recommended"
    ].copy()

    capacity_improvements = recommendations[
        recommendations["Recommendation Status"]
        == "Capacity Increase Recommended"
    ].copy()

    unresolved_capacity = recommendations[
        recommendations["Recommendation Status"]
        == "Capacity Review Required"
    ].copy()

    # ---------------------------------------------------------
    # Classification distribution
    # ---------------------------------------------------------

    classification_summary = (
        resource_summary.groupby("Classification")
        .agg(
            ResourceGroups=("Resource ID", "count"),
            Instances=("Quantity", "sum"),
            MonthlyCostUSD=("Monthly Cost (USD)", "sum")
        )
        .reset_index()
    )

    classification_summary["Resource Share (%)"] = (
        classification_summary["ResourceGroups"]
        / len(resource_summary)
        * 100
    )

    classification_summary["Instance Share (%)"] = (
        classification_summary["Instances"]
        / resource_summary["Quantity"].sum()
        * 100
    )

    # ---------------------------------------------------------
    # Recommendation status distribution
    # ---------------------------------------------------------

    recommendation_summary = (
        recommendations.groupby("Recommendation Status")
        .agg(
            ResourceGroups=("Resource ID", "count"),
            Instances=("Quantity", "sum"),
            MonthlySavingsUSD=("Monthly Savings (USD)", "sum"),
            AdditionalMonthlyCostUSD=(
                "Monthly Additional Cost (USD)", "sum"
            )
        )
        .reset_index()
    )

    # ---------------------------------------------------------
    # Department-level financial analysis
    # ---------------------------------------------------------

    department_summary = (
        recommendations.groupby("Department")
        .agg(
            ResourceGroups=("Resource ID", "count"),
            Instances=("Quantity", "sum"),
            CurrentMonthlyCostUSD=(
                "Current Monthly Cost (USD)", "sum"
            ),
            RecommendedMonthlyCostUSD=(
                "Recommended Monthly Cost (USD)", "sum"
            ),
            MonthlySavingsUSD=(
                "Monthly Savings (USD)", "sum"
            ),
            AdditionalMonthlyCostUSD=(
                "Monthly Additional Cost (USD)", "sum"
            )
        )
        .reset_index()
    )

    department_summary["NetMonthlySavingsUSD"] = (
        department_summary["CurrentMonthlyCostUSD"]
        - department_summary["RecommendedMonthlyCostUSD"]
    )

    department_summary["NetAnnualSavingsUSD"] = (
        department_summary["NetMonthlySavingsUSD"]
        * assumptions["months_per_year"]
    )

    # ---------------------------------------------------------
    # Pricing source analysis
    # ---------------------------------------------------------

    pricing_summary = (
        resource_summary.groupby("Pricing Source")
        .agg(
            ResourceGroups=("Resource ID", "count"),
            MonthlyCostUSD=("Monthly Cost (USD)", "sum")
        )
        .reset_index()
    )

    # ---------------------------------------------------------
    # Consolidated financial metrics
    # ---------------------------------------------------------

    current_monthly_cost = float(
        recommendations["Current Monthly Cost (USD)"].sum()
    )

    gross_monthly_savings = float(
        recommendations["Monthly Savings (USD)"].sum()
    )

    additional_monthly_cost = float(
        recommendations["Monthly Additional Cost (USD)"].sum()
    )

    recommended_monthly_cost = float(
        recommendations["Recommended Monthly Cost (USD)"].sum()
    )

    downsizing_only_monthly_cost = (
        current_monthly_cost - gross_monthly_savings
    )

    net_monthly_savings = (
        current_monthly_cost - recommended_monthly_cost
    )

    gross_savings_percentage = (
        gross_monthly_savings / current_monthly_cost * 100
        if current_monthly_cost > 0
        else 0.0
    )

    net_savings_percentage = (
        net_monthly_savings / current_monthly_cost * 100
        if current_monthly_cost > 0
        else 0.0
    )

    months_per_year = assumptions["months_per_year"]

    # ---------------------------------------------------------
    # Consolidated capacity metrics
    # ---------------------------------------------------------

    total_instances = int(
        resource_summary["Quantity"].sum()
    )

    total_vcpu = float(
        resource_summary["Total vCPU"].sum()
    )

    total_memory_gb = float(
        resource_summary["Total Memory GB"].sum()
    )

    weighted_cpu_utilization = float(
        (
            resource_summary["CPU Average (%)"]
            * resource_summary["Total vCPU"]
        ).sum() / total_vcpu
    )

    weighted_memory_utilization = float(
        (
            resource_summary["Memory Average (%)"]
            * resource_summary["Total Memory GB"]
        ).sum() / total_memory_gb
    )

    total_expected_samples = int(
        resource_summary["Expected Samples"].sum()
    )

    total_actual_samples = int(
        resource_summary["Actual Samples"].sum()
    )

    overall_coverage = (
        total_actual_samples
        / total_expected_samples
        * 100
    )

    # ---------------------------------------------------------
    # Financial reconciliation
    # ---------------------------------------------------------

    if not math.isclose(
        recommended_monthly_cost,
        current_monthly_cost
        - gross_monthly_savings
        + additional_monthly_cost,
        rel_tol=1e-9,
        abs_tol=1e-6
    ):

        raise ValueError(
            "Rightsizing financial totals do not reconcile."
        )

    if selected_candidates["Resource ID"].duplicated().any():

        raise ValueError(
            "Multiple candidates were selected for one resource."
        )

    # ---------------------------------------------------------
    # General report warnings
    # ---------------------------------------------------------

    warnings.append(
        "Utilization observations are synthetic and represent "
        "representative per-instance workload behavior."
    )

    warnings.append(
        "All proposed instance changes require performance "
        "validation before implementation."
    )

    warnings.append(
        "This expanded compute inventory is a separate analysis "
        "scenario. Do not add its savings to Module 7 savings "
        "without reconciling overlapping resources."
    )

    if not unresolved_capacity.empty:

        warnings.append(
            "Some capacity bottlenecks remain unresolved. "
            "Additional infrastructure costs may be required."
        )

    # ---------------------------------------------------------
    # Return consolidated report
    # ---------------------------------------------------------

    return {
        "organization": inventory["organization"],
        "currency": assumptions["currency"],

        "observation_start": start,
        "observation_end": end,

        "resource_count": len(resource_summary),
        "inventory_resource_count": len(inventory_lookup),
        "missing_resource_count": len(missing_resource_ids),
        "missing_resource_ids": missing_resource_ids,

        "total_instances": total_instances,
        "total_vcpu": total_vcpu,
        "total_memory_gb": total_memory_gb,

        "weighted_cpu_utilization": weighted_cpu_utilization,
        "weighted_memory_utilization": weighted_memory_utilization,

        "total_expected_samples": total_expected_samples,
        "total_actual_samples": total_actual_samples,

        "total_missing_samples": (
            total_expected_samples - total_actual_samples
        ),

        "overall_coverage_percentage": overall_coverage,

        "sufficient_data_resource_count": int(
            resource_summary["Sufficient Data"].sum()
        ),

        "underutilized_resource_count": int(
            (
                resource_summary["Classification"]
                == "Underutilized"
            ).sum()
        ),

        "overutilized_resource_count": int(
            (
                resource_summary["Classification"]
                == "Overutilized"
            ).sum()
        ),

        "appropriately_sized_resource_count": int(
            (
                resource_summary["Classification"]
                == "Appropriately Sized"
            ).sum()
        ),

        "insufficient_data_resource_count": int(
            (
                resource_summary["Classification"]
                == "Insufficient Data"
            ).sum()
        ),

        "current_monthly_cost": current_monthly_cost,

        "current_annual_cost": (
            current_monthly_cost * months_per_year
        ),

        "gross_monthly_savings": gross_monthly_savings,

        "gross_annual_savings": (
            gross_monthly_savings * months_per_year
        ),

        "gross_savings_percentage": gross_savings_percentage,

        "additional_monthly_capacity_cost": additional_monthly_cost,

        "additional_annual_capacity_cost": (
            additional_monthly_cost * months_per_year
        ),

        "downsizing_only_monthly_cost": (
            downsizing_only_monthly_cost
        ),

        "recommended_monthly_cost": recommended_monthly_cost,

        "recommended_annual_cost": (
            recommended_monthly_cost * months_per_year
        ),

        "net_monthly_savings": net_monthly_savings,

        "net_annual_savings": (
            net_monthly_savings * months_per_year
        ),

        "net_savings_percentage": net_savings_percentage,

        "candidate_count": len(candidate_evaluations),
        "selected_candidate_count": len(selected_candidates),
        "conditional_candidate_count": len(conditional_candidates),

        "rightsizing_recommendation_count": len(cost_optimization),

        "capacity_improvement_count": len(capacity_improvements),

        "unresolved_capacity_count": len(unresolved_capacity),

        "rightsizing_instance_count": int(
            cost_optimization["Quantity"].sum()
        ),

        "capacity_improvement_instance_count": int(
            capacity_improvements["Quantity"].sum()
        ),

        "allow_burstable": allow_burstable,

        "resource_summary": resource_summary,
        "recommendations": recommendations,
        "candidate_evaluations": candidate_evaluations,
        "selected_candidates": selected_candidates,
        "conditional_candidates": conditional_candidates,
        "cost_optimization": cost_optimization,
        "capacity_improvements": capacity_improvements,
        "unresolved_capacity": unresolved_capacity,

        "classification_summary": classification_summary,
        "recommendation_summary": recommendation_summary,
        "department_summary": department_summary,
        "pricing_summary": pricing_summary,

        "resource_details": resource_details,
        "telemetry": filtered_data.reset_index(drop=True),

        "data_sources": sorted(
            filtered_data["Source"].unique().tolist()
        ),

        "warnings": list(dict.fromkeys(warnings))
    }