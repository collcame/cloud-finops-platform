
import json
import math
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

ASSUMPTIONS_PATH = Path(
    "data/optimization_assumptions.json"
)


# ---------------------------------------------------------
# Load Optimization Assumptions
# ---------------------------------------------------------

def load_optimization_assumptions():

    with ASSUMPTIONS_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


# ---------------------------------------------------------
# Calculate Potential Savings
# ---------------------------------------------------------

def calculate_savings(
    current_monthly_cost,
    optimized_monthly_cost,
):

    for cost in [
        current_monthly_cost,
        optimized_monthly_cost,
    ]:

        if (
            isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(cost)
            or cost < 0
        ):

            raise ValueError(
                "Costs must be finite, non-negative numbers."
            )

    assumptions = load_optimization_assumptions()

    monthly_savings = (
        current_monthly_cost
        - optimized_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    savings_percentage = (
        monthly_savings / current_monthly_cost * 100
        if current_monthly_cost > 0
        else None
    )

    return {
        "current_monthly_cost": current_monthly_cost,
        "optimized_monthly_cost": optimized_monthly_cost,
        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "savings_percentage": savings_percentage,
    }


# ---------------------------------------------------------
# Determine Recommendation Priority
# ---------------------------------------------------------

def determine_priority(monthly_savings):

    assumptions = load_optimization_assumptions()

    thresholds = assumptions["priority_thresholds"]

    if monthly_savings <= 0:

        return "None"

    if monthly_savings >= thresholds[
        "high_monthly_savings_usd"
    ]:

        return "High"

    if monthly_savings >= thresholds[
        "medium_monthly_savings_usd"
    ]:

        return "Medium"

    return "Low"


# ---------------------------------------------------------
# Construct Standardized Recommendation
# ---------------------------------------------------------

def create_recommendation(
    recommendation_id,
    category,
    service,
    resource_id,
    title,
    current_monthly_cost,
    optimized_monthly_cost,
    justification,
    performance_considerations,
    implementation_risk,
    pricing_source,
    evidence_source,
    eligible=True,
    conflict_group=None,
):

    if implementation_risk not in [
        "Low",
        "Medium",
        "High",
    ]:

        raise ValueError(
            "Implementation risk must be Low, Medium, or High."
        )

    if not isinstance(eligible, bool):

        raise ValueError(
            "Eligibility must be a boolean."
        )

    savings = calculate_savings(
        current_monthly_cost,
        optimized_monthly_cost,
    )

    actionable = (
        eligible
        and savings["monthly_savings"] > 0
    )

    priority = (
        determine_priority(
            savings["monthly_savings"]
        )
        if actionable
        else "None"
    )

    return {
        "Recommendation ID": recommendation_id,
        "Category": category,
        "Service": service,
        "Resource ID": resource_id,
        "Recommendation": title,
        "Current Monthly Cost (USD)": (
            savings["current_monthly_cost"]
        ),
        "Optimized Monthly Cost (USD)": (
            savings["optimized_monthly_cost"]
        ),
        "Monthly Savings (USD)": (
            savings["monthly_savings"]
        ),
        "Annual Savings (USD)": (
            savings["annual_savings"]
        ),
        "Savings (%)": (
            savings["savings_percentage"]
        ),
        "Priority": priority,
        "Implementation Risk": implementation_risk,
        "Eligible": eligible,
        "Actionable": actionable,
        "Justification": justification,
        "Performance Considerations": (
            performance_considerations
        ),
        "Pricing Source": pricing_source,
        "Evidence Source": evidence_source,
        "Conflict Group": conflict_group,
    }


# ---------------------------------------------------------
# EC2 Rightsizing Optimization
# ---------------------------------------------------------

def recommend_ec2_rightsizing(
    resource_id,
    current_instance_type,
    candidate_instance_type,
    current_vcpu,
    current_memory_gb,
    candidate_vcpu,
    candidate_memory_gb,
    cpu_utilization,
    memory_utilization,
    observation_days,
    current_hourly_rate,
    candidate_hourly_rate,
    quantity=1,
    monthly_hours=730,
    pricing_source="Illustrative Pricing Assumption",
    evidence_source="Synthetic Utilization Data",
):

    assumptions = load_optimization_assumptions()

    rules = assumptions["rightsizing"]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    positive_values = {
        "Current vCPU": current_vcpu,
        "Current memory": current_memory_gb,
        "Candidate vCPU": candidate_vcpu,
        "Candidate memory": candidate_memory_gb,
        "Current hourly rate": current_hourly_rate,
        "Candidate hourly rate": candidate_hourly_rate,
    }

    for name, value in positive_values.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):

            raise ValueError(
                f"{name} must be a finite, positive number."
            )

    for utilization in [
        cpu_utilization,
        memory_utilization,
    ]:

        if (
            isinstance(utilization, bool)
            or not isinstance(utilization, (int, float))
            or not math.isfinite(utilization)
            or not 0 <= utilization <= 100
        ):

            raise ValueError(
                "Utilization must be between 0 and 100."
            )

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, int)
        or quantity < 1
    ):

        raise ValueError(
            "Quantity must be a positive integer."
        )

    if (
        isinstance(observation_days, bool)
        or not isinstance(observation_days, int)
        or observation_days < 0
    ):

        raise ValueError(
            "Observation days must be a non-negative integer."
        )

    if (
        isinstance(monthly_hours, bool)
        or not isinstance(monthly_hours, (int, float))
        or not math.isfinite(monthly_hours)
        or not 0 <= monthly_hours <= 744
    ):

        raise ValueError(
            "Monthly hours must be between 0 and 744."
        )

    # -----------------------------------------------------
    # Calculate Projected Utilization
    # -----------------------------------------------------

    projected_cpu = (
        cpu_utilization
        * current_vcpu
        / candidate_vcpu
    )

    projected_memory = (
        memory_utilization
        * current_memory_gb
        / candidate_memory_gb
    )

    # -----------------------------------------------------
    # Calculate Monthly Costs
    # -----------------------------------------------------

    current_monthly_cost = (
        current_hourly_rate
        * quantity
        * monthly_hours
    )

    optimized_monthly_cost = (
        candidate_hourly_rate
        * quantity
        * monthly_hours
    )

    # -----------------------------------------------------
    # Evaluate Eligibility
    # -----------------------------------------------------

    rejection_reasons = []

    if observation_days < rules[
        "minimum_observation_days"
    ]:

        rejection_reasons.append(
            "Insufficient utilization observation period."
        )

    if cpu_utilization > rules[
        "low_cpu_threshold_percentage"
    ]:

        rejection_reasons.append(
            "Current CPU utilization exceeds the "
            "overprovisioning threshold."
        )

    if memory_utilization > rules[
        "low_memory_threshold_percentage"
    ]:

        rejection_reasons.append(
            "Current memory utilization exceeds the "
            "overprovisioning threshold."
        )

    if projected_cpu > rules[
        "maximum_projected_cpu_percentage"
    ]:

        rejection_reasons.append(
            "Projected CPU utilization exceeds the "
            "acceptable threshold."
        )

    if projected_memory > rules[
        "maximum_projected_memory_percentage"
    ]:

        rejection_reasons.append(
            "Projected memory utilization exceeds the "
            "acceptable threshold."
        )

    if (
        candidate_vcpu > current_vcpu
        or candidate_memory_gb > current_memory_gb
        or (
            candidate_vcpu == current_vcpu
            and candidate_memory_gb == current_memory_gb
        )
    ):

        rejection_reasons.append(
            "Candidate is not a smaller infrastructure "
            "configuration."
        )

    if optimized_monthly_cost >= current_monthly_cost:

        rejection_reasons.append(
            "Candidate does not provide positive cost savings."
        )

    eligible = len(rejection_reasons) == 0

    # -----------------------------------------------------
    # Construct Justification
    # -----------------------------------------------------

    justification = (
        f"Current instance: {current_instance_type}. "
        f"Candidate instance: {candidate_instance_type}. "
        f"Observed CPU utilization: {cpu_utilization:.2f}%. "
        f"Observed memory utilization: "
        f"{memory_utilization:.2f}%. "
        f"Observation period: {observation_days} days."
    )

    if not eligible:

        justification += (
            " Eligibility restrictions: "
            + " ".join(rejection_reasons)
        )

    performance_considerations = (
        f"Projected CPU utilization: {projected_cpu:.2f}%. "
        f"Projected memory utilization: "
        f"{projected_memory:.2f}%. "
        "Validate peak utilization, CPU architecture, "
        "burstable CPU credits, network throughput, "
        "storage performance, and application latency "
        "before resizing. Use staged deployment and "
        "maintain a rollback plan."
    )

    # -----------------------------------------------------
    # Generate Recommendation
    # -----------------------------------------------------

    recommendation = create_recommendation(
        recommendation_id=(
            f"RIGHTSIZE-{resource_id}-"
            f"{candidate_instance_type}"
        ),
        category="EC2 Rightsizing",
        service="AmazonEC2",
        resource_id=resource_id,
        title=(
            f"Resize {current_instance_type} "
            f"to {candidate_instance_type}"
        ),
        current_monthly_cost=current_monthly_cost,
        optimized_monthly_cost=optimized_monthly_cost,
        justification=justification,
        performance_considerations=(
            performance_considerations
        ),
        implementation_risk="Medium",
        pricing_source=pricing_source,
        evidence_source=evidence_source,
        eligible=eligible,
        conflict_group=f"{resource_id}-compute",
    )

    recommendation.update({
        "Current Instance Type": current_instance_type,
        "Candidate Instance Type": candidate_instance_type,
        "Current CPU Utilization (%)": cpu_utilization,
        "Current Memory Utilization (%)": memory_utilization,
        "Projected CPU Utilization (%)": projected_cpu,
        "Projected Memory Utilization (%)": projected_memory,
        "Observation Days": observation_days,
        "Eligibility Restrictions": " ".join(
            rejection_reasons
        ),
    })

    return recommendation


