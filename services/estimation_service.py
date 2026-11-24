
import json
from pathlib import Path

import pandas as pd


PRICING_DIRECTORY = Path("data/pricing")
ASSUMPTIONS_PATH = Path("data/pricing_assumptions.json")


def load_pricing_assumptions():
    """
    Load documented pricing assumptions.
    """

    with ASSUMPTIONS_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_pricing_data():
    """
    Load pricing records previously retrieved from Floci.
    """

    pricing_frames = []

    for file_path in sorted(PRICING_DIRECTORY.glob("*.csv")):
        pricing_frames.append(pd.read_csv(file_path))

    if not pricing_frames:
        return pd.DataFrame()

    pricing = pd.concat(
        pricing_frames,
        ignore_index=True,
    )

    pricing["Price (USD)"] = pd.to_numeric(
        pricing["Price (USD)"],
        errors="coerce",
    )

    return pricing.dropna(subset=["Price (USD)"])


def find_floci_price(
    pricing,
    service,
    region,
    unit,
    instance_type=None,
    operating_system=None,
    description_contains=None,
):
    """
    Find a matching On-Demand Floci pricing record.
    Return None if no matching record exists.
    """

    if pricing.empty:
        return None

    matches = pricing[
        (pricing["Service"] == service)
        & (pricing["Region"] == region)
        & (pricing["Unit"] == unit)
        & (pricing["Pricing Model"] == "On-Demand")
        & (pricing["Source"] == "Floci Pricing API")
    ]

    if instance_type is not None:
        matches = matches[
            matches["Instance Type"] == instance_type
        ]

    if operating_system is not None:
        matches = matches[
            matches["Operating System"] == operating_system
        ]

    if description_contains is not None:
        matches = matches[
            matches["Description"].str.contains(
                description_contains,
                case=False,
                regex=False,
                na=False,
            )
        ]

    if matches.empty:
        return None

    prices = matches["Price (USD)"].unique()

    if len(prices) != 1:
        return None

    return float(prices[0])


def resolve_price(floci_price, assumed_price):
    """
    Prefer retrieved Floci pricing over assumed pricing.
    """

    if floci_price is not None:
        return {
            "rate": floci_price,
            "source": "Floci Pricing API (cached)",
        }

    if assumed_price is not None:
        return {
            "rate": float(assumed_price),
            "source": "Illustrative Pricing Assumption",
        }

    raise ValueError("No applicable pricing rate available.")


def estimate_ec2(resource, pricing, assumptions):
    """
    Estimate the monthly compute cost of an EC2 resource.
    """

    parameters = resource["parameters"]

    instance_type = resource["resource_type"]
    region = resource["region"]
    quantity = resource["quantity"]

    operating_system = parameters["operating_system"]
    hours = parameters["hours_per_month"]

    floci_price = find_floci_price(
        pricing,
        service="AmazonEC2",
        region=region,
        unit="Hrs",
        instance_type=instance_type,
        operating_system=operating_system,
    )

    pricing_key = (
        "windows_hourly"
        if operating_system == "Windows"
        else "linux_hourly"
    )

    assumed_price = assumptions["ec2"][pricing_key].get(
        instance_type
    )

    price = resolve_price(
        floci_price,
        assumed_price,
    )

    monthly_cost = quantity * hours * price["rate"]

    notes = "EC2 compute only. Excludes EBS and data transfer."

    if (
        price["source"] == "Illustrative Pricing Assumption"
        and region != assumptions["reference_region"]
    ):
        notes += (
            " Reference-region pricing used; "
            "regional price differences are not included."
        )

    return [
        {
            "Service": "AmazonEC2",
            "Resource Type": instance_type,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Instance compute",
            "Usage": quantity * hours,
            "Unit": "Instance hours",
            "Unit Price (USD)": price["rate"],
            "Monthly Cost (USD)": monthly_cost,
            "Pricing Source": price["source"],
            "Notes": notes,
        }
    ]


