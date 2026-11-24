
import pandas as pd
import plotly.express as px
import streamlit as st

from services.estimation_service import (
    load_pricing_data,
)

from services.pricing_model_service import (
    load_pricing_model_assumptions,
    compare_pricing_models,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Pricing Model Comparison",
    page_icon="💰",
    layout="wide",
)

st.title("💰 Cloud Pricing Model Comparison")

st.markdown(
    """
    Compare EC2 purchasing models and evaluate potential
    cost savings, financial commitments, utilization
    requirements, and workload suitability.
    """
)

st.info(
    "On-Demand rates are retrieved from cached Floci pricing "
    "data. Reserved Instance, Savings Plan, and Spot discounts "
    "are illustrative assumptions, not verified AWS offers."
)


# ---------------------------------------------------------
# Load Pricing Data
# ---------------------------------------------------------

try:
    pricing = load_pricing_data()
    assumptions = load_pricing_model_assumptions()

except (OSError, ValueError, KeyError) as error:
    st.error(f"Unable to load pricing data: {error}")
    st.stop()


if pricing.empty:
    st.warning(
        "No cached pricing data found. "
        "Retrieve pricing using the Pricing Explorer first."
    )
    st.stop()


ec2_pricing = pricing[
    (pricing["Service"] == "AmazonEC2")
    & (pricing["Unit"] == "Hrs")
    & (pricing["Pricing Model"] == "On-Demand")
    & (pricing["Source"] == "Floci Pricing API")
].copy()


if ec2_pricing.empty:
    st.warning("No EC2 On-Demand pricing is available.")
    st.stop()


# ---------------------------------------------------------
# Infrastructure Selection
# ---------------------------------------------------------

st.header("1. Infrastructure Configuration")

col1, col2, col3 = st.columns(3)

with col1:
    region = st.selectbox(
        "Region",
        sorted(ec2_pricing["Region"].dropna().unique()),
    )

region_pricing = ec2_pricing[
    ec2_pricing["Region"] == region
]

with col2:
    instance_type = st.selectbox(
        "EC2 Instance Type",
        sorted(
            region_pricing["Instance Type"]
            .dropna()
            .unique()
        ),
    )

instance_pricing = region_pricing[
    region_pricing["Instance Type"] == instance_type
]

with col3:
    operating_system = st.selectbox(
        "Operating System",
        sorted(
            instance_pricing["Operating System"]
            .dropna()
            .unique()
        ),
    )


selected_pricing = instance_pricing[
    instance_pricing["Operating System"]
    == operating_system
]

available_rates = (
    selected_pricing["Price (USD)"]
    .dropna()
    .unique()
)

if len(available_rates) != 1:
    st.error(
        "Unable to identify a unique On-Demand hourly rate."
    )
    st.stop()


hourly_rate = float(available_rates[0])

col1, col2, col3 = st.columns(3)

with col1:
    quantity = st.number_input(
        "Number of Instances",
        min_value=1,
        max_value=1000,
        value=1,
        step=1,
    )

with col2:
    monthly_hours = st.slider(
        "Monthly Usage Hours per Instance",
        min_value=0,
        max_value=730,
        value=730,
        step=1,
    )

with col3:
    workload = st.selectbox(
        "Workload Type",
        [
            "Production / Non-interruptible",
            "Development / Testing",
            "Batch Processing / Interruptible",
        ],
    )


spot_eligible = (
    workload == "Batch Processing / Interruptible"
)

if workload == "Development / Testing":
    spot_eligible = st.checkbox(
        "This development workload tolerates interruptions",
        value=False,
    )


col1, col2, col3 = st.columns(3)

col1.metric(
    "On-Demand Hourly Rate",
    f"${hourly_rate:.4f}",
)

col2.metric(
    "Monthly Usage Percentage",
    f"{monthly_hours / 730 * 100:.1f}%",
)

col3.metric(
    "Total Monthly Instance Hours",
    f"{quantity * monthly_hours:,}",
)

st.caption(
    "Monthly usage percentage represents running hours, "
    "not CPU or memory utilization."
)


# ---------------------------------------------------------
# Pricing Model Assumptions
# ---------------------------------------------------------

st.header("2. Pricing Model Assumptions")

discount_overrides = {}

with st.expander(
    "View or Customize Pricing Discounts"
):
    st.write(
        "Adjust the illustrative discounts to evaluate "
        "alternative purchasing scenarios."
    )

    for model_name, model in (
        assumptions["pricing_models"].items()
    ):

        if model_name == "On-Demand":
            continue

        discount = st.slider(
            f"{model_name} Discount (%)",
            min_value=0,
            max_value=90,
            value=int(
                round(model["discount"] * 100)
            ),
            step=1,
            key=f"discount_{model_name}",
        )

        discount_overrides[model_name] = (
            discount / 100
        )


# ---------------------------------------------------------
# Calculate Pricing Comparison
# ---------------------------------------------------------