# ---------------------------------------------------------
# EC2 Pricing Model Optimization
# ---------------------------------------------------------

def recommend_ec2_pricing_models(
    resource_id,
    instance_type,
    hourly_rate,
    quantity=1,
    monthly_hours=730,
    expected_workload_months=12,
    predictable_workload=True,
    interruption_tolerant=False,
    pricing_source="Floci Pricing API (cached)",
    evidence_source="Synthetic Workload Data",
):

    from services.pricing_model_service import (
        compare_pricing_models,
    )

    assumptions = load_optimization_assumptions()

    commitment_rules = assumptions["commitment_pricing"]
    spot_rules = assumptions["spot_instances"]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    if (
        isinstance(expected_workload_months, bool)
        or not isinstance(expected_workload_months, int)
        or expected_workload_months < 0
    ):

        raise ValueError(
            "Expected workload months must be a "
            "non-negative integer."
        )

    if not isinstance(predictable_workload, bool):

        raise ValueError(
            "Predictable workload must be a boolean."
        )

    if not isinstance(interruption_tolerant, bool):

        raise ValueError(
            "Interruption tolerance must be a boolean."
        )

    # -----------------------------------------------------
    # Reuse Module 5 Pricing Comparison
    # -----------------------------------------------------

    comparison = compare_pricing_models(
        hourly_rate=hourly_rate,
        quantity=quantity,
        monthly_hours=monthly_hours,
    )

    baseline = comparison.loc[
        comparison["Pricing Model"] == "On-Demand"
    ].iloc[0]

    current_monthly_cost = float(
        baseline["Monthly Cost (USD)"]
    )

    recommendations = []

    # -----------------------------------------------------
    # Evaluate Alternative Pricing Models
    # -----------------------------------------------------

    for _, row in comparison.iterrows():

        model = row["Pricing Model"]

        if model == "On-Demand":

            continue

        optimized_monthly_cost = float(
            row["Monthly Cost (USD)"]
        )

        commitment_years = int(
            row["Commitment (Years)"]
        )

        discount = float(
            row["Discount (%)"]
        )

        savings = calculate_savings(
            current_monthly_cost,
            optimized_monthly_cost,
        )

        rejection_reasons = []

        # -------------------------------------------------
        # Reserved Instances and Savings Plans
        # -------------------------------------------------

        if commitment_years > 0:

            if model.startswith("Reserved Instance"):

                category = "Reserved Instances"

            else:

                category = "Savings Plans"

            implementation_risk = "Medium"

            required_months = max(
                commitment_years * 12,
                commitment_rules[
                    "minimum_expected_workload_months"
                ],
            )

            if not predictable_workload:

                rejection_reasons.append(
                    "Workload demand is not sufficiently "
                    "predictable for a financial commitment."
                )

            if monthly_hours < commitment_rules[
                "minimum_monthly_usage_hours"
            ]:

                rejection_reasons.append(
                    "Monthly usage is below the configured "
                    "commitment eligibility threshold."
                )

            if expected_workload_months < required_months:

                rejection_reasons.append(
                    f"Expected workload lifetime is shorter "
                    f"than the required {required_months} "
                    "months."
                )

            if commitment_years > commitment_rules[
                "preferred_commitment_years"
            ]:

                implementation_risk = "High"

            performance_considerations = (
                "Commitment-based pricing does not directly "
                "reduce compute capacity. However, validate "
                "future workload demand, commitment coverage, "
                "instance compatibility, payment terms, "
                "and potential unused commitment costs."
            )

            if category == "Savings Plans":

                performance_considerations += (
                    " Actual Savings Plans use an hourly "
                    "spending commitment rather than the "
                    "simplified instance-equivalent model "
                    "used in this analysis."
                )

        # -------------------------------------------------
        # Spot Instances
        # -------------------------------------------------

        elif model == "Spot":

            category = "Spot Instances"

            implementation_risk = "High"

            if (
                spot_rules["requires_interruption_tolerance"]
                and not interruption_tolerant
            ):

                rejection_reasons.append(
                    "Workload cannot tolerate Spot "
                    "instance interruptions."
                )

            savings_percentage = savings[
                "savings_percentage"
            ]

            if (
                savings_percentage is None
                or savings_percentage < spot_rules[
                    "minimum_savings_percentage"
                ]
            ):

                rejection_reasons.append(
                    "Potential savings are below the "
                    "configured Spot eligibility threshold."
                )

            performance_considerations = (
                "Spot instances may be interrupted when "
                "AWS requires capacity. Use checkpointing, "
                "retry mechanisms, diversified capacity pools, "
                "and fallback infrastructure where appropriate. "
                "Do not use Spot as the sole capacity source "
                "for interruption-intolerant workloads."
            )

        else:

            continue

        # -------------------------------------------------
        # Financial Eligibility
        # -------------------------------------------------

        if savings["monthly_savings"] <= 0:

            rejection_reasons.append(
                "Pricing model does not provide positive "
                "monthly savings."
            )

        eligible = len(rejection_reasons) == 0

        # -------------------------------------------------
        # Construct Recommendation
        # -------------------------------------------------

        justification = (
            f"Current instance type: {instance_type}. "
            f"Instance quantity: {quantity}. "
            f"Monthly usage: {monthly_hours} hours. "
            f"Expected workload lifetime: "
            f"{expected_workload_months} months. "
            f"Illustrative pricing discount: {discount:.2f}%."
        )

        if not eligible:

            justification += (
                " Eligibility restrictions: "
                + " ".join(rejection_reasons)
            )

        recommendation = create_recommendation(
            recommendation_id=(
                f"PRICING-{resource_id}-"
                f"{model.replace(' ', '-').lower()}"
            ),
            category=category,
            service="AmazonEC2",
            resource_id=resource_id,
            title=f"Switch to {model}",
            current_monthly_cost=current_monthly_cost,
            optimized_monthly_cost=optimized_monthly_cost,
            justification=justification,
            performance_considerations=(
                performance_considerations
            ),
            implementation_risk=implementation_risk,
            pricing_source=(
                f"Baseline: {pricing_source}; "
                "Discount: Illustrative Pricing Assumption"
            ),
            evidence_source=evidence_source,
            eligible=eligible,
            conflict_group=f"{resource_id}-compute",
        )

        recommendation.update({
            "Instance Type": instance_type,
            "Pricing Model": model,
            "Discount (%)": discount,
            "Commitment (Years)": commitment_years,
            "Total Commitment Cost (USD)": float(
                row["Total Commitment Cost (USD)"]
            ),
            "Monthly Usage Hours": monthly_hours,
            "Monthly Billable Hours": float(
                row["Monthly Billable Hours"]
            ),
            "Expected Workload Months": (
                expected_workload_months
            ),
            "Predictable Workload": predictable_workload,
            "Interruption Tolerant": interruption_tolerant,
            "Eligibility Restrictions": " ".join(
                rejection_reasons
            ),
        })

        recommendations.append(recommendation)

    return recommendations


