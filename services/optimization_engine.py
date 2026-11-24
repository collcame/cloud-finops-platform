
import json

from pathlib import Path

import pandas as pd

from services.estimation_service import (
    load_pricing_assumptions,
    load_pricing_data,
    find_floci_price,
    resolve_price,
)

from services.optimization_service import (
    recommend_ec2_rightsizing,
    recommend_ec2_pricing_models,
    recommend_s3_storage_optimization,
    recommend_lambda_optimization,
    recommend_scaling_optimization,
    aggregate_recommendations,
)

from services.workload_service import (
    simulate_workload,
)


RESOURCES_PATH = Path(
    "data/optimization_resources.json"
)


# ---------------------------------------------------------
# Load Optimization Resource Dataset
# ---------------------------------------------------------

def load_optimization_resources(
    path=RESOURCES_PATH,
):

    with open(path, "r", encoding="utf-8") as file:

        return json.load(file)


# ---------------------------------------------------------
# Resolve EC2 Pricing
# ---------------------------------------------------------

def get_ec2_rate(
    instance_type,
    operating_system,
    region,
    pricing,
    assumptions,
):

    floci_price = find_floci_price(
        pricing=pricing,
        service="AmazonEC2",
        region=region,
        unit="Hrs",
        instance_type=instance_type,
        operating_system=operating_system,
    )

    os_key = (
        "linux_hourly"
        if operating_system == "Linux"
        else "windows_hourly"
    )

    assumed_price = assumptions[
        "ec2"
    ][os_key].get(instance_type)

    return resolve_price(
        floci_price,
        assumed_price,
    )


# ---------------------------------------------------------
# Analyze EC2 Resources
# ---------------------------------------------------------

def analyze_ec2_resource(
    resource,
    region,
    pricing,
    assumptions,
):

    recommendations = []

    resource_id = resource["resource_id"]

    instance_type = resource["instance_type"]

    operating_system = resource["operating_system"]

    quantity = resource["quantity"]

    monthly_hours = resource["monthly_hours"]

    current_price = get_ec2_rate(
        instance_type,
        operating_system,
        region,
        pricing,
        assumptions,
    )

    hourly_rate = current_price["rate"]

    pricing_source = current_price["source"]

    baseline_cost = (
        quantity
        * monthly_hours
        * hourly_rate
    )

    # -----------------------------------------------------
    # EC2 Rightsizing
    # -----------------------------------------------------

    for candidate in resource.get(
        "rightsizing_candidates",
        [],
    ):

        candidate_price = get_ec2_rate(
            candidate["instance_type"],
            operating_system,
            region,
            pricing,
            assumptions,
        )

        recommendation = recommend_ec2_rightsizing(
            resource_id=resource_id,
            current_instance_type=instance_type,
            candidate_instance_type=(
                candidate["instance_type"]
            ),
            current_vcpu=resource["vcpu"],
            current_memory_gb=resource["memory_gb"],
            candidate_vcpu=candidate["vcpu"],
            candidate_memory_gb=candidate["memory_gb"],
            cpu_utilization=resource["cpu_utilization"],
            memory_utilization=(
                resource["memory_utilization"]
            ),
            observation_days=resource["observation_days"],
            current_hourly_rate=hourly_rate,
            candidate_hourly_rate=candidate_price["rate"],
            quantity=quantity,
            monthly_hours=monthly_hours,
            pricing_source=(
                f"Current: {pricing_source}; "
                f"Candidate: {candidate_price['source']}"
            ),
            evidence_source="Synthetic Utilization Data",
        )

        recommendations.append(recommendation)

    # -----------------------------------------------------
    # Reserved Instances, Savings Plans, and Spot
    # -----------------------------------------------------

    pricing_recommendations = (
        recommend_ec2_pricing_models(
            resource_id=resource_id,
            instance_type=instance_type,
            hourly_rate=hourly_rate,
            quantity=quantity,
            monthly_hours=monthly_hours,
            expected_workload_months=(
                resource["expected_workload_months"]
            ),
            predictable_workload=(
                resource["predictable_workload"]
            ),
            interruption_tolerant=(
                resource["interruption_tolerant"]
            ),
            pricing_source=pricing_source,
            evidence_source="Synthetic Workload Data",
        )
    )

    recommendations.extend(
        pricing_recommendations
    )

    # -----------------------------------------------------
    # Infrastructure Scaling
    # -----------------------------------------------------

    scaling_profile = resource.get(
        "scaling_profile"
    )

    if scaling_profile:

        if monthly_hours != 730:

            raise ValueError(
                "Scaling analysis currently requires "
                "a full-time EC2 baseline of 730 hours."
            )

        simulation_options = scaling_profile.copy()

        additional_cost = simulation_options.pop(
            "additional_monthly_scaling_cost",
            0,
        )

        simulation = simulate_workload(
            **simulation_options,
            instance_type=instance_type,
            operating_system=operating_system,
            region=region,
        )

        scaling_recommendation = (
            recommend_scaling_optimization(
                resource_id=resource_id,
                fixed_instance_count=quantity,
                hourly_rate=hourly_rate,
                simulation_result=simulation,
                additional_monthly_scaling_cost=(
                    additional_cost
                ),
                pricing_source=pricing_source,
                evidence_source=(
                    "Synthetic Workload Simulation"
                ),
            )
        )

        recommendations.append(
            scaling_recommendation
        )

    return {
        "baseline_cost": baseline_cost,
        "pricing_source": pricing_source,
        "recommendations": recommendations,
    }


