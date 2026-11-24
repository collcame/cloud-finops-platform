
import json
import sqlite3
import math
from datetime import datetime, timezone
from pathlib import Path


DATABASE_PATH = Path("data/finops.db")

SUPPORTED_SERVICES = {
    "AmazonEC2",
    "AmazonS3",
    "AWSLambda",
    "AmazonDynamoDB",
    "AmazonRDS",
}


def validate_resource_parameters(
    service,
    resource_type,
    parameters,
):
    """
    Validate service-specific configuration parameters
    before saving resources to the database.
    """

    def validate_number(
        key,
        minimum=0,
        maximum=None,
        integer=False,
    ):
        if key not in parameters:
            raise ValueError(
                f"Missing required parameter: {key}"
            )

        value = parameters[key]

        if isinstance(value, bool):
            raise ValueError(f"{key} must be numeric.")

        if not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be numeric.")

        if not math.isfinite(value):
            raise ValueError(f"{key} must be finite.")

        if integer and not isinstance(value, int):
            raise ValueError(f"{key} must be an integer.")

        if value < minimum:
            raise ValueError(
                f"{key} must be at least {minimum}."
            )

        if maximum is not None and value > maximum:
            raise ValueError(
                f"{key} cannot exceed {maximum}."
            )

    def validate_choice(key, choices):
        if parameters.get(key) not in choices:
            raise ValueError(
                f"{key} must be one of: "
                f"{', '.join(map(str, choices))}"
            )

    if service == "AmazonEC2":
        if resource_type not in [
            "t3.micro",
            "m5.large",
            "c5.large",
        ]:
            raise ValueError("Unsupported EC2 instance type.")

        validate_number(
            "hours_per_month",
            maximum=744,
            integer=True,
        )

        validate_choice(
            "operating_system",
            ["Linux", "Windows"],
        )

    elif service == "AmazonS3":
        if resource_type not in [
            "STANDARD",
            "STANDARD_IA",
            "GLACIER",
        ]:
            raise ValueError("Unsupported S3 storage class.")

        validate_number("storage_gb")

        validate_number(
            "monthly_requests",
            integer=True,
        )

    elif service == "AWSLambda":
        if resource_type not in [
            "python3.12",
            "nodejs20.x",
            "java21",
        ]:
            raise ValueError("Unsupported Lambda runtime.")

        validate_number(
            "monthly_invocations",
            integer=True,
        )

        validate_number(
            "memory_mb",
            minimum=128,
            maximum=10240,
            integer=True,
        )

        validate_number(
            "duration_ms",
            minimum=1,
            maximum=900000,
            integer=True,
        )

    elif service == "AmazonDynamoDB":
        if resource_type not in [
            "PAY_PER_REQUEST",
            "PROVISIONED",
        ]:
            raise ValueError("Unsupported DynamoDB billing mode.")

        validate_number("storage_gb")
        validate_number("monthly_reads", integer=True)
        validate_number("monthly_writes", integer=True)

    elif service == "AmazonRDS":
        if resource_type not in [
            "db.t3.micro",
            "db.t3.small",
            "db.m5.large",
        ]:
            raise ValueError("Unsupported RDS instance type.")

        validate_number(
            "hours_per_month",
            maximum=744,
            integer=True,
        )

        validate_number("storage_gb")

        validate_choice(
            "engine",
            ["PostgreSQL", "MySQL"],
        )

    else:
        raise ValueError(f"Unsupported service: {service}")


def get_connection(db_path=None):
    """
    Create a SQLite connection with foreign keys enabled.
    """

    path = Path(db_path) if db_path else DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database(db_path=None):
    """
    Create the configuration tables if they do not exist.
    """

    with get_connection(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS configurations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS configuration_resources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                configuration_id INTEGER NOT NULL,
                service TEXT NOT NULL,
                region TEXT NOT NULL,
                resource_type TEXT NOT NULL,
                quantity INTEGER NOT NULL
                    CHECK (quantity > 0),
                parameters TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY (configuration_id)
                    REFERENCES configurations(id)
                    ON DELETE CASCADE
            );
            """
        )


def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def create_configuration(name, description="", db_path=None):
    """
    Create a named infrastructure configuration.
    """

    name = name.strip()

    if not name:
        raise ValueError("Configuration name cannot be empty.")

    timestamp = current_timestamp()

    with get_connection(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO configurations (
                name, description, created_at, updated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (name, description, timestamp, timestamp),
        )

        return cursor.lastrowid


def list_configurations(db_path=None):
    """
    Return all saved configurations.
    """

    with get_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM configurations
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def get_configuration(configuration_id, db_path=None):
    """
    Return a configuration and its resources.
    """

    with get_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM configurations
            WHERE id = ?
            """,
            (configuration_id,),
        ).fetchone()

        if row is None:
            return None

        configuration = dict(row)

        resources = connection.execute(
            """
            SELECT *
            FROM configuration_resources
            WHERE configuration_id = ?
            ORDER BY id
            """,
            (configuration_id,),
        ).fetchall()

        configuration["resources"] = []

        for resource in resources:
            item = dict(resource)
            item["parameters"] = json.loads(
                item["parameters"]
            )
            configuration["resources"].append(item)

        return configuration