# ---------------------------------------------------------
# S3 Storage Optimization
# ---------------------------------------------------------

def recommend_s3_storage_optimization(
    resource_id,
    total_storage_gb,
    infrequent_storage_percentage,
    minimum_object_age_days,
    monthly_retrieval_gb=0,
    immediate_access_required=True,
    expected_retention_days=90,
    transition_cost_usd=0,
    retrieval_cost_per_gb_ia=0.01,
    retrieval_cost_per_gb_glacier=0.02,
    pricing_source="Illustrative Pricing Assumption",
    evidence_source="Synthetic Storage Access Data",
):

    from services.estimation_service import (
        load_pricing_assumptions,
    )

    assumptions = load_optimization_assumptions()

    rules = assumptions["storage_optimization"]

    pricing = load_pricing_assumptions()

    storage_rates = pricing["s3"][
        "storage_per_gb_month"
    ]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    numeric_values = {
        "Total storage": total_storage_gb,
        "Infrequent storage percentage": (
            infrequent_storage_percentage
        ),
        "Monthly retrieval volume": monthly_retrieval_gb,
        "Transition cost": transition_cost_usd,
        "Standard-IA retrieval rate": (
            retrieval_cost_per_gb_ia
        ),
        "Glacier retrieval rate": (
            retrieval_cost_per_gb_glacier
        ),
    }

    for name, value in numeric_values.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):

            raise ValueError(
                f"{name} must be a finite, "
                "non-negative number."
            )

    if total_storage_gb <= 0:

        raise ValueError(
            "Total storage must be greater than zero."
        )

    if infrequent_storage_percentage > 100:

        raise ValueError(
            "Infrequent storage percentage must "
            "be between 0 and 100."
        )

    for name, value in {
        "Minimum object age": minimum_object_age_days,
        "Expected retention": expected_retention_days,
    }.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
        ):

            raise ValueError(
                f"{name} must be a non-negative integer."
            )

    if not isinstance(immediate_access_required, bool):

        raise ValueError(
            "Immediate access requirement must be a boolean."
        )

    # -----------------------------------------------------
    # Calculate Storage Distribution
    # -----------------------------------------------------

    infrequent_storage_gb = (
        total_storage_gb
        * infrequent_storage_percentage
        / 100
    )

    active_storage_gb = (
        total_storage_gb
        - infrequent_storage_gb
    )

    standard_rate = storage_rates["STANDARD"]

    current_monthly_cost = (
        total_storage_gb
        * standard_rate
    )

    recommendations = []

    # -----------------------------------------------------
    # Define Alternative Storage Classes
    # -----------------------------------------------------

    alternatives = [
        {
            "storage_class": "STANDARD_IA",
            "display_name": "S3 Standard-IA",
            "storage_rate": storage_rates["STANDARD_IA"],
            "retrieval_rate": retrieval_cost_per_gb_ia,
            "minimum_age_days": rules[
                "infrequent_access_minimum_age_days"
            ],
            "minimum_retention_days": 30,
            "immediate_access": True,
            "implementation_risk": "Low",
        },
        {
            "storage_class": "GLACIER",
            "display_name": "S3 Glacier Flexible Retrieval",
            "storage_rate": storage_rates["GLACIER"],
            "retrieval_rate": retrieval_cost_per_gb_glacier,
            "minimum_age_days": rules[
                "archive_minimum_age_days"
            ],
            "minimum_retention_days": 90,
            "immediate_access": False,
            "implementation_risk": "Medium",
        },
    ]

    # -----------------------------------------------------
    # Evaluate Each Storage Alternative
    # -----------------------------------------------------

    for alternative in alternatives:

        storage_class = alternative["storage_class"]

        display_name = alternative["display_name"]

        active_storage_cost = (
            active_storage_gb
            * standard_rate
        )

        infrequent_storage_cost = (
            infrequent_storage_gb
            * alternative["storage_rate"]
        )

        monthly_retrieval_cost = (
            monthly_retrieval_gb
            * alternative["retrieval_rate"]
        )

        optimized_monthly_cost = (
            active_storage_cost
            + infrequent_storage_cost
            + monthly_retrieval_cost
        )

        savings = calculate_savings(
            current_monthly_cost,
            optimized_monthly_cost,
        )

        monthly_savings = savings["monthly_savings"]

        first_month_savings = (
            monthly_savings
            - transition_cost_usd
        )

        first_year_savings = (
            savings["annual_savings"]
            - transition_cost_usd
        )

        payback_months = (
            transition_cost_usd / monthly_savings
            if monthly_savings > 0
            else None
        )

        # -------------------------------------------------
        # Evaluate Eligibility
        # -------------------------------------------------

        rejection_reasons = []

        if infrequent_storage_percentage < rules[
            "minimum_infrequent_storage_percentage"
        ]:

            rejection_reasons.append(
                "Infrequently accessed storage is below "
                "the configured optimization threshold."
            )

        if minimum_object_age_days < alternative[
            "minimum_age_days"
        ]:

            rejection_reasons.append(
                "Objects do not meet the configured "
                "minimum age requirement."
            )

        if expected_retention_days < alternative[
            "minimum_retention_days"
        ]:

            rejection_reasons.append(
                "Expected retention is shorter than "
                "the storage class minimum duration."
            )

        if (
            immediate_access_required
            and not alternative["immediate_access"]
        ):

            rejection_reasons.append(
                "The workload requires immediate access "
                "to stored objects."
            )

        if monthly_savings <= 0:

            rejection_reasons.append(
                "Storage and retrieval costs do not "
                "provide positive monthly savings."
            )

        if (
            payback_months is not None
            and payback_months > expected_retention_days / 30
        ):

            rejection_reasons.append(
                "Transition cost cannot be recovered "
                "within the expected retention period."
            )

        eligible = len(rejection_reasons) == 0

        # -------------------------------------------------
        # Construct Justification
        # -------------------------------------------------

        justification = (
            f"Total storage: {total_storage_gb:,.2f} GB. "
            f"Infrequently accessed storage: "
            f"{infrequent_storage_gb:,.2f} GB "
            f"({infrequent_storage_percentage:.2f}%). "
            f"Minimum object age: "
            f"{minimum_object_age_days} days. "
            f"Expected remaining retention: "
            f"{expected_retention_days} days. "
            f"Estimated monthly retrieval volume: "
            f"{monthly_retrieval_gb:,.2f} GB."
        )

        if not eligible:

            justification += (
                " Eligibility restrictions: "
                + " ".join(rejection_reasons)
            )

        # -------------------------------------------------
        # Performance Considerations
        # -------------------------------------------------

        if storage_class == "STANDARD_IA":

            performance_considerations = (
                "Standard-IA supports immediate object "
                "access but introduces retrieval charges, "
                "minimum billable object sizes, and "
                "minimum storage duration requirements. "
                "Validate access frequency and object sizes "
                "before configuring lifecycle transitions."
            )

        else:

            performance_considerations = (
                "Glacier Flexible Retrieval requires "
                "objects to be restored before access. "
                "Retrieval may take minutes to hours "
                "depending on the retrieval option. "
                "Validate recovery time objectives, "
                "retrieval charges, minimum storage duration, "
                "and archive metadata overhead."
            )

        performance_considerations += (
            " The model includes an illustrative retrieval "
            "rate and user-supplied transition cost, but "
            "excludes detailed request pricing, object-size "
            "overhead, temporary restored copies, and "
            "early-deletion charges."
        )

        # -------------------------------------------------
        # Generate Recommendation
        # -------------------------------------------------

        recommendation = create_recommendation(
            recommendation_id=(
                f"STORAGE-{resource_id}-{storage_class}"
            ),
            category="S3 Storage Optimization",
            service="AmazonS3",
            resource_id=resource_id,
            title=(
                f"Transition infrequent data to "
                f"{display_name}"
            ),
            current_monthly_cost=current_monthly_cost,
            optimized_monthly_cost=optimized_monthly_cost,
            justification=justification,
            performance_considerations=(
                performance_considerations
            ),
            implementation_risk=alternative[
                "implementation_risk"
            ],
            pricing_source=(
                f"{pricing_source}; "
                "Illustrative Retrieval Pricing"
            ),
            evidence_source=evidence_source,
            eligible=eligible,
            conflict_group=f"{resource_id}-storage",
        )

        recommendation.update({
            "Current Storage Class": "STANDARD",
            "Candidate Storage Class": storage_class,
            "Total Storage (GB)": total_storage_gb,
            "Active Storage (GB)": active_storage_gb,
            "Infrequent Storage (GB)": (
                infrequent_storage_gb
            ),
            "Infrequent Storage (%)": (
                infrequent_storage_percentage
            ),
            "Minimum Object Age (Days)": (
                minimum_object_age_days
            ),
            "Expected Retention (Days)": (
                expected_retention_days
            ),
            "Monthly Retrieval (GB)": monthly_retrieval_gb,
            "Monthly Retrieval Cost (USD)": (
                monthly_retrieval_cost
            ),
            "Transition Cost (USD)": transition_cost_usd,
            "First Month Savings (USD)": first_month_savings,
            "First Year Savings (USD)": first_year_savings,
            "Payback Period (Months)": payback_months,
            "Immediate Access Required": (
                immediate_access_required
            ),
            "Eligibility Restrictions": " ".join(
                rejection_reasons
            ),
        })

        recommendations.append(recommendation)

    return recommendations