# ---------------------------------------------------------
# Analyze S3 Resources
# ---------------------------------------------------------

def analyze_s3_resource(
    resource,
    assumptions,
):

    if resource["storage_class"] != "STANDARD":

        raise ValueError(
            "Storage optimization currently requires "
            "an S3 Standard baseline."
        )

    standard_rate = assumptions[
        "s3"
    ]["storage_per_gb_month"]["STANDARD"]

    baseline_cost = (
        resource["total_storage_gb"]
        * standard_rate
    )

    pricing_source = (
        "Illustrative Pricing Assumption"
    )

    recommendations = (
        recommend_s3_storage_optimization(
            resource_id=resource["resource_id"],
            total_storage_gb=resource["total_storage_gb"],
            infrequent_storage_percentage=(
                resource["infrequent_storage_percentage"]
            ),
            minimum_object_age_days=(
                resource["minimum_object_age_days"]
            ),
            monthly_retrieval_gb=(
                resource["monthly_retrieval_gb"]
            ),
            immediate_access_required=(
                resource["immediate_access_required"]
            ),
            expected_retention_days=(
                resource["expected_retention_days"]
            ),
            transition_cost_usd=(
                resource["transition_cost_usd"]
            ),
            pricing_source=pricing_source,
            evidence_source=(
                "Synthetic Storage Access Data"
            ),
        )
    )

    return {
        "baseline_cost": baseline_cost,
        "pricing_source": pricing_source,
        "recommendations": recommendations,
    }


# ---------------------------------------------------------
# Analyze Lambda Resources
# ---------------------------------------------------------

