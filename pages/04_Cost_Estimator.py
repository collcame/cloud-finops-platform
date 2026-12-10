"""Infrastructure cost estimation workspace."""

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

from services.ui_theme import (
    COLORS,
    CHART_COLORS,
    page_header,
    style_chart,
)


# ---------------------------------------------------------
# Page header
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Cost Estimator",
    layout="wide",
)

page_header(
    title="Cost estimator",
    description=(
        "Estimate infrastructure expenditure using retrieved "
        "cloud pricing and documented assumptions."
    ),
    section="Infrastructure planning / Cost estimator",
)

initialize_database()

SERVICE_NAMES = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
    "AmazonDynamoDB": "Amazon DynamoDB",
    "AmazonRDS": "Amazon RDS",
}


# ---------------------------------------------------------
# Configuration selection
# ---------------------------------------------------------

configurations = list_configurations()

if not configurations:
    st.warning(
        "No saved infrastructure configurations found."
    )

    st.page_link(
        "pages/03_Infrastructure_Builder.py",
        label="Open infrastructure builder",
        icon=":material/layers:",
    )

    st.stop()

configuration_lookup = {
    configuration["id"]: configuration
    for configuration in configurations
}

with st.container(border=True):

    st.subheader("Estimate configuration")

    selection_col, action_col = st.columns(
        [3, 1],
        vertical_alignment="bottom",
    )

    with selection_col:

        selected_id = st.selectbox(
            "Infrastructure configuration",
            options=list(configuration_lookup),
            format_func=lambda config_id: (
                configuration_lookup[config_id]["name"]
            ),
        )

    with action_col:

        st.page_link(
            "pages/03_Infrastructure_Builder.py",
            label="Manage infrastructure",
            icon=":material/layers:",
        )

    configuration = get_configuration(selected_id)

    if configuration is None:
        st.error(
            "The selected configuration could not be loaded."
        )
        st.stop()

    if configuration["description"]:
        st.caption(configuration["description"])

    if not configuration["resources"]:
        st.warning(
            "This configuration contains no resources."
        )
        st.stop()

    st.caption(
        "USD · On-Demand estimates · "
        "Floci pricing and illustrative assumptions"
    )


# ---------------------------------------------------------
# Generate estimate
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
        "Partial estimate. Totals exclude resources "
        "that could not be priced."
    )

    for warning in estimate["warnings"]:
        st.warning(warning)

if breakdown.empty:
    st.error("No resources could be priced.")
    st.stop()


# ---------------------------------------------------------
# Financial overview
# ---------------------------------------------------------

st.caption(
    "Estimated infrastructure expenditure"
    if estimate["is_complete"]
    else "Partial infrastructure expenditure estimate"
)

monthly, annual, daily, hourly = st.columns(4)

monthly.metric(
    "Monthly cost",
    f"${estimate['monthly_cost']:,.2f}",
)

annual.metric(
    "Annual cost",
    f"${estimate['annual_cost']:,.2f}",
)

daily.metric(
    "Average daily cost",
    f"${estimate['daily_cost']:,.2f}",
)

hourly.metric(
    "Average hourly cost",
    f"${estimate['hourly_cost']:,.4f}",
)

st.caption(
    f"{estimate['resource_count']} resource entries · "
    f"{estimate['total_resource_units']} resource units · "
    f"{len(breakdown)} cost components"
)


# ---------------------------------------------------------
# Service expenditure
# ---------------------------------------------------------

service_costs = (
    breakdown.groupby(
        "Service",
        as_index=False,
    )["Monthly Cost (USD)"]
    .sum()
    .sort_values(
        "Monthly Cost (USD)",
        ascending=False,
    )
)

service_costs["Cloud service"] = (
    service_costs["Service"]
    .map(SERVICE_NAMES)
    .fillna(service_costs["Service"])
)

left, right = st.columns([2, 1])

with left:

    with st.container(border=True):

        st.subheader("Monthly cost by service")

        st.caption(
            "Estimated expenditure across configured "
            "cloud services."
        )

        figure = px.bar(
            service_costs.sort_values(
                "Monthly Cost (USD)"
            ),
            x="Monthly Cost (USD)",
            y="Cloud service",
            orientation="h",
            text_auto=".2f",
            color_discrete_sequence=[
                COLORS["primary"]
            ],
        )

        figure = style_chart(
            figure,
            height=320,
        )

        figure.update_layout(
            showlegend=False,
            xaxis_title=None,
            yaxis_title=None,
        )

        figure.update_xaxes(
            tickprefix="$",
            rangemode="tozero",
        )

        figure.update_traces(
            texttemplate="$%{x:,.2f}",
            textposition="auto",
            hovertemplate=(
                "%{y}<br>"
                "$%{x:,.4f}"
                "<extra></extra>"
            ),
        )

        st.plotly_chart(
            figure,
            width="stretch",
            config={"displayModeBar": False},
        )

