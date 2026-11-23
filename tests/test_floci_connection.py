
from services.floci_client import (
    test_pricing_connection as check_pricing_connection
)


def test_floci_pricing():
    services = check_pricing_connection()

    assert isinstance(services, list)
    assert len(services) > 0

    print("\nFloci Pricing API connection successful!")
    print("Available services:")

    for service in services:
        print(f" - {service}")