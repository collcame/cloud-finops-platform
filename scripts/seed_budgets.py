from services.budget_service import (
    seed_default_budgets,
    list_budgets,
)


def main():

    result = seed_default_budgets()

    print("=== CLOUD FINOPS BUDGET PROVISIONING ===")

    print(f"Budgets created: {result['created_count']}")
    print(f"Budgets skipped: {result['skipped_count']}")

    budgets = list_budgets()

    department_budgets = [
        budget
        for budget in budgets
        if budget["scope"] == "Department"
    ]

    organization_budgets = [
        budget
        for budget in budgets
        if budget["scope"] == "Organization"
    ]

    print("\n=== SAVED DEPARTMENTAL BUDGETS ===")

    for budget in sorted(
        department_budgets,
        key=lambda item: item["department"],
    ):

        print(
            f"ID {budget['id']} | "
            f"{budget['department']}: "
            f"${budget['monthly_budget']:,.2f}/month"
        )

    total_allocation = sum(
        budget["monthly_budget"]
        for budget in department_budgets
    )

    print(
        f"\nTotal departmental allocation: "
        f"${total_allocation:,.2f}/month"
    )

    print(
        f"Annual departmental allocation: "
        f"${total_allocation * 12:,.2f}"
    )

    print(
        f"Organization-wide budgets: "
        f"{len(organization_budgets)}"
    )

    print("\nBudget provisioning completed successfully.")


if __name__ == "__main__":
    main()