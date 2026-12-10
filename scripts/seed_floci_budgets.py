from services.floci_client import get_floci_client


ACCOUNT_ID = "000000000000"

DEPARTMENT_BUDGETS = {
    "Development": 1000,
    "E-commerce": 3000,
    "Analytics": 1500,
    "Customer Services": 800,
    "IT Operations": 700,
}


def seed_floci_budgets():
    client = get_floci_client("budgets")

    existing_budgets = set()

    paginator = client.get_paginator("describe_budgets")

    for page in paginator.paginate(AccountId=ACCOUNT_ID):
        for budget in page.get("Budgets", []):
            existing_budgets.add(budget["BudgetName"])

    created = 0
    skipped = 0

    for department, amount in DEPARTMENT_BUDGETS.items():
        budget_name = f"FinOps-{department.replace(' ', '-')}"

        if budget_name in existing_budgets:
            print(f"SKIPPED: {budget_name} already exists.")
            skipped += 1
            continue

        client.create_budget(
            AccountId=ACCOUNT_ID,
            Budget={
                "BudgetName": budget_name,
                "BudgetLimit": {
                    "Amount": str(amount),
                    "Unit": "USD",
                },
                "TimeUnit": "MONTHLY",
                "BudgetType": "COST",
                "CostFilters": {
                    "TagKeyValue": [
                        f"user:Department${department}"
                    ]
                },
            },
        )

        print(f"CREATED: {budget_name} - ${amount:,.2f}/month")
        created += 1

    print("\nFloci budget seeding complete.")
    print(f"Budgets created: {created}")
    print(f"Budgets skipped: {skipped}")
    print(
        f"Target departmental allocation: "
        f"${sum(DEPARTMENT_BUDGETS.values()):,.2f}/month"
    )


if __name__ == "__main__":
    seed_floci_budgets()