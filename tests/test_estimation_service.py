
import pytest

from services.estimation_service import (
    load_pricing_data,
    load_pricing_assumptions,
    find_floci_price,
    resolve_price,
    estimate_ec2,
    estimate_s3,
    estimate_lambda,
    estimate_dynamodb,
    estimate_rds,
    estimate_configuration,
)


@pytest.fixture
def pricing():
    return load_pricing_data()


@pytest.fixture
def assumptions():
    return load_pricing_assumptions()


@pytest.fixture
def resources():
    return [
        {
            "id": 1,
            "service": "AmazonEC2",
            "resource_type": "m5.large",
            "region": "us-east-1",
            "quantity": 2,
            "parameters": {
                "operating_system": "Linux",
                "hours_per_month": 730,
            },
        },
        {
            "id": 2,
            "service": "AmazonS3",
            "resource_type": "STANDARD",
            "region": "us-east-1",
            "quantity": 1,
            "parameters": {
                "storage_gb": 500,
                "monthly_requests": 10000,
            },
        },
        {
            "id": 3,
            "service": "AWSLambda",
            "resource_type": "python3.12",
            "region": "us-east-1",
            "quantity": 2,
            "parameters": {
                "monthly_invocations": 100000,
                "memory_mb": 512,
                "duration_ms": 200,
            },
        },
        {
            "id": 4,
            "service": "AmazonDynamoDB",
            "resource_type": "PAY_PER_REQUEST",
            "region": "us-east-1",
            "quantity": 1,
            "parameters": {
                "storage_gb": 20,
                "monthly_reads": 100000,
                "monthly_writes": 50000,
            },
        },
        {
            "id": 5,
            "service": "AmazonRDS",
            "resource_type": "db.t3.micro",
            "region": "us-east-1",
            "quantity": 1,
            "parameters": {
                "hours_per_month": 730,
                "storage_gb": 100,
                "engine": "PostgreSQL",
            },
        },
    ]


def total_cost(results):
    return sum(
        row["Monthly Cost (USD)"]
        for row in results
    )


# ---------------------------------------------------------
# Pricing Lookup Tests
# ---------------------------------------------------------

def test_load_pricing_data(pricing):
    assert not pricing.empty
    assert len(pricing) >= 5
    assert "Price (USD)" in pricing.columns


def test_find_floci_price(pricing):
    rate = find_floci_price(
        pricing,
        service="AmazonEC2",
        region="us-east-1",
        unit="Hrs",
        instance_type="m5.large",
        operating_system="Linux",
    )

    assert rate == pytest.approx(0.096)


def test_missing_floci_price(pricing):
    rate = find_floci_price(
        pricing,
        service="AmazonEC2",
        region="us-east-1",
        unit="Hrs",
        instance_type="m5.large",
        operating_system="Windows",
    )

    assert rate is None


def test_resolve_price_priority():
    result = resolve_price(0.096, 0.100)

    assert result["rate"] == pytest.approx(0.096)
    assert result["source"] == "Floci Pricing API (cached)"


def test_resolve_price_fallback():
    result = resolve_price(None, 0.188)

    assert result["rate"] == pytest.approx(0.188)
    assert result["source"] == "Illustrative Pricing Assumption"


def test_missing_all_prices():
    with pytest.raises(ValueError):
        resolve_price(None, None)


# ---------------------------------------------------------
# Individual Service Estimation Tests
# ---------------------------------------------------------

def test_ec2_estimation(resources, pricing, assumptions):
    results = estimate_ec2(
        resources[0],
        pricing,
        assumptions,
    )

    assert len(results) == 1
    assert total_cost(results) == pytest.approx(140.16)

    assert (
        results[0]["Pricing Source"]
        == "Floci Pricing API (cached)"
    )


def test_s3_estimation(resources, pricing, assumptions):
    results = estimate_s3(
        resources[1],
        pricing,
        assumptions,
    )

    assert len(results) == 2
    assert total_cost(results) == pytest.approx(11.55)

    assert (
        results[0]["Pricing Source"]
        == "Floci Pricing API (cached)"
    )

    assert (
        results[1]["Pricing Source"]
        == "Illustrative Pricing Assumption"
    )


def test_lambda_estimation(resources, pricing, assumptions):
    results = estimate_lambda(
        resources[2],
        pricing,
        assumptions,
    )

    assert len(results) == 2
    assert results[0]["Usage"] == 200000
    assert results[1]["Usage"] == pytest.approx(20000)
    assert total_cost(results) == pytest.approx(0.373334)


def test_dynamodb_estimation(resources, pricing, assumptions):
    results = estimate_dynamodb(
        resources[3],
        pricing,
        assumptions,
    )

    assert len(results) == 3
    assert total_cost(results) == pytest.approx(5.04375)

    assert all(
        row["Pricing Source"]
        == "Illustrative Pricing Assumption"
        for row in results
    )


def test_rds_estimation(resources, pricing, assumptions):
    results = estimate_rds(
        resources[4],
        pricing,
        assumptions,
    )

    assert len(results) == 2
    assert total_cost(results) == pytest.approx(23.91)


# ---------------------------------------------------------
# Configuration Integration Tests
# ---------------------------------------------------------

def test_complete_configuration_estimation(resources):
    configuration = {
        "id": 1,
        "name": "Production Test",
        "resources": resources,
    }

    result = estimate_configuration(configuration)

    expected_monthly = 181.037084

    assert result["resource_count"] == 5
    assert result["total_resource_units"] == 7
    assert len(result["breakdown"]) == 10

    assert result["monthly_cost"] == pytest.approx(
        expected_monthly
    )

    assert result["hourly_cost"] == pytest.approx(
        expected_monthly / 730
    )

    assert result["daily_cost"] == pytest.approx(
        expected_monthly / 30
    )

    assert result["annual_cost"] == pytest.approx(
        expected_monthly * 12
    )

    assert result["is_complete"] is True
    assert result["warnings"] == []


def test_empty_configuration():
    configuration = {
        "id": 2,
        "name": "Empty Configuration",
        "resources": [],
    }

    result = estimate_configuration(configuration)

    assert result["monthly_cost"] == 0
    assert result["resource_count"] == 0
    assert result["breakdown"].empty


def test_unsupported_provisioned_dynamodb(
    resources,
    pricing,
    assumptions,
):
    resource = resources[3].copy()
    resource["resource_type"] = "PROVISIONED"

    with pytest.raises(ValueError):
        estimate_dynamodb(
            resource,
            pricing,
            assumptions,
        )


def test_incomplete_configuration(resources):
    unsupported_resource = resources[3].copy()
    unsupported_resource["resource_type"] = "PROVISIONED"

    configuration = {
        "id": 3,
        "name": "Incomplete Configuration",
        "resources": [
            resources[0],
            unsupported_resource,
        ],
    }

    result = estimate_configuration(configuration)

    assert result["is_complete"] is False
    assert len(result["warnings"]) == 1

    assert result["monthly_cost"] == pytest.approx(
        140.16
    )

    assert len(result["breakdown"]) == 1