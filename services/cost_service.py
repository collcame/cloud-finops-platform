
from datetime import date, timedelta

import pandas as pd

from services.floci_client import get_floci_client


COST_COLUMNS = [
    "Date",
    "Service",
    "Region",
    "Department",
    "Project",
    "ResourceId",
    "CostUSD",
    "Source",
]


def get_floci_costs(days=30):
    """
    Retrieve daily cloud expenditure from Floci.

    Returns one row per service and date.
    """

    client = get_floci_client("ce")

    end_date = date.today()
    start_date = end_date - timedelta(days=days)

    rows = []
    next_token = None

    while True:
        params = {
            "TimePeriod": {
                "Start": start_date.isoformat(),
                "End": end_date.isoformat(),
            },
            "Granularity": "DAILY",
            "Metrics": ["UnblendedCost"],
            "GroupBy": [
                {
                    "Type": "DIMENSION",
                    "Key": "SERVICE",
                }
            ],
        }

        if next_token:
            params["NextPageToken"] = next_token

        response = client.get_cost_and_usage(**params)

        for period in response.get("ResultsByTime", []):
            period_date = period["TimePeriod"]["Start"][:10]

            for group in period.get("Groups", []):
                service = group["Keys"][0]

                amount = float(
                    group["Metrics"]["UnblendedCost"]["Amount"]
                )

                rows.append({
                    "Date": period_date,
                    "Service": service,
                    "Region": "Not provided",
                    "Department": "Unallocated",
                    "Project": "Unallocated",
                    "ResourceId": "",
                    "CostUSD": amount,
                    "Source": "Floci Cost Explorer API",
                })

        next_token = response.get("NextPageToken")

        if not next_token:
            break

    return pd.DataFrame(rows, columns=COST_COLUMNS)


def load_simulated_costs(
    path="data/sample_billing.csv"
):
    """
    Load fictional organizational billing records.
    """

    df = pd.read_csv(path)

    df["Date"] = pd.to_datetime(df["Date"])
    df["CostUSD"] = pd.to_numeric(df["CostUSD"])

    df["Source"] = "Simulated Billing Data"

    return df