try:
    comparison = compare_pricing_models(
        hourly_rate=hourly_rate,
        quantity=int(quantity),
        monthly_hours=monthly_hours,
        discount_overrides=discount_overrides,
    )

except ValueError as error:
    st.error(str(error))
    st.stop()


comparison["Workload Eligible"] = (
    ~comparison["Interruptible"]
    | spot_eligible
)

eligible_models = comparison[
    comparison["Workload Eligible"]
].copy()

baseline = comparison[
    comparison["Pricing Model"] == "On-Demand"
].iloc[0]

cheapest_overall = comparison.loc[
    comparison["Monthly Cost (USD)"].idxmin()
]

cheapest_eligible = eligible_models.loc[
    eligible_models["Monthly Cost (USD)"].idxmin()
]


# ---------------------------------------------------------
# Cost Summary
# ---------------------------------------------------------

st.header("3. Pricing Comparison Summary")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "On-Demand Monthly Cost",
    f"${baseline['Monthly Cost (USD)']:,.2f}",
)

col2.metric(
    "Lowest Eligible Monthly Cost",
    f"${cheapest_eligible['Monthly Cost (USD)']:,.2f}",
)

col3.metric(
    "Potential Monthly Savings",
    f"${cheapest_eligible['Monthly Savings (USD)']:,.2f}",
)

col4.metric(
    "Potential Annual Savings",
    f"${cheapest_eligible['Annual Savings (USD)']:,.2f}",
)

st.write(
    "**Lowest-cost eligible model:** "
    f"{cheapest_eligible['Pricing Model']}"
)

st.caption(
    "Eligibility currently considers interruption tolerance. "
    "Long-term commitment suitability must also be evaluated."
)

if not cheapest_overall["Workload Eligible"]:
    st.warning(
        f"{cheapest_overall['Pricing Model']} has the "
        "lowest estimated cost overall, but is excluded "
        "from the eligible recommendation because the "
        "selected workload does not tolerate interruptions."
    )


# ---------------------------------------------------------
# Cost Visualization
# ---------------------------------------------------------

st.header("4. Cost Comparison Visualization")

monthly_chart = px.bar(
    comparison,
    x="Pricing Model",
    y="Monthly Cost (USD)",
    color="Workload Eligible",
    text_auto=".2f",
    title="Estimated Monthly Cost by Pricing Model",
)

monthly_chart.update_layout(
    xaxis_title="Pricing Model",
    yaxis_title="Monthly Cost (USD)",
)

st.plotly_chart(
    monthly_chart,
    use_container_width=True,
)


col1, col2 = st.columns(2)

with col1:
    annual_chart = px.bar(
        comparison,
        x="Pricing Model",
        y="Annual Cost (USD)",
        color="Pricing Model",
        text_auto=".2f",
        title="Estimated Annual Cost",
    )

    annual_chart.update_layout(
        showlegend=False,
        xaxis_title="Pricing Model",
    )

    st.plotly_chart(
        annual_chart,
        use_container_width=True,
    )

with col2:
    savings_chart = px.bar(
        comparison,
        x="Pricing Model",
        y="Savings (%)",
        color="Pricing Model",
        text_auto=".1f",
        title="Savings Relative to On-Demand",
    )

    savings_chart.update_layout(
        showlegend=False,
        xaxis_title="Pricing Model",
    )

    savings_chart.add_hline(
        y=0,
        line_dash="dash",
    )

    st.plotly_chart(
        savings_chart,
        use_container_width=True,
    )

if monthly_hours == 0:
    st.caption(
        "Percentage savings are undefined when the "
        "On-Demand baseline cost is zero."
    )


# ---------------------------------------------------------
# Break-Even Analysis
# ---------------------------------------------------------

st.header("5. Break-Even Utilization Analysis")

commitment_models = comparison[
    comparison["Commitment (Years)"] > 0
].copy()

commitment_models["Break-Even Utilization (%)"] = (
    commitment_models["Break-Even Hours"]
    / 730
    * 100
)

commitment_models["Usage Above Break-Even"] = (
    monthly_hours
    > commitment_models["Break-Even Hours"]
)

break_even_chart = px.bar(
    commitment_models,
    x="Pricing Model",
    y="Break-Even Utilization (%)",
    color="Pricing Model",
    text_auto=".1f",
    title="Required Monthly Usage for Break-Even",
)

break_even_chart.add_hline(
    y=monthly_hours / 730 * 100,
    line_dash="dash",
    annotation_text="Current Monthly Usage",
)

break_even_chart.update_layout(
    showlegend=False,
    yaxis_range=[0, 105],
)

st.plotly_chart(
    break_even_chart,
    use_container_width=True,
)

st.dataframe(
    commitment_models[
        [
            "Pricing Model",
            "Commitment (Years)",
            "Break-Even Hours",
            "Break-Even Utilization (%)",
            "Total Commitment Cost (USD)",
            "Usage Above Break-Even",
        ]
    ],
    use_container_width=True,
    hide_index=True,
    column_config={
        "Break-Even Hours":
            st.column_config.NumberColumn(
                format="%.1f"
            ),
        "Break-Even Utilization (%)":
            st.column_config.NumberColumn(
                format="%.1f%%"
            ),
        "Total Commitment Cost (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
    },
)