with right:

    with st.container(border=True):

        st.subheader("Cost distribution")

        st.caption(
            "Proportional service expenditure."
        )

        if estimate["monthly_cost"] > 0:

            figure = px.pie(
                service_costs,
                names="Cloud service",
                values="Monthly Cost (USD)",
                hole=0.65,
                color_discrete_sequence=CHART_COLORS,
            )

            figure = style_chart(
                figure,
                height=320,
            )

            figure.update_traces(
                textinfo="percent",
                textposition="inside",
                hovertemplate=(
                    "%{label}<br>"
                    "$%{value:,.2f}<br>"
                    "%{percent}"
                    "<extra></extra>"
                ),
            )

            figure.update_layout(
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.05,
                    xanchor="center",
                    x=0.5,
                ),
                margin=dict(
                    l=10,
                    r=10,
                    t=10,
                    b=65,
                ),
                annotations=[
                    dict(
                        text=(
                            f"<b>"
                            f"${estimate['monthly_cost']:,.2f}"
                            f"</b><br>Monthly"
                        ),
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font=dict(
                            size=15,
                            color=COLORS["text"],
                        ),
                    )
                ],
            )

            st.plotly_chart(
                figure,
                width="stretch",
                config={"displayModeBar": False},
            )

        else:
            st.info("No positive costs to display.")


# ---------------------------------------------------------
# Pricing source analysis
# ---------------------------------------------------------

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

with st.container(border=True):

    st.subheader("Pricing source analysis")

    st.caption(
        "Distinguish retrieved emulator pricing "
        "from illustrative reference rates."
    )

    a, b, c = st.columns(3)

    a.metric(
        "Floci-based cost",
        f"${retrieved_cost:,.2f}",
    )

    b.metric(
        "Assumption-based cost",
        f"${assumed_cost:,.2f}",
    )

    c.metric(
        "Floci pricing share",
        f"{retrieved_percentage:.1f}%",
    )

    if estimate["monthly_cost"] > 0:

        figure = px.bar(
            source_costs.assign(
                Estimate="Monthly estimate"
            ),
            x="Monthly Cost (USD)",
            y="Estimate",
            color="Pricing Source",
            orientation="h",
            color_discrete_map={
                "Floci Pricing API (cached)":
                    COLORS["primary"],
                "Illustrative Pricing Assumption":
                    "#94A3B8",
            },
        )

        figure = style_chart(
            figure,
            height=180,
        )

        figure.update_layout(
            barmode="stack",
            xaxis_title=None,
            yaxis_title=None,
            margin=dict(
                l=10,
                r=10,
                t=45,
                b=15,
            ),
        )

        figure.update_xaxes(
            tickprefix="$",
            rangemode="tozero",
        )

        figure.update_yaxes(
            showticklabels=False,
        )

        st.plotly_chart(
            figure,
            width="stretch",
            config={"displayModeBar": False},
        )

    st.caption(
        "Pricing coverage measures the share of estimated "
        "expenditure based on cached Floci pricing records. "
        "It does not measure invoice accuracy."
    )


# ---------------------------------------------------------
# Detailed cost breakdown
# ---------------------------------------------------------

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

export_data = display_breakdown.copy()

export_data.insert(
    0,
    "Configuration",
    estimate["configuration_name"],
)

export_data["Estimate Complete"] = (
    estimate["is_complete"]
)

export_data["Estimate Warnings"] = "; ".join(
    estimate["warnings"]
)

with st.container(border=True):

    st.subheader("Detailed cost breakdown")

    st.caption(
        "Resource-level estimates, unit prices "
        "and pricing source attribution."
    )

    st.dataframe(
        display_breakdown,
        width="stretch",
        hide_index=True,
        column_config={
            "Unit Price (USD)":
                st.column_config.NumberColumn(
                    format="$%.10f"
                ),
            "Monthly Cost (USD)":
                st.column_config.NumberColumn(
                    format="$%.4f"
                ),
            "Hourly Cost (USD)":
                st.column_config.NumberColumn(
                    format="$%.6f"
                ),
            "Daily Cost (USD)":
                st.column_config.NumberColumn(
                    format="$%.4f"
                ),
            "Annual Cost (USD)":
                st.column_config.NumberColumn(
                    format="$%.2f"
                ),
        },
    )

    st.download_button(
        label="Export cost estimate",
        data=export_data.to_csv(
            index=False
        ).encode("utf-8"),
        file_name=f"cost_estimate_{selected_id}.csv",
        mime="text/csv",
        icon=":material/download:",
    )


# ---------------------------------------------------------
# Methodology and limitations
# ---------------------------------------------------------

with st.expander(
    "Pricing assumptions and methodology",
    icon=":material/info:",
):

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

    st.caption(
        f"Hourly equivalent: "
        f"{assumptions['hours_per_month']} hours/month · "
        f"Daily equivalent: "
        f"{assumptions['days_per_month']} days/month · "
        f"Annual equivalent: "
        f"{assumptions['months_per_year']} months/year"
    )

    st.json(assumptions)

st.caption(
    "All estimates are expressed in USD. "
    "These are planning estimates, not actual AWS invoices "
    "or guaranteed current AWS prices."
)
