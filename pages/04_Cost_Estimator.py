
import pandas as pd
import plotly.express as px
import streamlit as st

from services.configuration_service import (
    initialize_database,
    list_configurations,
    get_configuration,
)

from services.estimation_service import (
    estimate_configuration,
    load_pricing_assumptions,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Infrastructure Cost Estimator",
    page_icon="💰",
    layout="wide",
)

initialize_database()


# ---------------------------------------------------------
# Page Header
# ---------------------------------------------------------

st.title("💰 Infrastructure Cost Estimator")

st.markdown(
    """
    Estimate the cost of saved cloud infrastructure
    configurations using retrieved Floci pricing and
    documented pricing assumptions.
    """
)

st.info(
    "All costs are expressed in USD. Estimates are not "
    "actual AWS invoices or guaranteed current AWS prices."
)


# ---------------------------------------------------------
# Configuration Selection
# ---------------------------------------------------------

configurations = list_configurations()

if not configurations:
    st.warning(
        "No saved infrastructure configurations found. "
        "Create one using the Infrastructure Builder."
    )
    st.stop()

configuration_lookup = {
    configuration["id"]: configuration
    for configuration in configurations
}

selected_id = st.selectbox(
    "Select infrastructure configuration",
    options=list(configuration_lookup),
    format_func=lambda config_id: (
        f"{configuration_lookup[config_id]['name']} "
        f"(ID: {config_id})"
    ),
)

configuration = get_configuration(selected_id)

if configuration is None:
    st.error("The selected configuration could not be loaded.")
    st.stop()

if configuration["description"]:
    st.caption(configuration["description"])

if not configuration["resources"]:
    st.warning("This configuration contains no resources.")
    st.stop()


# ---------------------------------------------------------
# Generate Cost Estimate
# ---------------------------------------------------------

try:
    estimate = estimate_configuration(configuration)
    assumptions = load_pricing_assumptions()

except (ValueError, KeyError, OSError) as error:
    st.error(f"Unable to generate estimate: {error}")
    st.stop()

breakdown = estimate["breakdown"]

if not estimate["is_complete"]:
    st.warning(
        "This estimate is incomplete. Totals include only "
        "successfully priced resources."
    )

    for warning in estimate["warnings"]:
        st.warning(warning)

if breakdown.empty:
    st.error("No resources could be priced.")
    st.stop()


# ---------------------------------------------------------
# Infrastructure Summary
# ---------------------------------------------------------

st.subheader("Infrastructure Summary")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Resource Entries",
    estimate["resource_count"],
)

col2.metric(
    "Total Resource Units",
    estimate["total_resource_units"],
)

col3.metric(
    "Cost Components",
    len(breakdown),
)


# ---------------------------------------------------------
# Cost Summary
# ---------------------------------------------------------

st.subheader("Estimated Infrastructure Costs")

if not estimate["is_complete"]:
    st.caption("Partial estimate — unpriced resources excluded.")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Average Hourly Cost",
    f"${estimate['hourly_cost']:,.4f}",
)

col2.metric(
    "Average Daily Cost",
    f"${estimate['daily_cost']:,.2f}",
)

col3.metric(
    "Monthly Cost",
    f"${estimate['monthly_cost']:,.2f}",
)

col4.metric(
    "Annual Cost",
    f"${estimate['annual_cost']:,.2f}",
)

st.caption(
    f"Hourly equivalent uses "
    f"{assumptions['hours_per_month']} hours/month. "
    f"Daily equivalent uses "
    f"{assumptions['days_per_month']} days/month. "
    f"Annual estimates use "
    f"{assumptions['months_per_year']} months/year."
)


# ---------------------------------------------------------
# Cost by Service
# ---------------------------------------------------------

st.divider()
st.subheader("Cost Distribution by Service")

service_costs = (
    breakdown.groupby("Service", as_index=False)[
        "Monthly Cost (USD)"
    ]
    .sum()
    .sort_values(
        "Monthly Cost (USD)",
        ascending=False,
    )
)

col1, col2 = st.columns(2)

with col1:
    figure = px.bar(
        service_costs,
        x="Service",
        y="Monthly Cost (USD)",
        color="Service",
        title="Monthly Cost by Service",
        text_auto=".2f",
    )

    figure.update_layout(showlegend=False)

    st.plotly_chart(
        figure,
        use_container_width=True,
    )