def estimate_s3(resource, pricing, assumptions):
    """
    Estimate monthly S3 storage and request costs.
    """

    parameters = resource["parameters"]

    storage_class = resource["resource_type"]
    region = resource["region"]
    quantity = resource["quantity"]

    storage_gb = parameters["storage_gb"]
    monthly_requests = parameters["monthly_requests"]

    total_storage = quantity * storage_gb
    total_requests = quantity * monthly_requests

    # Storage pricing
    floci_price = None

    if storage_class == "STANDARD" and total_storage <= 51200:
        floci_price = find_floci_price(
            pricing,
            service="AmazonS3",
            region=region,
            unit="GB-Mo",
            description_contains="first 50 TB",
        )

    assumed_price = assumptions["s3"][
        "storage_per_gb_month"
    ].get(storage_class)

    storage_price = resolve_price(
        floci_price,
        assumed_price,
    )

    storage_cost = total_storage * storage_price["rate"]

    storage_notes = (
        "Flat storage rate. Excludes retrieval fees, "
        "minimum storage duration charges and data transfer."
    )

    if total_storage > 51200:
        storage_notes += " Volume pricing tiers are not modeled."

    if (
        storage_price["source"] == "Illustrative Pricing Assumption"
        and region != assumptions["reference_region"]
    ):
        storage_notes += " Reference-region pricing used."

    # Request pricing
    request_rate = assumptions["s3"][
        "blended_request_cost_per_1000"
    ]

    request_cost = (total_requests / 1000) * request_rate

    request_notes = (
        "Illustrative blended request rate. "
        "GET and PUT requests are not priced separately."
    )

    if region != assumptions["reference_region"]:
        request_notes += " Reference-region pricing used."

    return [
        {
            "Service": "AmazonS3",
            "Resource Type": storage_class,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Storage",
            "Usage": total_storage,
            "Unit": "GB-month",
            "Unit Price (USD)": storage_price["rate"],
            "Monthly Cost (USD)": storage_cost,
            "Pricing Source": storage_price["source"],
            "Notes": storage_notes,
        },
        {
            "Service": "AmazonS3",
            "Resource Type": storage_class,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Requests",
            "Usage": total_requests / 1000,
            "Unit": "1,000 requests",
            "Unit Price (USD)": request_rate,
            "Monthly Cost (USD)": request_cost,
            "Pricing Source": "Illustrative Pricing Assumption",
            "Notes": request_notes,
        },
    ]


def estimate_lambda(resource, pricing, assumptions):
    """
    Estimate monthly Lambda request and execution costs.
    """

    parameters = resource["parameters"]

    runtime = resource["resource_type"]
    region = resource["region"]
    quantity = resource["quantity"]

    invocations = parameters["monthly_invocations"]
    memory_mb = parameters["memory_mb"]
    duration_ms = parameters["duration_ms"]

    total_invocations = quantity * invocations

    memory_gb = memory_mb / 1024
    duration_seconds = duration_ms / 1000

    total_gb_seconds = (
        total_invocations
        * memory_gb
        * duration_seconds
    )

    # Request pricing
    floci_price = find_floci_price(
        pricing,
        service="AWSLambda",
        region=region,
        unit="Requests",
    )

    request_price = resolve_price(
        floci_price,
        assumptions["lambda"]["cost_per_request"],
    )

    request_cost = (
        total_invocations * request_price["rate"]
    )

    # Execution pricing
    execution_rate = assumptions["lambda"][
        "cost_per_gb_second"
    ]

    execution_cost = (
        total_gb_seconds * execution_rate
    )

    request_notes = (
        "Request charges before free-tier allowances."
    )

    execution_notes = (
        "Illustrative x86 execution rate. "
        "Excludes free-tier allowances, provisioned "
        "concurrency and additional storage charges."
    )

    if region != assumptions["reference_region"]:
        execution_notes += " Reference-region pricing used."

        if request_price["source"] == "Illustrative Pricing Assumption":
            request_notes += " Reference-region pricing used."

    return [
        {
            "Service": "AWSLambda",
            "Resource Type": runtime,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Invocation requests",
            "Usage": total_invocations,
            "Unit": "Requests",
            "Unit Price (USD)": request_price["rate"],
            "Monthly Cost (USD)": request_cost,
            "Pricing Source": request_price["source"],
            "Notes": request_notes,
        },
        {
            "Service": "AWSLambda",
            "Resource Type": runtime,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Function execution",
            "Usage": total_gb_seconds,
            "Unit": "GB-seconds",
            "Unit Price (USD)": execution_rate,
            "Monthly Cost (USD)": execution_cost,
            "Pricing Source": "Illustrative Pricing Assumption",
            "Notes": execution_notes,
        },
    ]


def estimate_dynamodb(resource, pricing, assumptions):
    """
    Estimate monthly DynamoDB on-demand costs.
    """

    parameters = resource["parameters"]

    billing_mode = resource["resource_type"]
    region = resource["region"]
    quantity = resource["quantity"]

    if billing_mode != "PAY_PER_REQUEST":
        raise ValueError(
            "Provisioned DynamoDB estimation requires "
            "read and write capacity unit information."
        )

    rates = assumptions["dynamodb"]

    components = [
        (
            "Storage",
            quantity * parameters["storage_gb"],
            "GB-month",
            rates["storage_per_gb_month"],
        ),
        (
            "Read requests",
            quantity * parameters["monthly_reads"] / 1000000,
            "Million read request units",
            rates["on_demand_read_per_million"],
        ),
        (
            "Write requests",
            quantity * parameters["monthly_writes"] / 1000000,
            "Million write request units",
            rates["on_demand_write_per_million"],
        ),
    ]

    notes = (
        "Illustrative on-demand pricing. Assumes one "
        "request unit per read or write. Excludes "
        "free-tier allowances, backups and data transfer."
    )

    if region != assumptions["reference_region"]:
        notes += " Reference-region pricing used."

    results = []

    for component, usage, unit, rate in components:
        results.append(
            {
                "Service": "AmazonDynamoDB",
                "Resource Type": billing_mode,
                "Region": region,
                "Quantity": quantity,
                "Cost Component": component,
                "Usage": usage,
                "Unit": unit,
                "Unit Price (USD)": rate,
                "Monthly Cost (USD)": usage * rate,
                "Pricing Source": "Illustrative Pricing Assumption",
                "Notes": notes,
            }
        )

    return results


