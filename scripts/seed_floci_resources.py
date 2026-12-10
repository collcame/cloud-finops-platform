from services.floci_client import get_floci_client


RESOURCE_NAME = "FinOps-Demo-Development"

RESOURCE_TAGS = [
    {"Key": "Name", "Value": RESOURCE_NAME},
    {"Key": "Department", "Value": "Development"},
    {"Key": "Project", "Value": "FinOps"},
    {"Key": "Environment", "Value": "Development"},
    {"Key": "Owner", "Value": "Development Team"},
    {"Key": "CostCenter", "Value": "CC-100"},
]


def seed_floci_resources():
    client = get_floci_client("ec2")

    response = client.describe_instances(
        Filters=[
            {
                "Name": "tag:Name",
                "Values": [RESOURCE_NAME],
            }
        ]
    )

    existing_instances = [
        instance
        for reservation in response.get("Reservations", [])
        for instance in reservation.get("Instances", [])
        if instance["State"]["Name"] not in (
            "terminated",
            "shutting-down",
        )
    ]

    if existing_instances:
        instance_id = existing_instances[0]["InstanceId"]
        print(f"SKIPPED: {RESOURCE_NAME} already exists.")

    else:
        response = client.run_instances(
            ImageId="ami-12345678",
            InstanceType="t3.micro",
            MinCount=1,
            MaxCount=1,
            TagSpecifications=[
                {
                    "ResourceType": "instance",
                    "Tags": RESOURCE_TAGS,
                }
            ],
        )

        instance_id = response["Instances"][0]["InstanceId"]
        print(f"CREATED: {RESOURCE_NAME}")

    print(f"Instance ID: {instance_id}")

    response = client.describe_instances(
        InstanceIds=[instance_id]
    )

    instance = response["Reservations"][0]["Instances"][0]

    stored_tags = {
        tag["Key"]: tag["Value"]
        for tag in instance.get("Tags", [])
    }

    print("\nStored resource tags:")

    for key, value in stored_tags.items():
        print(f"  {key}: {value}")

    missing_tags = [
        tag["Key"]
        for tag in RESOURCE_TAGS
        if not stored_tags.get(tag["Key"])
    ]

    if missing_tags:
        print(f"\nWARNING: Missing tags: {missing_tags}")
    else:
        print("\nAll required resource tags are present.")

    print("Floci resource seeding complete.")


if __name__ == "__main__":
    seed_floci_resources()