import json
import numpy as np
from contextlib import closing

from services.configuration_service import get_connection
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# File Paths
# ---------------------------------------------------------

ASSUMPTIONS_PATH = Path("data/tagging_assumptions.json")

RESOURCES_PATH = Path("data/tagging_resources.json")

BILLING_DATA_PATH = Path("data/sample_billing.csv")


# ---------------------------------------------------------
# Required Fields
# ---------------------------------------------------------

REQUIRED_RESOURCE_FIELDS = {
    "resource_id",
    "resource_name",
    "service",
    "region",
    "tags"
}

REQUIRED_BILLING_COLUMNS = {
    "Date",
    "Service",
    "Region",
    "Department",
    "Project",
    "ResourceId",
    "CostUSD",
    "Source"
}


# ---------------------------------------------------------
# Load Tagging Assumptions
# ---------------------------------------------------------

def load_tagging_assumptions(path=ASSUMPTIONS_PATH):

    path = Path(path)

    with path.open("r", encoding="utf-8") as file:

        assumptions = json.load(file)

    if not isinstance(assumptions, dict):

        raise ValueError(
            "Tagging assumptions must be a JSON object."
        )

    required_fields = {
        "currency",
        "source",
        "required_tags",
        "allocation_dimensions",
        "allowed_tag_values",
        "department_cost_centers",
        "compliance_thresholds",
        "allocation_policy",
        "reporting_policy"
    }

    missing_fields = required_fields - set(assumptions)

    if missing_fields:

        raise ValueError(
            f"Missing tagging assumption fields: "
            f"{sorted(missing_fields)}"
        )

    required_tags = assumptions["required_tags"]

    if not isinstance(required_tags, list) or not required_tags:

        raise ValueError(
            "Required tags must be a non-empty list."
        )

    if any(
        not isinstance(tag, str) or not tag.strip()
        for tag in required_tags
    ):

        raise ValueError(
            "Required tag names must be non-empty strings."
        )

    if len(required_tags) != len(set(required_tags)):

        raise ValueError(
            "Required tag names must be unique."
        )

    dimensions = assumptions["allocation_dimensions"]

    if not isinstance(dimensions, list) or not dimensions:

        raise ValueError(
            "Allocation dimensions must be a non-empty list."
        )

    if any(
        not isinstance(dimension, str)
        or dimension not in required_tags
        for dimension in dimensions
    ):

        raise ValueError(
            "Allocation dimensions must reference required tags."
        )

    if len(dimensions) != len(set(dimensions)):

        raise ValueError(
            "Allocation dimensions must be unique."
        )

    return assumptions


# ---------------------------------------------------------
# Validate Resource Inventory Structure
# ---------------------------------------------------------

def validate_tagging_inventory(inventory):

    if not isinstance(inventory, dict):

        raise ValueError(
            "Tagging inventory must be a dictionary."
        )

    required_fields = {
        "organization",
        "currency",
        "source",
        "billing_source",
        "resources"
    }

    missing_fields = required_fields - set(inventory)

    if missing_fields:

        raise ValueError(
            f"Missing inventory fields: "
            f"{sorted(missing_fields)}"
        )

    for field in required_fields - {"resources"}:

        value = inventory[field]

        if not isinstance(value, str) or not value.strip():

            raise ValueError(
                f"Inventory field '{field}' must be "
                "a non-empty string."
            )

    resources = inventory["resources"]

    if not isinstance(resources, list):

        raise ValueError(
            "Inventory resources must be a list."
        )

    resource_ids = set()

    for resource in resources:

        if not isinstance(resource, dict):

            raise ValueError(
                "Each resource must be a dictionary."
            )

        missing_fields = (
            REQUIRED_RESOURCE_FIELDS - set(resource)
        )

        if missing_fields:

            raise ValueError(
                f"Missing resource fields: "
                f"{sorted(missing_fields)}"
            )

        for field in REQUIRED_RESOURCE_FIELDS - {"tags"}:

            value = resource[field]

            if not isinstance(value, str) or not value.strip():

                raise ValueError(
                    f"Resource field '{field}' must be "
                    "a non-empty string."
                )

        resource_id = resource["resource_id"]

        if resource_id != resource_id.strip():

            raise ValueError(
                f"Resource ID '{resource_id}' contains "
                "leading or trailing whitespace."
            )

        if resource_id in resource_ids:

            raise ValueError(
                f"Duplicate resource ID: {resource_id}"
            )

        resource_ids.add(resource_id)

        tags = resource["tags"]

        if not isinstance(tags, dict):

            raise ValueError(
                f"Tags for resource '{resource_id}' "
                "must be a dictionary."
            )

        for tag_key, tag_value in tags.items():

            if not isinstance(tag_key, str) or not tag_key.strip():

                raise ValueError(
                    f"Invalid tag key for resource "
                    f"'{resource_id}'."
                )

            if not isinstance(tag_value, str):

                raise ValueError(
                    f"Tag '{tag_key}' for resource "
                    f"'{resource_id}' must contain "
                    "a string value."
                )

    return inventory


# ---------------------------------------------------------
# Load Resource Tagging Inventory
# ---------------------------------------------------------

def load_tagging_resources(path=RESOURCES_PATH):

    path = Path(path)

    with path.open("r", encoding="utf-8") as file:

        inventory = json.load(file)

    return validate_tagging_inventory(inventory)


# ---------------------------------------------------------
# Convert Resource Inventory to DataFrame
# ---------------------------------------------------------

def get_tagging_inventory_dataframe(
    inventory=None,
    assumptions=None
):

    if inventory is None:

        inventory = load_tagging_resources()

    else:

        validate_tagging_inventory(inventory)

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    required_tags = assumptions["required_tags"]

    rows = []

    for resource in inventory["resources"]:

        tags = resource["tags"]

        row = {
            "Resource ID": resource["resource_id"],
            "Resource Name": resource["resource_name"],
            "Service": resource["service"],
            "Region": resource["region"],
            "Total Tags": len(tags),
            "Required Tags Present": sum(
                1
                for tag in required_tags
                if tag in tags and tags[tag].strip()
            ),
            "Custom Tags": sum(
                1
                for tag in tags
                if tag not in required_tags
            ),
            "Source": inventory["source"]
        }

        for tag in required_tags:

            row[tag] = tags.get(tag, "")

        rows.append(row)

    columns = [
        "Resource ID",
        "Resource Name",
        "Service",
        "Region",
        *required_tags,
        "Total Tags",
        "Required Tags Present",
        "Custom Tags",
        "Source"
    ]

    return pd.DataFrame(
        rows,
        columns=columns
    )

# ---------------------------------------------------------
# Initialize Tagging Database
# ---------------------------------------------------------

