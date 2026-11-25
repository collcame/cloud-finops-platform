import json
import math

from pathlib import Path
from numbers import Real

import numpy as np
import pandas as pd

from services.estimation_service import (
    load_pricing_data,
    find_floci_price,
    resolve_price
)


# ---------------------------------------------------------
# Constants
# ---------------------------------------------------------

ASSUMPTIONS_PATH = Path(
    "data/storage_assumptions.json"
)

RESOURCES_PATH = Path(
    "data/storage_resources.json"
)

SUPPORTED_STORAGE_CLASSES = [
    "STANDARD",
    "STANDARD_IA",
    "GLACIER_IR",
    "GLACIER",
    "DEEP_ARCHIVE"
]

SUPPORTED_BACKUP_RESOURCE_TYPES = [
    "RDS",
    "EBS",
    "EFS",
    "S3",
    "DynamoDB"
]


# ---------------------------------------------------------
# General Validation Helpers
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
            f"{name} must be numeric, not boolean."
        )

    if not isinstance(value, Real):

        raise ValueError(
            f"{name} must be numeric."
        )

    if not math.isfinite(value):

        raise ValueError(
            f"{name} must be finite."
        )

    if integer and not float(value).is_integer():

        raise ValueError(
            f"{name} must be an integer."
        )

    if minimum is not None and value < minimum:

        raise ValueError(
            f"{name} must be at least {minimum}."
        )

    if maximum is not None and value > maximum:

        raise ValueError(
            f"{name} must not exceed {maximum}."
        )

    return int(value) if integer else float(value)


def validate_text(value, name):

    if not isinstance(value, str) or not value.strip():

        raise ValueError(
            f"{name} must be a non-empty string."
        )

    return value.strip()


def validate_boolean(value, name):

    if not isinstance(value, bool):

        raise ValueError(
            f"{name} must be a boolean."
        )

    return value


def validate_required_fields(data, fields, name):

    if not isinstance(data, dict):

        raise ValueError(
            f"{name} must be a dictionary."
        )

    missing = [
        field
        for field in fields
        if field not in data
    ]

    if missing:

        raise ValueError(
            f"{name} is missing required fields: "
            f"{', '.join(missing)}"
        )


def load_json_file(path):

    path = Path(path)

    if not path.exists():

        raise FileNotFoundError(
            f"Required JSON file not found: {path}"
        )

    try:

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    except json.JSONDecodeError as error:

        raise ValueError(
            f"Invalid JSON file: {path}"
        ) from error


# ---------------------------------------------------------
# Storage Assumptions Validation
# ---------------------------------------------------------

def validate_storage_assumptions(assumptions):

    validate_required_fields(
        assumptions,
        [
            "currency",
            "source",
            "verified_live_pricing",
            "reference_region",
            "days_per_month",
            "months_per_year",
            "storage_classes",
            "transition_cost_per_1000_objects",
            "backup_pricing",
            "lifecycle_policy",
            "backup_policy",
            "optimization_constraints"
        ],
        "Storage assumptions"
    )

    if assumptions["currency"] != "USD":

        raise ValueError(
            "Storage calculations currently support USD only."
        )

    validate_text(
        assumptions["source"],
        "Assumptions source"
    )

    validate_text(
        assumptions["reference_region"],
        "Reference region"
    )

    validate_boolean(
        assumptions["verified_live_pricing"],
        "Verified live pricing"
    )

    validate_numeric(
        assumptions["days_per_month"],
        "Days per month",
        minimum=1,
        integer=True
    )

    validate_numeric(
        assumptions["months_per_year"],
        "Months per year",
        minimum=1,
        integer=True
    )

    # -----------------------------------------------------
    # Storage Classes
    # -----------------------------------------------------

    storage_classes = assumptions["storage_classes"]

    validate_required_fields(
        storage_classes,
        SUPPORTED_STORAGE_CLASSES,
        "Storage classes"
    )

    for storage_class in SUPPORTED_STORAGE_CLASSES:

        settings = storage_classes[storage_class]

        validate_required_fields(
            settings,
            [
                "display_name",
                "storage_per_gb_month",
                "retrieval_per_gb",
                "minimum_storage_days",
                "minimum_billable_object_size_kb",
                "immediate_access"
            ],
            storage_class
        )

        validate_text(
            settings["display_name"],
            f"{storage_class} display name"
        )

        for field in [
            "storage_per_gb_month",
            "retrieval_per_gb"
        ]:

            validate_numeric(
                settings[field],
                f"{storage_class} {field}",
                minimum=0
            )

        for field in [
            "minimum_storage_days",
            "minimum_billable_object_size_kb"
        ]:

            validate_numeric(
                settings[field],
                f"{storage_class} {field}",
                minimum=0,
                integer=True
            )

        validate_boolean(
            settings["immediate_access"],
            f"{storage_class} immediate access"
        )

    # -----------------------------------------------------
    # Transition Pricing
    # -----------------------------------------------------

    transition_rates = assumptions[
        "transition_cost_per_1000_objects"
    ]

    validate_required_fields(
        transition_rates,
        [
            storage_class
            for storage_class in SUPPORTED_STORAGE_CLASSES
            if storage_class != "STANDARD"
        ],
        "Transition pricing"
    )

    for storage_class, rate in transition_rates.items():

        if storage_class not in SUPPORTED_STORAGE_CLASSES:

            raise ValueError(
                f"Unsupported transition class: "
                f"{storage_class}"
            )

        validate_numeric(
            rate,
            f"{storage_class} transition rate",
            minimum=0
        )

    # -----------------------------------------------------
    # Backup Pricing
    # -----------------------------------------------------

    backup_pricing = assumptions["backup_pricing"]

    validate_required_fields(
        backup_pricing,
        [
            "warm_storage_per_gb_month",
            "cold_storage_per_gb_month",
            "warm_restore_per_gb",
            "cold_restore_per_gb",
            "minimum_cold_storage_days"
        ],
        "Backup pricing"
    )

    for field in [
        "warm_storage_per_gb_month",
        "cold_storage_per_gb_month",
        "warm_restore_per_gb",
        "cold_restore_per_gb"
    ]:

        validate_numeric(
            backup_pricing[field],
            field,
            minimum=0
        )

    validate_numeric(
        backup_pricing["minimum_cold_storage_days"],
        "Minimum cold storage days",
        minimum=1,
        integer=True
    )

    # -----------------------------------------------------
    # Lifecycle Policy
    # -----------------------------------------------------

    lifecycle = assumptions["lifecycle_policy"]

    validate_required_fields(
        lifecycle,
        [
            "infrequent_access_after_days",
            "archive_after_days",
            "deep_archive_after_days"
        ],
        "Lifecycle policy"
    )

    for field in [
        "infrequent_access_after_days",
        "archive_after_days",
        "deep_archive_after_days"
    ]:

        validate_numeric(
            lifecycle[field],
            field,
            minimum=1,
            integer=True
        )

    if not (
        lifecycle["infrequent_access_after_days"]
        < lifecycle["archive_after_days"]
        < lifecycle["deep_archive_after_days"]
    ):

        raise ValueError(
            "Lifecycle transition ages must be "
            "strictly increasing."
        )

    # -----------------------------------------------------
    # Backup Policy
    # -----------------------------------------------------

    backup_policy = assumptions["backup_policy"]

    validate_required_fields(
        backup_policy,
        [
            "default_retention_days",
            "minimum_retention_days",
            "default_backup_interval_hours",
            "default_daily_change_percentage",
            "default_cold_transition_days"
        ],
        "Backup policy"
    )

    for field in [
        "default_retention_days",
        "minimum_retention_days",
        "default_cold_transition_days"
    ]:

        validate_numeric(
            backup_policy[field],
            field,
            minimum=1,
            integer=True
        )

    validate_numeric(
        backup_policy["default_backup_interval_hours"],
        "Default backup interval",
        minimum=1,
        maximum=24,
        integer=True
    )

    validate_numeric(
        backup_policy["default_daily_change_percentage"],
        "Default daily change percentage",
        minimum=0,
        maximum=100
    )

    if (
        backup_policy["default_retention_days"]
        < backup_policy["minimum_retention_days"]
    ):

        raise ValueError(
            "Default backup retention cannot be "
            "below minimum retention."
        )

    # -----------------------------------------------------
    # Optimization Constraints
    # -----------------------------------------------------

    constraints = assumptions[
        "optimization_constraints"
    ]

    boolean_fields = [
        "preserve_required_retention",
        "preserve_recovery_requirements",
        "preserve_immediate_access_requirements",
        "account_for_retrieval_costs",
        "account_for_transition_costs",
        "account_for_minimum_storage_duration",
        "require_production_validation"
    ]

    validate_required_fields(
        constraints,
        [
            "minimum_savings_percentage",
            "maximum_payback_months"
        ] + boolean_fields,
        "Optimization constraints"
    )

    validate_numeric(
        constraints["minimum_savings_percentage"],
        "Minimum savings percentage",
        minimum=0,
        maximum=100
    )

    validate_numeric(
        constraints["maximum_payback_months"],
        "Maximum payback months",
        minimum=0
    )

    for field in boolean_fields:

        validate_boolean(
            constraints[field],
            field
        )

    return assumptions


def load_storage_assumptions(
    path=ASSUMPTIONS_PATH
):

    assumptions = load_json_file(path)

    return validate_storage_assumptions(
        assumptions
    )


# ---------------------------------------------------------
# Object Age Distribution Validation
# ---------------------------------------------------------

def validate_object_age_distribution(distribution):

    if not isinstance(distribution, list):

        raise ValueError(
            "Object age distribution must be a list."
        )

    if not distribution:

        raise ValueError(
            "Object age distribution cannot be empty."
        )

    ages = []

    storage_total = 0

    retrieval_total = 0

    for index, cohort in enumerate(distribution):

        name = f"Object age cohort {index + 1}"

        validate_required_fields(
            cohort,
            [
                "minimum_age_days",
                "storage_percentage",
                "retrieval_percentage"
            ],
            name
        )

        age = validate_numeric(
            cohort["minimum_age_days"],
            f"{name} minimum age",
            minimum=0,
            integer=True
        )

        storage_percentage = validate_numeric(
            cohort["storage_percentage"],
            f"{name} storage percentage",
            minimum=0,
            maximum=100
        )

        retrieval_percentage = validate_numeric(
            cohort["retrieval_percentage"],
            f"{name} retrieval percentage",
            minimum=0,
            maximum=100
        )

        if (
            storage_percentage == 0
            and retrieval_percentage > 0
        ):

            raise ValueError(
                "A cohort without stored data cannot "
                "have retrieval activity."
            )

        ages.append(age)

        storage_total += storage_percentage

        retrieval_total += retrieval_percentage

    if len(ages) != len(set(ages)):

        raise ValueError(
            "Object age cohorts must have unique ages."
        )

    if ages != sorted(ages):

        raise ValueError(
            "Object age cohorts must be sorted "
            "by ascending age."
        )

    if not math.isclose(
        storage_total,
        100,
        abs_tol=1e-6
    ):

        raise ValueError(
            "Storage percentages must total 100."
        )

    if not math.isclose(
        retrieval_total,
        100,
        abs_tol=1e-6
    ):

        raise ValueError(
            "Retrieval percentages must total 100."
        )

    return distribution


# ---------------------------------------------------------
# S3 Storage Resource Validation
# ---------------------------------------------------------

def validate_storage_resource(resource):

    validate_required_fields(
        resource,
        [
            "resource_id",
            "resource_name",
            "department",
            "environment",
            "region",
            "storage_class",
            "storage_gb",
            "object_count",
            "monthly_retrieval_gb",
            "required_retention_days",
            "immediate_access_required",
            "object_age_distribution"
        ],
        "Storage resource"
    )

    for field in [
        "resource_id",
        "resource_name",
        "department",
        "environment",
        "region"
    ]:

        validate_text(
            resource[field],
            field
        )

    if (
        resource["storage_class"]
        not in SUPPORTED_STORAGE_CLASSES
    ):

        raise ValueError(
            f"Unsupported storage class: "
            f"{resource['storage_class']}"
        )

    validate_numeric(
        resource["storage_gb"],
        "Storage size",
        minimum=0
    )

    validate_numeric(
        resource["object_count"],
        "Object count",
        minimum=0,
        integer=True
    )

    validate_numeric(
        resource["monthly_retrieval_gb"],
        "Monthly retrieval volume",
        minimum=0
    )

    validate_numeric(
        resource["required_retention_days"],
        "Required retention",
        minimum=1,
        integer=True
    )

    validate_boolean(
        resource["immediate_access_required"],
        "Immediate access requirement"
    )

    if (
        resource["storage_gb"] > 0
        and resource["object_count"] == 0
    ):

        raise ValueError(
            "Non-empty storage must contain objects."
        )

    if (
        resource["storage_gb"] == 0
        and resource["monthly_retrieval_gb"] > 0
    ):

        raise ValueError(
            "Empty storage cannot have retrieval activity."
        )

    validate_object_age_distribution(
        resource["object_age_distribution"]
    )

    return resource


# ---------------------------------------------------------
# Backup Resource Validation
# ---------------------------------------------------------

