
from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT = Path("data/sample_billing.csv")

RNG = np.random.default_rng(42)

DEPARTMENTS = {
    "Development": {
        "services": ["AmazonEC2", "AmazonS3"],
        "budget": 1000,
        "region": "us-east-1",
    },
    "E-commerce": {
        "services": [
            "AmazonEC2", "AmazonRDS",
            "AmazonS3", "AWSELB"
        ],
        "budget": 3000,
        "region": "us-east-1",
    },
    "Analytics": {
        "services": [
            "AmazonEC2", "AmazonS3",
            "AmazonAthena"
        ],
        "budget": 1500,
        "region": "us-west-2",
    },
    "Customer Services": {
        "services": [
            "AWSLambda", "AmazonDynamoDB",
            "AmazonS3"
        ],
        "budget": 800,
        "region": "us-east-1",
    },
    "IT Operations": {
        "services": [
            "AmazonCloudWatch", "AWSBackup"
        ],
        "budget": 700,
        "region": "us-west-2",
    },
}


def generate_billing_data():
    dates = pd.date_range(
        end=pd.Timestamp.today().normalize(),
        periods=180,
        freq="D",
    )

    rows = []

    for department, config in DEPARTMENTS.items():
        services = config["services"]

        for service_index, service in enumerate(services):
            resource_id = (
                f"{department[:3].upper()}-"
                f"{service_index + 1:03d}"
            )

            daily_base = (
                config["budget"]
                / 30
                / len(services)
            )

            for day_index, current_date in enumerate(dates):
                growth = 1 + (day_index / 180) * 0.25

                variation = RNG.normal(1.0, 0.08)

                daily_cost = max(
                    0,
                    daily_base * growth * variation
                )

                rows.append({
                    "Date": current_date.date(),
                    "Service": service,
                    "Region": config["region"],
                    "Department": department,
                    "Project": (
                        department.replace(" ", "")
                    ),
                    "ResourceId": resource_id,
                    "CostUSD": round(daily_cost, 4),
                    "Source": "Simulated Billing Data",
                })

    df = pd.DataFrame(rows)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(OUTPUT, index=False)

    print(f"Generated {len(df)} billing records")
    print(f"Saved to: {OUTPUT}")
    print(
        f"Total simulated expenditure: "
        f"${df['CostUSD'].sum():,.2f}"
    )


if __name__ == "__main__":
    generate_billing_data()