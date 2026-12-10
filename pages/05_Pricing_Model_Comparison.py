"""Cloud purchasing model comparison workspace."""

import pandas as pd
import plotly.express as px
import streamlit as st

from services.estimation_service import load_pricing_data

from services.pricing_model_service import (
    load_pricing_model_assumptions,
    compare_pricing_models,
)

from services.ui_theme import (
    COLORS,
    CHART_COLORS,
    page_header,
    style_chart,
)


st.set_page_config(
    page_title="Cloud FinOps | Pricing Models",
    page_icon=":material/cloud:",
    layout="wide",
)

page_header(
    title="Pricing models",
    description=(
        "Compare cloud purchasing strategies, financial "
        "commitments and potential cost savings."
    ),
    section="Infrastructure planning / Pricing models",
)


# ---------------------------------------------------------
# Load pricing data
# ---------------------------------------------------------

try:
    pricing = load_pricing_data()
    assumptions = load_pricing_model_assumptions()

except (OSError, ValueError, KeyError) as error:
    st.error(f"Unable to load pricing data: {error}")
    st.stop()

if pricing.empty:
    st.warning(
        "No cached pricing data found. Retrieve pricing "
        "using the Pricing Explorer first."
    )

    st.page_link(
        "pages/01_Pricing_Explorer.py",
        label="Open Pricing Explorer",
        icon=":material/sell:",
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
# Infrastructure configuration
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("Comparison configuration")

    st.caption(
        "Configure the infrastructure and workload "
        "requirements for the purchasing comparison."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        region = st.selectbox(
            "AWS region",
            sorted(
                ec2_pricing["Region"].dropna().unique()
            ),
        )

    region_pricing = ec2_pricing[
        ec2_pricing["Region"] == region
    ]

    with col2:
        instance_type = st.selectbox(
            "EC2 instance type",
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
            "Operating system",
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
            "Unable to identify a unique "
            "On-Demand hourly rate."
        )
        st.stop()

    hourly_rate = float(available_rates[0])

    col1, col2, col3 = st.columns([1, 1.5, 1.5])

    with col1:
        quantity = st.number_input(
            "Instance quantity",
            min_value=1,
            max_value=1000,
            value=1,
            step=1,
        )

    with col2:
        monthly_hours = st.slider(
            "Monthly hours per instance",
            min_value=0,
            max_value=730,
            value=730,
            step=1,
        )

    with col3:
        workload = st.selectbox(
            "Workload type",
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
            "This workload tolerates interruptions",
            value=False,
        )

    st.caption(
        f"On-Demand rate: ${hourly_rate:.4f}/hour"
        f" · Monthly usage: "
        f"{monthly_hours / 730 * 100:.1f}%"
        f" · Total instance hours: "
        f"{quantity * monthly_hours:,}"
    )

    st.caption(
        "Usage percentage represents running hours, "
        "not CPU or memory utilization."
    )

    discount_overrides = {}

    with st.expander(
        "Customize pricing discounts",
        icon=":material/tune:",
    ):

        st.caption(
            "Reserved Instance, Savings Plan and Spot "
            "discounts are illustrative assumptions."
        )

        discount_models = [
            (name, model)
            for name, model in
            assumptions["pricing_models"].items()
            if name != "On-Demand"
        ]

        discount_columns = st.columns(2)

        for index, (model_name, model) in enumerate(
            discount_models
        ):
            with discount_columns[index % 2]:

                discount = st.slider(
                    f"{model_name} discount (%)",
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

    st.caption(
        "USD · Cached Floci On-Demand rates · "
        "Illustrative purchasing discounts"
    )


# ---------------------------------------------------------
# Calculate pricing comparison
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

recommended_model = cheapest_eligible["Pricing Model"]

monthly_savings = cheapest_eligible[
    "Monthly Savings (USD)"
]

annual_savings = cheapest_eligible[
    "Annual Savings (USD)"
]


# ---------------------------------------------------------
# Financial overview
# ---------------------------------------------------------

st.caption("Estimated purchasing model expenditure")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "On-Demand monthly cost",
    f"${baseline['Monthly Cost (USD)']:,.2f}",
)

col2.metric(
    "Lowest eligible monthly cost",
    f"${cheapest_eligible['Monthly Cost (USD)']:,.2f}",
)

col3.metric(
    "Potential monthly savings",
    f"${monthly_savings:,.2f}",
)

col4.metric(
    "Potential annual savings",
    f"${annual_savings:,.2f}",
)

with st.container(border=True):

    st.subheader("Lowest-cost eligible model")

    st.markdown(f"**{recommended_model}**")

    st.caption(
        "Eligibility considers interruption tolerance. "
        "Long-term commitment suitability must also "
        "be evaluated."
    )

    if not cheapest_overall["Workload Eligible"]:
        st.warning(
            f"{cheapest_overall['Pricing Model']} has "
            "the lowest estimated cost overall, but "
            "is excluded because this workload does "
            "not tolerate interruptions."
        )


# ---------------------------------------------------------
# Analysis tabs
# ---------------------------------------------------------

(
    comparison_tab,
    commitment_tab,
    details_tab,
    suitability_tab,
) = st.tabs([
    "Cost comparison",
    "Commitment analysis",
    "Detailed pricing",
    "Workload suitability",
])


# ---------------------------------------------------------
# Cost comparison
# ---------------------------------------------------------

with comparison_tab:

    with st.container(border=True):

        st.subheader("Monthly cost comparison")

        st.caption(
            "Estimated monthly expenditure by "
            "purchasing model and workload eligibility."
        )

        chart_data = comparison.copy()

        chart_data["Eligibility"] = (
            chart_data["Workload Eligible"].map({
                True: "Eligible",
                False: "Ineligible",
            })
        )

        chart_data = chart_data.sort_values(
            "Monthly Cost (USD)",
            ascending=False,
        )

        monthly_chart = px.bar(
            chart_data,
            x="Monthly Cost (USD)",
            y="Pricing Model",
            orientation="h",
            color="Eligibility",
            color_discrete_map={
                "Eligible": COLORS["primary"],
                "Ineligible": "#CBD5E1",
            },
            text_auto=".2f",
        )

        style_chart(monthly_chart, height=360)

        monthly_chart.update_layout(
            xaxis_title="Monthly cost (USD)",
            yaxis_title=None,
            legend_title_text="",
        )

        monthly_chart.update_xaxes(
            tickprefix="$",
            rangemode="tozero",
        )

        monthly_chart.update_yaxes(
            categoryorder="array",
            categoryarray=chart_data[
                "Pricing Model"
            ].tolist(),
        )

        monthly_chart.update_traces(
            texttemplate="$%{x:,.2f}",
            textposition="auto",
        )

        st.plotly_chart(
            monthly_chart,
            width="stretch",
            config={"displayModeBar": False},
        )

    col1, col2 = st.columns(2)

    with col1:

        with st.container(border=True):

            st.subheader("Annual expenditure")

            st.caption(
                "Estimated cost over 12 standardized months."
            )

            annual_chart = px.bar(
                comparison,
                x="Annual Cost (USD)",
                y="Pricing Model",
                orientation="h",
                text_auto=".2f",
                color_discrete_sequence=[
                    COLORS["primary"]
                ],
            )

            style_chart(annual_chart, height=330)

            annual_chart.update_layout(
                showlegend=False,
                yaxis_title=None,
                xaxis_title="Annual cost (USD)",
            )

            annual_chart.update_xaxes(
                tickprefix="$",
                rangemode="tozero",
            )

            annual_chart.update_traces(
                texttemplate="$%{x:,.2f}",
                textposition="auto",
            )

            st.plotly_chart(
                annual_chart,
                width="stretch",
                config={"displayModeBar": False},
            )

    with col2:

        with st.container(border=True):

            st.subheader("Relative savings")

            st.caption(
                "Percentage savings compared with "
                "On-Demand expenditure."
            )

            if monthly_hours == 0:
                st.info(
                    "Percentage savings are undefined "
                    "when the On-Demand baseline is zero."
                )

            else:

                savings_data = comparison.copy()

                savings_data["Savings status"] = (
                    savings_data["Savings (%)"].apply(
                        lambda value: (
                            "Higher cost"
                            if value < 0
                            else "Savings"
                        )
                    )
                )

                savings_chart = px.bar(
                    savings_data,
                    x="Savings (%)",
                    y="Pricing Model",
                    orientation="h",
                    color="Savings status",
                    color_discrete_map={
                        "Savings": COLORS["success"],
                        "Higher cost": COLORS["danger"],
                    },
                    text_auto=".1f",
                )

                style_chart(
                    savings_chart,
                    height=330,
                )

                savings_chart.update_layout(
                    showlegend=False,
                    yaxis_title=None,
                    xaxis_title="Savings (%)",
                )

                savings_chart.update_xaxes(
                    ticksuffix="%",
                )

                savings_chart.update_traces(
                    texttemplate="%{x:.1f}%",
                    textposition="auto",
                )

                savings_chart.add_vline(
                    x=0,
                    line_dash="dash",
                    line_color=COLORS["muted"],
                )

                st.plotly_chart(
                    savings_chart,
                    width="stretch",
                    config={"displayModeBar": False},
                )


# ---------------------------------------------------------
# Commitment and break-even analysis
# ---------------------------------------------------------

with commitment_tab:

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

    with st.container(border=True):

        st.subheader("Break-even utilization")

        st.caption(
            "Required monthly usage for a commitment "
            "to match On-Demand expenditure."
        )

        break_even_chart = px.bar(
            commitment_models,
            x="Pricing Model",
            y="Break-Even Utilization (%)",
            text_auto=".1f",
            color_discrete_sequence=[
                COLORS["primary"]
            ],
        )

        style_chart(
            break_even_chart,
            height=360,
        )

        break_even_chart.update_layout(
            showlegend=False,
            xaxis_title=None,
            yaxis_title="Required usage (%)",
        )

        break_even_chart.update_yaxes(
            range=[0, 105],
            ticksuffix="%",
        )

        break_even_chart.update_traces(
            texttemplate="%{y:.1f}%",
            textposition="auto",
        )

        break_even_chart.add_hline(
            y=monthly_hours / 730 * 100,
            line_dash="dash",
            line_color=COLORS["success"],
            annotation_text="Current monthly usage",
            annotation_position="bottom right",
        )

        st.plotly_chart(
            break_even_chart,
            width="stretch",
            config={"displayModeBar": False},
        )

    with st.container(border=True):

        st.subheader("Financial commitments")

        st.caption(
            "Commitment duration, break-even requirements "
            "and estimated total contractual expenditure."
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
            width="stretch",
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
                "Usage Above Break-Even":
                    st.column_config.CheckboxColumn(
                        "Above break-even"
                    ),
            },
        )

        st.caption(
            "At the break-even threshold, commitment "
            "and On-Demand costs are equal. Usage "
            "above this threshold produces savings."
        )


# ---------------------------------------------------------
# Detailed pricing and export
# ---------------------------------------------------------

with details_tab:

    with st.container(border=True):

        st.subheader("Pricing comparison catalogue")

        st.caption(
            "Complete purchasing model estimates, "
            "discounts, savings and eligibility."
        )

        st.dataframe(
            comparison,
            width="stretch",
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
                "Workload Eligible":
                    st.column_config.CheckboxColumn(
                        "Eligible"
                    ),
            },
        )

        export_data = comparison.copy()

        export_data.insert(0, "Region", region)
        export_data.insert(1, "Instance Type", instance_type)
        export_data.insert(
            2,
            "Operating System",
            operating_system,
        )
        export_data.insert(3, "Workload Type", workload)

        export_data["Baseline Hourly Rate (USD)"] = (
            hourly_rate
        )

        export_data["Baseline Pricing Source"] = (
            "Floci Pricing API (cached)"
        )

        export_data["Discount Assumption Source"] = (
            assumptions["source"]
        )

        st.download_button(
            label="Export pricing comparison",
            data=export_data.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="pricing_model_comparison.csv",
            mime="text/csv",
            icon=":material/download:",
        )