def validate_backup_resource(resource):

    validate_required_fields(
        resource,
        [
            "resource_id",
            "resource_name",
            "protected_resource_type",
            "department",
            "environment",
            "region",
            "protected_data_gb",
            "daily_change_percentage",
            "current_retention_days",
            "required_retention_days",
            "current_backup_interval_hours",
            "required_rpo_hours",
            "required_rto_hours",
            "current_cold_transition_days",
            "cold_storage_allowed",
            "monthly_restore_gb"
        ],
        "Backup resource"
    )

    for field in [
        "resource_id",
        "resource_name",
        "department",
        "environment",
        "region"
    ]:

        validate_text(
            resource[field],
            field
        )

    if (
        resource["protected_resource_type"]
        not in SUPPORTED_BACKUP_RESOURCE_TYPES
    ):

        raise ValueError(
            f"Unsupported backup resource type: "
            f"{resource['protected_resource_type']}"
        )

    validate_numeric(
        resource["protected_data_gb"],
        "Protected data size",
        minimum=0
    )

    validate_numeric(
        resource["daily_change_percentage"],
        "Daily change percentage",
        minimum=0,
        maximum=100
    )

    for field in [
        "current_retention_days",
        "required_retention_days"
    ]:

        validate_numeric(
            resource[field],
            field,
            minimum=1,
            integer=True
        )

    validate_numeric(
        resource["current_backup_interval_hours"],
        "Current backup interval",
        minimum=1,
        maximum=24,
        integer=True
    )

    validate_numeric(
        resource["required_rpo_hours"],
        "Required RPO",
        minimum=1
    )

    validate_numeric(
        resource["required_rto_hours"],
        "Required RTO",
        minimum=1
    )

    validate_numeric(
        resource["monthly_restore_gb"],
        "Monthly restore volume",
        minimum=0
    )

    validate_boolean(
        resource["cold_storage_allowed"],
        "Cold storage allowed"
    )

    transition_days = resource[
        "current_cold_transition_days"
    ]

    if transition_days is not None:

        validate_numeric(
            transition_days,
            "Current cold transition days",
            minimum=1,
            integer=True
        )

        if (
            transition_days
            >= resource["current_retention_days"]
        ):

            raise ValueError(
                "Cold transition must occur before "
                "backup expiration."
            )

    if (
        resource["protected_data_gb"] == 0
        and resource["monthly_restore_gb"] > 0
    ):

        raise ValueError(
            "An empty protected resource cannot "
            "have restore activity."
        )

    return resource


# ---------------------------------------------------------
# Complete Inventory Validation
# ---------------------------------------------------------

def validate_storage_inventory(inventory):

    validate_required_fields(
        inventory,
        [
            "organization",
            "currency",
            "source",
            "region",
            "storage_resources",
            "backup_resources"
        ],
        "Storage inventory"
    )

    for field in [
        "organization",
        "source",
        "region"
    ]:

        validate_text(
            inventory[field],
            field
        )

    if inventory["currency"] != "USD":

        raise ValueError(
            "Storage inventory currency must be USD."
        )

    storage_resources = inventory[
        "storage_resources"
    ]

    backup_resources = inventory[
        "backup_resources"
    ]

    if not isinstance(storage_resources, list):

        raise ValueError(
            "Storage resources must be a list."
        )

    if not isinstance(backup_resources, list):

        raise ValueError(
            "Backup resources must be a list."
        )

    resource_ids = set()

    for resource in storage_resources:

        validate_storage_resource(resource)

        resource_id = resource["resource_id"].strip()

        if resource_id in resource_ids:

            raise ValueError(
                f"Duplicate resource ID: {resource_id}"
            )

        resource_ids.add(resource_id)

    for resource in backup_resources:

        validate_backup_resource(resource)

        resource_id = resource["resource_id"].strip()

        if resource_id in resource_ids:

            raise ValueError(
                f"Duplicate resource ID: {resource_id}"
            )

        resource_ids.add(resource_id)

    return inventory


def load_storage_resources(
    path=RESOURCES_PATH
):

    inventory = load_json_file(path)

    return validate_storage_inventory(
        inventory
    )


# ---------------------------------------------------------
# Inventory Summary
# ---------------------------------------------------------

def summarize_storage_inventory(inventory=None):

    if inventory is None:

        inventory = load_storage_resources()

    validate_storage_inventory(inventory)

    storage_resources = inventory[
        "storage_resources"
    ]

    backup_resources = inventory[
        "backup_resources"
    ]

    all_resources = (
        storage_resources + backup_resources
    )

    departments = sorted({
        resource["department"]
        for resource in all_resources
    })

    regions = sorted({
        resource["region"]
        for resource in all_resources
    })

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],
        "storage_resource_count": len(
            storage_resources
        ),
        "backup_resource_count": len(
            backup_resources
        ),
        "total_resource_count": len(
            all_resources
        ),
        "total_storage_gb": sum(
            resource["storage_gb"]
            for resource in storage_resources
        ),
        "total_object_count": sum(
            resource["object_count"]
            for resource in storage_resources
        ),
        "total_monthly_retrieval_gb": sum(
            resource["monthly_retrieval_gb"]
            for resource in storage_resources
        ),
        "total_protected_data_gb": sum(
            resource["protected_data_gb"]
            for resource in backup_resources
        ),
        "total_monthly_restore_gb": sum(
            resource["monthly_restore_gb"]
            for resource in backup_resources
        ),
        "immediate_access_resource_count": sum(
            resource["immediate_access_required"]
            for resource in storage_resources
        ),
        "cold_storage_allowed_backup_count": sum(
            resource["cold_storage_allowed"]
            for resource in backup_resources
        ),
        "department_count": len(departments),
        "region_count": len(regions),
        "departments": departments,
        "regions": regions
    }

# ---------------------------------------------------------
# Storage Pricing Resolution
# ---------------------------------------------------------

