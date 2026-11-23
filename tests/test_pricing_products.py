
import json

from services.floci_client import get_floci_client


def test_ec2_pricing():
    client = get_floci_client("pricing")

    response = client.get_products(
        ServiceCode="AmazonEC2",
        MaxResults=5
    )

    products = response.get("PriceList", [])

    assert len(products) > 0, "No EC2 pricing products returned"

    print(f"\nRetrieved {len(products)} EC2 pricing products")

    for index, product in enumerate(products, start=1):
        if isinstance(product, str):
            product = json.loads(product)

        print(f"\n--- Product {index} ---")
        print(json.dumps(product, indent=2)[:2000])