# ---------------------------------------------------------
# Workload suitability
# ---------------------------------------------------------

with suitability_tab:

    with st.container(border=True):

        st.subheader("Purchasing recommendation")

        if monthly_hours == 0:

            st.info(
                "No running hours are required. Avoid "
                "new financial commitments for an "
                "inactive workload."
            )

        elif recommended_model == "On-Demand":

            st.success(
                "On-Demand is the lowest-cost eligible "
                "model under the selected assumptions."
            )

            st.caption(
                "Avoids long-term commitments and "
                "unused capacity costs."
            )

        elif recommended_model == "Spot":

            st.success(
                "Spot provides the lowest estimated "
                "cost for this interruption-tolerant "
                "workload."
            )

            st.warning(
                "Use checkpointing, retries and "
                "fault-tolerant processing to "
                "mitigate interruption risks."
            )

        else:

            st.success(
                f"{recommended_model} provides the "
                "lowest estimated cost among "
                "eligible models."
            )

            st.warning(
                "Before committing, verify that demand "
                "will remain sufficiently consistent "
                "throughout the commitment period."
            )

    with st.container(border=True):

        st.subheader("Purchasing model suitability")

        suitability = pd.DataFrame([
            {
                "Pricing Model": "On-Demand",
                "Suitable Workloads":
                    "Short-term or unpredictable workloads",
                "Main Benefit":
                    "No long-term commitment",
                "Main Risk":
                    "Higher hourly rate",
            },
            {
                "Pricing Model": "Reserved Instances",
                "Suitable Workloads":
                    "Stable and predictable EC2 usage",
                "Main Benefit":
                    "Discounted eligible usage",
                "Main Risk":
                    "Unused financial commitments",
            },
            {
                "Pricing Model": "Savings Plans",
                "Suitable Workloads":
                    "Consistent eligible compute spending",
                "Main Benefit":
                    "Compute pricing flexibility",
                "Main Risk":
                    "Unused spending commitments",
            },
            {
                "Pricing Model": "Spot",
                "Suitable Workloads":
                    "Fault-tolerant batch processing",
                "Main Benefit":
                    "Potentially substantial savings",
                "Main Risk":
                    "Instance interruptions",
            },
        ])

        st.dataframe(
            suitability,
            width="stretch",
            hide_index=True,
        )


# ---------------------------------------------------------
# Assumptions and limitations
# ---------------------------------------------------------

with st.expander(
    "Pricing assumptions and limitations",
    icon=":material/info:",
):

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

st.caption(
    "Estimates are based on emulator pricing and "
    "illustrative assumptions, not verified AWS offers "
    "or actual account charges."
)