def get_storage_class_price(
    storage_class,
    region="us-east-1",
    storage_gb=0,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_storage_assumptions()

    if storage_class not in SUPPORTED_STORAGE_CLASSES:

        raise ValueError(
            f"Unsupported storage class: {storage_class}"
        )

    validate_text(region, "Region")

    validate_numeric(
        storage_gb,
        "Storage volume",
        minimum=0
    )

    settings = assumptions["storage_classes"][
        storage_class
    ]

    if pricing_data is None:

        pricing_data = load_pricing_data()

    if not isinstance(pricing_data, pd.DataFrame):

        raise ValueError(
            "Pricing data must be a DataFrame."
        )

    floci_price = None

    warnings = []

    # Only use the verified Standard storage tier
    # available in our cached Floci pricing data.

    if (
        storage_class == "STANDARD"
        and storage_gb <= 51200
        and not pricing_data.empty
    ):

        floci_price = find_floci_price(
            pricing_data,
            service="AmazonS3",
            region=region,
            unit="GB-Mo",
            description_contains="first 50 TB"
        )

    resolved = resolve_price(
        floci_price,
        settings["storage_per_gb_month"]
    )

    if floci_price is None:

        warnings.append(
            f"{storage_class} uses illustrative "
            "storage pricing."
        )

        if region != assumptions["reference_region"]:

            warnings.append(
                "Illustrative pricing is based on "
                f"{assumptions['reference_region']} "
                f"rather than {region}."
            )

    if (
        storage_class == "STANDARD"
        and storage_gb > 51200
    ):

        warnings.append(
            "Storage exceeds the verified first "
            "50 TB pricing tier. Tiered pricing "
            "is not modeled."
        )

    return {
        "storage_class": storage_class,
        "display_name": settings["display_name"],
        "region": region,
        "storage_rate": resolved["rate"],
        "retrieval_rate": settings["retrieval_per_gb"],
        "minimum_storage_days": (
            settings["minimum_storage_days"]
        ),
        "minimum_billable_object_size_kb": (
            settings[
                "minimum_billable_object_size_kb"
            ]
        ),
        "immediate_access": settings["immediate_access"],
        "pricing_source": resolved["source"],
        "retrieval_pricing_source": (
            "Illustrative Pricing Assumption"
        ),
        "warnings": warnings
    }


# ---------------------------------------------------------
# Object Size and Billable Storage
# ---------------------------------------------------------

def calculate_billable_storage(
    storage_gb,
    object_count,
    minimum_object_size_kb=0
):

    storage_gb = validate_numeric(
        storage_gb,
        "Storage volume",
        minimum=0
    )

    object_count = validate_numeric(
        object_count,
        "Object count",
        minimum=0,
        integer=True
    )

    minimum_object_size_kb = validate_numeric(
        minimum_object_size_kb,
        "Minimum object size",
        minimum=0
    )

    if storage_gb > 0 and object_count == 0:

        raise ValueError(
            "Non-empty storage must contain objects."
        )

    kb_per_gb = 1024 * 1024

    average_object_size_kb = (
        storage_gb * kb_per_gb / object_count
        if object_count > 0
        else 0
    )

    minimum_billable_storage_gb = (
        object_count
        * minimum_object_size_kb
        / kb_per_gb
    )

    billable_storage_gb = max(
        storage_gb,
        minimum_billable_storage_gb
    )

    additional_billable_gb = (
        billable_storage_gb - storage_gb
    )

    overhead_percentage = (
        additional_billable_gb
        / storage_gb
        * 100
        if storage_gb > 0
        else None
    )

    return {
        "actual_storage_gb": storage_gb,
        "object_count": object_count,
        "average_object_size_kb": (
            average_object_size_kb
        ),
        "minimum_object_size_kb": (
            minimum_object_size_kb
        ),
        "minimum_billable_storage_gb": (
            minimum_billable_storage_gb
        ),
        "billable_storage_gb": billable_storage_gb,
        "additional_billable_gb": (
            additional_billable_gb
        ),
        "billing_overhead_percentage": (
            overhead_percentage
        ),
        "minimum_size_charge_applied": (
            additional_billable_gb > 0
        )
    }


# ---------------------------------------------------------
# Storage Class Cost Calculation
# ---------------------------------------------------------

def calculate_storage_class_cost(
    storage_gb,
    object_count,
    monthly_retrieval_gb,
    storage_class,
    region="us-east-1",
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_storage_assumptions()

    monthly_retrieval_gb = validate_numeric(
        monthly_retrieval_gb,
        "Monthly retrieval volume",
        minimum=0
    )

    if storage_gb == 0 and monthly_retrieval_gb > 0:

        raise ValueError(
            "Empty storage cannot have retrieval activity."
        )

    pricing = get_storage_class_price(
        storage_class=storage_class,
        region=region,
        storage_gb=storage_gb,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    billing = calculate_billable_storage(
        storage_gb=storage_gb,
        object_count=object_count,
        minimum_object_size_kb=pricing[
            "minimum_billable_object_size_kb"
        ]
    )

    monthly_storage_cost = (
        billing["billable_storage_gb"]
        * pricing["storage_rate"]
    )

    monthly_retrieval_cost = (
        monthly_retrieval_gb
        * pricing["retrieval_rate"]
    )

    monthly_total_cost = (
        monthly_storage_cost
        + monthly_retrieval_cost
    )

    annual_total_cost = (
        monthly_total_cost
        * assumptions["months_per_year"]
    )

    minimum_size_overhead_cost = (
        billing["additional_billable_gb"]
        * pricing["storage_rate"]
    )

    return {
        "storage_class": storage_class,
        "display_name": pricing["display_name"],
        "region": region,
        "actual_storage_gb": (
            billing["actual_storage_gb"]
        ),
        "billable_storage_gb": (
            billing["billable_storage_gb"]
        ),
        "object_count": billing["object_count"],
        "average_object_size_kb": (
            billing["average_object_size_kb"]
        ),
        "monthly_retrieval_gb": monthly_retrieval_gb,
        "storage_rate": pricing["storage_rate"],
        "retrieval_rate": pricing["retrieval_rate"],
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_retrieval_cost": (
            monthly_retrieval_cost
        ),
        "monthly_total_cost": monthly_total_cost,
        "annual_total_cost": annual_total_cost,
        "minimum_size_overhead_cost": (
            minimum_size_overhead_cost
        ),
        "additional_billable_gb": (
            billing["additional_billable_gb"]
        ),
        "minimum_size_charge_applied": (
            billing["minimum_size_charge_applied"]
        ),
        "minimum_storage_days": (
            pricing["minimum_storage_days"]
        ),
        "immediate_access": pricing["immediate_access"],
        "pricing_source": pricing["pricing_source"],
        "retrieval_pricing_source": (
            pricing["retrieval_pricing_source"]
        ),
        "warnings": pricing["warnings"]
    }


# ---------------------------------------------------------
# Lifecycle Transition Charges
# ---------------------------------------------------------

def calculate_transition_cost(
    object_count,
    target_storage_class,
    source_storage_class="STANDARD",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_storage_assumptions()

    object_count = validate_numeric(
        object_count,
        "Transition object count",
        minimum=0,
        integer=True
    )

    for storage_class in [
        source_storage_class,
        target_storage_class
    ]:

        if storage_class not in SUPPORTED_STORAGE_CLASSES:

            raise ValueError(
                f"Unsupported storage class: "
                f"{storage_class}"
            )

    if source_storage_class == target_storage_class:

        transition_rate = 0

    elif target_storage_class == "STANDARD":

        raise ValueError(
            "Transitions back to Standard require "
            "a separate restore or copy cost model."
        )

    else:

        transition_rate = assumptions[
            "transition_cost_per_1000_objects"
        ][target_storage_class]

    total_cost = (
        object_count
        / 1000
        * transition_rate
    )

    return {
        "source_storage_class": source_storage_class,
        "target_storage_class": target_storage_class,
        "object_count": object_count,
        "transition_rate_per_1000_objects": (
            transition_rate
        ),
        "transition_cost": total_cost,
        "pricing_source": (
            "Illustrative Pricing Assumption"
        )
    }


# ---------------------------------------------------------
# Minimum Storage Duration Charges
# ---------------------------------------------------------

def calculate_early_deletion_cost(
    storage_gb,
    object_count,
    storage_class,
    days_in_storage_class,
    region="us-east-1",
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_storage_assumptions()

    days_in_storage_class = validate_numeric(
        days_in_storage_class,
        "Days in storage class",
        minimum=0
    )

    pricing = get_storage_class_price(
        storage_class=storage_class,
        region=region,
        storage_gb=storage_gb,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    billing = calculate_billable_storage(
        storage_gb=storage_gb,
        object_count=object_count,
        minimum_object_size_kb=pricing[
            "minimum_billable_object_size_kb"
        ]
    )

    minimum_days = pricing["minimum_storage_days"]

    remaining_days = max(
        0,
        minimum_days - days_in_storage_class
    )

    daily_storage_cost = (
        billing["billable_storage_gb"]
        * pricing["storage_rate"]
        / assumptions["days_per_month"]
    )

    early_deletion_cost = (
        daily_storage_cost
        * remaining_days
    )

    return {
        "storage_class": storage_class,
        "days_in_storage_class": days_in_storage_class,
        "minimum_storage_days": minimum_days,
        "remaining_billable_days": remaining_days,
        "billable_storage_gb": (
            billing["billable_storage_gb"]
        ),
        "early_deletion_cost": early_deletion_cost,
        "minimum_duration_satisfied": (
            remaining_days == 0
        ),
        "pricing_source": pricing["pricing_source"]
    }


# ---------------------------------------------------------
# Current Resource Cost
# ---------------------------------------------------------

def calculate_current_storage_cost(
    resource,
    pricing_data=None,
    assumptions=None
):

    validate_storage_resource(resource)

    if assumptions is None:

        assumptions = load_storage_assumptions()

    result = calculate_storage_class_cost(
        storage_gb=resource["storage_gb"],
        object_count=resource["object_count"],
        monthly_retrieval_gb=resource[
            "monthly_retrieval_gb"
        ],
        storage_class=resource["storage_class"],
        region=resource["region"],
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    result.update({
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "department": resource["department"],
        "environment": resource["environment"],
        "required_retention_days": resource[
            "required_retention_days"
        ],
        "immediate_access_required": resource[
            "immediate_access_required"
        ],
        "access_requirement_satisfied": (
            not resource["immediate_access_required"]
            or result["immediate_access"]
        )
    })

    if not result["access_requirement_satisfied"]:

        result["warnings"].append(
            "Current storage class does not satisfy "
            "the immediate access requirement."
        )

    return result


# ---------------------------------------------------------
# Consolidated Current Storage Costs
# ---------------------------------------------------------

def generate_current_storage_report(
    inventory=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_storage_assumptions()

    if inventory is None:

        inventory = load_storage_resources()

    validate_storage_inventory(inventory)

    if pricing_data is None:

        pricing_data = load_pricing_data()

    results = []

    records = []

    warnings = []

    for resource in inventory["storage_resources"]:

        result = calculate_current_storage_cost(
            resource=resource,
            pricing_data=pricing_data,
            assumptions=assumptions
        )

        results.append(result)

        warnings.extend(result["warnings"])

        records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Department": result["department"],
            "Environment": result["environment"],
            "Region": result["region"],
            "Storage Class": result["storage_class"],
            "Actual Storage (GB)": (
                result["actual_storage_gb"]
            ),
            "Billable Storage (GB)": (
                result["billable_storage_gb"]
            ),
            "Object Count": result["object_count"],
            "Average Object Size (KB)": (
                result["average_object_size_kb"]
            ),
            "Monthly Retrieval (GB)": (
                result["monthly_retrieval_gb"]
            ),
            "Storage Rate (USD/GB-Month)": (
                result["storage_rate"]
            ),
            "Retrieval Rate (USD/GB)": (
                result["retrieval_rate"]
            ),
            "Monthly Storage Cost (USD)": (
                result["monthly_storage_cost"]
            ),
            "Monthly Retrieval Cost (USD)": (
                result["monthly_retrieval_cost"]
            ),
            "Monthly Minimum Size Overhead (USD)": (
                result["minimum_size_overhead_cost"]
            ),
            "Monthly Cost (USD)": (
                result["monthly_total_cost"]
            ),
            "Annual Cost (USD)": (
                result["annual_total_cost"]
            ),
            "Required Retention (Days)": (
                result["required_retention_days"]
            ),
            "Immediate Access Required": (
                result["immediate_access_required"]
            ),
            "Access Requirement Satisfied": (
                result["access_requirement_satisfied"]
            ),
            "Pricing Source": result["pricing_source"],
            "Retrieval Pricing Source": (
                result["retrieval_pricing_source"]
            )
        })

    resource_costs = pd.DataFrame(records)

    monthly_storage_cost = sum(
        result["monthly_storage_cost"]
        for result in results
    )

    monthly_retrieval_cost = sum(
        result["monthly_retrieval_cost"]
        for result in results
    )

    monthly_total_cost = (
        monthly_storage_cost
        + monthly_retrieval_cost
    )

    annual_total_cost = (
        monthly_total_cost
        * assumptions["months_per_year"]
    )

    warnings.extend([
        "Storage inventory and access patterns "
        "are synthetic.",

        "Minimum billable object sizes use a "
        "representative object size approximation.",

        "Storage calculations exclude ordinary request "
        "charges, data transfer, archive metadata "
        "overhead and taxes.",

        "Annual projections assume constant storage "
        "volume and retrieval activity."
    ])

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],
        "resource_count": len(results),
        "total_storage_gb": sum(
            result["actual_storage_gb"]
            for result in results
        ),
        "total_billable_storage_gb": sum(
            result["billable_storage_gb"]
            for result in results
        ),
        "total_object_count": sum(
            result["object_count"]
            for result in results
        ),
        "total_monthly_retrieval_gb": sum(
            result["monthly_retrieval_gb"]
            for result in results
        ),
        "monthly_storage_cost": monthly_storage_cost,
        "monthly_retrieval_cost": (
            monthly_retrieval_cost
        ),
        "monthly_total_cost": monthly_total_cost,
        "annual_total_cost": annual_total_cost,
        "monthly_minimum_size_overhead": sum(
            result["minimum_size_overhead_cost"]
            for result in results
        ),
        "access_noncompliant_resource_count": sum(
            not result["access_requirement_satisfied"]
            for result in results
        ),
        "resource_costs": resource_costs,
        "resource_details": results,
        "warnings": list(dict.fromkeys(warnings))
    }

# ---------------------------------------------------------
# Supported Lifecycle Policies
# ---------------------------------------------------------

SUPPORTED_LIFECYCLE_POLICIES = [
    "Current Storage",
    "Infrequent Access",
    "Instant Retrieval",
    "Archive",
    "Multi-Tier Lifecycle"
]


def get_lifecycle_policies(assumptions=None):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    lifecycle = assumptions["lifecycle_policy"]

    return {
        "Current Storage": [],

        "Infrequent Access": [
            {
                "minimum_age_days": lifecycle[
                    "infrequent_access_after_days"
                ],
                "storage_class": "STANDARD_IA"
            }
        ],

        "Instant Retrieval": [
            {
                "minimum_age_days": lifecycle[
                    "archive_after_days"
                ],
                "storage_class": "GLACIER_IR"
            }
        ],

        "Archive": [
            {
                "minimum_age_days": lifecycle[
                    "archive_after_days"
                ],
                "storage_class": "GLACIER"
            }
        ],

        "Multi-Tier Lifecycle": [
            {
                "minimum_age_days": lifecycle[
                    "infrequent_access_after_days"
                ],
                "storage_class": "STANDARD_IA"
            },
            {
                "minimum_age_days": lifecycle[
                    "archive_after_days"
                ],
                "storage_class": "GLACIER"
            },
            {
                "minimum_age_days": lifecycle[
                    "deep_archive_after_days"
                ],
                "storage_class": "DEEP_ARCHIVE"
            }
        ]
    }


# ---------------------------------------------------------
# Lifecycle Policy Validation
# ---------------------------------------------------------

def validate_lifecycle_policy(policy):

    if not isinstance(policy, list):

        raise ValueError(
            "Lifecycle policy must be a list."
        )

    ages = []

    storage_classes = []

    for rule in policy:

        validate_required_fields(
            rule,
            [
                "minimum_age_days",
                "storage_class"
            ],
            "Lifecycle rule"
        )

        age = validate_numeric(
            rule["minimum_age_days"],
            "Transition age",
            minimum=1,
            integer=True
        )

        storage_class = rule["storage_class"]

        if (
            storage_class
            not in SUPPORTED_STORAGE_CLASSES
            or storage_class == "STANDARD"
        ):

            raise ValueError(
                f"Invalid lifecycle target: "
                f"{storage_class}"
            )

        ages.append(age)

        storage_classes.append(storage_class)

    if ages != sorted(ages):

        raise ValueError(
            "Lifecycle rules must be ordered "
            "by ascending age."
        )

    if len(ages) != len(set(ages)):

        raise ValueError(
            "Lifecycle transition ages must be unique."
        )

    if len(storage_classes) != len(set(storage_classes)):

        raise ValueError(
            "Lifecycle target classes must be unique."
        )

    return policy


# ---------------------------------------------------------
# Determine Target Storage Class
# ---------------------------------------------------------

def determine_lifecycle_target(
    minimum_age_days,
    policy,
    current_storage_class="STANDARD"
):

    minimum_age_days = validate_numeric(
        minimum_age_days,
        "Object minimum age",
        minimum=0,
        integer=True
    )

    validate_lifecycle_policy(policy)

    if current_storage_class not in SUPPORTED_STORAGE_CLASSES:

        raise ValueError(
            "Unsupported current storage class."
        )

    target_storage_class = current_storage_class

    transition_age = None

    for rule in policy:

        if minimum_age_days >= rule["minimum_age_days"]:

            target_storage_class = rule[
                "storage_class"
            ]

            transition_age = rule[
                "minimum_age_days"
            ]

    return {
        "storage_class": target_storage_class,
        "transition_age_days": transition_age
    }


# ---------------------------------------------------------
# Allocate Storage Across Object Age Cohorts
# ---------------------------------------------------------

def allocate_storage_cohorts(resource):

    validate_storage_resource(resource)

    cohorts = []

    allocated_objects = 0

    distribution = resource[
        "object_age_distribution"
    ]

    for index, cohort in enumerate(distribution):

        storage_fraction = (
            cohort["storage_percentage"] / 100
        )

        retrieval_fraction = (
            cohort["retrieval_percentage"] / 100
        )

        storage_gb = (
            resource["storage_gb"]
            * storage_fraction
        )

        retrieval_gb = (
            resource["monthly_retrieval_gb"]
            * retrieval_fraction
        )

        cumulative_fraction = sum(
            item["storage_percentage"]
            for item in distribution[:index + 1]
        ) / 100

        if index == len(distribution) - 1:

            object_count = (
                resource["object_count"]
                - allocated_objects
            )

        else:

            cumulative_objects = round(
                resource["object_count"]
                * cumulative_fraction
            )

            object_count = (
                cumulative_objects
                - allocated_objects
            )

        allocated_objects += object_count

        cohorts.append({
            "cohort_id": index + 1,
            "minimum_age_days": cohort[
                "minimum_age_days"
            ],
            "storage_percentage": cohort[
                "storage_percentage"
            ],
            "retrieval_percentage": cohort[
                "retrieval_percentage"
            ],
            "storage_gb": storage_gb,
            "object_count": object_count,
            "monthly_retrieval_gb": retrieval_gb
        })

    if not math.isclose(
        sum(
            cohort["storage_gb"]
            for cohort in cohorts
        ),
        resource["storage_gb"],
        abs_tol=1e-6
    ):

        raise ValueError(
            "Allocated storage does not reconcile."
        )

    if sum(
        cohort["object_count"]
        for cohort in cohorts
    ) != resource["object_count"]:

        raise ValueError(
            "Allocated object counts do not reconcile."
        )

    if not math.isclose(
        sum(
            cohort["monthly_retrieval_gb"]
            for cohort in cohorts
        ),
        resource["monthly_retrieval_gb"],
        abs_tol=1e-6
    ):

        raise ValueError(
            "Allocated retrieval does not reconcile."
        )

    return cohorts


# ---------------------------------------------------------
# Evaluate Lifecycle Cohort
# ---------------------------------------------------------

def evaluate_lifecycle_cohort(
    resource,
    cohort,
    policy,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    current_class = resource["storage_class"]

    target = determine_lifecycle_target(
        minimum_age_days=cohort["minimum_age_days"],
        policy=policy,
        current_storage_class=current_class
    )

    target_class = target["storage_class"]

    constraints = assumptions[
        "optimization_constraints"
    ]

    rejection_reasons = []

    target_settings = assumptions[
        "storage_classes"
    ][target_class]

    # This simulator models direct migrations from
    # Standard, not restores from existing archives.

    if (
        current_class != "STANDARD"
        and target_class != current_class
    ):

        rejection_reasons.append(
            "Migration from an existing non-Standard "
            "class requires a separate transition model."
        )

    if (
        constraints[
            "preserve_immediate_access_requirements"
        ]
        and resource["immediate_access_required"]
        and not target_settings["immediate_access"]
    ):

        rejection_reasons.append(
            "Target class does not provide "
            "required immediate access."
        )

    remaining_retention_days = max(
        0,
        resource["required_retention_days"]
        - cohort["minimum_age_days"]
    )

    if (
        target_class != current_class
        and constraints[
            "account_for_minimum_storage_duration"
        ]
        and remaining_retention_days
        < target_settings["minimum_storage_days"]
    ):

        rejection_reasons.append(
            "Remaining required retention is shorter "
            "than the target minimum storage duration."
        )

    # Keep ineligible cohorts in their existing class.

    applied_class = (
        current_class
        if rejection_reasons
        else target_class
    )

    current_cost = calculate_storage_class_cost(
        storage_gb=cohort["storage_gb"],
        object_count=cohort["object_count"],
        monthly_retrieval_gb=cohort[
            "monthly_retrieval_gb"
        ],
        storage_class=current_class,
        region=resource["region"],
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    proposed_cost = calculate_storage_class_cost(
        storage_gb=cohort["storage_gb"],
        object_count=cohort["object_count"],
        monthly_retrieval_gb=cohort[
            "monthly_retrieval_gb"
        ],
        storage_class=applied_class,
        region=resource["region"],
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    transition = calculate_transition_cost(
        object_count=cohort["object_count"],
        target_storage_class=applied_class,
        source_storage_class=current_class,
        assumptions=assumptions
    )

    transition_cost = transition[
        "transition_cost"
    ]

    monthly_savings = (
        current_cost["monthly_total_cost"]
        - proposed_cost["monthly_total_cost"]
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    payback_months = (
        transition_cost / monthly_savings
        if monthly_savings > 0
        else None
    )

    return {
        "cohort_id": cohort["cohort_id"],
        "minimum_age_days": cohort[
            "minimum_age_days"
        ],
        "storage_gb": cohort["storage_gb"],
        "object_count": cohort["object_count"],
        "monthly_retrieval_gb": cohort[
            "monthly_retrieval_gb"
        ],
        "current_storage_class": current_class,
        "target_storage_class": target_class,
        "applied_storage_class": applied_class,
        "transition_age_days": target[
            "transition_age_days"
        ],
        "remaining_retention_days": (
            remaining_retention_days
        ),
        "transition_eligible": (
            not rejection_reasons
        ),
        "transition_applied": (
            applied_class != current_class
        ),
        "rejection_reasons": rejection_reasons,
        "current_monthly_cost": current_cost[
            "monthly_total_cost"
        ],
        "proposed_monthly_cost": proposed_cost[
            "monthly_total_cost"
        ],
        "proposed_storage_cost": proposed_cost[
            "monthly_storage_cost"
        ],
        "proposed_retrieval_cost": proposed_cost[
            "monthly_retrieval_cost"
        ],
        "proposed_billable_storage_gb": proposed_cost[
            "billable_storage_gb"
        ],
        "minimum_size_overhead_cost": proposed_cost[
            "minimum_size_overhead_cost"
        ],
        "transition_cost": transition_cost,
        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "first_year_net_savings": (
            annual_savings - transition_cost
        ),
        "payback_months": payback_months,
        "immediate_access_satisfied": (
            not resource["immediate_access_required"]
            or proposed_cost["immediate_access"]
        ),
        "pricing_source": proposed_cost[
            "pricing_source"
        ],
        "warnings": list(dict.fromkeys(
            current_cost["warnings"]
            + proposed_cost["warnings"]
        ))
    }


# ---------------------------------------------------------
# Simulate Lifecycle Policy
# ---------------------------------------------------------

def simulate_storage_lifecycle(
    resource,
    policy_name="Multi-Tier Lifecycle",
    custom_policy=None,
    pricing_data=None,
    assumptions=None
):

    validate_storage_resource(resource)

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if pricing_data is None:
        pricing_data = load_pricing_data()

    policies = get_lifecycle_policies(
        assumptions
    )

    if custom_policy is not None:

        policy = validate_lifecycle_policy(
            custom_policy
        )

        policy_name = "Custom Lifecycle Policy"

    else:

        if policy_name not in policies:

            raise ValueError(
                f"Unsupported lifecycle policy: "
                f"{policy_name}"
            )

        policy = policies[policy_name]

    cohorts = allocate_storage_cohorts(
        resource
    )

    results = [
        evaluate_lifecycle_cohort(
            resource=resource,
            cohort=cohort,
            policy=policy,
            pricing_data=pricing_data,
            assumptions=assumptions
        )
        for cohort in cohorts
    ]

    baseline = calculate_current_storage_cost(
        resource=resource,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    current_monthly_cost = baseline[
        "monthly_total_cost"
    ]

    # Preserve the exact resource-level baseline
    # when no migration is applied.

    transitioned_cohorts = [
        result
        for result in results
        if result["transition_applied"]
    ]

    proposed_monthly_cost = (
        current_monthly_cost
        - sum(
            result["monthly_savings"]
            for result in transitioned_cohorts
        )
    )

    transition_cost = sum(
        result["transition_cost"]
        for result in results
    )

    monthly_savings = (
        current_monthly_cost
        - proposed_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    savings_percentage = (
        monthly_savings
        / current_monthly_cost
        * 100
        if current_monthly_cost > 0
        else 0
    )

    first_year_net_savings = (
        annual_savings - transition_cost
    )

    payback_months = (
        transition_cost / monthly_savings
        if monthly_savings > 0
        else None
    )

    transitioned_storage_gb = sum(
        result["storage_gb"]
        for result in transitioned_cohorts
    )

    transitioned_objects = sum(
        result["object_count"]
        for result in transitioned_cohorts
    )

    rejected_cohorts = [
        result
        for result in results
        if not result["transition_eligible"]
    ]

    access_compliant = all(
        result["immediate_access_satisfied"]
        for result in results
    )

    constraints = assumptions[
        "optimization_constraints"
    ]

    recommendation_reasons = []

    if not transitioned_cohorts:

        recommendation_reasons.append(
            "No eligible storage transitions."
        )

    if monthly_savings <= 0:

        recommendation_reasons.append(
            "Policy does not reduce recurring costs."
        )

    if (
        savings_percentage
        < constraints["minimum_savings_percentage"]
    ):

        recommendation_reasons.append(
            "Savings are below the minimum threshold."
        )

    if (
        payback_months is not None
        and payback_months
        > constraints["maximum_payback_months"]
    ):

        recommendation_reasons.append(
            "Transition payback exceeds "
            "the maximum allowed period."
        )

    if first_year_net_savings <= 0:

        recommendation_reasons.append(
            "First-year net savings are not positive."
        )

    if not access_compliant:

        recommendation_reasons.append(
            "Immediate access requirements are not met."
        )

    # Ensure each migrated cohort can recover its
    # transition costs within its modeled retention.

    for result in transitioned_cohorts:

        remaining_months = (
            result["remaining_retention_days"]
            / assumptions["days_per_month"]
        )

        cohort_payback = result["payback_months"]

        if (
            cohort_payback is None
            or cohort_payback > remaining_months
        ):

            recommendation_reasons.append(
                f"Cohort {result['cohort_id']} cannot "
                "recover transition costs within "
                "its remaining required retention."
            )

    recommended = not recommendation_reasons

    warnings = list(baseline["warnings"])

    for result in results:

        warnings.extend(result["warnings"])

    warnings.extend([
        "Lifecycle analysis is a static inventory "
        "migration simulation, not a time-series "
        "forecast of future object arrivals.",

        "Object counts are distributed proportionally "
        "to storage volume using representative "
        "object sizes.",

        "Retention eligibility uses the minimum "
        "age of each cohort as a representative age.",

        "Transition costs represent direct migration "
        "of existing objects, not future sequential "
        "lifecycle transitions.",

        "Archive retrieval delays, metadata overhead "
        "and provider-specific transition restrictions "
        "require production validation.",

        "No objects are deleted by this simulation."
    ])

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "department": resource["department"],
        "environment": resource["environment"],
        "region": resource["region"],
        "policy_name": policy_name,
        "policy": policy,
        "currency": assumptions["currency"],
        "total_storage_gb": resource["storage_gb"],
        "total_object_count": resource["object_count"],
        "current_monthly_cost": current_monthly_cost,
        "proposed_monthly_cost": proposed_monthly_cost,
        "current_annual_cost": (
            current_monthly_cost
            * assumptions["months_per_year"]
        ),
        "proposed_annual_cost": (
            proposed_monthly_cost
            * assumptions["months_per_year"]
        ),
        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "savings_percentage": savings_percentage,
        "transition_cost": transition_cost,
        "first_year_net_savings": (
            first_year_net_savings
        ),
        "first_year_proposed_cost": (
            proposed_monthly_cost
            * assumptions["months_per_year"]
            + transition_cost
        ),
        "payback_months": payback_months,
        "transitioned_storage_gb": (
            transitioned_storage_gb
        ),
        "transitioned_objects": transitioned_objects,
        "transitioned_cohort_count": len(
            transitioned_cohorts
        ),
        "rejected_cohort_count": len(
            rejected_cohorts
        ),
        "total_cohort_count": len(results),
        "access_compliant": access_compliant,
        "recommended": recommended,
        "recommendation_reasons": (
            recommendation_reasons
        ),
        "production_validation_required": (
            constraints[
                "require_production_validation"
            ]
        ),
        "cohort_details": results,
        "cohort_results": pd.DataFrame(results),
        "warnings": list(dict.fromkeys(warnings))
    }


# ---------------------------------------------------------
# Compare Lifecycle Policies
# ---------------------------------------------------------

def compare_storage_lifecycle_policies(
    resource,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if pricing_data is None:
        pricing_data = load_pricing_data()

    results = []

    records = []

    for policy_name in SUPPORTED_LIFECYCLE_POLICIES:

        result = simulate_storage_lifecycle(
            resource=resource,
            policy_name=policy_name,
            pricing_data=pricing_data,
            assumptions=assumptions
        )

        results.append(result)

        records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Policy": result["policy_name"],
            "Current Monthly Cost (USD)": result[
                "current_monthly_cost"
            ],
            "Proposed Monthly Cost (USD)": result[
                "proposed_monthly_cost"
            ],
            "Monthly Savings (USD)": result[
                "monthly_savings"
            ],
            "Annual Savings (USD)": result[
                "annual_savings"
            ],
            "Savings (%)": result[
                "savings_percentage"
            ],
            "Transition Cost (USD)": result[
                "transition_cost"
            ],
            "First-Year Net Savings (USD)": result[
                "first_year_net_savings"
            ],
            "Payback (Months)": result[
                "payback_months"
            ],
            "Transitioned Storage (GB)": result[
                "transitioned_storage_gb"
            ],
            "Transitioned Objects": result[
                "transitioned_objects"
            ],
            "Rejected Cohorts": result[
                "rejected_cohort_count"
            ],
            "Access Compliant": result[
                "access_compliant"
            ],
            "Recommended": result["recommended"],
            "Recommendation Reasons": "; ".join(
                result["recommendation_reasons"]
            )
        })

    comparison = pd.DataFrame(records)

    eligible_results = [
        result
        for result in results
        if result["recommended"]
    ]

    eligible_results.sort(
        key=lambda result: (
            -result["first_year_net_savings"],
            -result["monthly_savings"],
            result["transition_cost"],
            result["policy_name"]
        )
    )

    selected_policy = (
        eligible_results[0]
        if eligible_results
        else results[0]
    )

    comparison["Selected"] = (
        comparison["Policy"]
        == selected_policy["policy_name"]
    )

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "comparison": comparison,
        "policy_results": results,
        "selected_policy": selected_policy,
        "eligible_policy_count": len(
            eligible_results
        ),
        "optimization_available": bool(
            eligible_results
        )
    }

# ---------------------------------------------------------
# Backup Recovery Time Assumptions
# ---------------------------------------------------------

BACKUP_RECOVERY_TIME_ASSUMPTIONS = {
    "warm_restore_hours": 1,
    "cold_restore_hours": 24
}


# ---------------------------------------------------------
# Incremental Backup Storage Calculation
# ---------------------------------------------------------

def calculate_incremental_backup_storage(
    protected_data_gb,
    daily_change_percentage,
    retention_days,
    backup_interval_hours=24
):

    protected_data_gb = validate_numeric(
        protected_data_gb,
        "Protected data size",
        minimum=0
    )

    daily_change_percentage = validate_numeric(
        daily_change_percentage,
        "Daily change percentage",
        minimum=0,
        maximum=100
    )

    retention_days = validate_numeric(
        retention_days,
        "Retention days",
        minimum=1,
        integer=True
    )

    backup_interval_hours = validate_numeric(
        backup_interval_hours,
        "Backup interval",
        minimum=1,
        maximum=24,
        integer=True
    )

    backups_per_day = (
        24 / backup_interval_hours
    )

    estimated_recovery_points = math.ceil(
        retention_days * backups_per_day
    )

    daily_changed_data_gb = (
        protected_data_gb
        * daily_change_percentage
        / 100
    )

    incremental_data_per_backup_gb = (
        daily_changed_data_gb
        / backups_per_day
    )

    retained_incremental_data_gb = (
        daily_changed_data_gb
        * (retention_days - 1)
    )

    total_backup_storage_gb = (
        protected_data_gb
        + retained_incremental_data_gb
    )

    full_backup_equivalent_gb = (
        protected_data_gb
        * estimated_recovery_points
    )

    incremental_storage_reduction_gb = (
        full_backup_equivalent_gb
        - total_backup_storage_gb
    )

    storage_multiplier = (
        total_backup_storage_gb
        / protected_data_gb
        if protected_data_gb > 0
        else 0
    )

    return {
        "protected_data_gb": protected_data_gb,
        "daily_change_percentage": (
            daily_change_percentage
        ),
        "retention_days": retention_days,
        "backup_interval_hours": (
            backup_interval_hours
        ),
        "backups_per_day": backups_per_day,
        "estimated_recovery_points": (
            estimated_recovery_points
        ),
        "daily_changed_data_gb": (
            daily_changed_data_gb
        ),
        "incremental_data_per_backup_gb": (
            incremental_data_per_backup_gb
        ),
        "retained_incremental_data_gb": (
            retained_incremental_data_gb
        ),
        "total_backup_storage_gb": (
            total_backup_storage_gb
        ),
        "full_backup_equivalent_gb": (
            full_backup_equivalent_gb
        ),
        "incremental_storage_reduction_gb": (
            incremental_storage_reduction_gb
        ),
        "storage_multiplier": storage_multiplier
    }


# ---------------------------------------------------------
# Warm and Cold Backup Storage Allocation
# ---------------------------------------------------------

def calculate_backup_storage_distribution(
    protected_data_gb,
    daily_change_percentage,
    retention_days,
    backup_interval_hours=24,
    cold_transition_days=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    storage = calculate_incremental_backup_storage(
        protected_data_gb=protected_data_gb,
        daily_change_percentage=(
            daily_change_percentage
        ),
        retention_days=retention_days,
        backup_interval_hours=(
            backup_interval_hours
        )
    )

    minimum_cold_days = assumptions[
        "backup_pricing"
    ]["minimum_cold_storage_days"]

    if cold_transition_days is None:

        warm_storage_gb = storage[
            "total_backup_storage_gb"
        ]

        cold_storage_gb = 0

        warm_retention_days = retention_days

        cold_retention_days = 0

        minimum_cold_duration_satisfied = True

    else:

        cold_transition_days = validate_numeric(
            cold_transition_days,
            "Cold transition days",
            minimum=1,
            integer=True
        )

        if cold_transition_days >= retention_days:

            raise ValueError(
                "Cold transition must occur before "
                "backup expiration."
            )

        warm_retention_days = cold_transition_days

        cold_retention_days = (
            retention_days
            - cold_transition_days
        )

        # Retain the base backup in warm storage.
        # Older incremental data is assigned to cold.

        warm_storage_gb = (
            storage["protected_data_gb"]
            + storage["daily_changed_data_gb"]
            * (warm_retention_days - 1)
        )

        cold_storage_gb = (
            storage["daily_changed_data_gb"]
            * cold_retention_days
        )

        minimum_cold_duration_satisfied = (
            cold_retention_days
            >= minimum_cold_days
        )

    total_storage_gb = (
        warm_storage_gb
        + cold_storage_gb
    )

    if not math.isclose(
        total_storage_gb,
        storage["total_backup_storage_gb"],
        abs_tol=1e-6
    ):

        raise ValueError(
            "Backup storage distribution "
            "does not reconcile."
        )

    return {
        **storage,
        "cold_transition_days": (
            cold_transition_days
        ),
        "warm_retention_days": (
            warm_retention_days
        ),
        "cold_retention_days": (
            cold_retention_days
        ),
        "warm_storage_gb": warm_storage_gb,
        "cold_storage_gb": cold_storage_gb,
        "minimum_cold_storage_days": (
            minimum_cold_days
        ),
        "minimum_cold_duration_satisfied": (
            minimum_cold_duration_satisfied
        ),
        "cold_storage_percentage": (
            cold_storage_gb
            / total_storage_gb
            * 100
            if total_storage_gb > 0
            else 0
        )
    }


# ---------------------------------------------------------
# Backup Storage and Restore Costs
# ---------------------------------------------------------

def calculate_backup_cost(
    protected_data_gb,
    daily_change_percentage,
    retention_days,
    backup_interval_hours=24,
    cold_transition_days=None,
    monthly_restore_gb=0,
    cold_restore_percentage=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    monthly_restore_gb = validate_numeric(
        monthly_restore_gb,
        "Monthly restore volume",
        minimum=0
    )

    distribution = (
        calculate_backup_storage_distribution(
            protected_data_gb=protected_data_gb,
            daily_change_percentage=(
                daily_change_percentage
            ),
            retention_days=retention_days,
            backup_interval_hours=(
                backup_interval_hours
            ),
            cold_transition_days=(
                cold_transition_days
            ),
            assumptions=assumptions
        )
    )

    if (
        protected_data_gb == 0
        and monthly_restore_gb > 0
    ):

        raise ValueError(
            "Empty protected storage cannot "
            "have restore activity."
        )

    pricing = assumptions["backup_pricing"]

    if cold_restore_percentage is None:

        cold_restore_percentage = distribution[
            "cold_storage_percentage"
        ]

    cold_restore_percentage = validate_numeric(
        cold_restore_percentage,
        "Cold restore percentage",
        minimum=0,
        maximum=100
    )

    if (
        distribution["cold_storage_gb"] == 0
        and cold_restore_percentage > 0
    ):

        raise ValueError(
            "Cold restores require cold storage."
        )

    cold_restore_gb = (
        monthly_restore_gb
        * cold_restore_percentage
        / 100
    )

    warm_restore_gb = (
        monthly_restore_gb
        - cold_restore_gb
    )

    warm_storage_cost = (
        distribution["warm_storage_gb"]
        * pricing["warm_storage_per_gb_month"]
    )

    cold_storage_cost = (
        distribution["cold_storage_gb"]
        * pricing["cold_storage_per_gb_month"]
    )

    warm_restore_cost = (
        warm_restore_gb
        * pricing["warm_restore_per_gb"]
    )

    cold_restore_cost = (
        cold_restore_gb
        * pricing["cold_restore_per_gb"]
    )

    monthly_storage_cost = (
        warm_storage_cost
        + cold_storage_cost
    )

    monthly_restore_cost = (
        warm_restore_cost
        + cold_restore_cost
    )

    monthly_total_cost = (
        monthly_storage_cost
        + monthly_restore_cost
    )

    warnings = [
        "Backup pricing is illustrative and "
        "not resource-specific AWS pricing.",

        "Incremental backup storage assumes "
        "constant daily changed data.",

        "Backup frequency changes recovery points "
        "but does not change total daily data "
        "volume in this model.",

        "Restore distribution is proportional "
        "to warm and cold storage unless "
        "explicitly provided.",

        "Backup job charges, transfer costs, "
        "cross-region copies and taxes "
        "are excluded."
    ]

    if not distribution[
        "minimum_cold_duration_satisfied"
    ]:

        warnings.append(
            "Cold retention is below the minimum "
            "storage duration. Additional charges "
            "may apply; this policy is unsuitable "
            "for automatic recommendation."
        )

    return {
        **distribution,
        "monthly_restore_gb": monthly_restore_gb,
        "cold_restore_percentage": (
            cold_restore_percentage
        ),
        "warm_restore_gb": warm_restore_gb,
        "cold_restore_gb": cold_restore_gb,
        "monthly_warm_storage_cost": (
            warm_storage_cost
        ),
        "monthly_cold_storage_cost": (
            cold_storage_cost
        ),
        "monthly_warm_restore_cost": (
            warm_restore_cost
        ),
        "monthly_cold_restore_cost": (
            cold_restore_cost
        ),
        "monthly_storage_cost": (
            monthly_storage_cost
        ),
        "monthly_restore_cost": (
            monthly_restore_cost
        ),
        "monthly_total_cost": (
            monthly_total_cost
        ),
        "annual_total_cost": (
            monthly_total_cost
            * assumptions["months_per_year"]
        ),
        "pricing_source": (
            "Illustrative Pricing Assumption"
        ),
        "warnings": warnings
    }


# ---------------------------------------------------------
# Backup Recovery Requirement Evaluation
# ---------------------------------------------------------

def evaluate_backup_recovery_requirements(
    resource,
    retention_days,
    backup_interval_hours,
    cold_transition_days=None,
    assumptions=None
):

    validate_backup_resource(resource)

    if assumptions is None:
        assumptions = load_storage_assumptions()

    retention_days = validate_numeric(
        retention_days,
        "Proposed retention",
        minimum=1,
        integer=True
    )

    backup_interval_hours = validate_numeric(
        backup_interval_hours,
        "Proposed backup interval",
        minimum=1,
        maximum=24,
        integer=True
    )

    minimum_retention_days = assumptions[
        "backup_policy"
    ]["minimum_retention_days"]

    effective_required_retention = max(
        resource["required_retention_days"],
        minimum_retention_days
    )

    retention_compliant = (
        retention_days
        >= effective_required_retention
    )

    estimated_rpo_hours = (
        backup_interval_hours
    )

    rpo_compliant = (
        estimated_rpo_hours
        <= resource["required_rpo_hours"]
    )

    cold_storage_compliant = True

    minimum_cold_duration_satisfied = True

    estimated_rto_hours = (
        BACKUP_RECOVERY_TIME_ASSUMPTIONS[
            "warm_restore_hours"
        ]
    )

    if cold_transition_days is not None:

        cold_transition_days = validate_numeric(
            cold_transition_days,
            "Cold transition days",
            minimum=1,
            integer=True
        )

        if cold_transition_days >= retention_days:

            raise ValueError(
                "Cold transition must occur before "
                "backup expiration."
            )

        cold_storage_compliant = resource[
            "cold_storage_allowed"
        ]

        minimum_cold_duration_satisfied = (
            retention_days - cold_transition_days
            >= assumptions["backup_pricing"][
                "minimum_cold_storage_days"
            ]
        )

        # Conservatively evaluate the slower
        # recovery tier when cold storage is used.

        estimated_rto_hours = (
            BACKUP_RECOVERY_TIME_ASSUMPTIONS[
                "cold_restore_hours"
            ]
        )

    rto_compliant = (
        estimated_rto_hours
        <= resource["required_rto_hours"]
    )

    rejection_reasons = []

    if not retention_compliant:

        rejection_reasons.append(
            "Backup retention is below "
            "the required minimum."
        )

    if not rpo_compliant:

        rejection_reasons.append(
            "Backup interval exceeds "
            "the required RPO."
        )

    if not rto_compliant:

        rejection_reasons.append(
            "Estimated recovery time exceeds "
            "the required RTO."
        )

    if not cold_storage_compliant:

        rejection_reasons.append(
            "Cold backup storage is not "
            "permitted for this resource."
        )

    if not minimum_cold_duration_satisfied:

        rejection_reasons.append(
            "Cold retention is below the "
            "minimum cold storage duration."
        )

    return {
        "resource_id": resource["resource_id"],
        "required_retention_days": (
            resource["required_retention_days"]
        ),
        "effective_required_retention_days": (
            effective_required_retention
        ),
        "proposed_retention_days": (
            retention_days
        ),
        "required_rpo_hours": (
            resource["required_rpo_hours"]
        ),
        "estimated_rpo_hours": (
            estimated_rpo_hours
        ),
        "required_rto_hours": (
            resource["required_rto_hours"]
        ),
        "estimated_rto_hours": (
            estimated_rto_hours
        ),
        "retention_compliant": (
            retention_compliant
        ),
        "rpo_compliant": rpo_compliant,
        "rto_compliant": rto_compliant,
        "cold_storage_compliant": (
            cold_storage_compliant
        ),
        "minimum_cold_duration_satisfied": (
            minimum_cold_duration_satisfied
        ),
        "recovery_requirements_satisfied": (
            not rejection_reasons
        ),
        "rejection_reasons": rejection_reasons,
        "recovery_validation_source": (
            "Illustrative Recovery Time Assumptions"
        ),
        "production_restore_test_required": True
    }


# ---------------------------------------------------------
# Current Backup Resource Cost
# ---------------------------------------------------------

def calculate_current_backup_cost(
    resource,
    assumptions=None
):

    validate_backup_resource(resource)

    if assumptions is None:
        assumptions = load_storage_assumptions()

    result = calculate_backup_cost(
        protected_data_gb=resource[
            "protected_data_gb"
        ],
        daily_change_percentage=resource[
            "daily_change_percentage"
        ],
        retention_days=resource[
            "current_retention_days"
        ],
        backup_interval_hours=resource[
            "current_backup_interval_hours"
        ],
        cold_transition_days=resource[
            "current_cold_transition_days"
        ],
        monthly_restore_gb=resource[
            "monthly_restore_gb"
        ],
        assumptions=assumptions
    )

    recovery = evaluate_backup_recovery_requirements(
        resource=resource,
        retention_days=resource[
            "current_retention_days"
        ],
        backup_interval_hours=resource[
            "current_backup_interval_hours"
        ],
        cold_transition_days=resource[
            "current_cold_transition_days"
        ],
        assumptions=assumptions
    )

    result.update({
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "protected_resource_type": resource[
            "protected_resource_type"
        ],
        "department": resource["department"],
        "environment": resource["environment"],
        "region": resource["region"],
        "recovery": recovery,
        "recovery_requirements_satisfied": (
            recovery[
                "recovery_requirements_satisfied"
            ]
        )
    })

    result["warnings"].extend(
        recovery["rejection_reasons"]
    )

    return result


# ---------------------------------------------------------
# Consolidated Current Backup Report
# ---------------------------------------------------------

def generate_current_backup_report(
    inventory=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if inventory is None:
        inventory = load_storage_resources()

    validate_storage_inventory(inventory)

    results = []

    records = []

    warnings = []

    for resource in inventory["backup_resources"]:

        result = calculate_current_backup_cost(
            resource=resource,
            assumptions=assumptions
        )

        results.append(result)

        warnings.extend(result["warnings"])

        records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Protected Resource Type": result[
                "protected_resource_type"
            ],
            "Department": result["department"],
            "Environment": result["environment"],
            "Region": result["region"],
            "Protected Data (GB)": result[
                "protected_data_gb"
            ],
            "Daily Changed Data (GB)": result[
                "daily_changed_data_gb"
            ],
            "Retention (Days)": result[
                "retention_days"
            ],
            "Backup Interval (Hours)": result[
                "backup_interval_hours"
            ],
            "Estimated Recovery Points": result[
                "estimated_recovery_points"
            ],
            "Total Backup Storage (GB)": result[
                "total_backup_storage_gb"
            ],
            "Warm Storage (GB)": result[
                "warm_storage_gb"
            ],
            "Cold Storage (GB)": result[
                "cold_storage_gb"
            ],
            "Monthly Restore (GB)": result[
                "monthly_restore_gb"
            ],
            "Monthly Storage Cost (USD)": result[
                "monthly_storage_cost"
            ],
            "Monthly Restore Cost (USD)": result[
                "monthly_restore_cost"
            ],
            "Monthly Cost (USD)": result[
                "monthly_total_cost"
            ],
            "Annual Cost (USD)": result[
                "annual_total_cost"
            ],
            "Required RPO (Hours)": result[
                "recovery"
            ]["required_rpo_hours"],
            "Estimated RPO (Hours)": result[
                "recovery"
            ]["estimated_rpo_hours"],
            "Required RTO (Hours)": result[
                "recovery"
            ]["required_rto_hours"],
            "Estimated RTO (Hours)": result[
                "recovery"
            ]["estimated_rto_hours"],
            "Retention Compliant": result[
                "recovery"
            ]["retention_compliant"],
            "RPO Compliant": result[
                "recovery"
            ]["rpo_compliant"],
            "RTO Compliant": result[
                "recovery"
            ]["rto_compliant"],
            "Recovery Requirements Satisfied": result[
                "recovery_requirements_satisfied"
            ],
            "Pricing Source": result[
                "pricing_source"
            ]
        })

    monthly_storage_cost = sum(
        result["monthly_storage_cost"]
        for result in results
    )

    monthly_restore_cost = sum(
        result["monthly_restore_cost"]
        for result in results
    )

    monthly_total_cost = (
        monthly_storage_cost
        + monthly_restore_cost
    )

    compliant_resource_count = sum(
        result["recovery_requirements_satisfied"]
        for result in results
    )

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],
        "resource_count": len(results),
        "total_protected_data_gb": sum(
            result["protected_data_gb"]
            for result in results
        ),
        "total_backup_storage_gb": sum(
            result["total_backup_storage_gb"]
            for result in results
        ),
        "total_warm_storage_gb": sum(
            result["warm_storage_gb"]
            for result in results
        ),
        "total_cold_storage_gb": sum(
            result["cold_storage_gb"]
            for result in results
        ),
        "total_monthly_restore_gb": sum(
            result["monthly_restore_gb"]
            for result in results
        ),
        "total_estimated_recovery_points": sum(
            result["estimated_recovery_points"]
            for result in results
        ),
        "monthly_storage_cost": (
            monthly_storage_cost
        ),
        "monthly_restore_cost": (
            monthly_restore_cost
        ),
        "monthly_total_cost": monthly_total_cost,
        "annual_total_cost": (
            monthly_total_cost
            * assumptions["months_per_year"]
        ),
        "compliant_resource_count": (
            compliant_resource_count
        ),
        "noncompliant_resource_count": (
            len(results)
            - compliant_resource_count
        ),
        "recovery_compliance_percentage": (
            compliant_resource_count
            / len(results)
            * 100
            if results
            else 0
        ),
        "resource_costs": pd.DataFrame(records),
        "resource_details": results,
        "warnings": list(dict.fromkeys(warnings))
    }

# ---------------------------------------------------------
# Supported Backup Optimization Policies
# ---------------------------------------------------------

SUPPORTED_BACKUP_POLICIES = [
    "Current Policy",
    "Retention Optimization",
    "Frequency Optimization",
    "Cold Storage Optimization",
    "Combined Optimization"
]


# ---------------------------------------------------------
# Generate Backup Policy Candidates
# ---------------------------------------------------------

def generate_backup_policy_candidates(
    resource,
    assumptions=None
):

    validate_backup_resource(resource)

    if assumptions is None:
        assumptions = load_storage_assumptions()

    current_retention = resource[
        "current_retention_days"
    ]

    current_interval = resource[
        "current_backup_interval_hours"
    ]

    current_cold_transition = resource[
        "current_cold_transition_days"
    ]

    optimized_retention = max(
        resource["required_retention_days"],
        assumptions["backup_policy"][
            "minimum_retention_days"
        ]
    )

    optimized_interval = min(
        24,
        int(resource["required_rpo_hours"])
    )

    default_cold_transition = assumptions[
        "backup_policy"
    ]["default_cold_transition_days"]

    minimum_cold_days = assumptions[
        "backup_pricing"
    ]["minimum_cold_storage_days"]

    def preserve_valid_transition(
        retention_days,
        transition_days
    ):

        if transition_days is None:
            return None

        if (
            retention_days - transition_days
            < minimum_cold_days
        ):
            return None

        return transition_days

    def determine_cold_transition(retention_days):

        if not resource["cold_storage_allowed"]:
            return None

        if (
            resource["required_rto_hours"]
            < BACKUP_RECOVERY_TIME_ASSUMPTIONS[
                "cold_restore_hours"
            ]
        ):
            return None

        transition_days = (
            current_cold_transition
            if current_cold_transition is not None
            else default_cold_transition
        )

        if (
            retention_days - transition_days
            < minimum_cold_days
        ):
            return None

        return transition_days

    return [
        {
            "policy_name": "Current Policy",
            "retention_days": current_retention,
            "backup_interval_hours": current_interval,
            "cold_transition_days": (
                current_cold_transition
            )
        },
        {
            "policy_name": "Retention Optimization",
            "retention_days": optimized_retention,
            "backup_interval_hours": current_interval,
            "cold_transition_days": (
                preserve_valid_transition(
                    optimized_retention,
                    current_cold_transition
                )
            )
        },
        {
            "policy_name": "Frequency Optimization",
            "retention_days": current_retention,
            "backup_interval_hours": optimized_interval,
            "cold_transition_days": (
                current_cold_transition
            )
        },
        {
            "policy_name": "Cold Storage Optimization",
            "retention_days": current_retention,
            "backup_interval_hours": current_interval,
            "cold_transition_days": (
                determine_cold_transition(
                    current_retention
                )
            )
        },
        {
            "policy_name": "Combined Optimization",
            "retention_days": optimized_retention,
            "backup_interval_hours": optimized_interval,
            "cold_transition_days": (
                determine_cold_transition(
                    optimized_retention
                )
            )
        }
    ]


# ---------------------------------------------------------
# Evaluate Backup Policy Candidate
# ---------------------------------------------------------

def evaluate_backup_policy(
    resource,
    policy,
    assumptions=None
):

    validate_backup_resource(resource)

    if assumptions is None:
        assumptions = load_storage_assumptions()

    validate_required_fields(
        policy,
        [
            "policy_name",
            "retention_days",
            "backup_interval_hours",
            "cold_transition_days"
        ],
        "Backup policy"
    )

    validate_text(
        policy["policy_name"],
        "Policy name"
    )

    current = calculate_current_backup_cost(
        resource,
        assumptions=assumptions
    )

    proposed = calculate_backup_cost(
        protected_data_gb=resource[
            "protected_data_gb"
        ],
        daily_change_percentage=resource[
            "daily_change_percentage"
        ],
        retention_days=policy[
            "retention_days"
        ],
        backup_interval_hours=policy[
            "backup_interval_hours"
        ],
        cold_transition_days=policy[
            "cold_transition_days"
        ],
        monthly_restore_gb=resource[
            "monthly_restore_gb"
        ],
        assumptions=assumptions
    )

    recovery = evaluate_backup_recovery_requirements(
        resource=resource,
        retention_days=policy[
            "retention_days"
        ],
        backup_interval_hours=policy[
            "backup_interval_hours"
        ],
        cold_transition_days=policy[
            "cold_transition_days"
        ],
        assumptions=assumptions
    )

    current_monthly_cost = current[
        "monthly_total_cost"
    ]

    proposed_monthly_cost = proposed[
        "monthly_total_cost"
    ]

    monthly_savings = (
        current_monthly_cost
        - proposed_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    savings_percentage = (
        monthly_savings
        / current_monthly_cost
        * 100
        if current_monthly_cost > 0
        else 0
    )

    storage_reduction_gb = (
        current["total_backup_storage_gb"]
        - proposed["total_backup_storage_gb"]
    )

    recovery_point_reduction = (
        current["estimated_recovery_points"]
        - proposed["estimated_recovery_points"]
    )

    retention_reduction_days = (
        current["retention_days"]
        - proposed["retention_days"]
    )

    backup_interval_change_hours = (
        proposed["backup_interval_hours"]
        - current["backup_interval_hours"]
    )

    retention_changed = (
        current["retention_days"]
        != proposed["retention_days"]
    )

    frequency_changed = (
        current["backup_interval_hours"]
        != proposed["backup_interval_hours"]
    )

    cold_transition_changed = (
        current["cold_transition_days"]
        != proposed["cold_transition_days"]
    )

    configuration_changed = any([
        retention_changed,
        frequency_changed,
        cold_transition_changed
    ])

    change_count = sum([
        retention_changed,
        frequency_changed,
        cold_transition_changed
    ])

    constraints = assumptions[
        "optimization_constraints"
    ]

    rejection_reasons = list(
        recovery["rejection_reasons"]
    )

    if not configuration_changed:

        rejection_reasons.append(
            "Policy does not change the "
            "existing backup configuration."
        )

    if monthly_savings <= 0:

        rejection_reasons.append(
            "Policy does not reduce modeled "
            "recurring backup costs."
        )

    if (
        savings_percentage
        < constraints["minimum_savings_percentage"]
    ):

        rejection_reasons.append(
            "Savings are below the minimum "
            "optimization threshold."
        )

    recommended = not rejection_reasons

    # A compliant policy may still be necessary
    # when it repairs an existing recovery violation,
    # even if it increases costs.

    compliance_remediation = (
        not current[
            "recovery_requirements_satisfied"
        ]
        and recovery[
            "recovery_requirements_satisfied"
        ]
        and configuration_changed
    )

    changes = []

    if retention_changed:

        changes.append(
            f"Change retention from "
            f"{current['retention_days']} to "
            f"{proposed['retention_days']} days."
        )

    if frequency_changed:

        changes.append(
            f"Change backup interval from "
            f"{current['backup_interval_hours']} to "
            f"{proposed['backup_interval_hours']} hours."
        )

    if cold_transition_changed:

        if proposed["cold_transition_days"] is None:

            changes.append(
                "Disable cold storage transitions."
            )

        else:

            changes.append(
                "Transition eligible backup data "
                f"to cold storage after "
                f"{proposed['cold_transition_days']} days."
            )

    if not changes:

        changes.append(
            "Retain the existing backup policy."
        )

    warnings = (
        current["warnings"]
        + proposed["warnings"]
    )

    warnings.extend([
        "Backup savings are steady-state estimates. "
        "Existing backups may remain billable until "
        "their retention periods expire.",

        "No backup deletion, retention change or "
        "storage transition is executed.",

        "Implementation and migration costs "
        "are not modeled.",

        "Actual recovery performance must be "
        "validated through restore testing."
    ])

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "department": resource["department"],
        "environment": resource["environment"],
        "region": resource["region"],
        "protected_resource_type": resource[
            "protected_resource_type"
        ],
        "policy_name": policy["policy_name"],
        "currency": assumptions["currency"],

        "current_retention_days": current[
            "retention_days"
        ],
        "proposed_retention_days": proposed[
            "retention_days"
        ],
        "required_retention_days": resource[
            "required_retention_days"
        ],
        "retention_reduction_days": (
            retention_reduction_days
        ),

        "current_backup_interval_hours": current[
            "backup_interval_hours"
        ],
        "proposed_backup_interval_hours": proposed[
            "backup_interval_hours"
        ],
        "backup_interval_change_hours": (
            backup_interval_change_hours
        ),

        "current_cold_transition_days": current[
            "cold_transition_days"
        ],
        "proposed_cold_transition_days": proposed[
            "cold_transition_days"
        ],

        "current_backup_storage_gb": current[
            "total_backup_storage_gb"
        ],
        "proposed_backup_storage_gb": proposed[
            "total_backup_storage_gb"
        ],
        "storage_reduction_gb": (
            storage_reduction_gb
        ),

        "current_warm_storage_gb": current[
            "warm_storage_gb"
        ],
        "proposed_warm_storage_gb": proposed[
            "warm_storage_gb"
        ],
        "current_cold_storage_gb": current[
            "cold_storage_gb"
        ],
        "proposed_cold_storage_gb": proposed[
            "cold_storage_gb"
        ],

        "current_recovery_points": current[
            "estimated_recovery_points"
        ],
        "proposed_recovery_points": proposed[
            "estimated_recovery_points"
        ],
        "recovery_point_reduction": (
            recovery_point_reduction
        ),

        "current_monthly_cost": current_monthly_cost,
        "proposed_monthly_cost": proposed_monthly_cost,
        "current_annual_cost": current[
            "annual_total_cost"
        ],
        "proposed_annual_cost": proposed[
            "annual_total_cost"
        ],

        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "savings_percentage": savings_percentage,

        "current_monthly_storage_cost": current[
            "monthly_storage_cost"
        ],
        "proposed_monthly_storage_cost": proposed[
            "monthly_storage_cost"
        ],
        "current_monthly_restore_cost": current[
            "monthly_restore_cost"
        ],
        "proposed_monthly_restore_cost": proposed[
            "monthly_restore_cost"
        ],

        "current_recovery_compliant": current[
            "recovery_requirements_satisfied"
        ],
        "proposed_recovery_compliant": recovery[
            "recovery_requirements_satisfied"
        ],

        "required_rpo_hours": recovery[
            "required_rpo_hours"
        ],
        "estimated_rpo_hours": recovery[
            "estimated_rpo_hours"
        ],
        "required_rto_hours": recovery[
            "required_rto_hours"
        ],
        "estimated_rto_hours": recovery[
            "estimated_rto_hours"
        ],

        "retention_compliant": recovery[
            "retention_compliant"
        ],
        "rpo_compliant": recovery[
            "rpo_compliant"
        ],
        "rto_compliant": recovery[
            "rto_compliant"
        ],
        "cold_storage_compliant": recovery[
            "cold_storage_compliant"
        ],
        "minimum_cold_duration_satisfied": recovery[
            "minimum_cold_duration_satisfied"
        ],

        "configuration_changed": (
            configuration_changed
        ),
        "change_count": change_count,
        "recommended": recommended,
        "compliance_remediation": (
            compliance_remediation
        ),
        "recommendation_reasons": rejection_reasons,
        "recommended_changes": changes,

        "production_validation_required": True,
        "pricing_source": proposed["pricing_source"],
        "current_details": current,
        "proposed_details": proposed,
        "recovery_details": recovery,
        "warnings": list(dict.fromkeys(warnings))
    }


# ---------------------------------------------------------
# Compare Backup Optimization Policies
# ---------------------------------------------------------

def compare_backup_policies(
    resource,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    candidates = generate_backup_policy_candidates(
        resource,
        assumptions=assumptions
    )

    results = [
        evaluate_backup_policy(
            resource=resource,
            policy=policy,
            assumptions=assumptions
        )
        for policy in candidates
    ]

    eligible_results = [
        result
        for result in results
        if result["recommended"]
    ]

    # Prefer greater financial savings.
    # When savings are equal, prefer fewer
    # configuration changes and faster recovery.

    eligible_results.sort(
        key=lambda result: (
            -round(result["monthly_savings"], 8),
            result["change_count"],
            result["estimated_rpo_hours"],
            result["estimated_rto_hours"],
            SUPPORTED_BACKUP_POLICIES.index(
                result["policy_name"]
            )
        )
    )

    remediation_results = [
        result
        for result in results
        if result["compliance_remediation"]
    ]

    remediation_results.sort(
        key=lambda result: (
            result["proposed_monthly_cost"],
            result["change_count"],
            result["estimated_rpo_hours"],
            result["estimated_rto_hours"]
        )
    )

    if eligible_results:

        selected_policy = eligible_results[0]

        selection_status = "Optimization Recommended"

    elif remediation_results:

        selected_policy = remediation_results[0]

        selection_status = "Compliance Remediation"

    else:

        selected_policy = results[0]

        if selected_policy[
            "current_recovery_compliant"
        ]:

            selection_status = "Retain Current Policy"

        else:

            selection_status = (
                "Manual Remediation Required"
            )

    records = []

    for result in results:

        records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Policy": result["policy_name"],

            "Current Retention (Days)": result[
                "current_retention_days"
            ],
            "Proposed Retention (Days)": result[
                "proposed_retention_days"
            ],
            "Proposed Backup Interval (Hours)": result[
                "proposed_backup_interval_hours"
            ],
            "Cold Transition (Days)": result[
                "proposed_cold_transition_days"
            ],

            "Current Backup Storage (GB)": result[
                "current_backup_storage_gb"
            ],
            "Proposed Backup Storage (GB)": result[
                "proposed_backup_storage_gb"
            ],
            "Storage Reduction (GB)": result[
                "storage_reduction_gb"
            ],
            "Proposed Warm Storage (GB)": result[
                "proposed_warm_storage_gb"
            ],
            "Proposed Cold Storage (GB)": result[
                "proposed_cold_storage_gb"
            ],

            "Current Monthly Cost (USD)": result[
                "current_monthly_cost"
            ],
            "Proposed Monthly Cost (USD)": result[
                "proposed_monthly_cost"
            ],
            "Monthly Savings (USD)": result[
                "monthly_savings"
            ],
            "Annual Savings (USD)": result[
                "annual_savings"
            ],
            "Savings (%)": result[
                "savings_percentage"
            ],

            "Required RPO (Hours)": result[
                "required_rpo_hours"
            ],
            "Estimated RPO (Hours)": result[
                "estimated_rpo_hours"
            ],
            "Required RTO (Hours)": result[
                "required_rto_hours"
            ],
            "Estimated RTO (Hours)": result[
                "estimated_rto_hours"
            ],

            "Retention Compliant": result[
                "retention_compliant"
            ],
            "RPO Compliant": result[
                "rpo_compliant"
            ],
            "RTO Compliant": result[
                "rto_compliant"
            ],
            "Recovery Compliant": result[
                "proposed_recovery_compliant"
            ],

            "Configuration Changes": result[
                "change_count"
            ],
            "Recommended": result[
                "recommended"
            ],
            "Compliance Remediation": result[
                "compliance_remediation"
            ],
            "Recommendation Reasons": "; ".join(
                result["recommendation_reasons"]
            ),
            "Proposed Changes": " ".join(
                result["recommended_changes"]
            ),
            "Selected": (
                result["policy_name"]
                == selected_policy["policy_name"]
            )
        })

    comparison = pd.DataFrame(records)

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "comparison": comparison,
        "policy_results": results,
        "selected_policy": selected_policy,
        "selection_status": selection_status,
        "eligible_policy_count": len(
            eligible_results
        ),
        "optimization_available": bool(
            eligible_results
        ),
        "compliance_remediation_available": bool(
            remediation_results
        )
    }


# ---------------------------------------------------------
# Consolidated Backup Optimization Report
# ---------------------------------------------------------

def generate_backup_optimization_report(
    inventory=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if inventory is None:
        inventory = load_storage_resources()

    validate_storage_inventory(inventory)

    resource_comparisons = []

    selected_policies = []

    comparison_frames = []

    records = []

    warnings = []

    for resource in inventory["backup_resources"]:

        comparison = compare_backup_policies(
            resource,
            assumptions=assumptions
        )

        selected = comparison["selected_policy"]

        resource_comparisons.append(comparison)

        selected_policies.append(selected)

        comparison_frames.append(
            comparison["comparison"]
        )

        warnings.extend(selected["warnings"])

        records.append({
            "Resource ID": selected["resource_id"],
            "Resource Name": selected["resource_name"],
            "Department": selected["department"],
            "Environment": selected["environment"],
            "Region": selected["region"],
            "Protected Resource Type": selected[
                "protected_resource_type"
            ],
            "Selected Policy": selected[
                "policy_name"
            ],
            "Selection Status": comparison[
                "selection_status"
            ],

            "Current Retention (Days)": selected[
                "current_retention_days"
            ],
            "Proposed Retention (Days)": selected[
                "proposed_retention_days"
            ],
            "Required Retention (Days)": selected[
                "required_retention_days"
            ],

            "Current Backup Interval (Hours)": selected[
                "current_backup_interval_hours"
            ],
            "Proposed Backup Interval (Hours)": selected[
                "proposed_backup_interval_hours"
            ],

            "Current Backup Storage (GB)": selected[
                "current_backup_storage_gb"
            ],
            "Proposed Backup Storage (GB)": selected[
                "proposed_backup_storage_gb"
            ],
            "Storage Reduction (GB)": selected[
                "storage_reduction_gb"
            ],
            "Proposed Warm Storage (GB)": selected[
                "proposed_warm_storage_gb"
            ],
            "Proposed Cold Storage (GB)": selected[
                "proposed_cold_storage_gb"
            ],

            "Current Monthly Cost (USD)": selected[
                "current_monthly_cost"
            ],
            "Proposed Monthly Cost (USD)": selected[
                "proposed_monthly_cost"
            ],
            "Monthly Savings (USD)": selected[
                "monthly_savings"
            ],
            "Annual Savings (USD)": selected[
                "annual_savings"
            ],
            "Savings (%)": selected[
                "savings_percentage"
            ],

            "Current Recovery Compliant": selected[
                "current_recovery_compliant"
            ],
            "Proposed Recovery Compliant": selected[
                "proposed_recovery_compliant"
            ],

            "Required RPO (Hours)": selected[
                "required_rpo_hours"
            ],
            "Estimated RPO (Hours)": selected[
                "estimated_rpo_hours"
            ],
            "Required RTO (Hours)": selected[
                "required_rto_hours"
            ],
            "Estimated RTO (Hours)": selected[
                "estimated_rto_hours"
            ],

            "Proposed Changes": " ".join(
                selected["recommended_changes"]
            ),
            "Pricing Source": selected[
                "pricing_source"
            ]
        })

    current_monthly_cost = sum(
        result["current_monthly_cost"]
        for result in selected_policies
    )

    optimized_monthly_cost = sum(
        result["proposed_monthly_cost"]
        for result in selected_policies
    )

    monthly_savings = (
        current_monthly_cost
        - optimized_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    current_storage_gb = sum(
        result["current_backup_storage_gb"]
        for result in selected_policies
    )

    optimized_storage_gb = sum(
        result["proposed_backup_storage_gb"]
        for result in selected_policies
    )

    current_compliant_count = sum(
        result["current_recovery_compliant"]
        for result in selected_policies
    )

    optimized_compliant_count = sum(
        result["proposed_recovery_compliant"]
        for result in selected_policies
    )

    resource_count = len(selected_policies)

    selected_results = pd.DataFrame(records)

    policy_comparison = (
        pd.concat(
            comparison_frames,
            ignore_index=True
        )
        if comparison_frames
        else pd.DataFrame()
    )

    financial_integrity_verified = math.isclose(
        sum(
            result["monthly_savings"]
            for result in selected_policies
        ),
        monthly_savings,
        abs_tol=1e-6
    )

    if not financial_integrity_verified:

        raise ValueError(
            "Backup optimization savings "
            "do not reconcile."
        )

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],
        "resource_count": resource_count,
        "candidate_policy_count": len(
            policy_comparison
        ),

        "optimized_resource_count": sum(
            comparison["selection_status"]
            == "Optimization Recommended"
            for comparison in resource_comparisons
        ),

        "unchanged_resource_count": sum(
            not result["configuration_changed"]
            for result in selected_policies
        ),

        "remediation_resource_count": sum(
            comparison["selection_status"]
            == "Compliance Remediation"
            for comparison in resource_comparisons
        ),

        "manual_remediation_count": sum(
            comparison["selection_status"]
            == "Manual Remediation Required"
            for comparison in resource_comparisons
        ),

        "current_monthly_cost": current_monthly_cost,
        "optimized_monthly_cost": optimized_monthly_cost,
        "monthly_savings": monthly_savings,

        "current_annual_cost": (
            current_monthly_cost
            * assumptions["months_per_year"]
        ),

        "optimized_annual_cost": (
            optimized_monthly_cost
            * assumptions["months_per_year"]
        ),

        "annual_savings": annual_savings,

        "savings_percentage": (
            monthly_savings
            / current_monthly_cost
            * 100
            if current_monthly_cost > 0
            else 0
        ),

        "current_backup_storage_gb": current_storage_gb,
        "optimized_backup_storage_gb": optimized_storage_gb,

        "storage_reduction_gb": (
            current_storage_gb
            - optimized_storage_gb
        ),

        "optimized_warm_storage_gb": sum(
            result["proposed_warm_storage_gb"]
            for result in selected_policies
        ),

        "optimized_cold_storage_gb": sum(
            result["proposed_cold_storage_gb"]
            for result in selected_policies
        ),

        "current_recovery_points": sum(
            result["current_recovery_points"]
            for result in selected_policies
        ),

        "optimized_recovery_points": sum(
            result["proposed_recovery_points"]
            for result in selected_policies
        ),

        "current_compliant_resource_count": (
            current_compliant_count
        ),

        "optimized_compliant_resource_count": (
            optimized_compliant_count
        ),

        "current_compliance_percentage": (
            current_compliant_count
            / resource_count
            * 100
            if resource_count
            else 0
        ),

        "optimized_compliance_percentage": (
            optimized_compliant_count
            / resource_count
            * 100
            if resource_count
            else 0
        ),

        "selected_policies": selected_results,
        "policy_comparison": policy_comparison,
        "resource_comparisons": resource_comparisons,
        "selected_policy_details": selected_policies,
        "financial_integrity_verified": (
            financial_integrity_verified
        ),
        "warnings": list(dict.fromkeys(warnings))
    }

# ---------------------------------------------------------
# Consolidated Storage Lifecycle Optimization Report
# ---------------------------------------------------------

def generate_storage_lifecycle_report(
    inventory=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if inventory is None:
        inventory = load_storage_resources()

    if pricing_data is None:
        pricing_data = load_pricing_data()

    validate_storage_inventory(inventory)

    resource_comparisons = []
    selected_policies = []
    comparison_frames = []
    cohort_frames = []
    records = []
    warnings = []

    for resource in inventory["storage_resources"]:

        comparison = compare_storage_lifecycle_policies(
            resource=resource,
            pricing_data=pricing_data,
            assumptions=assumptions
        )

        selected = comparison["selected_policy"]

        resource_comparisons.append(comparison)
        selected_policies.append(selected)

        comparison_frames.append(
            comparison["comparison"]
        )

        warnings.extend(selected["warnings"])

        cohorts = selected["cohort_results"].copy()

        cohorts.insert(
            0,
            "Resource ID",
            resource["resource_id"]
        )

        cohorts.insert(
            1,
            "Resource Name",
            resource["resource_name"]
        )

        cohorts.insert(
            2,
            "Selected Policy",
            selected["policy_name"]
        )

        cohort_frames.append(cohorts)

        records.append({
            "Resource ID": resource["resource_id"],
            "Resource Name": resource["resource_name"],
            "Department": resource["department"],
            "Environment": resource["environment"],
            "Region": resource["region"],

            "Selected Policy": selected[
                "policy_name"
            ],

            "Storage (GB)": selected[
                "total_storage_gb"
            ],

            "Object Count": selected[
                "total_object_count"
            ],

            "Transitioned Storage (GB)": selected[
                "transitioned_storage_gb"
            ],

            "Transitioned Objects": selected[
                "transitioned_objects"
            ],

            "Current Monthly Cost (USD)": selected[
                "current_monthly_cost"
            ],

            "Proposed Monthly Cost (USD)": selected[
                "proposed_monthly_cost"
            ],

            "Monthly Savings (USD)": selected[
                "monthly_savings"
            ],

            "Annual Savings (USD)": selected[
                "annual_savings"
            ],

            "Savings (%)": selected[
                "savings_percentage"
            ],

            "Transition Cost (USD)": selected[
                "transition_cost"
            ],

            "First-Year Net Savings (USD)": selected[
                "first_year_net_savings"
            ],

            "Payback (Months)": selected[
                "payback_months"
            ],

            "Rejected Cohorts": selected[
                "rejected_cohort_count"
            ],

            "Access Compliant": selected[
                "access_compliant"
            ],

            "Optimization Recommended": selected[
                "recommended"
            ]
        })

    current_monthly_cost = sum(
        result["current_monthly_cost"]
        for result in selected_policies
    )

    optimized_monthly_cost = sum(
        result["proposed_monthly_cost"]
        for result in selected_policies
    )

    monthly_savings = (
        current_monthly_cost
        - optimized_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * assumptions["months_per_year"]
    )

    transition_cost = sum(
        result["transition_cost"]
        for result in selected_policies
    )

    first_year_net_savings = (
        annual_savings
        - transition_cost
    )

    resource_count = len(selected_policies)

    optimized_resource_count = sum(
        result["recommended"]
        for result in selected_policies
    )

    access_compliant_count = sum(
        result["access_compliant"]
        for result in selected_policies
    )

    policy_comparison = (
        pd.concat(
            comparison_frames,
            ignore_index=True
        )
        if comparison_frames
        else pd.DataFrame()
    )

    cohort_results = (
        pd.concat(
            cohort_frames,
            ignore_index=True
        )
        if cohort_frames
        else pd.DataFrame()
    )

    financial_integrity_verified = all([
        math.isclose(
            sum(
                result["monthly_savings"]
                for result in selected_policies
            ),
            monthly_savings,
            abs_tol=1e-6
        ),

        math.isclose(
            sum(
                result["first_year_net_savings"]
                for result in selected_policies
            ),
            first_year_net_savings,
            abs_tol=1e-6
        )
    ])

    if not financial_integrity_verified:

        raise ValueError(
            "Storage lifecycle financial totals "
            "do not reconcile."
        )

    warnings.extend([
        "Storage lifecycle estimates assume "
        "a steady-state inventory.",

        "Annual savings assume recurring "
        "monthly storage and retrieval patterns.",

        "Aggregate account-level pricing tiers "
        "are not modeled.",

        "Lifecycle transitions are simulated "
        "and are not executed against AWS."
    ])

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],

        "resource_count": resource_count,

        "candidate_policy_count": len(
            policy_comparison
        ),

        "optimized_resource_count": (
            optimized_resource_count
        ),

        "unchanged_resource_count": (
            resource_count
            - optimized_resource_count
        ),

        "total_storage_gb": sum(
            result["total_storage_gb"]
            for result in selected_policies
        ),

        "total_object_count": sum(
            result["total_object_count"]
            for result in selected_policies
        ),

        "transitioned_storage_gb": sum(
            result["transitioned_storage_gb"]
            for result in selected_policies
        ),

        "transitioned_objects": sum(
            result["transitioned_objects"]
            for result in selected_policies
        ),

        "current_monthly_cost": current_monthly_cost,

        "optimized_monthly_cost": (
            optimized_monthly_cost
        ),

        "monthly_savings": monthly_savings,

        "current_annual_cost": (
            current_monthly_cost
            * assumptions["months_per_year"]
        ),

        "optimized_annual_cost": (
            optimized_monthly_cost
            * assumptions["months_per_year"]
        ),

        "annual_savings": annual_savings,

        "savings_percentage": (
            monthly_savings
            / current_monthly_cost
            * 100
            if current_monthly_cost > 0
            else 0
        ),

        "transition_cost": transition_cost,

        "first_year_net_savings": (
            first_year_net_savings
        ),

        "first_year_proposed_cost": (
            optimized_monthly_cost
            * assumptions["months_per_year"]
            + transition_cost
        ),

        "payback_months": (
            transition_cost / monthly_savings
            if monthly_savings > 0
            else None
        ),

        "access_compliant_resource_count": (
            access_compliant_count
        ),

        "access_compliance_percentage": (
            access_compliant_count
            / resource_count
            * 100
            if resource_count
            else 0
        ),

        "selected_policies": pd.DataFrame(records),
        "policy_comparison": policy_comparison,
        "cohort_results": cohort_results,

        "resource_comparisons": (
            resource_comparisons
        ),

        "selected_policy_details": (
            selected_policies
        ),

        "financial_integrity_verified": (
            financial_integrity_verified
        ),

        "warnings": list(dict.fromkeys(warnings))
    }


# ---------------------------------------------------------
# Consolidated Storage and Backup Optimization Report
# ---------------------------------------------------------

def generate_storage_optimization_report(
    inventory=None,
    pricing_data=None,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_storage_assumptions()

    if inventory is None:
        inventory = load_storage_resources()

    if pricing_data is None:
        pricing_data = load_pricing_data()

    validate_storage_inventory(inventory)

    inventory_summary = summarize_storage_inventory(
        inventory
    )

    current_storage = generate_current_storage_report(
        inventory=inventory,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    current_backup = generate_current_backup_report(
        inventory=inventory,
        assumptions=assumptions
    )

    lifecycle = generate_storage_lifecycle_report(
        inventory=inventory,
        pricing_data=pricing_data,
        assumptions=assumptions
    )

    backup = generate_backup_optimization_report(
        inventory=inventory,
        assumptions=assumptions
    )

    months_per_year = assumptions[
        "months_per_year"
    ]

    current_monthly_cost = (
        lifecycle["current_monthly_cost"]
        + backup["current_monthly_cost"]
    )

    optimized_monthly_cost = (
        lifecycle["optimized_monthly_cost"]
        + backup["optimized_monthly_cost"]
    )

    monthly_savings = (
        current_monthly_cost
        - optimized_monthly_cost
    )

    annual_savings = (
        monthly_savings
        * months_per_year
    )

    transition_cost = lifecycle[
        "transition_cost"
    ]

    first_year_net_savings = (
        annual_savings
        - transition_cost
    )

    savings_percentage = (
        monthly_savings
        / current_monthly_cost
        * 100
        if current_monthly_cost > 0
        else 0
    )

    # -----------------------------------------------------
    # Financial Summary by Component
    # -----------------------------------------------------

    component_summary = pd.DataFrame([
        {
            "Component": "S3 Object Storage",

            "Resource Count": lifecycle[
                "resource_count"
            ],

            "Optimized Resources": lifecycle[
                "optimized_resource_count"
            ],

            "Current Monthly Cost (USD)": lifecycle[
                "current_monthly_cost"
            ],

            "Optimized Monthly Cost (USD)": lifecycle[
                "optimized_monthly_cost"
            ],

            "Monthly Savings (USD)": lifecycle[
                "monthly_savings"
            ],

            "Annual Savings (USD)": lifecycle[
                "annual_savings"
            ],

            "Savings (%)": lifecycle[
                "savings_percentage"
            ],

            "Modeled Transition Cost (USD)": (
                transition_cost
            ),

            "First-Year Net Savings (USD)": lifecycle[
                "first_year_net_savings"
            ]
        },
        {
            "Component": "Backup Storage and Restores",

            "Resource Count": backup[
                "resource_count"
            ],

            "Optimized Resources": backup[
                "optimized_resource_count"
            ],

            "Current Monthly Cost (USD)": backup[
                "current_monthly_cost"
            ],

            "Optimized Monthly Cost (USD)": backup[
                "optimized_monthly_cost"
            ],

            "Monthly Savings (USD)": backup[
                "monthly_savings"
            ],

            "Annual Savings (USD)": backup[
                "annual_savings"
            ],

            "Savings (%)": backup[
                "savings_percentage"
            ],

            "Modeled Transition Cost (USD)": 0,

            "First-Year Net Savings (USD)": backup[
                "annual_savings"
            ]
        }
    ])

    # -----------------------------------------------------
    # Unified Resource Recommendations
    # -----------------------------------------------------

    recommendation_records = []

    for result in lifecycle[
        "selected_policy_details"
    ]:

        recommendation_records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Department": result["department"],
            "Environment": result["environment"],
            "Region": result["region"],
            "Component": "S3 Object Storage",

            "Selected Policy": result[
                "policy_name"
            ],

            "Status": (
                "Optimization Recommended"
                if result["recommended"]
                else (
                    "Retain Current Policy"
                    if result["access_compliant"]
                    else "Manual Remediation Required"
                )
            ),

            "Current Monthly Cost (USD)": result[
                "current_monthly_cost"
            ],

            "Optimized Monthly Cost (USD)": result[
                "proposed_monthly_cost"
            ],

            "Monthly Savings (USD)": result[
                "monthly_savings"
            ],

            "Annual Savings (USD)": result[
                "annual_savings"
            ],

            "Savings (%)": result[
                "savings_percentage"
            ],

            "Modeled Transition Cost (USD)": result[
                "transition_cost"
            ],

            "First-Year Net Savings (USD)": result[
                "first_year_net_savings"
            ],

            "Requirements Satisfied": result[
                "access_compliant"
            ],

            "Production Validation Required": True
        })

    for comparison in backup[
        "resource_comparisons"
    ]:

        result = comparison["selected_policy"]

        recommendation_records.append({
            "Resource ID": result["resource_id"],
            "Resource Name": result["resource_name"],
            "Department": result["department"],
            "Environment": result["environment"],
            "Region": result["region"],
            "Component": "Backup Storage and Restores",

            "Selected Policy": result[
                "policy_name"
            ],

            "Status": comparison[
                "selection_status"
            ],

            "Current Monthly Cost (USD)": result[
                "current_monthly_cost"
            ],

            "Optimized Monthly Cost (USD)": result[
                "proposed_monthly_cost"
            ],

            "Monthly Savings (USD)": result[
                "monthly_savings"
            ],

            "Annual Savings (USD)": result[
                "annual_savings"
            ],

            "Savings (%)": result[
                "savings_percentage"
            ],

            "Modeled Transition Cost (USD)": 0,

            "First-Year Net Savings (USD)": result[
                "annual_savings"
            ],

            "Requirements Satisfied": result[
                "proposed_recovery_compliant"
            ],

            "Production Validation Required": True
        })

    recommendations = pd.DataFrame(
        recommendation_records
    )

    if not recommendations.empty:

        recommendations = (
            recommendations.sort_values(
                by="Monthly Savings (USD)",
                ascending=False
            ).reset_index(drop=True)
        )

        selected_recommendations = recommendations[
            recommendations["Status"]
            == "Optimization Recommended"
        ].copy()

        financial_columns = [
            "Current Monthly Cost (USD)",
            "Optimized Monthly Cost (USD)",
            "Monthly Savings (USD)",
            "Annual Savings (USD)",
            "Modeled Transition Cost (USD)",
            "First-Year Net Savings (USD)"
        ]

        department_summary = (
            recommendations.groupby(
                "Department",
                as_index=False
            )[financial_columns]
            .sum()
        )

        department_summary["Savings (%)"] = np.where(
            department_summary[
                "Current Monthly Cost (USD)"
            ] > 0,

            department_summary[
                "Monthly Savings (USD)"
            ]
            / department_summary[
                "Current Monthly Cost (USD)"
            ]
            * 100,

            0
        )

        department_summary = (
            department_summary.sort_values(
                by="Monthly Savings (USD)",
                ascending=False
            ).reset_index(drop=True)
        )

    else:

        selected_recommendations = pd.DataFrame()
        department_summary = pd.DataFrame()

    # -----------------------------------------------------
    # Financial and Operational Integrity
    # -----------------------------------------------------

    financial_integrity_verified = all([
        lifecycle["financial_integrity_verified"],

        backup["financial_integrity_verified"],

        math.isclose(
            current_storage["monthly_total_cost"]
            + current_backup["monthly_total_cost"],
            current_monthly_cost,
            abs_tol=1e-6
        ),

        math.isclose(
            lifecycle["monthly_savings"]
            + backup["monthly_savings"],
            monthly_savings,
            abs_tol=1e-6
        ),

        math.isclose(
            component_summary[
                "Monthly Savings (USD)"
            ].sum(),
            monthly_savings,
            abs_tol=1e-6
        ),

        math.isclose(
            component_summary[
                "First-Year Net Savings (USD)"
            ].sum(),
            first_year_net_savings,
            abs_tol=1e-6
        )
    ])

    if not recommendations.empty:

        financial_integrity_verified = (
            financial_integrity_verified
            and math.isclose(
                recommendations[
                    "Monthly Savings (USD)"
                ].sum(),
                monthly_savings,
                abs_tol=1e-6
            )
            and math.isclose(
                department_summary[
                    "Monthly Savings (USD)"
                ].sum(),
                monthly_savings,
                abs_tol=1e-6
            )
        )

    if not financial_integrity_verified:

        raise ValueError(
            "Consolidated storage and backup "
            "financial totals do not reconcile."
        )

    total_resource_count = (
        lifecycle["resource_count"]
        + backup["resource_count"]
    )

    optimized_resource_count = (
        lifecycle["optimized_resource_count"]
        + backup["optimized_resource_count"]
    )

    compliant_resource_count = (
        lifecycle["access_compliant_resource_count"]
        + backup["optimized_compliant_resource_count"]
    )

    requirements_satisfied = (
        compliant_resource_count
        == total_resource_count
    )

    warnings = (
        lifecycle["warnings"]
        + backup["warnings"]
    )

    warnings.extend([
        "This report uses a synthetic storage "
        "and backup inventory.",

        "Pricing combines cached Floci S3 prices "
        "with illustrative pricing assumptions.",

        "Backup implementation and migration "
        "costs are excluded from first-year savings.",

        "First-year savings assume steady-state "
        "monthly savings for twelve months.",

        "Backup retention changes may take time "
        "to produce the modeled savings.",

        "Recovery requirements are evaluated "
        "using assumptions rather than measured "
        "production restore performance.",

        "This inventory is a separate demonstration "
        "scenario. Savings must not be added to "
        "other platform modules without reconciling "
        "overlapping resources."
    ])

    # -----------------------------------------------------
    # Final Report
    # -----------------------------------------------------

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "data_source": inventory["source"],

        "inventory_summary": inventory_summary,

        "total_resource_count": total_resource_count,

        "storage_resource_count": lifecycle[
            "resource_count"
        ],

        "backup_resource_count": backup[
            "resource_count"
        ],

        "candidate_policy_count": (
            lifecycle["candidate_policy_count"]
            + backup["candidate_policy_count"]
        ),

        "optimized_resource_count": (
            optimized_resource_count
        ),

        "unchanged_resource_count": (
            lifecycle["unchanged_resource_count"]
            + backup["unchanged_resource_count"]
        ),

        "remediation_resource_count": backup[
            "remediation_resource_count"
        ],

        "manual_remediation_count": (
            lifecycle["resource_count"]
            - lifecycle["access_compliant_resource_count"]
            + backup["manual_remediation_count"]
        ),

        "current_monthly_cost": current_monthly_cost,

        "optimized_monthly_cost": (
            optimized_monthly_cost
        ),

        "monthly_savings": monthly_savings,

        "current_annual_cost": (
            current_monthly_cost
            * months_per_year
        ),

        "optimized_annual_cost": (
            optimized_monthly_cost
            * months_per_year
        ),

        "annual_savings": annual_savings,

        "savings_percentage": savings_percentage,

        "transition_cost": transition_cost,

        "first_year_net_savings": (
            first_year_net_savings
        ),

        "first_year_proposed_cost": (
            optimized_monthly_cost
            * months_per_year
            + transition_cost
        ),

        "modeled_transition_payback_months": (
            transition_cost / monthly_savings
            if monthly_savings > 0
            else None
        ),

        "storage_transitioned_gb": lifecycle[
            "transitioned_storage_gb"
        ],

        "backup_storage_reduction_gb": backup[
            "storage_reduction_gb"
        ],

        "optimized_cold_backup_storage_gb": backup[
            "optimized_cold_storage_gb"
        ],

        "storage_access_compliance_percentage": lifecycle[
            "access_compliance_percentage"
        ],

        "backup_recovery_compliance_percentage": backup[
            "optimized_compliance_percentage"
        ],

        "compliant_resource_count": (
            compliant_resource_count
        ),

        "requirements_satisfied": (
            requirements_satisfied
        ),

        "production_validation_required": True,

        "financial_integrity_verified": (
            financial_integrity_verified
        ),

        "component_summary": component_summary,

        "department_summary": department_summary,

        "recommendations": recommendations,

        "selected_recommendations": (
            selected_recommendations
        ),

        "current_storage": current_storage,
        "current_backup": current_backup,
        "lifecycle": lifecycle,
        "backup": backup,

        "assumptions": assumptions,

        "warnings": list(dict.fromkeys(warnings))
    }