with col2:
    if estimate["monthly_cost"] > 0:
        figure = px.pie(
            service_costs,
            names="Service",
            values="Monthly Cost (USD)",
            hole=0.4,
            title="Infrastructure Cost Distribution",
        )

        st.plotly_chart(
            figure,
            use_container_width=True,
        )
    else:
        st.info("No positive costs to display.")


# ---------------------------------------------------------
# Pricing Source Analysis
# ---------------------------------------------------------

st.divider()
st.subheader("Pricing Source Analysis")

source_costs = (
    breakdown.groupby(
        "Pricing Source",
        as_index=False,
    )["Monthly Cost (USD)"]
    .sum()
)

retrieved_cost = breakdown.loc[
    breakdown["Pricing Source"]
    == "Floci Pricing API (cached)",
    "Monthly Cost (USD)",
].sum()

assumed_cost = breakdown.loc[
    breakdown["Pricing Source"]
    == "Illustrative Pricing Assumption",
    "Monthly Cost (USD)",
].sum()

retrieved_percentage = (
    retrieved_cost / estimate["monthly_cost"] * 100
    if estimate["monthly_cost"] > 0
    else 0
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Floci-Based Cost",
    f"${retrieved_cost:,.2f}",
)

col2.metric(
    "Assumption-Based Cost",
    f"${assumed_cost:,.2f}",
)

col3.metric(
    "Floci-Based Cost Share",
    f"{retrieved_percentage:.1f}%",
)

if estimate["monthly_cost"] > 0:
    figure = px.pie(
        source_costs,
        names="Pricing Source",
        values="Monthly Cost (USD)",
        hole=0.4,
        title="Estimated Cost by Pricing Source",
    )

    st.plotly_chart(
        figure,
        use_container_width=True,
    )


# ---------------------------------------------------------
# Detailed Cost Breakdown
# ---------------------------------------------------------

st.divider()
st.subheader("Detailed Cost Breakdown")

display_breakdown = breakdown.copy()

display_breakdown["Hourly Cost (USD)"] = (
    display_breakdown["Monthly Cost (USD)"]
    / assumptions["hours_per_month"]
)

display_breakdown["Daily Cost (USD)"] = (
    display_breakdown["Monthly Cost (USD)"]
    / assumptions["days_per_month"]
)

display_breakdown["Annual Cost (USD)"] = (
    display_breakdown["Monthly Cost (USD)"]
    * assumptions["months_per_year"]
)

st.dataframe(
    display_breakdown,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Unit Price (USD)": st.column_config.NumberColumn(
            format="$%.10f"
        ),
        "Monthly Cost (USD)": st.column_config.NumberColumn(
            format="$%.4f"
        ),
        "Hourly Cost (USD)": st.column_config.NumberColumn(
            format="$%.6f"
        ),
        "Daily Cost (USD)": st.column_config.NumberColumn(
            format="$%.4f"
        ),
        "Annual Cost (USD)": st.column_config.NumberColumn(
            format="$%.2f"
        ),
    },
)


# ---------------------------------------------------------
# CSV Export
# ---------------------------------------------------------

export_data = display_breakdown.copy()

export_data.insert(
    0,
    "Configuration",
    estimate["configuration_name"],
)

export_data["Estimate Complete"] = estimate["is_complete"]

export_data["Estimate Warnings"] = "; ".join(
    estimate["warnings"]
)

st.download_button(
    label="Download Cost Estimate (CSV)",
    data=export_data.to_csv(index=False).encode("utf-8"),
    file_name=f"cost_estimate_{selected_id}.csv",
    mime="text/csv",
)


# ---------------------------------------------------------
# Pricing Assumptions and Limitations
# ---------------------------------------------------------

st.divider()

with st.expander("Pricing Assumptions and Limitations"):

    st.markdown(
        """
        - Retrieved Floci prices are prioritized whenever
          matching pricing records are available.
        - Missing rates use documented illustrative
          pricing assumptions.
        - Reference-region rates may be used when
          regional pricing is unavailable.
        - Free-tier allowances, taxes and additional
          charges are not fully modeled.
        - Reserved Instances, Savings Plans and Spot
          pricing are not included in this estimator.
        - Provisioned DynamoDB configurations require
          additional capacity information.
        - Complete estimates indicate that all configured
          resources were priced, not that every possible
          AWS charge was included.
        """
    )

    st.json(assumptions)