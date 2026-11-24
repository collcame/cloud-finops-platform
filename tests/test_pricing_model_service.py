
import pandas as pd
import pytest

from services.pricing_model_service import (
    load_pricing_model_assumptions,
    compare_pricing_models,
)


@pytest.fixture
def full_usage():
    return compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=730,
    ).set_index("Pricing Model")


@pytest.fixture
def partial_usage():
    return compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=200,
    ).set_index("Pricing Model")


# ---------------------------------------------------------
# Pricing Assumptions Tests
# ---------------------------------------------------------

def test_load_pricing_model_assumptions():
    assumptions = load_pricing_model_assumptions()

    assert assumptions["currency"] == "USD"
    assert assumptions["verified_live_pricing"] is False
    assert len(assumptions["pricing_models"]) == 6


def test_all_pricing_models_present(full_usage):
    expected_models = {
        "On-Demand",
        "Reserved Instance (1 Year)",
        "Reserved Instance (3 Years)",
        "Savings Plan (1 Year)",
        "Savings Plan (3 Years)",
        "Spot",
    }

    assert set(full_usage.index) == expected_models


# ---------------------------------------------------------
# Full Utilization Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "model,monthly_cost,savings",
    [
        ("On-Demand", 70.080, 0),
        ("Reserved Instance (1 Year)", 45.552, 35),
        ("Reserved Instance (3 Years)", 31.536, 55),
        ("Savings Plan (1 Year)", 49.056, 30),
        ("Savings Plan (3 Years)", 35.040, 50),
        ("Spot", 21.024, 70),
    ],
)
def test_full_usage_costs(
    full_usage,
    model,
    monthly_cost,
    savings,
):
    result = full_usage.loc[model]

    assert result["Monthly Cost (USD)"] == pytest.approx(
        monthly_cost
    )

    assert result["Annual Cost (USD)"] == pytest.approx(
        monthly_cost * 12
    )

    assert result["Savings (%)"] == pytest.approx(
        savings
    )


# ---------------------------------------------------------
# Partial Utilization Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "model,monthly_cost,billable_hours,savings",
    [
        ("On-Demand", 19.200, 200, 0),
        ("Reserved Instance (1 Year)", 45.552, 730, -137.25),
        ("Reserved Instance (3 Years)", 31.536, 730, -64.25),
        ("Savings Plan (1 Year)", 49.056, 730, -155.50),
        ("Savings Plan (3 Years)", 35.040, 730, -82.50),
        ("Spot", 5.760, 200, 70),
    ],
)
def test_partial_usage_costs(
    partial_usage,
    model,
    monthly_cost,
    billable_hours,
    savings,
):
    result = partial_usage.loc[model]

    assert result["Monthly Cost (USD)"] == pytest.approx(
        monthly_cost
    )

    assert result["Monthly Billable Hours"] == billable_hours

    assert result["Savings (%)"] == pytest.approx(
        savings
    )


# ---------------------------------------------------------
# Commitment and Break-Even Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "model,break_even_hours,commitment_cost",
    [
        ("Reserved Instance (1 Year)", 474.5, 546.624),
        ("Reserved Instance (3 Years)", 328.5, 1135.296),
        ("Savings Plan (1 Year)", 511.0, 588.672),
        ("Savings Plan (3 Years)", 365.0, 1261.440),
    ],
)
def test_commitment_calculations(
    full_usage,
    model,
    break_even_hours,
    commitment_cost,
):
    result = full_usage.loc[model]

    assert result["Break-Even Hours"] == pytest.approx(
        break_even_hours
    )

    assert result["Total Commitment Cost (USD)"] == (
        pytest.approx(commitment_cost)
    )


def test_break_even_cost_equality():
    results = compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=474.5,
    ).set_index("Pricing Model")

    on_demand = results.loc[
        "On-Demand",
        "Monthly Cost (USD)",
    ]

    reserved = results.loc[
        "Reserved Instance (1 Year)",
        "Monthly Cost (USD)",
    ]

    assert on_demand == pytest.approx(reserved)


def test_non_commitment_models(full_usage):
    for model in ["On-Demand", "Spot"]:
        result = full_usage.loc[model]

        assert result["Commitment (Years)"] == 0
        assert result["Total Commitment Cost (USD)"] == 0
        assert pd.isna(result["Break-Even Hours"])


# ---------------------------------------------------------
# Workload Characteristics Tests
# ---------------------------------------------------------

def test_spot_is_interruptible(full_usage):
    assert bool(
        full_usage.loc["Spot", "Interruptible"]
    ) is True

    non_spot = full_usage.drop(index="Spot")

    assert not non_spot["Interruptible"].any()


# ---------------------------------------------------------
# Discount Override Tests
# ---------------------------------------------------------

def test_custom_discount():
    results = compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=730,
        discount_overrides={
            "Spot": 0.50,
        },
    ).set_index("Pricing Model")

    assert results.loc[
        "Spot",
        "Monthly Cost (USD)",
    ] == pytest.approx(35.04)

    assert results.loc[
        "Spot",
        "Savings (%)",
    ] == pytest.approx(50)


def test_on_demand_discount_cannot_be_overridden():
    results = compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=730,
        discount_overrides={
            "On-Demand": 0.50,
        },
    ).set_index("Pricing Model")

    assert results.loc[
        "On-Demand",
        "Discount (%)",
    ] == 0

    assert results.loc[
        "On-Demand",
        "Monthly Cost (USD)",
    ] == pytest.approx(70.08)


# ---------------------------------------------------------
# Quantity and Zero Usage Tests
# ---------------------------------------------------------

def test_multiple_instances(full_usage):
    results = compare_pricing_models(
        hourly_rate=0.096,
        quantity=5,
        monthly_hours=730,
    ).set_index("Pricing Model")

    for model in full_usage.index:
        expected_cost = (
            full_usage.loc[model, "Monthly Cost (USD)"]
            * 5
        )

        assert results.loc[
            model,
            "Monthly Cost (USD)",
        ] == pytest.approx(expected_cost)


def test_zero_usage():
    results = compare_pricing_models(
        hourly_rate=0.096,
        quantity=1,
        monthly_hours=0,
    ).set_index("Pricing Model")

    assert results.loc[
        "On-Demand",
        "Monthly Cost (USD)",
    ] == 0

    assert results.loc[
        "Spot",
        "Monthly Cost (USD)",
    ] == 0

    assert results.loc[
        "Reserved Instance (1 Year)",
        "Monthly Cost (USD)",
    ] == pytest.approx(45.552)

    assert results["Savings (%)"].isna().all()


# ---------------------------------------------------------
# Input Validation Tests
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "hourly_rate,quantity,monthly_hours",
    [
        (0, 1, 730),
        (-0.096, 1, 730),
        (0.096, 0, 730),
        (0.096, -1, 730),
        (0.096, 1, -10),
        (0.096, 1, 731),
    ],
)
def test_invalid_inputs(
    hourly_rate,
    quantity,
    monthly_hours,
):
    with pytest.raises(ValueError):
        compare_pricing_models(
            hourly_rate=hourly_rate,
            quantity=quantity,
            monthly_hours=monthly_hours,
        )


@pytest.mark.parametrize(
    "discount",
    [-0.10, 1.0, 1.50],
)
def test_invalid_discount(discount):
    with pytest.raises(ValueError):
        compare_pricing_models(
            hourly_rate=0.096,
            quantity=1,
            monthly_hours=730,
            discount_overrides={
                "Spot": discount,
            },
        )