def initialize_tagging_database(db_path=None):

    with closing(get_connection(db_path)) as connection:

        with connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS tagging_resources (
                    resource_id TEXT PRIMARY KEY,
                    resource_name TEXT NOT NULL,
                    service TEXT NOT NULL,
                    region TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS resource_tags (
                    resource_id TEXT NOT NULL,
                    tag_key TEXT NOT NULL,
                    tag_value TEXT NOT NULL,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    PRIMARY KEY (resource_id, tag_key),

                    FOREIGN KEY (resource_id)
                        REFERENCES tagging_resources(resource_id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_resource_tags_key_value
                ON resource_tags(tag_key, tag_value)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_tagging_resources_service
                ON tagging_resources(service)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_tagging_resources_region
                ON tagging_resources(region)
            """)


# ---------------------------------------------------------
# Seed Resource Tagging Database
# ---------------------------------------------------------

def seed_tagging_resources(
    inventory=None,
    db_path=None
):

    if inventory is None:

        inventory = load_tagging_resources()

    else:

        validate_tagging_inventory(inventory)

    initialize_tagging_database(db_path)

    inserted_resources = 0
    skipped_resources = 0
    inserted_tags = 0

    with closing(get_connection(db_path)) as connection:

        with connection:

            for resource in inventory["resources"]:

                cursor = connection.execute("""
                    INSERT INTO tagging_resources (
                        resource_id,
                        resource_name,
                        service,
                        region,
                        source
                    )
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(resource_id) DO NOTHING
                """, (
                    resource["resource_id"],
                    resource["resource_name"],
                    resource["service"],
                    resource["region"],
                    inventory["source"]
                ))

                if cursor.rowcount == 0:

                    skipped_resources += 1

                    continue

                inserted_resources += 1

                for tag_key, tag_value in resource["tags"].items():

                    connection.execute("""
                        INSERT INTO resource_tags (
                            resource_id,
                            tag_key,
                            tag_value
                        )
                        VALUES (?, ?, ?)
                    """, (
                        resource["resource_id"],
                        tag_key,
                        tag_value
                    ))

                    inserted_tags += 1

    return {
        "inventory_resource_count": len(
            inventory["resources"]
        ),
        "inserted_resources": inserted_resources,
        "skipped_resources": skipped_resources,
        "inserted_tags": inserted_tags,
        "source": inventory["source"]
    }


# ---------------------------------------------------------
# Retrieve All Tagged Resources
# ---------------------------------------------------------

def list_tagging_resources(db_path=None):

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        resource_rows = connection.execute("""
            SELECT
                resource_id,
                resource_name,
                service,
                region,
                source,
                created_at,
                updated_at
            FROM tagging_resources
            ORDER BY resource_id
        """).fetchall()

        tag_rows = connection.execute("""
            SELECT
                resource_id,
                tag_key,
                tag_value
            FROM resource_tags
            ORDER BY resource_id, tag_key
        """).fetchall()

    tags_by_resource = {}

    for row in tag_rows:

        resource_id = row["resource_id"]

        if resource_id not in tags_by_resource:

            tags_by_resource[resource_id] = {}

        tags_by_resource[resource_id][
            row["tag_key"]
        ] = row["tag_value"]

    resources = []

    for row in resource_rows:

        resource = dict(row)

        resource["tags"] = tags_by_resource.get(
            resource["resource_id"],
            {}
        )

        resources.append(resource)

    return resources


# ---------------------------------------------------------
# Retrieve Individual Resource
# ---------------------------------------------------------

def get_tagging_resource(
    resource_id,
    db_path=None
):

    if (
        not isinstance(resource_id, str)
        or not resource_id.strip()
    ):

        raise ValueError(
            "Resource ID must be a non-empty string."
        )

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        resource_row = connection.execute("""
            SELECT
                resource_id,
                resource_name,
                service,
                region,
                source,
                created_at,
                updated_at
            FROM tagging_resources
            WHERE resource_id = ?
        """, (resource_id,)).fetchone()

        if resource_row is None:

            return None

        tag_rows = connection.execute("""
            SELECT
                tag_key,
                tag_value
            FROM resource_tags
            WHERE resource_id = ?
            ORDER BY tag_key
        """, (resource_id,)).fetchall()

    resource = dict(resource_row)

    resource["tags"] = {
        row["tag_key"]: row["tag_value"]
        for row in tag_rows
    }

    return resource


# ---------------------------------------------------------
# Load Persistent Tagging Inventory
# ---------------------------------------------------------

def load_persistent_tagging_inventory(db_path=None):

    assumptions = load_tagging_assumptions()

    original_inventory = load_tagging_resources()

    resources = list_tagging_resources(db_path)

    inventory = {
        "organization": original_inventory["organization"],
        "currency": assumptions["currency"],
        "source": "Persistent Synthetic Resource Tagging Inventory",
        "billing_source": original_inventory["billing_source"],
        "resources": resources
    }

    return validate_tagging_inventory(inventory)


# ---------------------------------------------------------
# Retrieve Tagging Database Summary
# ---------------------------------------------------------

def get_tagging_database_summary(db_path=None):

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        resource_count = connection.execute("""
            SELECT COUNT(*)
            FROM tagging_resources
        """).fetchone()[0]

        tag_count = connection.execute("""
            SELECT COUNT(*)
            FROM resource_tags
        """).fetchone()[0]

        tagged_resource_count = connection.execute("""
            SELECT COUNT(DISTINCT resource_id)
            FROM resource_tags
        """).fetchone()[0]

        distinct_tag_key_count = connection.execute("""
            SELECT COUNT(DISTINCT tag_key)
            FROM resource_tags
        """).fetchone()[0]

    untagged_resource_count = (
        resource_count - tagged_resource_count
    )

    return {
        "resource_count": resource_count,
        "tag_count": tag_count,
        "tagged_resource_count": tagged_resource_count,
        "untagged_resource_count": untagged_resource_count,
        "distinct_tag_key_count": distinct_tag_key_count,
        "average_tags_per_resource": (
            tag_count / resource_count
            if resource_count > 0
            else 0.0
        )
    }

# ---------------------------------------------------------
# Validate Resource Tag Input
# ---------------------------------------------------------

def validate_tag_input(
    tag_key,
    tag_value,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if not isinstance(tag_key, str) or not tag_key.strip():

        raise ValueError(
            "Tag key must be a non-empty string."
        )

    if not isinstance(tag_value, str):

        raise ValueError(
            "Tag value must be a string."
        )

    tag_key = tag_key.strip()
    tag_value = tag_value.strip()

    policy = assumptions["allocation_policy"]

    if (
        not tag_value
        and not policy["allow_empty_tag_values"]
    ):

        raise ValueError(
            "Tag value cannot be empty."
        )

    required_tags = assumptions["required_tags"]

    for required_tag in required_tags:

        if (
            tag_key.casefold() == required_tag.casefold()
            and tag_key != required_tag
        ):

            raise ValueError(
                f"Incorrect tag key capitalization. "
                f"Use '{required_tag}'."
            )

    if (
        tag_key not in required_tags
        and not policy["allow_custom_tags"]
    ):

        raise ValueError(
            f"Custom tag '{tag_key}' is not permitted."
        )

    allowed_values = assumptions["allowed_tag_values"]

    if tag_key in allowed_values:

        if tag_value not in allowed_values[tag_key]:

            raise ValueError(
                f"Invalid value '{tag_value}' for "
                f"tag '{tag_key}'. Allowed values: "
                f"{allowed_values[tag_key]}"
            )

    unallocated_label = policy["unallocated_label"]

    if tag_value.casefold() == unallocated_label.casefold():

        raise ValueError(
            f"'{unallocated_label}' is reserved "
            "for cost allocation reporting."
        )

    return tag_key, tag_value


# ---------------------------------------------------------
# Create or Update Resource Tag
# ---------------------------------------------------------

def set_resource_tag(
    resource_id,
    tag_key,
    tag_value,
    db_path=None
):

    assumptions = load_tagging_assumptions()

    tag_key, tag_value = validate_tag_input(
        tag_key,
        tag_value,
        assumptions
    )

    if not isinstance(resource_id, str) or not resource_id.strip():

        raise ValueError(
            "Resource ID must be a non-empty string."
        )

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        with connection:

            resource = connection.execute("""
                SELECT resource_id
                FROM tagging_resources
                WHERE resource_id = ?
            """, (resource_id,)).fetchone()

            if resource is None:

                raise ValueError(
                    f"Resource '{resource_id}' does not exist."
                )

            existing_tag = connection.execute("""
                SELECT tag_value
                FROM resource_tags
                WHERE resource_id = ?
                    AND tag_key = ?
            """, (
                resource_id,
                tag_key
            )).fetchone()

            previous_value = (
                existing_tag["tag_value"]
                if existing_tag is not None
                else None
            )

            if previous_value == tag_value:

                return {
                    "resource_id": resource_id,
                    "tag_key": tag_key,
                    "previous_value": previous_value,
                    "tag_value": tag_value,
                    "action": "Unchanged"
                }

            connection.execute("""
                INSERT INTO resource_tags (
                    resource_id,
                    tag_key,
                    tag_value
                )
                VALUES (?, ?, ?)

                ON CONFLICT(resource_id, tag_key)
                DO UPDATE SET
                    tag_value = excluded.tag_value,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                resource_id,
                tag_key,
                tag_value
            ))

            connection.execute("""
                UPDATE tagging_resources
                SET updated_at = CURRENT_TIMESTAMP
                WHERE resource_id = ?
            """, (resource_id,))

    return {
        "resource_id": resource_id,
        "tag_key": tag_key,
        "previous_value": previous_value,
        "tag_value": tag_value,
        "action": (
            "Created"
            if existing_tag is None
            else "Updated"
        )
    }


# ---------------------------------------------------------
# Delete Individual Resource Tag
# ---------------------------------------------------------

def delete_resource_tag(
    resource_id,
    tag_key,
    db_path=None
):

    if not isinstance(resource_id, str) or not resource_id.strip():

        raise ValueError(
            "Resource ID must be a non-empty string."
        )

    if not isinstance(tag_key, str) or not tag_key.strip():

        raise ValueError(
            "Tag key must be a non-empty string."
        )

    tag_key = tag_key.strip()

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        with connection:

            resource = connection.execute("""
                SELECT resource_id
                FROM tagging_resources
                WHERE resource_id = ?
            """, (resource_id,)).fetchone()

            if resource is None:

                raise ValueError(
                    f"Resource '{resource_id}' does not exist."
                )

            existing_tag = connection.execute("""
                SELECT tag_value
                FROM resource_tags
                WHERE resource_id = ?
                    AND tag_key = ?
            """, (
                resource_id,
                tag_key
            )).fetchone()

            if existing_tag is None:

                return {
                    "resource_id": resource_id,
                    "tag_key": tag_key,
                    "previous_value": None,
                    "deleted": False,
                    "action": "Not Found"
                }

            connection.execute("""
                DELETE FROM resource_tags
                WHERE resource_id = ?
                    AND tag_key = ?
            """, (
                resource_id,
                tag_key
            ))

            connection.execute("""
                UPDATE tagging_resources
                SET updated_at = CURRENT_TIMESTAMP
                WHERE resource_id = ?
            """, (resource_id,))

    return {
        "resource_id": resource_id,
        "tag_key": tag_key,
        "previous_value": existing_tag["tag_value"],
        "deleted": True,
        "action": "Deleted"
    }


# ---------------------------------------------------------
# Replace All Tags for a Resource
# ---------------------------------------------------------

def replace_resource_tags(
    resource_id,
    tags,
    db_path=None
):

    if not isinstance(resource_id, str) or not resource_id.strip():

        raise ValueError(
            "Resource ID must be a non-empty string."
        )

    if not isinstance(tags, dict):

        raise ValueError(
            "Resource tags must be a dictionary."
        )

    assumptions = load_tagging_assumptions()

    validated_tags = {}

    for tag_key, tag_value in tags.items():

        key, value = validate_tag_input(
            tag_key,
            tag_value,
            assumptions
        )

        if key in validated_tags:

            raise ValueError(
                f"Duplicate normalized tag key: {key}"
            )

        validated_tags[key] = value

    initialize_tagging_database(db_path)

    with closing(get_connection(db_path)) as connection:

        with connection:

            resource = connection.execute("""
                SELECT resource_id
                FROM tagging_resources
                WHERE resource_id = ?
            """, (resource_id,)).fetchone()

            if resource is None:

                raise ValueError(
                    f"Resource '{resource_id}' does not exist."
                )

            existing_rows = connection.execute("""
                SELECT tag_key, tag_value
                FROM resource_tags
                WHERE resource_id = ?
            """, (resource_id,)).fetchall()

            previous_tags = {
                row["tag_key"]: row["tag_value"]
                for row in existing_rows
            }

            created_count = 0
            updated_count = 0
            deleted_count = 0
            unchanged_count = 0

            for key in previous_tags:

                if key not in validated_tags:

                    connection.execute("""
                        DELETE FROM resource_tags
                        WHERE resource_id = ?
                            AND tag_key = ?
                    """, (resource_id, key))

                    deleted_count += 1

            for key, value in validated_tags.items():

                if key not in previous_tags:

                    connection.execute("""
                        INSERT INTO resource_tags (
                            resource_id,
                            tag_key,
                            tag_value
                        )
                        VALUES (?, ?, ?)
                    """, (
                        resource_id,
                        key,
                        value
                    ))

                    created_count += 1

                elif previous_tags[key] != value:

                    connection.execute("""
                        UPDATE resource_tags
                        SET
                            tag_value = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE resource_id = ?
                            AND tag_key = ?
                    """, (
                        value,
                        resource_id,
                        key
                    ))

                    updated_count += 1

                else:

                    unchanged_count += 1

            if created_count or updated_count or deleted_count:

                connection.execute("""
                    UPDATE tagging_resources
                    SET updated_at = CURRENT_TIMESTAMP
                    WHERE resource_id = ?
                """, (resource_id,))

    return {
        "resource_id": resource_id,
        "previous_tags": previous_tags,
        "tags": validated_tags,
        "previous_tag_count": len(previous_tags),
        "current_tag_count": len(validated_tags),
        "created_count": created_count,
        "updated_count": updated_count,
        "deleted_count": deleted_count,
        "unchanged_count": unchanged_count,
        "action": (
            "Replaced"
            if created_count or updated_count or deleted_count
            else "Unchanged"
        )
    }

# ---------------------------------------------------------
# Classify Overall Tag Compliance
# ---------------------------------------------------------

def classify_tag_compliance(
    compliance_percentage,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if (
        isinstance(compliance_percentage, bool)
        or not isinstance(compliance_percentage, (int, float))
        or not 0 <= compliance_percentage <= 100
    ):

        raise ValueError(
            "Compliance percentage must be between 0 and 100."
        )

    thresholds = assumptions["compliance_thresholds"]

    if compliance_percentage >= thresholds["target_percentage"]:

        return "Fully Compliant"

    if compliance_percentage >= thresholds["healthy_percentage"]:

        return "Healthy"

    if compliance_percentage >= thresholds["warning_percentage"]:

        return "Warning"

    return "Critical"


# ---------------------------------------------------------
# Evaluate Individual Resource Tag Compliance
# ---------------------------------------------------------

def evaluate_resource_tag_compliance(
    resource,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if not isinstance(resource, dict):

        raise ValueError(
            "Resource must be a dictionary."
        )

    missing_fields = REQUIRED_RESOURCE_FIELDS - set(resource)

    if missing_fields:

        raise ValueError(
            f"Missing resource fields: {sorted(missing_fields)}"
        )

    tags = resource["tags"]

    if not isinstance(tags, dict):

        raise ValueError(
            "Resource tags must be a dictionary."
        )

    required_tags = assumptions["required_tags"]

    policy = assumptions["allocation_policy"]

    missing_tags = []
    present_tags = []
    valid_tags = []
    invalid_tags = {}
    invalid_custom_tags = {}
    recommendations = []

    # -----------------------------------------------------
    # Evaluate Required Tags
    # -----------------------------------------------------

    for tag_key in required_tags:

        if (
            tag_key not in tags
            or (
                isinstance(tags[tag_key], str)
                and not tags[tag_key].strip()
            )
        ):

            missing_tags.append(tag_key)

            recommendations.append(
                f"Add required tag '{tag_key}'."
            )

            continue

        present_tags.append(tag_key)

        tag_value = tags[tag_key]

        try:

            validate_tag_input(
                tag_key,
                tag_value,
                assumptions
            )

            valid_tags.append(tag_key)

        except ValueError as error:

            invalid_tags[tag_key] = str(error)

    # -----------------------------------------------------
    # Validate Custom Tags and Capitalization
    # -----------------------------------------------------

    custom_tags = {
        key: value
        for key, value in tags.items()
        if key not in required_tags
    }

    for tag_key, tag_value in custom_tags.items():

        try:

            validate_tag_input(
                tag_key,
                tag_value,
                assumptions
            )

        except ValueError as error:

            invalid_custom_tags[tag_key] = str(error)

    # -----------------------------------------------------
    # Validate Department and CostCenter Relationship
    # -----------------------------------------------------

    department = tags.get("Department")

    cost_center = tags.get("CostCenter")

    expected_cost_center = None

    cost_center_mismatch = False

    if isinstance(department, str):

        expected_cost_center = assumptions[
            "department_cost_centers"
        ].get(department)

    if policy["enforce_department_cost_center_mapping"]:

        if (
            expected_cost_center is not None
            and isinstance(cost_center, str)
            and cost_center.strip()
            and cost_center != expected_cost_center
        ):

            cost_center_mismatch = True

            invalid_tags["CostCenter"] = (
                f"Department '{department}' requires "
                f"CostCenter '{expected_cost_center}', "
                f"but found '{cost_center}'."
            )

            if "CostCenter" in valid_tags:

                valid_tags.remove("CostCenter")

    # -----------------------------------------------------
    # Generate Remediation Recommendations
    # -----------------------------------------------------

    for tag_key, reason in invalid_tags.items():

        recommendations.append(
            f"Correct tag '{tag_key}': {reason}"
        )

    for tag_key, reason in invalid_custom_tags.items():

        recommendations.append(
            f"Correct or remove tag '{tag_key}': {reason}"
        )

    # -----------------------------------------------------
    # Calculate Compliance Metrics
    # -----------------------------------------------------

    required_tag_count = len(required_tags)

    present_tag_count = len(present_tags)

    missing_tag_count = len(missing_tags)

    valid_tag_count = len(valid_tags)

    invalid_tag_count = len(invalid_tags)

    invalid_custom_tag_count = len(invalid_custom_tags)

    tag_coverage_percentage = (
        present_tag_count / required_tag_count * 100
    )

    valid_tag_coverage_percentage = (
        valid_tag_count / required_tag_count * 100
    )

    # -----------------------------------------------------
    # Determine Resource Compliance Status
    # -----------------------------------------------------

    if not tags:

        status = "Untagged"

    elif invalid_tags or invalid_custom_tags:

        status = "Invalid Tags"

    elif missing_tags:

        status = "Partially Tagged"

    else:

        status = "Compliant"

    is_compliant = status == "Compliant"

    return {
        "resource_id": resource["resource_id"],
        "resource_name": resource["resource_name"],
        "service": resource["service"],
        "region": resource["region"],
        "tags": dict(tags),
        "total_tag_count": len(tags),
        "required_tag_count": required_tag_count,
        "present_tag_count": present_tag_count,
        "missing_tag_count": missing_tag_count,
        "valid_tag_count": valid_tag_count,
        "invalid_tag_count": invalid_tag_count,
        "custom_tag_count": len(custom_tags),
        "invalid_custom_tag_count": invalid_custom_tag_count,
        "present_tags": present_tags,
        "missing_tags": missing_tags,
        "valid_tags": valid_tags,
        "invalid_tags": invalid_tags,
        "custom_tags": custom_tags,
        "invalid_custom_tags": invalid_custom_tags,
        "tag_coverage_percentage": tag_coverage_percentage,
        "valid_tag_coverage_percentage": (
            valid_tag_coverage_percentage
        ),
        "expected_cost_center": expected_cost_center,
        "cost_center_mismatch": cost_center_mismatch,
        "status": status,
        "is_compliant": is_compliant,
        "recommendations": recommendations
    }


# ---------------------------------------------------------
# Generate Inventory Compliance Report
# ---------------------------------------------------------

def generate_tag_compliance_report(
    inventory=None,
    assumptions=None,
    db_path=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if inventory is None:

        inventory = load_persistent_tagging_inventory(
            db_path
        )

    else:

        validate_tagging_inventory(inventory)

    required_tags = assumptions["required_tags"]

    evaluations = []

    resource_rows = []

    # -----------------------------------------------------
    # Evaluate Every Resource
    # -----------------------------------------------------

    for resource in inventory["resources"]:

        evaluation = evaluate_resource_tag_compliance(
            resource,
            assumptions
        )

        evaluations.append(evaluation)

        row = {
            "Resource ID": evaluation["resource_id"],
            "Resource Name": evaluation["resource_name"],
            "Service": evaluation["service"],
            "Region": evaluation["region"],
            "Total Tags": evaluation["total_tag_count"],
            "Required Tags": evaluation["required_tag_count"],
            "Present Tags": evaluation["present_tag_count"],
            "Missing Tags": evaluation["missing_tag_count"],
            "Valid Tags": evaluation["valid_tag_count"],
            "Invalid Tags": evaluation["invalid_tag_count"],
            "Custom Tags": evaluation["custom_tag_count"],
            "Invalid Custom Tags": (
                evaluation["invalid_custom_tag_count"]
            ),
            "Tag Coverage (%)": (
                evaluation["tag_coverage_percentage"]
            ),
            "Valid Tag Coverage (%)": (
                evaluation["valid_tag_coverage_percentage"]
            ),
            "Missing Tag Names": ", ".join(
                evaluation["missing_tags"]
            ),
            "Invalid Tag Names": ", ".join(
                evaluation["invalid_tags"].keys()
            ),
            "Invalid Custom Tag Names": ", ".join(
                evaluation["invalid_custom_tags"].keys()
            ),
            "Expected CostCenter": (
                evaluation["expected_cost_center"] or ""
            ),
            "CostCenter Mismatch": (
                evaluation["cost_center_mismatch"]
            ),
            "Compliance Status": evaluation["status"],
            "Compliant": evaluation["is_compliant"],
            "Recommendations": " | ".join(
                evaluation["recommendations"]
            )
        }

        for tag_key in required_tags:

            row[tag_key] = evaluation["tags"].get(
                tag_key,
                ""
            )

        resource_rows.append(row)

    resource_columns = [
        "Resource ID",
        "Resource Name",
        "Service",
        "Region",
        *required_tags,
        "Total Tags",
        "Required Tags",
        "Present Tags",
        "Missing Tags",
        "Valid Tags",
        "Invalid Tags",
        "Custom Tags",
        "Invalid Custom Tags",
        "Tag Coverage (%)",
        "Valid Tag Coverage (%)",
        "Missing Tag Names",
        "Invalid Tag Names",
        "Invalid Custom Tag Names",
        "Expected CostCenter",
        "CostCenter Mismatch",
        "Compliance Status",
        "Compliant",
        "Recommendations"
    ]

    resource_summary = pd.DataFrame(
        resource_rows,
        columns=resource_columns
    )

    # -----------------------------------------------------
    # Calculate Inventory-Level Metrics
    # -----------------------------------------------------

    resource_count = len(evaluations)

    compliant_count = sum(
        evaluation["is_compliant"]
        for evaluation in evaluations
    )

    partially_tagged_count = sum(
        evaluation["status"] == "Partially Tagged"
        for evaluation in evaluations
    )

    invalid_resource_count = sum(
        evaluation["status"] == "Invalid Tags"
        for evaluation in evaluations
    )

    untagged_count = sum(
        evaluation["status"] == "Untagged"
        for evaluation in evaluations
    )

    required_assignments = (
        resource_count * len(required_tags)
    )

    present_assignments = sum(
        evaluation["present_tag_count"]
        for evaluation in evaluations
    )

    missing_assignments = sum(
        evaluation["missing_tag_count"]
        for evaluation in evaluations
    )

    valid_assignments = sum(
        evaluation["valid_tag_count"]
        for evaluation in evaluations
    )

    invalid_assignments = sum(
        evaluation["invalid_tag_count"]
        for evaluation in evaluations
    )

    invalid_custom_assignments = sum(
        evaluation["invalid_custom_tag_count"]
        for evaluation in evaluations
    )

    compliance_percentage = (
        compliant_count / resource_count * 100
        if resource_count
        else 0.0
    )

    coverage_percentage = (
        present_assignments / required_assignments * 100
        if required_assignments
        else 0.0
    )

    valid_coverage_percentage = (
        valid_assignments / required_assignments * 100
        if required_assignments
        else 0.0
    )

    # -----------------------------------------------------
    # Generate Compliance Status Summary
    # -----------------------------------------------------

    status_counts = {
        "Compliant": compliant_count,
        "Partially Tagged": partially_tagged_count,
        "Invalid Tags": invalid_resource_count,
        "Untagged": untagged_count
    }

    status_summary = pd.DataFrame([
        {
            "Compliance Status": status,
            "Resource Count": count,
            "Resource Share (%)": (
                count / resource_count * 100
                if resource_count
                else 0.0
            )
        }
        for status, count in status_counts.items()
    ])

    # -----------------------------------------------------
    # Generate Per-Tag Coverage Summary
    # -----------------------------------------------------

    coverage_rows = []

    for tag_key in required_tags:

        present_count = sum(
            tag_key in evaluation["present_tags"]
            for evaluation in evaluations
        )

        missing_count = sum(
            tag_key in evaluation["missing_tags"]
            for evaluation in evaluations
        )

        valid_count = sum(
            tag_key in evaluation["valid_tags"]
            for evaluation in evaluations
        )

        invalid_count = sum(
            tag_key in evaluation["invalid_tags"]
            for evaluation in evaluations
        )

        coverage_rows.append({
            "Tag": tag_key,
            "Required Assignments": resource_count,
            "Present Assignments": present_count,
            "Missing Assignments": missing_count,
            "Valid Assignments": valid_count,
            "Invalid Assignments": invalid_count,
            "Coverage (%)": (
                present_count / resource_count * 100
                if resource_count
                else 0.0
            ),
            "Valid Coverage (%)": (
                valid_count / resource_count * 100
                if resource_count
                else 0.0
            )
        })

    tag_coverage_summary = pd.DataFrame(
        coverage_rows
    )

    # -----------------------------------------------------
    # Generate Remediation Summary
    # -----------------------------------------------------

    remediation_rows = []

    for evaluation in evaluations:

        for tag_key in evaluation["missing_tags"]:

            remediation_rows.append({
                "Resource ID": evaluation["resource_id"],
                "Resource Name": evaluation["resource_name"],
                "Tag": tag_key,
                "Issue Type": "Missing Required Tag",
                "Current Value": evaluation["tags"].get(
                    tag_key,
                    ""
                ),
                "Recommendation": (
                    f"Add required tag '{tag_key}'."
                )
            })

        for tag_key, reason in evaluation["invalid_tags"].items():

            remediation_rows.append({
                "Resource ID": evaluation["resource_id"],
                "Resource Name": evaluation["resource_name"],
                "Tag": tag_key,
                "Issue Type": "Invalid Required Tag",
                "Current Value": evaluation["tags"].get(
                    tag_key,
                    ""
                ),
                "Recommendation": reason
            })

        for tag_key, reason in evaluation[
            "invalid_custom_tags"
        ].items():

            remediation_rows.append({
                "Resource ID": evaluation["resource_id"],
                "Resource Name": evaluation["resource_name"],
                "Tag": tag_key,
                "Issue Type": "Invalid Custom Tag",
                "Current Value": evaluation["tags"].get(
                    tag_key,
                    ""
                ),
                "Recommendation": reason
            })

    remediation_summary = pd.DataFrame(
        remediation_rows,
        columns=[
            "Resource ID",
            "Resource Name",
            "Tag",
            "Issue Type",
            "Current Value",
            "Recommendation"
        ]
    )

    # -----------------------------------------------------
    # Generate Warnings
    # -----------------------------------------------------

    warnings = []

    if resource_count == 0:

        warnings.append(
            "No resources are available for compliance analysis."
        )

    if missing_assignments:

        warnings.append(
            f"{missing_assignments} required tag assignments "
            "are missing."
        )

    if invalid_assignments:

        warnings.append(
            f"{invalid_assignments} required tag assignments "
            "contain invalid values."
        )

    if invalid_custom_assignments:

        warnings.append(
            f"{invalid_custom_assignments} custom tags "
            "violate the tagging policy."
        )

    if untagged_count:

        warnings.append(
            f"{untagged_count} resources are completely untagged."
        )

    if (
        resource_count
        and compliance_percentage
        < assumptions["compliance_thresholds"]["target_percentage"]
    ):

        warnings.append(
            "The organization has not achieved its "
            "resource tagging compliance target."
        )

    return {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "source": inventory["source"],
        "resource_count": resource_count,
        "compliant_resource_count": compliant_count,
        "noncompliant_resource_count": (
            resource_count - compliant_count
        ),
        "partially_tagged_resource_count": (
            partially_tagged_count
        ),
        "invalid_resource_count": invalid_resource_count,
        "untagged_resource_count": untagged_count,
        "tagged_resource_count": (
            resource_count - untagged_count
        ),
        "required_tag_count": len(required_tags),
        "required_tag_assignments": required_assignments,
        "present_tag_assignments": present_assignments,
        "missing_tag_assignments": missing_assignments,
        "valid_tag_assignments": valid_assignments,
        "invalid_tag_assignments": invalid_assignments,
        "invalid_custom_tag_assignments": (
            invalid_custom_assignments
        ),
        "compliance_percentage": compliance_percentage,
        "tag_coverage_percentage": coverage_percentage,
        "valid_tag_coverage_percentage": (
            valid_coverage_percentage
        ),
        "compliance_classification": (
            classify_tag_compliance(
                compliance_percentage,
                assumptions
            )
            if resource_count
            else "No Data"
        ),
        "compliance_target_percentage": assumptions[
            "compliance_thresholds"
        ]["target_percentage"],
        "cost_center_mismatch_count": sum(
            evaluation["cost_center_mismatch"]
            for evaluation in evaluations
        ),
        "remediation_issue_count": len(
            remediation_summary
        ),
        "resource_summary": resource_summary,
        "status_summary": status_summary,
        "tag_coverage_summary": tag_coverage_summary,
        "remediation_summary": remediation_summary,
        "resource_evaluations": evaluations,
        "warnings": warnings
    }

# ---------------------------------------------------------
# Prepare Billing Data for Cost Allocation
# ---------------------------------------------------------

def prepare_tagging_billing_data(billing_data):

    if not isinstance(billing_data, pd.DataFrame):

        raise ValueError(
            "Billing data must be a pandas DataFrame."
        )

    missing_columns = (
        REQUIRED_BILLING_COLUMNS - set(billing_data.columns)
    )

    if missing_columns:

        raise ValueError(
            f"Missing billing columns: "
            f"{sorted(missing_columns)}"
        )

    data = billing_data.copy()

    # -----------------------------------------------------
    # Validate Billing Dates
    # -----------------------------------------------------

    data["Date"] = pd.to_datetime(
        data["Date"],
        errors="coerce",
        utc=True
    ).dt.tz_localize(None).dt.normalize()

    if data["Date"].isna().any():

        raise ValueError(
            "Billing data contains invalid dates."
        )

    # -----------------------------------------------------
    # Validate Billing Costs
    # -----------------------------------------------------

    if data["CostUSD"].map(
        lambda value: isinstance(value, (bool, np.bool_))
    ).any():

        raise ValueError(
            "Billing costs cannot contain Boolean values."
        )

    data["CostUSD"] = pd.to_numeric(
        data["CostUSD"],
        errors="coerce"
    )

    if data["CostUSD"].isna().any():

        raise ValueError(
            "Billing data contains invalid cost values."
        )

    if not np.isfinite(data["CostUSD"]).all():

        raise ValueError(
            "Billing costs must be finite."
        )

    if (data["CostUSD"] < 0).any():

        raise ValueError(
            "Billing costs cannot be negative."
        )

    data["CostUSD"] = data["CostUSD"].astype(float)

    # -----------------------------------------------------
    # Normalize Billing Metadata
    # -----------------------------------------------------

    metadata_columns = [
        "Service",
        "Region",
        "Department",
        "Project",
        "Source"
    ]

    for column in metadata_columns:

        data[column] = (
            data[column]
            .fillna("")
            .astype(str)
            .str.strip()
            .replace("", "Unallocated")
        )

    # Preserve internal spaces in resource identifiers.

    data["ResourceId"] = (
        data["ResourceId"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    return (
        data.sort_values(
            ["Date", "ResourceId"]
        )
        .reset_index(drop=True)
    )


# ---------------------------------------------------------
# Load Billing Data for Cost Allocation
# ---------------------------------------------------------

def load_tagging_billing_data(
    path=BILLING_DATA_PATH
):

    path = Path(path)

    data = pd.read_csv(path)

    return prepare_tagging_billing_data(data)


# ---------------------------------------------------------
# Filter Billing Data
# ---------------------------------------------------------

def filter_tagging_billing_data(
    billing_data,
    start_date=None,
    end_date=None,
    services=None,
    regions=None,
    resource_ids=None
):

    data = prepare_tagging_billing_data(
        billing_data
    )

    start = None
    end = None

    if start_date is not None:

        start = pd.to_datetime(
            start_date,
            errors="coerce",
            utc=True
        )

        if pd.isna(start):

            raise ValueError(
                "Invalid start date."
            )

        start = start.tz_localize(None).normalize()

    if end_date is not None:

        end = pd.to_datetime(
            end_date,
            errors="coerce",
            utc=True
        )

        if pd.isna(end):

            raise ValueError(
                "Invalid end date."
            )

        end = end.tz_localize(None).normalize()

    if (
        start is not None
        and end is not None
        and start > end
    ):

        raise ValueError(
            "Start date cannot be after end date."
        )

    if start is not None:

        data = data.loc[
            data["Date"] >= start
        ]

    if end is not None:

        data = data.loc[
            data["Date"] <= end
        ]

    filters = {
        "Service": services,
        "Region": regions,
        "ResourceId": resource_ids
    }

    for column, values in filters.items():

        if values is None:

            continue

        if isinstance(values, str):

            values = [values]

        elif not isinstance(
            values,
            (list, tuple, set)
        ):

            raise ValueError(
                f"Filter for '{column}' must be "
                "a string or collection of strings."
            )

        if any(
            not isinstance(value, str)
            for value in values
        ):

            raise ValueError(
                f"Filter for '{column}' must "
                "contain only strings."
            )

        data = data.loc[
            data[column].isin(values)
        ]

    return data.reset_index(drop=True)


# ---------------------------------------------------------
# Integrate Resource Tags with Billing Records
# ---------------------------------------------------------

def integrate_billing_resource_tags(
    billing_data,
    inventory=None,
    assumptions=None,
    db_path=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if inventory is None:

        inventory = load_persistent_tagging_inventory(
            db_path
        )

    else:

        validate_tagging_inventory(inventory)

    data = prepare_tagging_billing_data(
        billing_data
    )

    original_record_count = len(data)

    original_total_cost = float(
        data["CostUSD"].sum()
    )

    required_tags = assumptions["required_tags"]

    unallocated_label = assumptions[
        "allocation_policy"
    ]["unallocated_label"]

    # -----------------------------------------------------
    # Evaluate Resource Tagging Compliance
    # -----------------------------------------------------

    compliance_report = generate_tag_compliance_report(
        inventory=inventory,
        assumptions=assumptions
    )

    evaluations = compliance_report[
        "resource_evaluations"
    ]

    tag_rows = []

    for evaluation in evaluations:

        row = {
            "ResourceId": evaluation["resource_id"],
            "Inventory Resource Name": (
                evaluation["resource_name"]
            ),
            "Inventory Service": evaluation["service"],
            "Inventory Region": evaluation["region"],
            "Inventory Matched": True,
            "Compliance Status": evaluation["status"],
            "Compliant": evaluation["is_compliant"],
            "Required Tag Count": (
                evaluation["required_tag_count"]
            ),
            "Present Tag Count": (
                evaluation["present_tag_count"]
            ),
            "Valid Tag Count": (
                evaluation["valid_tag_count"]
            ),
            "Missing Tag Count": (
                evaluation["missing_tag_count"]
            ),
            "Invalid Tag Count": (
                evaluation["invalid_tag_count"]
            ),
            "Tag Coverage (%)": (
                evaluation["tag_coverage_percentage"]
            ),
            "Valid Tag Coverage (%)": (
                evaluation["valid_tag_coverage_percentage"]
            ),
            "Tag Source": inventory["source"]
        }

        for tag_key in required_tags:

            raw_value = evaluation["tags"].get(
                tag_key,
                ""
            )

            row[f"Tag {tag_key}"] = raw_value

            if tag_key in evaluation["valid_tags"]:

                row[f"Allocated {tag_key}"] = (
                    raw_value.strip()
                )

                row[f"{tag_key} Allocation Status"] = (
                    "Allocated"
                )

            elif tag_key in evaluation["invalid_tags"]:

                row[f"Allocated {tag_key}"] = (
                    unallocated_label
                )

                row[f"{tag_key} Allocation Status"] = (
                    "Invalid Tag"
                )

            else:

                row[f"Allocated {tag_key}"] = (
                    unallocated_label
                )

                row[f"{tag_key} Allocation Status"] = (
                    "Missing Tag"
                )

        tag_rows.append(row)

    tag_columns = [
        "ResourceId",
        "Inventory Resource Name",
        "Inventory Service",
        "Inventory Region",
        "Inventory Matched",
        "Compliance Status",
        "Compliant",
        "Required Tag Count",
        "Present Tag Count",
        "Valid Tag Count",
        "Missing Tag Count",
        "Invalid Tag Count",
        "Tag Coverage (%)",
        "Valid Tag Coverage (%)",
        "Tag Source"
    ]

    for tag_key in required_tags:

        tag_columns.extend([
            f"Tag {tag_key}",
            f"Allocated {tag_key}",
            f"{tag_key} Allocation Status"
        ])

    tag_data = pd.DataFrame(
        tag_rows,
        columns=tag_columns
    )

    # -----------------------------------------------------
    # Merge Billing and Tagging Data
    # -----------------------------------------------------

    integrated = data.merge(
        tag_data,
        on="ResourceId",
        how="left",
        validate="many_to_one"
    )

    integrated["Inventory Matched"] = (
        integrated["Inventory Matched"]
        .eq(True)
    )

    unmatched = ~integrated["Inventory Matched"]

    # -----------------------------------------------------
    # Handle Unknown Billing Resources
    # -----------------------------------------------------

    integrated["Compliant"] = (
        integrated["Compliant"].eq(True)
    )

    integrated.loc[
        unmatched,
        "Compliance Status"
    ] = "Unknown Resource"

    integrated.loc[
        unmatched,
        "Inventory Resource Name"
    ] = "Unknown Resource"

    integrated.loc[
        unmatched,
        "Inventory Service"
    ] = "Unknown"

    integrated.loc[
        unmatched,
        "Inventory Region"
    ] = "Unknown"

    integrated.loc[
        unmatched,
        "Tag Source"
    ] = "No Matching Tag Inventory"

    integrated.loc[
        unmatched,
        "Required Tag Count"
    ] = len(required_tags)

    integrated.loc[
        unmatched,
        "Missing Tag Count"
    ] = len(required_tags)

    zero_columns = [
        "Present Tag Count",
        "Valid Tag Count",
        "Invalid Tag Count",
        "Tag Coverage (%)",
        "Valid Tag Coverage (%)"
    ]

    for column in zero_columns:

        integrated.loc[
            unmatched,
            column
        ] = 0

    for tag_key in required_tags:

        integrated.loc[
            unmatched,
            f"Tag {tag_key}"
        ] = ""

        integrated.loc[
            unmatched,
            f"Allocated {tag_key}"
        ] = unallocated_label

        integrated.loc[
            unmatched,
            f"{tag_key} Allocation Status"
        ] = "Unknown Resource"

    # -----------------------------------------------------
    # Detect Inventory Metadata Mismatches
    # -----------------------------------------------------

    integrated["Service Mismatch"] = (
        integrated["Inventory Matched"]
        & (
            integrated["Service"]
            != integrated["Inventory Service"]
        )
    )

    integrated["Region Mismatch"] = (
        integrated["Inventory Matched"]
        & (
            integrated["Region"]
            != integrated["Inventory Region"]
        )
    )

    integrated["Inventory Metadata Mismatch"] = (
        integrated["Service Mismatch"]
        | integrated["Region Mismatch"]
    )

    # Do not allocate costs using potentially
    # incorrect resource metadata.

    mismatch = integrated[
        "Inventory Metadata Mismatch"
    ]

    integrated.loc[
        mismatch,
        "Compliant"
    ] = False

    integrated.loc[
        mismatch,
        "Compliance Status"
    ] = "Inventory Mismatch"

    for tag_key in required_tags:

        integrated.loc[
            mismatch,
            f"Allocated {tag_key}"
        ] = unallocated_label

        integrated.loc[
            mismatch,
            f"{tag_key} Allocation Status"
        ] = "Inventory Mismatch"

    # -----------------------------------------------------
    # Detect Differences from Original Billing Metadata
    # -----------------------------------------------------

    for tag_key in ["Department", "Project"]:

        integrated[f"{tag_key} Billing Mismatch"] = (
            integrated["Inventory Matched"]
            & (
                integrated[
                    f"{tag_key} Allocation Status"
                ] == "Allocated"
            )
            & (
                integrated[tag_key]
                != integrated[f"Allocated {tag_key}"]
            )
        )

    # -----------------------------------------------------
    # Calculate Allocation Completeness
    # -----------------------------------------------------

    allocation_status_columns = [
        f"{tag_key} Allocation Status"
        for tag_key in required_tags
    ]

    integrated["Allocated Tag Count"] = (
        integrated[allocation_status_columns]
        .eq("Allocated")
        .sum(axis=1)
    )

    integrated["Unallocated Tag Count"] = (
        len(required_tags)
        - integrated["Allocated Tag Count"]
    )

    integrated["Fully Allocated"] = (
        integrated["Allocated Tag Count"]
        == len(required_tags)
    )

    integrated["Allocation Coverage (%)"] = (
        integrated["Allocated Tag Count"]
        / len(required_tags)
        * 100
    )

    # -----------------------------------------------------
    # Verify Financial Integrity
    # -----------------------------------------------------

    integrated_record_count = len(integrated)

    integrated_total_cost = float(
        integrated["CostUSD"].sum()
    )

    if integrated_record_count != original_record_count:

        raise RuntimeError(
            "Tag integration changed the number "
            "of billing records."
        )

    if not np.isclose(
        original_total_cost,
        integrated_total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Tag integration changed the "
            "total historical billing cost."
        )

    return integrated.reset_index(drop=True)

# ---------------------------------------------------------
# Validate Integrated Billing Data
# ---------------------------------------------------------

def validate_integrated_billing_data(
    integrated_data,
    assumptions=None
):

    if assumptions is None:
        assumptions = load_tagging_assumptions()

    if not isinstance(integrated_data, pd.DataFrame):
        raise ValueError(
            "Integrated billing data must be a DataFrame."
        )

    required_columns = {
        "Date",
        "ResourceId",
        "Service",
        "Region",
        "CostUSD",
        "Compliance Status",
        "Compliant",
        "Fully Allocated",
        "Inventory Matched",
        "Inventory Metadata Mismatch",
        "Allocated Tag Count",
        "Unallocated Tag Count"
    }

    for dimension in assumptions["allocation_dimensions"]:

        required_columns.update({
            f"Allocated {dimension}",
            f"{dimension} Allocation Status"
        })

    missing_columns = (
        required_columns - set(integrated_data.columns)
    )

    if missing_columns:

        raise ValueError(
            f"Missing integrated billing columns: "
            f"{sorted(missing_columns)}"
        )

    costs = integrated_data["CostUSD"]

    if not pd.api.types.is_numeric_dtype(costs):

        raise ValueError(
            "Integrated billing costs must be numeric."
        )

    if costs.isna().any():

        raise ValueError(
            "Integrated billing costs cannot be missing."
        )

    if not np.isfinite(costs).all():

        raise ValueError(
            "Integrated billing costs must be finite."
        )

    if (costs < 0).any():

        raise ValueError(
            "Integrated billing costs cannot be negative."
        )

    return integrated_data


# ---------------------------------------------------------
# Calculate Allocation Breakdown by Tag
# ---------------------------------------------------------

def calculate_tag_allocation_breakdown(
    integrated_data,
    dimension="Department",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    if dimension not in assumptions["allocation_dimensions"]:

        raise ValueError(
            f"Unsupported allocation dimension: {dimension}"
        )

    allocation_column = f"Allocated {dimension}"

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    breakdown = (
        integrated_data
        .groupby(
            allocation_column,
            dropna=False
        )
        .agg(
            **{
                "Cost (USD)": ("CostUSD", "sum"),
                "Resource Count": ("ResourceId", "nunique"),
                "Billing Records": ("CostUSD", "size")
            }
        )
        .reset_index()
        .rename(columns={
            allocation_column: "Tag Value"
        })
    )

    breakdown.insert(
        0,
        "Allocation Dimension",
        dimension
    )

    breakdown["Cost Share (%)"] = (
        breakdown["Cost (USD)"] / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    unallocated_label = assumptions[
        "allocation_policy"
    ]["unallocated_label"]

    breakdown["Allocation Status"] = np.where(
        breakdown["Tag Value"] == unallocated_label,
        "Unallocated",
        "Allocated"
    )

    breakdown = (
        breakdown.sort_values(
            "Cost (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )

    if not np.isclose(
        breakdown["Cost (USD)"].sum(),
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Allocation breakdown does not reconcile "
            "with total billing expenditure."
        )

    return breakdown


# ---------------------------------------------------------
# Calculate Allocation Status Breakdown
# ---------------------------------------------------------

def calculate_allocation_status_breakdown(
    integrated_data,
    dimension="Department",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    if dimension not in assumptions["allocation_dimensions"]:

        raise ValueError(
            f"Unsupported allocation dimension: {dimension}"
        )

    status_column = f"{dimension} Allocation Status"

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    statuses = [
        "Allocated",
        "Missing Tag",
        "Invalid Tag",
        "Unknown Resource",
        "Inventory Mismatch"
    ]

    rows = []

    for status in statuses:

        subset = integrated_data.loc[
            integrated_data[status_column] == status
        ]

        cost = float(
            subset["CostUSD"].sum()
        )

        rows.append({
            "Allocation Dimension": dimension,
            "Allocation Status": status,
            "Resource Count": subset["ResourceId"].nunique(),
            "Billing Records": len(subset),
            "Cost (USD)": cost,
            "Cost Share (%)": (
                cost / total_cost * 100
                if total_cost > 0
                else 0.0
            )
        })

    result = pd.DataFrame(rows)

    if not np.isclose(
        result["Cost (USD)"].sum(),
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Allocation status breakdown does not reconcile."
        )

    return result


# ---------------------------------------------------------
# Calculate Allocation Coverage Across All Tags
# ---------------------------------------------------------

def calculate_allocation_coverage_summary(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    total_resources = integrated_data[
        "ResourceId"
    ].nunique()

    rows = []

    for dimension in assumptions["allocation_dimensions"]:

        status_column = f"{dimension} Allocation Status"

        allocated = integrated_data.loc[
            integrated_data[status_column] == "Allocated"
        ]

        unallocated = integrated_data.loc[
            integrated_data[status_column] != "Allocated"
        ]

        allocated_cost = float(
            allocated["CostUSD"].sum()
        )

        unallocated_cost = float(
            unallocated["CostUSD"].sum()
        )

        allocated_resources = allocated[
            "ResourceId"
        ].nunique()

        unallocated_resources = unallocated[
            "ResourceId"
        ].nunique()

        cost_coverage = (
            allocated_cost / total_cost * 100
            if total_cost > 0
            else 0.0
        )

        # A resource is fully covered for this dimension
        # only when all of its billing records are allocated.

        fully_covered_resources = (
            total_resources - unallocated_resources
        )

        resource_coverage = (
            fully_covered_resources / total_resources * 100
            if total_resources > 0
            else 0.0
        )

        missing_tag_cost = float(
            integrated_data.loc[
                integrated_data[status_column] == "Missing Tag",
                "CostUSD"
            ].sum()
        )

        invalid_tag_cost = float(
            integrated_data.loc[
                integrated_data[status_column] == "Invalid Tag",
                "CostUSD"
            ].sum()
        )

        unknown_resource_cost = float(
            integrated_data.loc[
                integrated_data[status_column] == "Unknown Resource",
                "CostUSD"
            ].sum()
        )

        inventory_mismatch_cost = float(
            integrated_data.loc[
                integrated_data[status_column] == "Inventory Mismatch",
                "CostUSD"
            ].sum()
        )

        rows.append({
            "Allocation Dimension": dimension,
            "Total Cost (USD)": total_cost,
            "Allocated Cost (USD)": allocated_cost,
            "Unallocated Cost (USD)": unallocated_cost,
            "Cost Coverage (%)": cost_coverage,
            "Total Resources": total_resources,
            "Allocated Resources": allocated_resources,
            "Unallocated Resources": unallocated_resources,
            "Fully Covered Resources": fully_covered_resources,
            "Resource Coverage (%)": resource_coverage,
            "Missing Tag Cost (USD)": missing_tag_cost,
            "Invalid Tag Cost (USD)": invalid_tag_cost,
            "Unknown Resource Cost (USD)": unknown_resource_cost,
            "Inventory Mismatch Cost (USD)": inventory_mismatch_cost,
            "Coverage Classification": (
                classify_tag_compliance(
                    min(100.0, max(0.0, cost_coverage)),
                    assumptions
                )
                if total_cost > 0
                else "No Data"
            )
        })

        if not np.isclose(
            allocated_cost + unallocated_cost,
            total_cost,
            rtol=0,
            atol=1e-8
        ):

            raise RuntimeError(
                f"Allocation coverage does not reconcile "
                f"for dimension '{dimension}'."
            )

    return pd.DataFrame(rows)


# ---------------------------------------------------------
# Calculate Cost-Weighted Tag Compliance
# ---------------------------------------------------------

def calculate_cost_weighted_compliance(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    compliant_cost = float(
        integrated_data.loc[
            integrated_data["Compliant"],
            "CostUSD"
        ].sum()
    )

    noncompliant_cost = float(
        integrated_data.loc[
            ~integrated_data["Compliant"],
            "CostUSD"
        ].sum()
    )

    fully_allocated_cost = float(
        integrated_data.loc[
            integrated_data["Fully Allocated"],
            "CostUSD"
        ].sum()
    )

    incompletely_allocated_cost = float(
        integrated_data.loc[
            ~integrated_data["Fully Allocated"],
            "CostUSD"
        ].sum()
    )

    completely_unallocated_cost = float(
        integrated_data.loc[
            integrated_data["Allocated Tag Count"] == 0,
            "CostUSD"
        ].sum()
    )

    partially_allocated_cost = float(
        integrated_data.loc[
            (integrated_data["Allocated Tag Count"] > 0)
            & (~integrated_data["Fully Allocated"]),
            "CostUSD"
        ].sum()
    )

    unknown_resource_cost = float(
        integrated_data.loc[
            ~integrated_data["Inventory Matched"],
            "CostUSD"
        ].sum()
    )

    inventory_mismatch_cost = float(
        integrated_data.loc[
            integrated_data["Inventory Metadata Mismatch"],
            "CostUSD"
        ].sum()
    )

    required_tag_count = len(
        assumptions["required_tags"]
    )

    weighted_allocated_assignments = float(
        (
            integrated_data["CostUSD"]
            * integrated_data["Allocated Tag Count"]
        ).sum()
    )

    weighted_required_assignments = (
        total_cost * required_tag_count
    )

    weighted_tag_coverage = (
        weighted_allocated_assignments
        / weighted_required_assignments
        * 100
        if weighted_required_assignments > 0
        else 0.0
    )

    compliance_percentage = (
        compliant_cost / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    fully_allocated_percentage = (
        fully_allocated_cost / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    if not np.isclose(
        compliant_cost + noncompliant_cost,
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Compliance expenditure does not reconcile."
        )

    if not np.isclose(
        fully_allocated_cost
        + partially_allocated_cost
        + completely_unallocated_cost,
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Allocation completeness does not reconcile."
        )

    return {
        "total_cost": total_cost,
        "compliant_cost": compliant_cost,
        "noncompliant_cost": noncompliant_cost,
        "fully_allocated_cost": fully_allocated_cost,
        "incompletely_allocated_cost": (
            incompletely_allocated_cost
        ),
        "partially_allocated_cost": partially_allocated_cost,
        "completely_unallocated_cost": (
            completely_unallocated_cost
        ),
        "unknown_resource_cost": unknown_resource_cost,
        "inventory_mismatch_cost": inventory_mismatch_cost,
        "cost_weighted_compliance_percentage": (
            compliance_percentage
        ),
        "fully_allocated_cost_percentage": (
            fully_allocated_percentage
        ),
        "cost_weighted_tag_coverage_percentage": (
            weighted_tag_coverage
        ),
        "compliance_classification": (
            classify_tag_compliance(
                min(100.0, max(0.0, compliance_percentage)),
                assumptions
            )
            if total_cost > 0
            else "No Data"
        ),
        "billing_record_count": len(integrated_data),
        "billing_resource_count": integrated_data[
            "ResourceId"
        ].nunique(),
        "has_billing_data": not integrated_data.empty
    }


# ---------------------------------------------------------
# Calculate Expenditure by Compliance Status
# ---------------------------------------------------------

def calculate_compliance_cost_breakdown(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    statuses = [
        "Compliant",
        "Partially Tagged",
        "Invalid Tags",
        "Untagged",
        "Unknown Resource",
        "Inventory Mismatch"
    ]

    rows = []

    for status in statuses:

        subset = integrated_data.loc[
            integrated_data["Compliance Status"] == status
        ]

        cost = float(
            subset["CostUSD"].sum()
        )

        rows.append({
            "Compliance Status": status,
            "Resource Count": subset["ResourceId"].nunique(),
            "Billing Records": len(subset),
            "Cost (USD)": cost,
            "Cost Share (%)": (
                cost / total_cost * 100
                if total_cost > 0
                else 0.0
            )
        })

    breakdown = pd.DataFrame(rows)

    if not np.isclose(
        breakdown["Cost (USD)"].sum(),
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Compliance cost breakdown does not reconcile."
        )

    return breakdown


# ---------------------------------------------------------
# Calculate Daily Cost Allocation Trends
# ---------------------------------------------------------

def calculate_daily_allocation_trends(
    integrated_data,
    dimension="Department",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    if dimension not in assumptions["allocation_dimensions"]:

        raise ValueError(
            f"Unsupported allocation dimension: {dimension}"
        )

    data = integrated_data.copy()

    status_column = f"{dimension} Allocation Status"

    data["Allocated Cost (USD)"] = np.where(
        data[status_column] == "Allocated",
        data["CostUSD"],
        0.0
    )

    data["Unallocated Cost (USD)"] = np.where(
        data[status_column] != "Allocated",
        data["CostUSD"],
        0.0
    )

    trends = (
        data.groupby("Date")
        .agg(
            **{
                "Total Cost (USD)": ("CostUSD", "sum"),
                "Allocated Cost (USD)": (
                    "Allocated Cost (USD)", "sum"
                ),
                "Unallocated Cost (USD)": (
                    "Unallocated Cost (USD)", "sum"
                ),
                "Billing Records": ("CostUSD", "size")
            }
        )
        .reset_index()
        .sort_values("Date")
        .reset_index(drop=True)
    )

    trends["Cost Coverage (%)"] = (
        trends["Allocated Cost (USD)"]
        .div(
            trends["Total Cost (USD)"].replace(0, np.nan)
        )
        .fillna(0)
        * 100
    )

    trends["Cumulative Allocated Cost (USD)"] = (
        trends["Allocated Cost (USD)"].cumsum()
    )

    trends["Cumulative Unallocated Cost (USD)"] = (
        trends["Unallocated Cost (USD)"].cumsum()
    )

    trends.insert(
        1,
        "Allocation Dimension",
        dimension
    )

    return trends

# ---------------------------------------------------------
# Generate Departmental Showback Report
# ---------------------------------------------------------

def generate_department_showback(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    data = integrated_data.copy()

    data["Compliant Cost (USD)"] = np.where(
        data["Compliant"],
        data["CostUSD"],
        0.0
    )

    data["Noncompliant Cost (USD)"] = np.where(
        ~data["Compliant"],
        data["CostUSD"],
        0.0
    )

    data["Fully Allocated Cost (USD)"] = np.where(
        data["Fully Allocated"],
        data["CostUSD"],
        0.0
    )

    showback = (
        data.groupby("Allocated Department")
        .agg(
            **{
                "Total Cost (USD)": (
                    "CostUSD", "sum"
                ),
                "Compliant Cost (USD)": (
                    "Compliant Cost (USD)", "sum"
                ),
                "Noncompliant Cost (USD)": (
                    "Noncompliant Cost (USD)", "sum"
                ),
                "Fully Allocated Cost (USD)": (
                    "Fully Allocated Cost (USD)", "sum"
                ),
                "Resource Count": (
                    "ResourceId", "nunique"
                ),
                "Service Count": (
                    "Service", "nunique"
                ),
                "Region Count": (
                    "Region", "nunique"
                ),
                "Billing Records": (
                    "CostUSD", "size"
                )
            }
        )
        .reset_index()
        .rename(columns={
            "Allocated Department": "Department"
        })
    )

    showback["Cost Share (%)"] = (
        showback["Total Cost (USD)"] / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    showback["Cost-Weighted Compliance (%)"] = (
        showback["Compliant Cost (USD)"]
        .div(
            showback["Total Cost (USD)"]
            .replace(0, np.nan)
        )
        .fillna(0)
        * 100
    )

    showback["Fully Allocated Cost (%)"] = (
        showback["Fully Allocated Cost (USD)"]
        .div(
            showback["Total Cost (USD)"]
            .replace(0, np.nan)
        )
        .fillna(0)
        * 100
    )

    unallocated_label = assumptions[
        "allocation_policy"
    ]["unallocated_label"]

    showback["Attribution Status"] = np.where(
        showback["Department"] == unallocated_label,
        "Unallocated",
        "Allocated"
    )

    showback["Compliance Classification"] = [
        classify_tag_compliance(
            min(100.0, max(0.0, percentage)),
            assumptions
        )
        if cost > 0
        else "No Data"
        for percentage, cost in zip(
            showback["Cost-Weighted Compliance (%)"],
            showback["Total Cost (USD)"]
        )
    ]

    showback = (
        showback.sort_values(
            "Total Cost (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )

    if not np.isclose(
        showback["Total Cost (USD)"].sum(),
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Departmental showback does not reconcile."
        )

    return showback


# ---------------------------------------------------------
# Generate Departmental Service Cost Breakdown
# ---------------------------------------------------------

def generate_department_service_breakdown(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    breakdown = (
        integrated_data.groupby(
            ["Allocated Department", "Service"]
        )
        .agg(
            **{
                "Cost (USD)": (
                    "CostUSD", "sum"
                ),
                "Resource Count": (
                    "ResourceId", "nunique"
                ),
                "Billing Records": (
                    "CostUSD", "size"
                )
            }
        )
        .reset_index()
        .rename(columns={
            "Allocated Department": "Department"
        })
    )

    breakdown["Department Total (USD)"] = (
        breakdown.groupby("Department")[
            "Cost (USD)"
        ].transform("sum")
    )

    breakdown["Department Cost Share (%)"] = (
        breakdown["Cost (USD)"]
        .div(
            breakdown["Department Total (USD)"]
            .replace(0, np.nan)
        )
        .fillna(0)
        * 100
    )

    return (
        breakdown.sort_values(
            ["Department", "Cost (USD)"],
            ascending=[True, False]
        )
        .reset_index(drop=True)
    )


# ---------------------------------------------------------
# Compare Original and Tag-Based Attribution
# ---------------------------------------------------------

def compare_department_attribution(
    integrated_data,
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    if "Department" not in integrated_data.columns:

        raise ValueError(
            "Original billing department is missing."
        )

    original = (
        integrated_data.groupby("Department")[
            "CostUSD"
        ]
        .sum()
        .rename("Original Billing Cost (USD)")
        .reset_index()
    )

    allocated = (
        integrated_data.groupby(
            "Allocated Department"
        )["CostUSD"]
        .sum()
        .rename("Tag-Based Cost (USD)")
        .reset_index()
        .rename(columns={
            "Allocated Department": "Department"
        })
    )

    comparison = original.merge(
        allocated,
        on="Department",
        how="outer",
        validate="one_to_one"
    )

    cost_columns = [
        "Original Billing Cost (USD)",
        "Tag-Based Cost (USD)"
    ]

    comparison[cost_columns] = (
        comparison[cost_columns].fillna(0.0)
    )

    comparison["Attribution Difference (USD)"] = (
        comparison["Tag-Based Cost (USD)"]
        - comparison["Original Billing Cost (USD)"]
    )

    comparison["Attribution Change (%)"] = (
        comparison["Attribution Difference (USD)"]
        .div(
            comparison["Original Billing Cost (USD)"]
            .replace(0, np.nan)
        )
        * 100
    )

    comparison["Attribution Status"] = [
        "Unchanged"
        if np.isclose(
            difference,
            0,
            rtol=0,
            atol=1e-8
        )
        else (
            "Increased Attribution"
            if difference > 0
            else "Decreased Attribution"
        )
        for difference in comparison[
            "Attribution Difference (USD)"
        ]
    ]

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    for column in cost_columns:

        if not np.isclose(
            comparison[column].sum(),
            total_cost,
            rtol=0,
            atol=1e-8
        ):

            raise RuntimeError(
                "Department attribution comparison "
                "does not reconcile."
            )

    return (
        comparison.sort_values(
            "Tag-Based Cost (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )


# ---------------------------------------------------------
# Generate Departmental Chargeback Report
# ---------------------------------------------------------

def generate_department_chargeback(
    integrated_data,
    allocation_method="Direct",
    assumptions=None
):

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    validate_integrated_billing_data(
        integrated_data,
        assumptions
    )

    supported_methods = [
        "Direct",
        "Proportional"
    ]

    if allocation_method not in supported_methods:

        raise ValueError(
            f"Unsupported chargeback method: "
            f"{allocation_method}"
        )

    unallocated_label = assumptions[
        "allocation_policy"
    ]["unallocated_label"]

    showback = generate_department_showback(
        integrated_data,
        assumptions
    )

    total_cost = float(
        integrated_data["CostUSD"].sum()
    )

    departments = showback.loc[
        showback["Department"] != unallocated_label
    ].copy()

    unallocated_cost = float(
        showback.loc[
            showback["Department"] == unallocated_label,
            "Total Cost (USD)"
        ].sum()
    )

    direct_cost = float(
        departments["Total Cost (USD)"].sum()
    )

    chargeback = departments[
        [
            "Department",
            "Total Cost (USD)",
            "Resource Count",
            "Billing Records"
        ]
    ].copy()

    chargeback = chargeback.rename(columns={
        "Total Cost (USD)": "Direct Cost (USD)"
    })

    chargeback["Allocation Weight (%)"] = (
        chargeback["Direct Cost (USD)"]
        / direct_cost
        * 100
        if direct_cost > 0
        else 0.0
    )

    chargeback["Redistributed Cost (USD)"] = 0.0

    remaining_unallocated_cost = unallocated_cost

    warnings = []

    # -----------------------------------------------------
    # Optional Proportional Redistribution
    # -----------------------------------------------------

    if allocation_method == "Proportional":

        if direct_cost > 0:

            chargeback["Redistributed Cost (USD)"] = (
                chargeback["Direct Cost (USD)"]
                / direct_cost
                * unallocated_cost
            )

            remaining_unallocated_cost = 0.0

            if unallocated_cost > 0:

                warnings.append(
                    "Unallocated expenditure has been "
                    "redistributed proportionally according "
                    "to each department's directly "
                    "attributed expenditure. This is an "
                    "illustrative accounting assumption, "
                    "not verified resource ownership."
                )

        elif unallocated_cost > 0:

            warnings.append(
                "Proportional redistribution is unavailable "
                "because no directly allocated departmental "
                "expenditure exists."
            )

    elif unallocated_cost > 0:

        warnings.append(
            "Unallocated expenditure remains separate "
            "until resource ownership can be verified."
        )

    # -----------------------------------------------------
    # Calculate Final Departmental Charges
    # -----------------------------------------------------

    chargeback["Final Chargeback (USD)"] = (
        chargeback["Direct Cost (USD)"]
        + chargeback["Redistributed Cost (USD)"]
    )

    chargeback["Chargeback Share (%)"] = (
        chargeback["Final Chargeback (USD)"]
        / total_cost
        * 100
        if total_cost > 0
        else 0.0
    )

    chargeback["Allocation Method"] = allocation_method

    chargeback = (
        chargeback.sort_values(
            "Final Chargeback (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )

    total_redistributed_cost = float(
        chargeback["Redistributed Cost (USD)"].sum()
    )

    total_chargeback = float(
        chargeback["Final Chargeback (USD)"].sum()
    )

    reconciled_cost = (
        total_chargeback
        + remaining_unallocated_cost
    )

    if not np.isclose(
        reconciled_cost,
        total_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Departmental chargeback does not reconcile "
            "with total billing expenditure."
        )

    if not np.isclose(
        total_redistributed_cost
        + remaining_unallocated_cost,
        unallocated_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Unallocated cost redistribution "
            "does not reconcile."
        )

    return {
        "allocation_method": allocation_method,
        "currency": assumptions["currency"],
        "total_cost": total_cost,
        "department_count": len(chargeback),
        "directly_allocated_cost": direct_cost,
        "original_unallocated_cost": unallocated_cost,
        "redistributed_cost": total_redistributed_cost,
        "remaining_unallocated_cost": (
            remaining_unallocated_cost
        ),
        "total_chargeback": total_chargeback,
        "reconciled_cost": reconciled_cost,
        "chargeback_coverage_percentage": (
            total_chargeback / total_cost * 100
            if total_cost > 0
            else 0.0
        ),
        "fully_reconciled": True,
        "chargeback_details": chargeback,
        "warnings": warnings
    }

# ---------------------------------------------------------
# Generate Consolidated Cost Allocation and Tagging Report
# ---------------------------------------------------------

def generate_tagging_report(
    billing_data=None,
    inventory=None,
    start_date=None,
    end_date=None,
    services=None,
    regions=None,
    resource_ids=None,
    allocation_method="Direct",
    assumptions=None,
    db_path=None
):

    # -----------------------------------------------------
    # Load Assumptions and Resource Inventory
    # -----------------------------------------------------

    if assumptions is None:

        assumptions = load_tagging_assumptions()

    if inventory is None:

        inventory = load_persistent_tagging_inventory(
            db_path
        )

    else:

        validate_tagging_inventory(inventory)

    if billing_data is None:

        billing_data = load_tagging_billing_data()

    # -----------------------------------------------------
    # Prepare and Filter Historical Billing Data
    # -----------------------------------------------------

    original_billing = prepare_tagging_billing_data(
        billing_data
    )

    filtered_billing = filter_tagging_billing_data(
        original_billing,
        start_date=start_date,
        end_date=end_date,
        services=services,
        regions=regions,
        resource_ids=resource_ids
    )

    # -----------------------------------------------------
    # Generate Inventory Compliance Report
    # -----------------------------------------------------

    compliance = generate_tag_compliance_report(
        inventory=inventory,
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Integrate Billing and Resource Tags
    # -----------------------------------------------------

    integrated = integrate_billing_resource_tags(
        filtered_billing,
        inventory=inventory,
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Generate Financial Compliance Analysis
    # -----------------------------------------------------

    weighted_compliance = (
        calculate_cost_weighted_compliance(
            integrated,
            assumptions
        )
    )

    allocation_coverage = (
        calculate_allocation_coverage_summary(
            integrated,
            assumptions
        )
    )

    compliance_costs = (
        calculate_compliance_cost_breakdown(
            integrated,
            assumptions
        )
    )

    # -----------------------------------------------------
    # Generate Reports for Every Allocation Dimension
    # -----------------------------------------------------

    allocation_breakdowns = {}

    allocation_status_breakdowns = {}

    daily_allocation_trends = {}

    for dimension in assumptions["allocation_dimensions"]:

        allocation_breakdowns[dimension] = (
            calculate_tag_allocation_breakdown(
                integrated,
                dimension,
                assumptions
            )
        )

        allocation_status_breakdowns[dimension] = (
            calculate_allocation_status_breakdown(
                integrated,
                dimension,
                assumptions
            )
        )

        daily_allocation_trends[dimension] = (
            calculate_daily_allocation_trends(
                integrated,
                dimension,
                assumptions
            )
        )

    # -----------------------------------------------------
    # Generate Departmental Financial Reports
    # -----------------------------------------------------

    department_showback = (
        generate_department_showback(
            integrated,
            assumptions
        )
    )

    department_service_breakdown = (
        generate_department_service_breakdown(
            integrated,
            assumptions
        )
    )

    attribution_comparison = (
        compare_department_attribution(
            integrated,
            assumptions
        )
    )

    chargeback = generate_department_chargeback(
        integrated,
        allocation_method=allocation_method,
        assumptions=assumptions
    )

    # -----------------------------------------------------
    # Generate Resource-Level Financial Summary
    # -----------------------------------------------------

    resource_costs = (
        integrated.groupby("ResourceId")
        .agg(
            **{
                "Historical Cost (USD)": (
                    "CostUSD", "sum"
                ),
                "Billing Records": (
                    "CostUSD", "size"
                ),
                "First Billing Date": (
                    "Date", "min"
                ),
                "Last Billing Date": (
                    "Date", "max"
                )
            }
        )
        .reset_index()
        .rename(columns={
            "ResourceId": "Resource ID"
        })
    )

    resource_financial_summary = (
        compliance["resource_summary"]
        .merge(
            resource_costs,
            on="Resource ID",
            how="left",
            validate="one_to_one"
        )
    )

    resource_financial_summary[
        "Historical Cost (USD)"
    ] = resource_financial_summary[
        "Historical Cost (USD)"
    ].fillna(0.0)

    resource_financial_summary[
        "Billing Records"
    ] = resource_financial_summary[
        "Billing Records"
    ].fillna(0).astype(int)

    total_cost = weighted_compliance["total_cost"]

    resource_financial_summary["Cost Share (%)"] = (
        resource_financial_summary[
            "Historical Cost (USD)"
        ] / total_cost * 100
        if total_cost > 0
        else 0.0
    )

    resource_financial_summary = (
        resource_financial_summary.sort_values(
            "Historical Cost (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )

    # -----------------------------------------------------
    # Prioritize Tagging Remediation by Expenditure
    # -----------------------------------------------------

    remediation_priorities = (
        compliance["remediation_summary"]
        .merge(
            resource_costs[
                [
                    "Resource ID",
                    "Historical Cost (USD)"
                ]
            ],
            on="Resource ID",
            how="left",
            validate="many_to_one"
        )
    )

    remediation_priorities[
        "Historical Cost (USD)"
    ] = remediation_priorities[
        "Historical Cost (USD)"
    ].fillna(0.0)

    remediation_priorities = (
        remediation_priorities.sort_values(
            ["Historical Cost (USD)", "Resource ID"],
            ascending=[False, True]
        )
        .reset_index(drop=True)
    )

    remediation_priorities.insert(
        0,
        "Priority Rank",
        range(1, len(remediation_priorities) + 1)
    )

    # -----------------------------------------------------
    # Identify Unmatched Billing Resources
    # -----------------------------------------------------

    unmatched = integrated.loc[
        ~integrated["Inventory Matched"]
    ].copy()

    unmatched_resources = (
        unmatched.groupby(
            ["ResourceId", "Service", "Region"]
        )
        .agg(
            **{
                "Historical Cost (USD)": (
                    "CostUSD", "sum"
                ),
                "Billing Records": (
                    "CostUSD", "size"
                )
            }
        )
        .reset_index()
        .sort_values(
            "Historical Cost (USD)",
            ascending=False
        )
        .reset_index(drop=True)
    )

    metadata_mismatches = integrated.loc[
        integrated["Inventory Metadata Mismatch"]
    ].copy()

    # -----------------------------------------------------
    # Identify Billing Attribution Differences
    # -----------------------------------------------------

    attribution_mismatches = integrated.loc[
        integrated["Department Billing Mismatch"]
        | integrated["Project Billing Mismatch"]
    ].copy()

    # -----------------------------------------------------
    # Calculate Reporting Period
    # -----------------------------------------------------

    if filtered_billing.empty:

        reporting_start = None

        reporting_end = None

        reporting_days = 0

        observed_billing_days = 0

    else:

        reporting_start = filtered_billing["Date"].min()

        reporting_end = filtered_billing["Date"].max()

        reporting_days = (
            reporting_end - reporting_start
        ).days + 1

        observed_billing_days = (
            filtered_billing["Date"].nunique()
        )

    average_daily_cost = (
        total_cost / reporting_days
        if reporting_days > 0
        else 0.0
    )

    # -----------------------------------------------------
    # Identify Strongest and Weakest Allocation Dimensions
    # -----------------------------------------------------

    strongest_dimension = None

    weakest_dimension = None

    if total_cost > 0 and not allocation_coverage.empty:

        strongest_row = allocation_coverage.loc[
            allocation_coverage["Cost Coverage (%)"].idxmax()
        ]

        weakest_row = allocation_coverage.loc[
            allocation_coverage["Cost Coverage (%)"].idxmin()
        ]

        strongest_dimension = {
            "dimension": strongest_row[
                "Allocation Dimension"
            ],
            "coverage_percentage": float(
                strongest_row["Cost Coverage (%)"]
            ),
            "allocated_cost": float(
                strongest_row["Allocated Cost (USD)"]
            ),
            "unallocated_cost": float(
                strongest_row["Unallocated Cost (USD)"]
            )
        }

        weakest_dimension = {
            "dimension": weakest_row[
                "Allocation Dimension"
            ],
            "coverage_percentage": float(
                weakest_row["Cost Coverage (%)"]
            ),
            "allocated_cost": float(
                weakest_row["Allocated Cost (USD)"]
            ),
            "unallocated_cost": float(
                weakest_row["Unallocated Cost (USD)"]
            )
        }

    # -----------------------------------------------------
    # Generate Executive Summary
    # -----------------------------------------------------

    summary = {
        "organization": inventory["organization"],
        "currency": inventory["currency"],
        "inventory_resource_count": (
            compliance["resource_count"]
        ),
        "compliant_resource_count": (
            compliance["compliant_resource_count"]
        ),
        "noncompliant_resource_count": (
            compliance["noncompliant_resource_count"]
        ),
        "resource_compliance_percentage": (
            compliance["compliance_percentage"]
        ),
        "tag_coverage_percentage": (
            compliance["tag_coverage_percentage"]
        ),
        "valid_tag_coverage_percentage": (
            compliance["valid_tag_coverage_percentage"]
        ),
        "compliance_classification": (
            compliance["compliance_classification"]
        ),
        "compliance_target_percentage": (
            compliance["compliance_target_percentage"]
        ),
        "remediation_issue_count": (
            compliance["remediation_issue_count"]
        ),
        "original_billing_record_count": len(
            original_billing
        ),
        "billing_record_count": len(
            filtered_billing
        ),
        "billing_resource_count": (
            weighted_compliance["billing_resource_count"]
        ),
        "reporting_start": reporting_start,
        "reporting_end": reporting_end,
        "reporting_days": reporting_days,
        "observed_billing_days": observed_billing_days,
        "total_cost": total_cost,
        "average_daily_cost": average_daily_cost,
        "compliant_cost": (
            weighted_compliance["compliant_cost"]
        ),
        "noncompliant_cost": (
            weighted_compliance["noncompliant_cost"]
        ),
        "fully_allocated_cost": (
            weighted_compliance["fully_allocated_cost"]
        ),
        "partially_allocated_cost": (
            weighted_compliance["partially_allocated_cost"]
        ),
        "completely_unallocated_cost": (
            weighted_compliance[
                "completely_unallocated_cost"
            ]
        ),
        "cost_weighted_compliance_percentage": (
            weighted_compliance[
                "cost_weighted_compliance_percentage"
            ]
        ),
        "cost_weighted_tag_coverage_percentage": (
            weighted_compliance[
                "cost_weighted_tag_coverage_percentage"
            ]
        ),
        "fully_allocated_cost_percentage": (
            weighted_compliance[
                "fully_allocated_cost_percentage"
            ]
        ),
        "chargeback_method": allocation_method,
        "total_chargeback": chargeback[
            "total_chargeback"
        ],
        "remaining_unallocated_chargeback_cost": (
            chargeback["remaining_unallocated_cost"]
        ),
        "chargeback_coverage_percentage": (
            chargeback["chargeback_coverage_percentage"]
        ),
        "unknown_resource_cost": (
            weighted_compliance["unknown_resource_cost"]
        ),
        "inventory_mismatch_cost": (
            weighted_compliance["inventory_mismatch_cost"]
        ),
        "strongest_allocation_dimension": (
            strongest_dimension
        ),
        "weakest_allocation_dimension": (
            weakest_dimension
        ),
        "has_billing_data": (
            weighted_compliance["has_billing_data"]
        )
    }

    # -----------------------------------------------------
    # Generate Consolidated Warnings
    # -----------------------------------------------------

    warnings = list(compliance["warnings"])

    warnings.extend(chargeback["warnings"])

    if filtered_billing.empty:

        warnings.append(
            "No billing records match the selected filters."
        )

    elif observed_billing_days < reporting_days:

        warnings.append(
            "Some dates within the reporting period "
            "have no billing records."
        )

    if weighted_compliance["unknown_resource_cost"] > 0:

        warnings.append(
            "Some billing expenditure could not be "
            "matched to the resource tagging inventory."
        )

    if not metadata_mismatches.empty:

        warnings.append(
            "Some billing records contain service or "
            "region metadata that conflicts with "
            "the tagging inventory."
        )

    if not attribution_mismatches.empty:

        warnings.append(
            "Some current resource tags differ from "
            "the original billing department or project."
        )

    if (
        total_cost > 0
        and weighted_compliance[
            "cost_weighted_compliance_percentage"
        ] < compliance["compliance_target_percentage"]
    ):

        warnings.append(
            "Cost-weighted tagging compliance is "
            "below the organizational target."
        )

    warnings.extend([
        "Inventory compliance covers the complete "
        "resource inventory, while financial analysis "
        "uses the selected billing filters.",

        "Current resource tags are applied retrospectively "
        "to historical billing records. Historical tag "
        "versions are not maintained.",

        "Unallocated expenditure is not equivalent "
        "to wasted expenditure or potential savings.",

        "Allocation dimensions overlap. Their unallocated "
        "costs must not be added together.",

        "Remediation priorities use historical resource "
        "expenditure, not recoverable costs. Multiple "
        "issues on the same resource may repeat its cost.",

        "Tagging and chargeback results are based on "
        "synthetic academic demonstration data."
    ])

    warnings = list(dict.fromkeys(warnings))

    # -----------------------------------------------------
    # Verify Consolidated Financial Integrity
    # -----------------------------------------------------

    original_filtered_cost = float(
        filtered_billing["CostUSD"].sum()
    )

    if not np.isclose(
        total_cost,
        original_filtered_cost,
        rtol=0,
        atol=1e-8
    ):

        raise RuntimeError(
            "Consolidated tagging report changed "
            "the selected billing expenditure."
        )

    # -----------------------------------------------------
    # Return Consolidated Report
    # -----------------------------------------------------

    return {
        "summary": summary,
        "compliance": compliance,
        "weighted_compliance": weighted_compliance,
        "allocation_coverage": allocation_coverage,
        "allocation_breakdowns": allocation_breakdowns,
        "allocation_status_breakdowns": (
            allocation_status_breakdowns
        ),
        "daily_allocation_trends": daily_allocation_trends,
        "compliance_costs": compliance_costs,
        "department_showback": department_showback,
        "department_service_breakdown": (
            department_service_breakdown
        ),
        "attribution_comparison": attribution_comparison,
        "chargeback": chargeback,
        "resource_financial_summary": (
            resource_financial_summary
        ),
        "remediation_priorities": remediation_priorities,
        "unmatched_resources": unmatched_resources,
        "metadata_mismatches": metadata_mismatches,
        "attribution_mismatches": attribution_mismatches,
        "integrated_billing": integrated,
        "billing_records": filtered_billing,
        "inventory": inventory,
        "assumptions": assumptions,
        "billing_sources": sorted(
            filtered_billing["Source"].unique().tolist()
        ),
        "tagging_source": inventory["source"],
        "warnings": warnings,
        "financial_integrity_verified": True
    }