def analyze_lambda_resource(
    resource,
    assumptions,
):

    import math

    recommendations = []

    lambda_rates = assumptions["lambda"]

    monthly_invocations = resource[
        "monthly_invocations"
    ]

    current_memory = resource[
        "current_memory_mb"
    ]

    current_duration = resource[
        "current_duration_ms"
    ]

    billed_duration = math.ceil(
        current_duration
    )

    gb_seconds = (
        monthly_invocations
        * (current_memory / 1024)
        * (billed_duration / 1000)
    )

    request_cost = (
        monthly_invocations
        * lambda_rates["cost_per_request"]
    )

    execution_cost = (
        gb_seconds
        * lambda_rates["cost_per_gb_second"]
    )

    baseline_cost = (
        request_cost + execution_cost
    )

    pricing_source = (
        "Illustrative Pricing Assumption"
    )

    for candidate in resource.get(
        "benchmark_candidates",
        [],
    ):

        recommendation = (
            recommend_lambda_optimization(
                resource_id=resource["resource_id"],
                monthly_invocations=monthly_invocations,
                current_memory_mb=current_memory,
                current_duration_ms=current_duration,
                candidate_memory_mb=(
                    candidate["candidate_memory_mb"]
                ),
                candidate_duration_ms=(
                    candidate["candidate_duration_ms"]
                ),
                benchmark_validated=(
                    candidate["benchmark_validated"]
                ),
                pricing_source=pricing_source,
                evidence_source="Synthetic Benchmark Data",
            )
        )

        recommendations.append(
            recommendation
        )

    return {
        "baseline_cost": baseline_cost,
        "pricing_source": pricing_source,
        "recommendations": recommendations,
    }


# ---------------------------------------------------------
# Run Consolidated Optimization Analysis
# ---------------------------------------------------------