# ---------------------------------------------------------
# Lambda Memory and Execution Optimization
# ---------------------------------------------------------

def recommend_lambda_optimization(
    resource_id,
    monthly_invocations,
    current_memory_mb,
    current_duration_ms,
    candidate_memory_mb,
    candidate_duration_ms,
    benchmark_validated=False,
    pricing_source="Illustrative Pricing Assumption",
    evidence_source="Synthetic Benchmark Data",
):

    from services.estimation_service import (
        load_pricing_assumptions,
    )

    assumptions = load_optimization_assumptions()

    rules = assumptions["lambda_optimization"]

    pricing = load_pricing_assumptions()

    lambda_rates = pricing["lambda"]

    request_rate = lambda_rates["cost_per_request"]

    execution_rate = lambda_rates["cost_per_gb_second"]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    if (
        isinstance(monthly_invocations, bool)
        or not isinstance(monthly_invocations, int)
        or monthly_invocations < 0
    ):

        raise ValueError(
            "Monthly invocations must be a "
            "non-negative integer."
        )

    for memory in [
        current_memory_mb,
        candidate_memory_mb,
    ]:

        if (
            isinstance(memory, bool)
            or not isinstance(memory, int)
            or not 128 <= memory <= 10240
        ):

            raise ValueError(
                "Lambda memory must be an integer "
                "between 128 and 10240 MB."
            )

    for duration in [
        current_duration_ms,
        candidate_duration_ms,
    ]:

        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not math.isfinite(duration)
            or not 0 < duration <= 900000
        ):

            raise ValueError(
                "Execution duration must be greater "
                "than zero and no more than 900000 ms."
            )

    if not isinstance(benchmark_validated, bool):

        raise ValueError(
            "Benchmark validation must be a boolean."
        )

    # -----------------------------------------------------
    # Calculate Billed Duration
    # -----------------------------------------------------

    current_billed_duration_ms = math.ceil(
        current_duration_ms
    )

    candidate_billed_duration_ms = math.ceil(
        candidate_duration_ms
    )

    # -----------------------------------------------------
    # Calculate Execution Consumption
    # -----------------------------------------------------

    current_gb_seconds = (
        monthly_invocations
        * (current_memory_mb / 1024)
        * (current_billed_duration_ms / 1000)
    )

    candidate_gb_seconds = (
        monthly_invocations
        * (candidate_memory_mb / 1024)
        * (candidate_billed_duration_ms / 1000)
    )

    # -----------------------------------------------------
    # Calculate Monthly Costs
    # -----------------------------------------------------

    monthly_request_cost = (
        monthly_invocations
        * request_rate
    )

    current_execution_cost = (
        current_gb_seconds
        * execution_rate
    )

    candidate_execution_cost = (
        candidate_gb_seconds
        * execution_rate
    )

    current_monthly_cost = (
        monthly_request_cost
        + current_execution_cost
    )

    optimized_monthly_cost = (
        monthly_request_cost
        + candidate_execution_cost
    )

    savings = calculate_savings(
        current_monthly_cost,
        optimized_monthly_cost,
    )

    # -----------------------------------------------------
    # Calculate Performance Changes
    # -----------------------------------------------------

    duration_change_percentage = (
        (candidate_duration_ms - current_duration_ms)
        / current_duration_ms
        * 100
    )

    memory_change_percentage = (
        (candidate_memory_mb - current_memory_mb)
        / current_memory_mb
        * 100
    )

    # -----------------------------------------------------
    # Evaluate Eligibility
    # -----------------------------------------------------

    rejection_reasons = []

    if current_memory_mb == candidate_memory_mb:

        rejection_reasons.append(
            "Candidate memory allocation is unchanged."
        )

    if savings["monthly_savings"] <= 0:

        rejection_reasons.append(
            "Candidate does not provide positive "
            "monthly savings."
        )

    if (
        savings["savings_percentage"] is None
        or savings["savings_percentage"] < rules[
            "minimum_savings_percentage"
        ]
    ):

        rejection_reasons.append(
            "Potential savings are below the configured "
            "minimum savings threshold."
        )

    if duration_change_percentage > rules[
        "maximum_duration_increase_percentage"
    ]:

        rejection_reasons.append(
            "Execution duration increase exceeds "
            "the acceptable performance threshold."
        )

    if (
        rules["requires_benchmark_validation"]
        and not benchmark_validated
    ):

        rejection_reasons.append(
            "Candidate configuration requires "
            "benchmark validation."
        )

    eligible = len(rejection_reasons) == 0

    # -----------------------------------------------------
    # Construct Justification
    # -----------------------------------------------------

    justification = (
        f"Monthly invocations: "
        f"{monthly_invocations:,}. "
        f"Current memory: {current_memory_mb} MB. "
        f"Candidate memory: {candidate_memory_mb} MB. "
        f"Current execution duration: "
        f"{current_duration_ms:.2f} ms. "
        f"Candidate execution duration: "
        f"{candidate_duration_ms:.2f} ms. "
        f"Execution duration change: "
        f"{duration_change_percentage:.2f}%. "
        f"Benchmark validated: {benchmark_validated}."
    )

    if not eligible:

        justification += (
            " Eligibility restrictions: "
            + " ".join(rejection_reasons)
        )

    performance_considerations = (
        "Lambda CPU allocation changes with memory. "
        "Validate execution duration, peak memory usage, "
        "timeouts, error rates, cold starts, concurrency, "
        "and application latency using representative "
        "workloads before deployment. "
        "The benchmark validation flag represents "
        "supplied evidence rather than independent "
        "verification by this engine. "
        "The cost model assumes unchanged invocation "
        "volume and x86 pricing, and excludes free-tier "
        "allowances, provisioned concurrency, additional "
        "ephemeral storage, and volume discounts."
    )

    # -----------------------------------------------------
    # Generate Recommendation
    # -----------------------------------------------------

    recommendation = create_recommendation(
        recommendation_id=(
            f"LAMBDA-{resource_id}-"
            f"{candidate_memory_mb}MB"
        ),
        category="Lambda Optimization",
        service="AWSLambda",
        resource_id=resource_id,
        title=(
            f"Change Lambda memory from "
            f"{current_memory_mb} MB to "
            f"{candidate_memory_mb} MB"
        ),
        current_monthly_cost=current_monthly_cost,
        optimized_monthly_cost=optimized_monthly_cost,
        justification=justification,
        performance_considerations=(
            performance_considerations
        ),
        implementation_risk="Medium",
        pricing_source=pricing_source,
        evidence_source=evidence_source,
        eligible=eligible,
        conflict_group=f"{resource_id}-execution",
    )

    recommendation.update({
        "Monthly Invocations": monthly_invocations,
        "Current Memory (MB)": current_memory_mb,
        "Candidate Memory (MB)": candidate_memory_mb,
        "Memory Change (%)": memory_change_percentage,
        "Current Duration (ms)": current_duration_ms,
        "Candidate Duration (ms)": candidate_duration_ms,
        "Current Billed Duration (ms)": (
            current_billed_duration_ms
        ),
        "Candidate Billed Duration (ms)": (
            candidate_billed_duration_ms
        ),
        "Duration Change (%)": duration_change_percentage,
        "Current GB-Seconds": current_gb_seconds,
        "Candidate GB-Seconds": candidate_gb_seconds,
        "Monthly Request Cost (USD)": monthly_request_cost,
        "Current Execution Cost (USD)": (
            current_execution_cost
        ),
        "Candidate Execution Cost (USD)": (
            candidate_execution_cost
        ),
        "Benchmark Validated": benchmark_validated,
        "Eligibility Restrictions": " ".join(
            rejection_reasons
        ),
    })

    return recommendation