def update_configuration(
    configuration_id,
    name,
    description="",
    db_path=None,
):
    """
    Update a configuration's name and description.
    """

    name = name.strip()

    if not name:
        raise ValueError("Configuration name cannot be empty.")

    with get_connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE configurations
            SET name = ?,
                description = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                name,
                description,
                current_timestamp(),
                configuration_id,
            ),
        )

        return cursor.rowcount > 0


def delete_configuration(configuration_id, db_path=None):
    """
    Delete a configuration and its resources.
    """

    with get_connection(db_path) as connection:
        cursor = connection.execute(
            """
            DELETE FROM configurations
            WHERE id = ?
            """,
            (configuration_id,),
        )

        return cursor.rowcount > 0


def add_resource(
    configuration_id,
    service,
    region,
    resource_type,
    quantity=1,
    parameters=None,
    db_path=None,
):
    """
    Add a cloud resource to a saved configuration.
    """

    if service not in SUPPORTED_SERVICES:
        raise ValueError(
            f"Unsupported service: {service}"
        )

    if not isinstance(quantity, int) or isinstance(quantity, bool):
        raise ValueError("Quantity must be a positive integer.")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if not region.strip():
        raise ValueError("Region cannot be empty.")

    if not resource_type.strip():
        raise ValueError("Resource type cannot be empty.")

    if parameters is None:
        parameters = {}

    if not isinstance(parameters, dict):
        raise ValueError("Parameters must be a dictionary.")

    validate_resource_parameters(
        service,
        resource_type,
        parameters,
    )

    serialized_parameters = json.dumps(parameters)

    with get_connection(db_path) as connection:
        exists = connection.execute(
            """
            SELECT id
            FROM configurations
            WHERE id = ?
            """,
            (configuration_id,),
        ).fetchone()

        if exists is None:
            raise ValueError(
                "The selected configuration does not exist."
            )

        cursor = connection.execute(
            """
            INSERT INTO configuration_resources (
                configuration_id,
                service,
                region,
                resource_type,
                quantity,
                parameters
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                configuration_id,
                service,
                region,
                resource_type,
                quantity,
                serialized_parameters,
            ),
        )

        connection.execute(
            """
            UPDATE configurations
            SET updated_at = ?
            WHERE id = ?
            """,
            (current_timestamp(), configuration_id),
        )

        return cursor.lastrowid


def update_resource(
    resource_id,
    service,
    region,
    resource_type,
    quantity=1,
    parameters=None,
    db_path=None,
):
    """
    Update an existing cloud resource.
    """

    if service not in SUPPORTED_SERVICES:
        raise ValueError(f"Unsupported service: {service}")

    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise ValueError("Quantity must be a positive integer.")

    if not region.strip() or not resource_type.strip():
        raise ValueError("Region and resource type are required.")

    if parameters is None:
        parameters = {}

    if not isinstance(parameters, dict):
        raise ValueError("Parameters must be a dictionary.")

    validate_resource_parameters(
        service,
        resource_type,
        parameters,
    )

    with get_connection(db_path) as connection:
        existing = connection.execute(
            """
            SELECT configuration_id
            FROM configuration_resources
            WHERE id = ?
            """,
            (resource_id,),
        ).fetchone()

        if existing is None:
            return False

        connection.execute(
            """
            UPDATE configuration_resources
            SET service = ?,
                region = ?,
                resource_type = ?,
                quantity = ?,
                parameters = ?
            WHERE id = ?
            """,
            (
                service,
                region,
                resource_type,
                quantity,
                json.dumps(parameters),
                resource_id,
            ),
        )

        connection.execute(
            """
            UPDATE configurations
            SET updated_at = ?
            WHERE id = ?
            """,
            (
                current_timestamp(),
                existing["configuration_id"],
            ),
        )

        return True


def delete_resource(resource_id, db_path=None):
    """
    Remove a resource from its configuration.
    """

    with get_connection(db_path) as connection:
        existing = connection.execute(
            """
            SELECT configuration_id
            FROM configuration_resources
            WHERE id = ?
            """,
            (resource_id,),
        ).fetchone()

        if existing is None:
            return False

        connection.execute(
            """
            DELETE FROM configuration_resources
            WHERE id = ?
            """,
            (resource_id,),
        )

        connection.execute(
            """
            UPDATE configurations
            SET updated_at = ?
            WHERE id = ?
            """,
            (
                current_timestamp(),
                existing["configuration_id"],
            ),
        )

        return True


def duplicate_configuration(configuration_id, db_path=None):
    """
    Duplicate a configuration and all its resources.
    """

    original = get_configuration(
        configuration_id,
        db_path=db_path,
    )

    if original is None:
        raise ValueError("Configuration does not exist.")

    new_id = create_configuration(
        f"{original['name']} (Copy)",
        original["description"],
        db_path=db_path,
    )

    for resource in original["resources"]:
        add_resource(
            configuration_id=new_id,
            service=resource["service"],
            region=resource["region"],
            resource_type=resource["resource_type"],
            quantity=resource["quantity"],
            parameters=resource["parameters"],
            db_path=db_path,
        )

    return new_id