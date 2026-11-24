
from services.configuration_service import (
    initialize_database,
    create_configuration,
    list_configurations,
    add_resource,
)


CONFIGURATION_NAME = "Production Web Application"


def seed_configurations():
    initialize_database()

    configurations = list_configurations()

    for configuration in configurations:
        if configuration["name"] == CONFIGURATION_NAME:
            print(
                "Demonstration configuration already exists."
            )
            print(
                f"Configuration ID: {configuration['id']}"
            )
            return

    configuration_id = create_configuration(
        name=CONFIGURATION_NAME,
        description=(
            "Example production infrastructure "
            "for FinOps cost analysis."
        ),
    )

    resources = [
        {
            "service": "AmazonEC2",
            "region": "us-east-1",
            "resource_type": "m5.large",
            "quantity": 2,
            "parameters": {
                "hours_per_month": 730,
                "operating_system": "Linux",
            },
        },
        {
            "service": "AmazonS3",
            "region": "us-east-1",
            "resource_type": "STANDARD",
            "quantity": 1,
            "parameters": {
                "storage_gb": 500.0,
                "monthly_requests": 10000,
            },
        },
        {
            "service": "AWSLambda",
            "region": "us-east-1",
            "resource_type": "python3.12",
            "quantity": 2,
            "parameters": {
                "monthly_invocations": 100000,
                "memory_mb": 512,
                "duration_ms": 200,
            },
        },
        {
            "service": "AmazonDynamoDB",
            "region": "us-east-1",
            "resource_type": "PAY_PER_REQUEST",
            "quantity": 1,
            "parameters": {
                "storage_gb": 20.0,
                "monthly_reads": 100000,
                "monthly_writes": 50000,
            },
        },
        {
            "service": "AmazonRDS",
            "region": "us-east-1",
            "resource_type": "db.t3.micro",
            "quantity": 1,
            "parameters": {
                "hours_per_month": 730,
                "storage_gb": 100.0,
                "engine": "PostgreSQL",
            },
        },
    ]

    for resource in resources:
        add_resource(
            configuration_id=configuration_id,
            **resource,
        )

        print(
            f"Added {resource['service']}: "
            f"{resource['resource_type']}"
        )

    print("\nDemonstration configuration created.")
    print(f"Configuration ID: {configuration_id}")
    print(f"Resource entries: {len(resources)}")
    print(
        "Total resource units: "
        f"{sum(r['quantity'] for r in resources)}"
    )


if __name__ == "__main__":
    seed_configurations()