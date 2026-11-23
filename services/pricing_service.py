
import json

import pandas as pd

from services.floci_client import get_floci_client


def get_available_services():
    """Retrieve available services from Floci Pricing."""

    client = get_floci_client("pricing")
    response = client.describe_services(MaxResults=100)

    return sorted(
        service["ServiceCode"]
        for service in response.get("Services", [])
    )


def get_pricing_products(service_code, region=None):
    """
    Retrieve and normalize pricing records from Floci.

    The returned DataFrame contains one row per
    On-Demand pricing dimension.
    """

    client = get_floci_client("pricing")

    products = []
    next_token = None

    while True:
        params = {
            "ServiceCode": service_code,
            "MaxResults": 100,
        }

        if next_token:
            params["NextToken"] = next_token

        response = client.get_products(**params)

        for item in response.get("PriceList", []):
            if isinstance(item, str):
                item = json.loads(item)

            products.append(item)

        next_token = response.get("NextToken")

        if not next_token:
            break

    rows = []

    for item in products:
        product = item.get("product", {})
        attributes = product.get("attributes", {})

        product_region = attributes.get("regionCode", "")

        if region and product_region != region:
            continue

        on_demand = item.get("terms", {}).get("OnDemand", {})

        for term in on_demand.values():
            dimensions = term.get("priceDimensions", {})

            for dimension in dimensions.values():
                price = dimension.get(
                    "pricePerUnit", {}
                ).get("USD")

                if price is None:
                    continue

                rows.append({
                    "Service": service_code,
                    "SKU": product.get("sku", ""),
                    "Region": product_region,
                    "Location": attributes.get("location", ""),
                    "Instance Type": attributes.get(
                        "instanceType", ""
                    ),
                    "Operating System": attributes.get(
                        "operatingSystem", ""
                    ),
                    "Product Family": product.get(
                        "productFamily", ""
                    ),
                    "Description": dimension.get(
                        "description", ""
                    ),
                    "Unit": dimension.get("unit", ""),
                    "Price (USD)": float(price),
                    "Pricing Model": "On-Demand",
                    "Source": "Floci Pricing API",
                })

    return pd.DataFrame(
        rows,
        columns=[
            "Service", "SKU", "Region", "Location",
            "Instance Type", "Operating System",
            "Product Family", "Description", "Unit",
            "Price (USD)", "Pricing Model", "Source"
        ],
    )