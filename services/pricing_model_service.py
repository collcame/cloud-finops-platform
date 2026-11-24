
import json
from pathlib import Path

import pandas as pd


ASSUMPTIONS_PATH = Path(
    "data/pricing_model_assumptions.json"
)


def load_pricing_model_assumptions():
    """Load illustrative pricing model assumptions."""

    with open(ASSUMPTIONS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def compare_pricing_models(
    hourly_rate,
    quantity=1,
    monthly_hours=730,
    discount_overrides=None,
):
    """
    Compare EC2 purchasing models using an On-Demand
    hourly rate and illustrative discounts.

    Commitment-based models assume a full-time
    commitment for the selected instance quantity.
    """

    if hourly_rate <= 0:
        raise ValueError("Hourly rate must be positive.")

    if quantity <= 0:
        raise ValueError("Quantity must be positive.")

    if not 0 <= monthly_hours <= 730:
        raise ValueError(
            "Monthly usage must be between 0 and 730 hours."
        )

    assumptions = load_pricing_model_assumptions()
    models = assumptions["pricing_models"]

    discount_overrides = discount_overrides or {}

    baseline_monthly_cost = (
        hourly_rate * quantity * monthly_hours
    )

    results = []

    for model_name, model in models.items():

        discount = discount_overrides.get(
            model_name,
            model["discount"],
        )

        if model_name == "On-Demand":
            discount = 0.0

        if not 0 <= discount < 1:
            raise ValueError(
                f"Invalid discount for {model_name}."
            )

        commitment_years = model["commitment_years"]
        interruptible = model["interruptible"]

        effective_hourly_rate = (
            hourly_rate * (1 - discount)
        )

        # Commitment-based models are paid for the
        # entire month, regardless of actual usage.
        if commitment_years > 0:
            billable_hours = 730
        else:
            billable_hours = monthly_hours

        monthly_cost = (
            effective_hourly_rate
            * quantity
            * billable_hours
        )

        annual_cost = monthly_cost * 12

        monthly_savings = (
            baseline_monthly_cost - monthly_cost
        )

        annual_savings = monthly_savings * 12

        if baseline_monthly_cost > 0:
            savings_percentage = (
                monthly_savings
                / baseline_monthly_cost
                * 100
            )
        else:
            savings_percentage = None

        total_commitment_cost = (
            monthly_cost * 12 * commitment_years
        )

        utilization_percentage = (
            monthly_hours / 730 * 100
        )

        if commitment_years > 0:
            break_even_hours = 730 * (1 - discount)
        else:
            break_even_hours = None

        results.append({
            "Pricing Model": model_name,
            "Discount (%)": discount * 100,
            "Hourly Rate (USD)": effective_hourly_rate,
            "Instance Quantity": quantity,
            "Monthly Usage Hours": monthly_hours,
            "Monthly Billable Hours": billable_hours,
            "Utilization (%)": utilization_percentage,
            "Monthly Cost (USD)": monthly_cost,
            "Annual Cost (USD)": annual_cost,
            "Monthly Savings (USD)": monthly_savings,
            "Annual Savings (USD)": annual_savings,
            "Savings (%)": savings_percentage,
            "Commitment (Years)": commitment_years,
            "Total Commitment Cost (USD)": total_commitment_cost,
            "Break-Even Hours": break_even_hours,
            "Interruptible": interruptible,
            "Pricing Source": (
                "On-Demand baseline"
                if model_name == "On-Demand"
                else "Illustrative Discount Assumption"
            ),
        })

    return pd.DataFrame(results)