# ---------------------------------------------------------
# Infrastructure Scaling Optimization
# ---------------------------------------------------------

def recommend_scaling_optimization(
    resource_id,
    fixed_instance_count,
    hourly_rate,
    simulation_result,
    additional_monthly_scaling_cost=0,
    pricing_source="Floci Pricing API (cached)",
    evidence_source="Synthetic Workload Simulation",
):

    assumptions = load_optimization_assumptions()

    rules = assumptions["scaling_optimization"]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    if (
        isinstance(fixed_instance_count, bool)
        or not isinstance(fixed_instance_count, int)
        or fixed_instance_count < 1
    ):

        raise ValueError(
            "Fixed instance count must be a positive integer."
        )

    if (
        isinstance(hourly_rate, bool)
        or not isinstance(hourly_rate, (int, float))
        or not math.isfinite(hourly_rate)
        or hourly_rate <= 0
    ):

        raise ValueError(
            "Hourly rate must be a finite, positive number."
        )

    if (
        isinstance(additional_monthly_scaling_cost, bool)
        or not isinstance(
            additional_monthly_scaling_cost,
            (int, float),
        )
        or not math.isfinite(
            additional_monthly_scaling_cost
        )
        or additional_monthly_scaling_cost < 0
    ):

        raise ValueError(
            "Additional scaling cost must be a "
            "finite, non-negative number."
        )

    if not isinstance(simulation_result, dict):

        raise ValueError(
            "Simulation result must be a dictionary."
        )

    required_fields = [
        "scenario",
        "simulation_days",
        "total_requests",
        "served_requests",
        "unmet_requests",
        "request_success_rate",
        "peak_instances",
        "peak_required_instances",
        "average_instances",
        "total_instance_hours",
        "peak_utilization",
        "scaling_limit_days",
        "target_exceeded_days",
        "daily_results",
    ]

    missing_fields = [
        field
        for field in required_fields
        if field not in simulation_result
    ]

    if missing_fields:

        raise ValueError(
            "Missing simulation fields: "
            + ", ".join(missing_fields)
        )

    simulation_days = simulation_result[
        "simulation_days"
    ]

    if (
        isinstance(simulation_days, bool)
        or not isinstance(simulation_days, int)
        or simulation_days <= 0
    ):

        raise ValueError(
            "Simulation days must be a positive integer."
        )

    # -----------------------------------------------------
    # Extract Simulation Results
    # -----------------------------------------------------

    scenario = simulation_result["scenario"]

    total_requests = simulation_result[
        "total_requests"
    ]

    served_requests = simulation_result[
        "served_requests"
    ]

    unmet_requests = simulation_result[
        "unmet_requests"
    ]

    success_rate = simulation_result[
        "request_success_rate"
    ]

    peak_instances = simulation_result[
        "peak_instances"
    ]

    peak_required_instances = simulation_result[
        "peak_required_instances"
    ]

    average_instances = simulation_result[
        "average_instances"
    ]

    simulated_instance_hours = simulation_result[
        "total_instance_hours"
    ]

    peak_utilization = simulation_result[
        "peak_utilization"
    ]

    scaling_limit_days = simulation_result[
        "scaling_limit_days"
    ]

    target_exceeded_days = simulation_result[
        "target_exceeded_days"
    ]

    # -----------------------------------------------------
    # Validate Simulation Metrics
    # -----------------------------------------------------

    numeric_metrics = {
        "Total requests": total_requests,
        "Served requests": served_requests,
        "Unmet requests": unmet_requests,
        "Request success rate": success_rate,
        "Peak instances": peak_instances,
        "Peak required instances": peak_required_instances,
        "Average instances": average_instances,
        "Simulated instance hours": simulated_instance_hours,
        "Peak utilization": peak_utilization,
        "Scaling limit days": scaling_limit_days,
        "Target exceeded days": target_exceeded_days,
    }

    for name, value in numeric_metrics.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):

            raise ValueError(
                f"{name} must be a finite, "
                "non-negative number."
            )

    if success_rate > 100 or peak_utilization > 100:

        raise ValueError(
            "Percentage metrics cannot exceed 100."
        )

    if served_requests + unmet_requests != total_requests:

        raise ValueError(
            "Served and unmet requests must equal "
            "total requests."
        )

    calculated_success_rate = (
        served_requests / total_requests * 100
        if total_requests > 0
        else 100
    )

    if not math.isclose(
        success_rate,
        calculated_success_rate,
        abs_tol=0.000001,
    ):

        raise ValueError(
            "Request success rate is inconsistent "
            "with the request totals."
        )

    simulation_hours = simulation_days * 24

    calculated_average_instances = (
        simulated_instance_hours
        / simulation_hours
    )

    if not math.isclose(
        average_instances,
        calculated_average_instances,
        abs_tol=0.000001,
    ):

        raise ValueError(
            "Average instance count is inconsistent "
            "with simulated instance hours."
        )

    if average_instances > peak_instances:

        raise ValueError(
            "Average instance count cannot exceed "
            "peak instance count."
        )

    # -----------------------------------------------------
    # Normalize To Monthly Instance Hours
    # -----------------------------------------------------

    hours_per_month = assumptions[
        "hours_per_month"
    ]

    fixed_monthly_instance_hours = (
        fixed_instance_count
        * hours_per_month
    )

    scaled_monthly_instance_hours = (
        simulated_instance_hours
        / simulation_hours
        * hours_per_month
    )

    # -----------------------------------------------------
    # Calculate Monthly Costs
    # -----------------------------------------------------

    current_monthly_cost = (
        fixed_monthly_instance_hours
        * hourly_rate
    )

    scaled_compute_cost = (
        scaled_monthly_instance_hours
        * hourly_rate
    )

    optimized_monthly_cost = (
        scaled_compute_cost
        + additional_monthly_scaling_cost
    )

    savings = calculate_savings(
        current_monthly_cost,
        optimized_monthly_cost,
    )

    # -----------------------------------------------------
    # Evaluate Eligibility
    # -----------------------------------------------------

    rejection_reasons = []

    if total_requests <= 0:

        rejection_reasons.append(
            "Simulation contains no workload demand."
        )

    if fixed_instance_count < peak_required_instances:

        rejection_reasons.append(
            "Fixed infrastructure does not satisfy "
            "the simulated peak capacity requirement. "
            "The baseline is not an equivalent "
            "performance comparison."
        )

    if unmet_requests > rules[
        "maximum_unmet_requests"
    ]:

        rejection_reasons.append(
            "Scaled infrastructure produces "
            "unmet workload requests."
        )

    if success_rate < rules[
        "minimum_request_success_rate_percentage"
    ]:

        rejection_reasons.append(
            "Request success rate is below "
            "the configured minimum."
        )

    if peak_utilization > rules[
        "target_utilization_percentage"
    ]:

        rejection_reasons.append(
            "Peak utilization exceeds the "
            "configured target."
        )

    if scaling_limit_days > 0:

        rejection_reasons.append(
            "Infrastructure scaling limits were "
            "reached during the simulation."
        )

    if target_exceeded_days > 0:

        rejection_reasons.append(
            "Target utilization was exceeded "
            "during the simulation."
        )

    if savings["monthly_savings"] <= 0:

        rejection_reasons.append(
            "Scaling does not provide positive "
            "monthly savings after additional costs."
        )

    eligible = len(rejection_reasons) == 0

    # -----------------------------------------------------
    # Construct Justification
    # -----------------------------------------------------

    justification = (
        f"Workload scenario: {scenario}. "
        f"Simulation duration: {simulation_days} days. "
        f"Fixed infrastructure: "
        f"{fixed_instance_count} instances. "
        f"Average scaled infrastructure: "
        f"{average_instances:.2f} instances. "
        f"Peak scaled infrastructure: "
        f"{peak_instances} instances. "
        f"Total workload requests: "
        f"{total_requests:,}. "
        f"Request success rate: "
        f"{success_rate:.2f}%. "
        f"Unmet requests: {unmet_requests:,}."
    )

    if not eligible:

        justification += (
            " Eligibility restrictions: "
            + " ".join(rejection_reasons)
        )

    performance_considerations = (
        "The simulation assumes infrastructure capacity "
        "can be adjusted according to daily workload demand. "
        "Actual autoscaling introduces instance startup "
        "delays, health checks, cooldown periods, "
        "load-balancing requirements, and potential "
        "short-term capacity shortages. "
        "Validate scaling policies using load tests "
        "and representative traffic patterns. "
        "The supplied additional monthly scaling cost "
        "should include incremental load-balancer and "
        "other scaling-related expenditure. "
        "Monthly costs are normalized to 730 hours "
        "using average simulated instance consumption. "
        "Unchanged service costs are excluded from "
        "this compute-focused comparison."
    )

    # -----------------------------------------------------
    # Generate Recommendation
    # -----------------------------------------------------

    recommendation = create_recommendation(
        recommendation_id=f"SCALING-{resource_id}",
        category="Infrastructure Scaling",
        service="AmazonEC2",
        resource_id=resource_id,
        title=(
            "Replace fixed EC2 capacity "
            "with workload-based scaling"
        ),
        current_monthly_cost=current_monthly_cost,
        optimized_monthly_cost=optimized_monthly_cost,
        justification=justification,
        performance_considerations=(
            performance_considerations
        ),
        implementation_risk="Medium",
        pricing_source=pricing_source,
        evidence_source=evidence_source,
        eligible=eligible,
        conflict_group=f"{resource_id}-compute",
    )

    recommendation.update({
        "Workload Scenario": scenario,
        "Simulation Days": simulation_days,
        "Fixed Instance Count": fixed_instance_count,
        "Average Scaled Instances": average_instances,
        "Peak Scaled Instances": peak_instances,
        "Peak Required Instances": peak_required_instances,
        "Fixed Monthly Instance Hours": (
            fixed_monthly_instance_hours
        ),
        "Scaled Monthly Instance Hours": (
            scaled_monthly_instance_hours
        ),
        "Scaled Compute Cost (USD)": scaled_compute_cost,
        "Additional Scaling Cost (USD)": (
            additional_monthly_scaling_cost
        ),
        "Total Requests": total_requests,
        "Served Requests": served_requests,
        "Unmet Requests": unmet_requests,
        "Request Success Rate (%)": success_rate,
        "Peak Utilization (%)": peak_utilization,
        "Scaling Limit Days": scaling_limit_days,
        "Target Exceeded Days": target_exceeded_days,
        "Eligibility Restrictions": " ".join(
            rejection_reasons
        ),
    })

    return recommendation


