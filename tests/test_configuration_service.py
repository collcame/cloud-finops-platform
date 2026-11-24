
import pytest

from services.configuration_service import (
    initialize_database,
    create_configuration,
    list_configurations,
    get_configuration,
    update_configuration,
    delete_configuration,
    add_resource,
    update_resource,
    delete_resource,
    duplicate_configuration,
)


@pytest.fixture
def test_db(tmp_path):
    db_path = tmp_path / "test_finops.db"
    initialize_database(db_path)
    return db_path


def test_create_and_list_configurations(test_db):
    config_id = create_configuration(
        "Development Environment",
        "Test infrastructure",
        db_path=test_db,
    )

    configurations = list_configurations(test_db)

    assert len(configurations) == 1
    assert configurations[0]["id"] == config_id
    assert configurations[0]["name"] == "Development Environment"


def test_add_and_retrieve_resource(test_db):
    config_id = create_configuration(
        "Web Application",
        db_path=test_db,
    )

    add_resource(
        configuration_id=config_id,
        service="AmazonEC2",
        region="us-east-1",
        resource_type="t3.micro",
        quantity=2,
        parameters={
            "hours_per_month": 730,
            "operating_system": "Linux",
        },
        db_path=test_db,
    )

    configuration = get_configuration(
        config_id,
        db_path=test_db,
    )

    assert len(configuration["resources"]) == 1
    assert configuration["resources"][0]["quantity"] == 2
    assert (
        configuration["resources"][0]["parameters"]["hours_per_month"]
        == 730
    )


def test_update_configuration_and_resource(test_db):
    config_id = create_configuration(
        "Original",
        db_path=test_db,
    )

    assert update_configuration(
        config_id,
        "Updated",
        db_path=test_db,
    )

    resource_id = add_resource(
        config_id,
        "AmazonEC2",
        "us-east-1",
        "t3.micro",
        parameters={
            "hours_per_month": 730,
            "operating_system": "Linux",
        },
        db_path=test_db,
    )

    assert update_resource(
        resource_id,
        "AmazonEC2",
        "us-east-1",
        "m5.large",
        quantity=3,
        parameters={
            "hours_per_month": 730,
            "operating_system": "Linux",
        },
        db_path=test_db,
    )

    configuration = get_configuration(
        config_id,
        db_path=test_db,
    )

    assert configuration["name"] == "Updated"
    assert configuration["resources"][0]["resource_type"] == "m5.large"
    assert configuration["resources"][0]["quantity"] == 3


def test_duplicate_configuration(test_db):
    original_id = create_configuration(
        "Production",
        db_path=test_db,
    )

    add_resource(
        original_id,
        "AmazonS3",
        "us-east-1",
        "STANDARD",
        parameters={
            "storage_gb": 500,
            "monthly_requests": 10000,
        },
        db_path=test_db,
    )

    copy_id = duplicate_configuration(
        original_id,
        db_path=test_db,
    )

    original = get_configuration(original_id, test_db)
    copied = get_configuration(copy_id, test_db)

    assert original_id != copy_id
    assert copied["name"] == "Production (Copy)"
    assert len(original["resources"]) == len(copied["resources"])
    assert copied["resources"][0]["parameters"] == {
        "storage_gb": 500,
        "monthly_requests": 10000,
    }

    assert (
        original["resources"][0]["id"]
        != copied["resources"][0]["id"]
    )


def test_delete_resource_and_configuration(test_db):
    config_id = create_configuration(
        "Temporary",
        db_path=test_db,
    )

    resource_id = add_resource(
        config_id,
        "AWSLambda",
        "us-east-1",
        "python3.12",
        parameters={
            "monthly_invocations": 100000,
            "memory_mb": 512,
            "duration_ms": 200,
        },
        db_path=test_db,
    )

    assert delete_resource(resource_id, test_db)
    assert get_configuration(config_id, test_db)["resources"] == []

    assert delete_configuration(config_id, test_db)
    assert get_configuration(config_id, test_db) is None


def test_invalid_resource_rejected(test_db):
    config_id = create_configuration(
        "Validation Test",
        db_path=test_db,
    )

    with pytest.raises(ValueError):
        add_resource(
            config_id,
            "UnsupportedService",
            "us-east-1",
            "test",
            db_path=test_db,
        )

    with pytest.raises(ValueError):
        add_resource(
            config_id,
            "AmazonEC2",
            "us-east-1",
            "t3.micro",
            quantity=0,
            parameters={
                "hours_per_month": 730,
                "operating_system": "Linux",
            },
            db_path=test_db,
        )


# --------------------------------------------------
# Service-Specific Parameter Validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "service,resource_type,parameters",
    [
        (
            "AmazonEC2",
            "m5.large",
            {
                "hours_per_month": 800,
                "operating_system": "Linux",
            },
        ),
        (
            "AmazonS3",
            "STANDARD",
            {
                "storage_gb": -500,
                "monthly_requests": 10000,
            },
        ),
        (
            "AWSLambda",
            "python3.12",
            {
                "monthly_invocations": 100000,
                "memory_mb": 64,
                "duration_ms": 200,
            },
        ),
        (
            "AmazonDynamoDB",
            "PAY_PER_REQUEST",
            {
                "storage_gb": 20,
                "monthly_reads": -100,
                "monthly_writes": 50000,
            },
        ),
        (
            "AmazonRDS",
            "db.t3.micro",
            {
                "hours_per_month": 730,
                "storage_gb": 100,
                "engine": "InvalidEngine",
            },
        ),
        (
            "AmazonEC2",
            "python3.12",
            {
                "monthly_invocations": 100000,
                "memory_mb": 512,
                "duration_ms": 200,
            },
        ),
    ],
    ids=[
        "invalid-ec2-hours",
        "negative-s3-storage",
        "invalid-lambda-memory",
        "negative-dynamodb-reads",
        "invalid-rds-engine",
        "mismatched-service-parameters",
    ],
)
def test_invalid_service_parameters(
    test_db,
    service,
    resource_type,
    parameters,
):
    config_id = create_configuration(
        "Parameter Validation Test",
        db_path=test_db,
    )

    with pytest.raises(ValueError):
        add_resource(
            configuration_id=config_id,
            service=service,
            region="us-east-1",
            resource_type=resource_type,
            parameters=parameters,
            db_path=test_db,
        )

    configuration = get_configuration(
        config_id,
        db_path=test_db,
    )

    assert configuration["resources"] == []