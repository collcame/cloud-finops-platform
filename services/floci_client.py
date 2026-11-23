
import os

import boto3
from botocore.config import Config
from dotenv import load_dotenv

load_dotenv()

FLOCI_ENDPOINT = os.getenv(
    "FLOCI_ENDPOINT", "http://localhost:4566"
)

AWS_REGION = os.getenv(
    "AWS_DEFAULT_REGION", "us-east-1"
)


def get_floci_client(service_name: str):
    """
    Create a Boto3 client connected to the local Floci emulator.
    """

    return boto3.client(
        service_name,
        endpoint_url=FLOCI_ENDPOINT,
        region_name=AWS_REGION,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "test"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
        config=Config(
            connect_timeout=5,
            read_timeout=15,
            retries={"max_attempts": 2},
        ),
    )


def test_pricing_connection():
    """
    Test whether the Floci Pricing API supports DescribeServices.
    """

    client = get_floci_client("pricing")

    response = client.describe_services(MaxResults=10)

    return [
        service["ServiceCode"]
        for service in response.get("Services", [])
    ]