def estimate_rds(resource, pricing, assumptions):
    """
    Estimate monthly RDS instance and storage costs.
    """

    parameters = resource["parameters"]

    instance_type = resource["resource_type"]
    region = resource["region"]
    quantity = resource["quantity"]

    hours = parameters["hours_per_month"]
    storage_gb = parameters["storage_gb"]
    engine = parameters["engine"]

    rates = assumptions["rds"]

    instance_rate = rates["instance_hourly"].get(
        instance_type
    )

    if instance_rate is None:
        raise ValueError(
            f"No RDS pricing available for {instance_type}."
        )

    storage_rate = rates["storage_per_gb_month"]

    total_hours = quantity * hours
    total_storage = quantity * storage_gb

    instance_cost = total_hours * instance_rate
    storage_cost = total_storage * storage_rate

    instance_notes = (
        f"Illustrative Single-AZ pricing for {engine}. "
        "Engine-specific price differences are not modeled. "
        "Excludes Multi-AZ deployment and licensing fees."
    )

    storage_notes = (
        "Illustrative general-purpose storage pricing. "
        "Excludes additional IOPS, backups and data transfer."
    )

    if region != assumptions["reference_region"]:
        instance_notes += " Reference-region pricing used."
        storage_notes += " Reference-region pricing used."

    return [
        {
            "Service": "AmazonRDS",
            "Resource Type": instance_type,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Database instance",
            "Usage": total_hours,
            "Unit": "Instance hours",
            "Unit Price (USD)": instance_rate,
            "Monthly Cost (USD)": instance_cost,
            "Pricing Source": "Illustrative Pricing Assumption",
            "Notes": instance_notes,
        },
        {
            "Service": "AmazonRDS",
            "Resource Type": instance_type,
            "Region": region,
            "Quantity": quantity,
            "Cost Component": "Database storage",
            "Usage": total_storage,
            "Unit": "GB-month",
            "Unit Price (USD)": storage_rate,
            "Monthly Cost (USD)": storage_cost,
            "Pricing Source": "Illustrative Pricing Assumption",
            "Notes": storage_notes,
        },
    ]


def estimate_configuration(configuration):
    """
    Estimate the costs of all resources in a saved
    infrastructure configuration.
    """

    pricing = load_pricing_data()
    assumptions = load_pricing_assumptions()

    estimators = {
        "AmazonEC2": estimate_ec2,
        "AmazonS3": estimate_s3,
        "AWSLambda": estimate_lambda,
        "AmazonDynamoDB": estimate_dynamodb,
        "AmazonRDS": estimate_rds,
    }

    results = []
    warnings = []

    for resource in configuration["resources"]:
        service = resource["service"]

        estimator = estimators.get(service)

        if estimator is None:
            warnings.append(
                f"Unsupported service: {service}"
            )
            continue

        try:
            components = estimator(
                resource,
                pricing,
                assumptions,
            )

            for component in components:
                component["Resource ID"] = resource.get("id")
                results.append(component)

        except (ValueError, KeyError) as error:
            warnings.append(
                f"{service} - {resource['resource_type']}: "
                f"{error}"
            )

    breakdown = pd.DataFrame(results)

    monthly_cost = (
        float(breakdown["Monthly Cost (USD)"].sum())
        if not breakdown.empty
        else 0.0
    )

    return {
        "configuration_id": configuration["id"],
        "configuration_name": configuration["name"],
        "resource_count": len(configuration["resources"]),
        "total_resource_units": sum(
            resource["quantity"]
            for resource in configuration["resources"]
        ),
        "hourly_cost": (
            monthly_cost / assumptions["hours_per_month"]
        ),
        "daily_cost": (
            monthly_cost / assumptions["days_per_month"]
        ),
        "monthly_cost": monthly_cost,
        "annual_cost": (
            monthly_cost * assumptions["months_per_year"]
        ),
        "breakdown": breakdown,
        "warnings": warnings,
        "is_complete": len(warnings) == 0,
    }