st.caption(
    "At the break-even threshold, the commitment-based "
    "model and On-Demand have equal estimated costs. "
    "Usage above this threshold produces savings."
)


# ---------------------------------------------------------
# Detailed Pricing Comparison
# ---------------------------------------------------------

st.header("6. Detailed Pricing Comparison")

st.dataframe(
    comparison,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Discount (%)":
            st.column_config.NumberColumn(
                format="%.1f%%"
            ),
        "Hourly Rate (USD)":
            st.column_config.NumberColumn(
                format="$%.5f"
            ),
        "Monthly Cost (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
        "Annual Cost (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
        "Monthly Savings (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
        "Annual Savings (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
        "Savings (%)":
            st.column_config.NumberColumn(
                format="%.2f%%"
            ),
        "Total Commitment Cost (USD)":
            st.column_config.NumberColumn(
                format="$%.2f"
            ),
    },
)


# ---------------------------------------------------------
# Workload Recommendations
# ---------------------------------------------------------

st.header("7. Workload Suitability and Recommendations")

if monthly_hours == 0:
    st.info(
        "No running hours are required. Avoid new "
        "financial commitments for an inactive workload."
    )

elif cheapest_eligible["Pricing Model"] == "On-Demand":
    st.success(
        "On-Demand is the lowest-cost eligible model "
        "under the selected assumptions. It avoids "
        "long-term commitments and unused capacity costs."
    )

elif cheapest_eligible["Pricing Model"] == "Spot":
    st.success(
        "Spot provides the lowest estimated cost for "
        "this interruption-tolerant workload."
    )

    st.warning(
        "Use checkpointing, retries, and fault-tolerant "
        "processing to mitigate interruption risks."
    )

else:
    st.success(
        f"{cheapest_eligible['Pricing Model']} provides "
        "the lowest estimated cost among eligible models."
    )

    st.warning(
        "Before committing, verify that expected demand "
        "will remain sufficiently consistent throughout "
        "the entire commitment period."
    )


suitability = pd.DataFrame([
    {
        "Pricing Model": "On-Demand",
        "Suitable Workloads":
            "Short-term or unpredictable workloads",
        "Main Benefit": "No long-term commitment",
        "Main Risk": "Higher hourly rate",
    },
    {
        "Pricing Model": "Reserved Instances",
        "Suitable Workloads":
            "Stable and predictable EC2 usage",
        "Main Benefit": "Discounted eligible usage",
        "Main Risk": "Unused financial commitments",
    },
    {
        "Pricing Model": "Savings Plans",
        "Suitable Workloads":
            "Consistent eligible compute spending",
        "Main Benefit": "Compute pricing flexibility",
        "Main Risk": "Unused spending commitments",
    },
    {
        "Pricing Model": "Spot",
        "Suitable Workloads":
            "Fault-tolerant batch processing",
        "Main Benefit": "Potentially substantial savings",
        "Main Risk": "Instance interruptions",
    },
])

st.dataframe(
    suitability,
    use_container_width=True,
    hide_index=True,
)


# ---------------------------------------------------------
# CSV Export
# ---------------------------------------------------------

st.header("8. Export Pricing Comparison")

export_data = comparison.copy()

export_data.insert(0, "Region", region)
export_data.insert(1, "Instance Type", instance_type)
export_data.insert(2, "Operating System", operating_system)
export_data.insert(3, "Workload Type", workload)

export_data["Baseline Hourly Rate (USD)"] = hourly_rate

export_data["Baseline Pricing Source"] = (
    "Floci Pricing API (cached)"
)

export_data["Discount Assumption Source"] = (
    assumptions["source"]
)

st.download_button(
    label="Download Pricing Comparison (CSV)",
    data=export_data.to_csv(index=False).encode("utf-8"),
    file_name="pricing_model_comparison.csv",
    mime="text/csv",
)


# ---------------------------------------------------------
# Assumptions and Limitations
# ---------------------------------------------------------

with st.expander("Pricing Assumptions and Limitations"):

    st.markdown(
        """
        - All monetary values are expressed in USD.
        - A standardized month contains 730 hours.
        - Annual costs represent 12 standardized months.
        - On-Demand rates originate from cached Floci
          Pricing API results.
        - Other purchasing model discounts are illustrative.
        - Reserved Instances and Savings Plans are modeled
          as full-time commitments for the selected quantity.
        - Commitment costs are represented as equivalent
          monthly payments.
        - Actual Savings Plans involve hourly spending
          commitments rather than fixed instance quantities.
        - Actual AWS discounts depend on region, instance
          family, contract terms, and payment options.
        - Upfront payments and the time value of money
          are not modeled.
        - Spot prices may fluctuate and instances may
          be interrupted.
        - Interruption recovery costs are not included.
        - Storage, networking, taxes, and other service
          charges are excluded.
        """
    )

    st.json(assumptions)