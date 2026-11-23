
from datetime import date, timedelta

from botocore.exceptions import BotoCoreError, ClientError

from services.floci_client import get_floci_client


def test_cost_explorer_connection():
    client = get_floci_client("ce")

    end_date = date.today()
    start_date = end_date - timedelta(days=30)

    try:
        response = client.get_cost_and_usage(
            TimePeriod={
                "Start": start_date.isoformat(),
                "End": end_date.isoformat(),
            },
            Granularity="DAILY",
            Metrics=["UnblendedCost"],
            GroupBy=[
                {
                    "Type": "DIMENSION",
                    "Key": "SERVICE",
                }
            ],
        )

        results = response.get("ResultsByTime", [])

        print("\nCost Explorer API response:")
        print(f"Periods returned: {len(results)}")

        for period in results[:3]:
            print(period)

        if not results:
            print(
                "No billing records returned. "
                "Synthetic billing data may be required."
            )

    except (ClientError, BotoCoreError) as error:
        print(
            "\nCost Explorer operation unavailable "
            "or failed:"
        )
        print(error)

        raise