# ---------------------------------------------------------
# Recommendation Aggregation and Conflict Resolution
# ---------------------------------------------------------

def aggregate_recommendations(
    recommendations,
    baseline_monthly_cost,
    maximum_implementation_risk="High",
):

    assumptions = load_optimization_assumptions()

    target_percentage = assumptions[
        "optimization_target_percentage"
    ]

    # -----------------------------------------------------
    # Validate Inputs
    # -----------------------------------------------------

    if (
        isinstance(baseline_monthly_cost, bool)
        or not isinstance(
            baseline_monthly_cost,
            (int, float),
        )
        or not math.isfinite(baseline_monthly_cost)
        or baseline_monthly_cost <= 0
    ):

        raise ValueError(
            "Baseline monthly cost must be a "
            "finite, positive number."
        )

    if not isinstance(recommendations, list):

        raise ValueError(
            "Recommendations must be supplied as a list."
        )

    risk_levels = {
        "Low": 1,
        "Medium": 2,
        "High": 3,
    }

    if maximum_implementation_risk not in risk_levels:

        raise ValueError(
            "Maximum implementation risk must be "
            "Low, Medium, or High."
        )

    maximum_risk_score = risk_levels[
        maximum_implementation_risk
    ]

    required_fields = [
        "Recommendation ID",
        "Category",
        "Service",
        "Resource ID",
        "Recommendation",
        "Current Monthly Cost (USD)",
        "Optimized Monthly Cost (USD)",
        "Monthly Savings (USD)",
        "Annual Savings (USD)",
        "Priority",
        "Implementation Risk",
        "Eligible",
        "Actionable",
        "Conflict Group",
    ]

    seen_ids = set()

    group_baselines = {}

    evaluated = []

    # -----------------------------------------------------
    # Evaluate Recommendation Eligibility
    # -----------------------------------------------------

    for recommendation in recommendations:

        if not isinstance(recommendation, dict):

            raise ValueError(
                "Each recommendation must be a dictionary."
            )

        missing_fields = [
            field
            for field in required_fields
            if field not in recommendation
        ]

        if missing_fields:

            raise ValueError(
                "Missing recommendation fields: "
                + ", ".join(missing_fields)
            )

        item = recommendation.copy()

        recommendation_id = item["Recommendation ID"]

        if (
            not isinstance(recommendation_id, str)
            or not recommendation_id.strip()
        ):

            raise ValueError(
                "Recommendation ID must be a "
                "non-empty string."
            )

        if recommendation_id in seen_ids:

            raise ValueError(
                f"Duplicate recommendation ID: "
                f"{recommendation_id}"
            )

        seen_ids.add(recommendation_id)

        risk = item["Implementation Risk"]

        if risk not in risk_levels:

            raise ValueError(
                f"Invalid implementation risk: {risk}"
            )

        for field in ["Eligible", "Actionable"]:

            if not isinstance(item[field], bool):

                raise ValueError(
                    f"{field} must be a boolean."
                )

        savings = calculate_savings(
            item["Current Monthly Cost (USD)"],
            item["Optimized Monthly Cost (USD)"],
        )

        for field, expected in [
            (
                "Monthly Savings (USD)",
                savings["monthly_savings"],
            ),
            (
                "Annual Savings (USD)",
                savings["annual_savings"],
            ),
        ]:

            if not math.isclose(
                item[field],
                expected,
                abs_tol=0.000001,
            ):

                raise ValueError(
                    f"Inconsistent {field} for "
                    f"{recommendation_id}."
                )

        # -------------------------------------------------
        # Validate Conflict Group Baselines
        # -------------------------------------------------

        conflict_group = item["Conflict Group"]

        if conflict_group is None:

            conflict_group = (
                f"{item['Service']}-"
                f"{item['Resource ID']}"
            )

        if (
            not isinstance(conflict_group, str)
            or not conflict_group.strip()
        ):

            raise ValueError(
                "Conflict group must be a "
                "non-empty string."
            )

        item["Conflict Group"] = conflict_group

        current_cost = item[
            "Current Monthly Cost (USD)"
        ]

        if conflict_group in group_baselines:

            if not math.isclose(
                group_baselines[conflict_group],
                current_cost,
                abs_tol=0.000001,
            ):

                raise ValueError(
                    "Recommendations in conflict group "
                    f"{conflict_group} have inconsistent "
                    "baseline costs."
                )

        else:

            group_baselines[conflict_group] = current_cost

        # -------------------------------------------------
        # Assign Initial Selection Status
        # -------------------------------------------------

        item["Selected"] = False

        if (
            not item["Eligible"]
            or not item["Actionable"]
            or savings["monthly_savings"] <= 0
        ):

            item["Selection Status"] = "Ineligible"

            item["Selection Reason"] = (
                "Recommendation does not satisfy "
                "eligibility or financial requirements."
            )

        elif risk_levels[risk] > maximum_risk_score:

            item["Selection Status"] = "Risk Excluded"

            item["Selection Reason"] = (
                "Implementation risk exceeds "
                "the selected risk tolerance."
            )

        else:

            item["Selection Status"] = "Candidate"

            item["Selection Reason"] = (
                "Eligible for conflict resolution."
            )

        evaluated.append(item)

    # -----------------------------------------------------
    # Validate Baseline Coverage
    # -----------------------------------------------------

    analyzed_baseline_cost = sum(
        group_baselines.values()
    )

    if (
        analyzed_baseline_cost
        > baseline_monthly_cost + 0.000001
    ):

        raise ValueError(
            "Combined resource baseline costs exceed "
            "the supplied infrastructure baseline."
        )

    # -----------------------------------------------------
    # Rank Eligible Recommendations
    # -----------------------------------------------------

    candidates = [
        item
        for item in evaluated
        if item["Selection Status"] == "Candidate"
    ]

    candidates.sort(
        key=lambda item: (
            -item["Monthly Savings (USD)"],
            risk_levels[item["Implementation Risk"]],
            item["Recommendation ID"],
        )
    )

    selected_groups = {}

    selected_recommendations = []

    # -----------------------------------------------------
    # Resolve Overlapping Recommendations
    # -----------------------------------------------------

    for item in candidates:

        group = item["Conflict Group"]

        if group in selected_groups:

            item["Selection Status"] = (
                "Alternative Excluded"
            )

            item["Selection Reason"] = (
                "Overlapping savings with selected "
                f"recommendation: "
                f"{selected_groups[group]}"
            )

            continue

        item["Selected"] = True

        item["Selection Status"] = "Selected"

        item["Selection Reason"] = (
            "Highest monthly savings among eligible "
            "recommendations in this conflict group."
        )

        selected_groups[group] = item[
            "Recommendation ID"
        ]

        selected_recommendations.append(item)

    # -----------------------------------------------------
    # Calculate Consolidated Savings
    # -----------------------------------------------------

    monthly_savings = sum(
        item["Monthly Savings (USD)"]
        for item in selected_recommendations
    )

    annual_savings = sum(
        item["Annual Savings (USD)"]
        for item in selected_recommendations
    )

    first_year_net_savings = sum(
        item.get(
            "First Year Savings (USD)",
            item["Annual Savings (USD)"],
        )
        for item in selected_recommendations
    )

    transition_costs = sum(
        item.get("Transition Cost (USD)", 0)
        for item in selected_recommendations
    )

    optimized_monthly_cost = (
        baseline_monthly_cost
        - monthly_savings
    )

    savings_percentage = (
        monthly_savings
        / baseline_monthly_cost
        * 100
    )

    # -----------------------------------------------------
    # Evaluate Optimization Target
    # -----------------------------------------------------

    target_monthly_savings = (
        baseline_monthly_cost
        * target_percentage
        / 100
    )

    target_achieved = (
        monthly_savings
        >= target_monthly_savings - 0.000001
    )

    remaining_target_savings = max(
        0,
        target_monthly_savings - monthly_savings,
    )

    target_progress_percentage = (
        monthly_savings
        / target_monthly_savings
        * 100
        if target_monthly_savings > 0
        else 100
    )

    # -----------------------------------------------------
    # Calculate Recommendation Statistics
    # -----------------------------------------------------

    alternative_count = sum(
        item["Selection Status"] == "Alternative Excluded"
        for item in evaluated
    )

    ineligible_count = sum(
        item["Selection Status"] == "Ineligible"
        for item in evaluated
    )

    risk_excluded_count = sum(
        item["Selection Status"] == "Risk Excluded"
        for item in evaluated
    )

    # -----------------------------------------------------
    # Generate Consolidated Result
    # -----------------------------------------------------

    return {
        "baseline_monthly_cost": baseline_monthly_cost,
        "analyzed_baseline_cost": analyzed_baseline_cost,
        "unanalyzed_baseline_cost": max(
            0,
            baseline_monthly_cost - analyzed_baseline_cost,
        ),
        "optimized_monthly_cost": optimized_monthly_cost,
        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "first_year_net_savings": first_year_net_savings,
        "transition_costs": transition_costs,
        "savings_percentage": savings_percentage,
        "target_percentage": target_percentage,
        "target_monthly_savings": target_monthly_savings,
        "target_achieved": target_achieved,
        "remaining_target_savings": remaining_target_savings,
        "target_progress_percentage": (
            target_progress_percentage
        ),
        "maximum_implementation_risk": (
            maximum_implementation_risk
        ),
        "total_recommendations": len(evaluated),
        "selected_count": len(selected_recommendations),
        "alternative_count": alternative_count,
        "ineligible_count": ineligible_count,
        "risk_excluded_count": risk_excluded_count,
        "recommendations": pd.DataFrame(evaluated),
        "selected_recommendations": pd.DataFrame(
            selected_recommendations
        ),
    }