def run_optimization_analysis(
    maximum_implementation_risk="High",
    dataset=None,
):

    if dataset is None:

        dataset = load_optimization_resources()

    pricing = load_pricing_data()

    assumptions = load_pricing_assumptions()

    default_region = dataset["region"]

    recommendations = []

    resource_inventory = []

    seen_resource_ids = set()

    # -----------------------------------------------------
    # Analyze Individual Resources
    # -----------------------------------------------------

    for resource in dataset["resources"]:

        resource_id = resource["resource_id"]

        if resource_id in seen_resource_ids:

            raise ValueError(
                f"Duplicate resource ID: {resource_id}"
            )

        seen_resource_ids.add(resource_id)

        service = resource["service"]

        region = resource.get(
            "region",
            default_region,
        )

        if service == "AmazonEC2":

            analysis = analyze_ec2_resource(
                resource,
                region,
                pricing,
                assumptions,
            )

        elif service == "AmazonS3":

            analysis = analyze_s3_resource(
                resource,
                assumptions,
            )

        elif service == "AWSLambda":

            analysis = analyze_lambda_resource(
                resource,
                assumptions,
            )

        else:

            raise ValueError(
                f"Unsupported optimization service: "
                f"{service}"
            )

        # Add resource metadata to recommendations.

        for recommendation in analysis[
            "recommendations"
        ]:

            recommendation.update({
                "Resource Name": resource["name"],
                "Department": resource["department"],
                "Environment": resource["environment"],
                "Project": resource["project"],
                "Region": region,
            })

            recommendations.append(
                recommendation
            )

        resource_inventory.append({
            "Resource ID": resource_id,
            "Resource Name": resource["name"],
            "Service": service,
            "Department": resource["department"],
            "Environment": resource["environment"],
            "Project": resource["project"],
            "Region": region,
            "Monthly Cost (USD)": (
                analysis["baseline_cost"]
            ),
            "Pricing Source": (
                analysis["pricing_source"]
            ),
            "Optimization Analyzed": True,
        })

    # -----------------------------------------------------
    # Include Additional Infrastructure Costs
    # -----------------------------------------------------

    for index, item in enumerate(
        dataset.get("additional_monthly_costs", []),
        start=1,
    ):

        additional_id = f"additional-{index:03d}"

        if additional_id in seen_resource_ids:

            raise ValueError(
                f"Duplicate resource ID: {additional_id}"
            )

        seen_resource_ids.add(additional_id)

        resource_inventory.append({
            "Resource ID": additional_id,
            "Resource Name": item["description"],
            "Service": item["service"],
            "Department": item["department"],
            "Environment": "Not specified",
            "Project": "Shared Infrastructure",
            "Region": default_region,
            "Monthly Cost (USD)": (
                item["monthly_cost_usd"]
            ),
            "Pricing Source": (
                "Illustrative Monthly Cost Assumption"
            ),
            "Optimization Analyzed": False,
        })

    inventory = pd.DataFrame(
        resource_inventory
    )

    if inventory.empty:

        raise ValueError(
            "The resource dataset is empty."
        )

    costs = inventory["Monthly Cost (USD)"]

    import math

    if not costs.map(
        lambda value: (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and value >= 0
        )
    ).all():

        raise ValueError(
            "Resource costs must be finite, "
            "non-negative numbers."
        )

    baseline_monthly_cost = float(
        costs.sum()
    )

    # -----------------------------------------------------
    # Aggregate Recommendations
    # -----------------------------------------------------

    result = aggregate_recommendations(
        recommendations=recommendations,
        baseline_monthly_cost=baseline_monthly_cost,
        maximum_implementation_risk=(
            maximum_implementation_risk
        ),
    )

    # -----------------------------------------------------
    # Calculate Budget Compliance
    # -----------------------------------------------------

    monthly_budget = dataset["monthly_budget"]

    if (
        isinstance(monthly_budget, bool)
        or not isinstance(monthly_budget, (int, float))
        or not math.isfinite(monthly_budget)
        or monthly_budget <= 0
    ):

        raise ValueError(
            "Monthly budget must be a finite, "
            "positive number."
        )

    current_budget_variance = (
        monthly_budget
        - baseline_monthly_cost
    )

    optimized_budget_variance = (
        monthly_budget
        - result["optimized_monthly_cost"]
    )

    # -----------------------------------------------------
    # Build Resource-Level Optimization Summary
    # -----------------------------------------------------

    selected = result[
        "selected_recommendations"
    ]

    if selected.empty:

        savings_by_resource = {}

    else:

        savings_by_resource = (
            selected.groupby("Resource ID")[
                "Monthly Savings (USD)"
            ].sum().to_dict()
        )

    inventory["Monthly Savings (USD)"] = (
        inventory["Resource ID"]
        .map(savings_by_resource)
        .fillna(0)
    )

    inventory["Optimized Monthly Cost (USD)"] = (
        inventory["Monthly Cost (USD)"]
        - inventory["Monthly Savings (USD)"]
    )

    # -----------------------------------------------------
    # Build Service-Level Cost Summary
    # -----------------------------------------------------

    cost_columns = [
        "Monthly Cost (USD)",
        "Monthly Savings (USD)",
        "Optimized Monthly Cost (USD)",
    ]

    service_summary = (
        inventory.groupby(
            "Service",
            as_index=False,
        )[cost_columns]
        .sum()
        .sort_values(
            "Monthly Cost (USD)",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    # -----------------------------------------------------
    # Build Department-Level Cost Summary
    # -----------------------------------------------------

    department_summary = (
        inventory.groupby(
            "Department",
            as_index=False,
        )[cost_columns]
        .sum()
        .sort_values(
            "Monthly Cost (USD)",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    # -----------------------------------------------------
    # Return Complete Optimization Analysis
    # -----------------------------------------------------

    result.update({
        "organization": dataset["organization"],
        "currency": dataset["currency"],
        "data_source": dataset["source"],
        "monthly_budget": monthly_budget,
        "current_budget_variance": (
            current_budget_variance
        ),
        "optimized_budget_variance": (
            optimized_budget_variance
        ),
        "current_budget_utilization": (
            baseline_monthly_cost
            / monthly_budget
            * 100
        ),
        "optimized_budget_utilization": (
            result["optimized_monthly_cost"]
            / monthly_budget
            * 100
        ),
        "currently_over_budget": (
            baseline_monthly_cost > monthly_budget
        ),
        "optimized_within_budget": (
            result["optimized_monthly_cost"]
            <= monthly_budget
        ),
        "resource_count": len(inventory),
        "resource_inventory": inventory,
        "service_summary": service_summary,
        "department_summary": department_summary,
    })

    return result