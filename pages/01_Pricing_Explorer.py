"""Cloud service pricing explorer."""

from pathlib import Path

import plotly.express as px
import streamlit as st

from services.pricing_service import (
    get_available_services,
    get_pricing_products,
)

from services.ui_theme import (
    COLORS,
    page_header,
    style_chart,
)


# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Pricing Explorer",
    layout="wide",
)

page_header(
    title="Pricing explorer",
    description=(
        "Explore cloud service rates and estimate "
        "resource expenditure."
    ),
    section="Financial intelligence / Pricing explorer",
)


# ---------------------------------------------------------
# Service configuration
# ---------------------------------------------------------

SERVICE_NAMES = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
}


@st.cache_data(ttl=300, show_spinner=False)
def load_services():
    return get_available_services()


@st.cache_data(ttl=300, show_spinner=False)
def load_prices(service):
    return get_pricing_products(service)


# ---------------------------------------------------------
# Pricing filters
# ---------------------------------------------------------

try:

    services = load_services()

    if not services:
        st.warning("No cloud services were returned by Floci.")
        st.stop()

    with st.container(border=True):

        st.subheader("Pricing configuration")

        service_col, region_col = st.columns(2)

        with service_col:

            selected_service = st.selectbox(
                "Cloud service",
                services,
                format_func=lambda service: SERVICE_NAMES.get(
                    service, service
                ),
            )

        df = load_prices(selected_service)

        pricing_directory = Path("data/pricing")
        pricing_directory.mkdir(parents=True, exist_ok=True)

        pricing_file = (
            pricing_directory
            / f"{selected_service}_pricing.csv"
        )

        df.to_csv(pricing_file, index=False)

        if df.empty:

            st.warning(
                "No On-Demand pricing records were "
                "returned for this service."
            )

            st.stop()

        regions = sorted(
            region
            for region in df["Region"].dropna().unique()
            if region
        )

        with region_col:

            selected_region = st.selectbox(
                "Region",
                ["All Regions"] + regions,
            )

        if selected_region != "All Regions":

            df = df[
                df["Region"] == selected_region
            ].copy()

        st.caption(
            "Source: Floci Pricing API · "
            "On-Demand pricing · USD"
        )

    if df.empty:
        st.warning("No pricing records match the selected filters.")
        st.stop()

    # -----------------------------------------------------
    # Summary metrics
    # -----------------------------------------------------

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Pricing records",
        f"{len(df):,}",
    )

    col2.metric(
        "Available services",
        df["Service"].nunique(),
    )

    col3.metric(
        "Available regions",
        df["Region"].nunique(),
    )

    # -----------------------------------------------------
    # Pricing information
    # -----------------------------------------------------

    with st.container(border=True):

        st.subheader("Pricing catalogue")

        st.caption(
            "Resource-level rates returned by the "
            "AWS-compatible pricing emulator."
        )

        base_columns = [
            "Service",
            "Region",
            "Description",
            "Unit",
            "Price (USD)",
            "Pricing Model",
        ]

        if selected_service == "AmazonEC2":

            display_columns = [
                "Instance Type",
                "Operating System",
            ] + base_columns

        else:

            display_columns = base_columns

        st.dataframe(
            df[display_columns],
            width="stretch",
            hide_index=True,
            column_config={
                "Price (USD)": st.column_config.NumberColumn(
                    "Unit price (USD)",
                    format="%.10f",
                ),
            },
        )

        st.download_button(
            "Export pricing data",
            data=df.to_csv(index=False),
            file_name=f"{selected_service}_pricing.csv",
            mime="text/csv",
            icon=":material/download:",
        )

    # -----------------------------------------------------
    # Cost calculator
    # -----------------------------------------------------

    with st.container(border=True):

        st.subheader("Cost calculator")

        st.caption(
            "Estimate expenditure using the selected "
            "service's available pricing records."
        )

        if selected_service == "AmazonEC2":

            instance_types = sorted(
                instance
                for instance in df["Instance Type"].dropna().unique()
                if instance
            )

            if not instance_types:

                st.warning(
                    "No compatible EC2 instance types "
                    "were returned."
                )

            else:

                col1, col2, col3 = st.columns(3)

                with col1:

                    selected_instance = st.selectbox(
                        "Instance type",
                        instance_types,
                    )

                with col2:

                    hours = st.number_input(
                        "Monthly operating hours",
                        min_value=0,
                        max_value=744,
                        value=730,
                    )

                with col3:

                    quantity = st.number_input(
                        "Instance quantity",
                        min_value=1,
                        value=1,
                    )

                instance_data = df[
                    (df["Instance Type"] == selected_instance)
                    & (df["Unit"] == "Hrs")
                ]

                if not instance_data.empty:

                    hourly_rate = float(
                        instance_data.iloc[0]["Price (USD)"]
                    )

                    monthly_cost = (
                        hourly_rate * hours * quantity
                    )

                    annual_cost = monthly_cost * 12

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Hourly rate per instance",
                        f"${hourly_rate:,.4f}",
                    )

                    col2.metric(
                        "Estimated monthly cost",
                        f"${monthly_cost:,.2f}",
                    )

                    col3.metric(
                        "Estimated annual cost",
                        f"${annual_cost:,.2f}",
                    )

                    st.caption(
                        "Compute-only estimate using Floci "
                        "On-Demand pricing. Excludes storage, "
                        "networking, taxes and additional "
                        "AWS charges."
                    )

                else:

                    st.info(
                        "No compatible hourly rate is "
                        "available for this instance."
                    )

        elif selected_service == "AWSLambda":

            request_prices = df[
                df["Unit"] == "Requests"
            ]

            if not request_prices.empty:

                rate = float(
                    request_prices.iloc[0]["Price (USD)"]
                )

                input_col, rate_col, result_col = st.columns(
                    [1.3, 1, 1]
                )

                with input_col:

                    requests = st.number_input(
                        "Monthly invocations",
                        min_value=0,
                        value=1_000_000,
                        step=100_000,
                    )

                rate_col.metric(
                    "Rate per million requests",
                    f"${rate * 1_000_000:,.2f}",
                )

                result_col.metric(
                    "Monthly request cost",
                    f"${requests * rate:,.2f}",
                )

                st.caption(
                    "Request charges only. Excludes Lambda "
                    "duration, provisioned concurrency "
                    "and other applicable charges."
                )

            else:

                st.info(
                    "No compatible Lambda request rate "
                    "was returned."
                )

        elif selected_service == "AmazonS3":

            storage_prices = df[
                df["Unit"].isin(["GB-Mo", "GB-Month"])
            ]

            if not storage_prices.empty:

                rate = float(
                    storage_prices.iloc[0]["Price (USD)"]
                )

                input_col, rate_col, result_col = st.columns(
                    [1.3, 1, 1]
                )

                with input_col:

                    storage_gb = st.number_input(
                        "Storage capacity (GB)",
                        min_value=0.0,
                        value=500.0,
                        step=50.0,
                    )

                rate_col.metric(
                    "Rate per GB-month",
                    f"${rate:,.4f}",
                )

                result_col.metric(
                    "Monthly storage cost",
                    f"${storage_gb * rate:,.2f}",
                )

                st.caption(
                    "Storage-only estimate using the "
                    "returned unit rate. Excludes requests, "
                    "retrieval, data transfer and other charges."
                )

            else:

                st.info(
                    "No compatible GB-month storage rate "
                    "was returned."
                )

        else:

            st.info(
                "A dedicated calculator is not available "
                "for this service."
            )

    # -----------------------------------------------------
    # EC2 price comparison
    # -----------------------------------------------------

    chart_df = df[
        (df["Unit"] == "Hrs")
        & df["Instance Type"].notna()
        & (df["Instance Type"] != "")
    ].copy()

    if not chart_df.empty:

        with st.container(border=True):

            st.subheader("Instance price comparison")

            st.caption(
                "Compare available On-Demand hourly "
                "compute rates."
            )

            chart_df = chart_df.sort_values(
                "Price (USD)",
                ascending=True,
            )

            fig = px.bar(
                chart_df,
                x="Price (USD)",
                y="Instance Type",
                orientation="h",
                color_discrete_sequence=[
                    COLORS["primary"]
                ],
                hover_data=[
                    "Operating System",
                    "Region",
                ],
            )

            fig.update_traces(
                hovertemplate=(
                    "%{y}<br>"
                    "Hourly rate: $%{x:.4f}"
                    "<extra></extra>"
                ),
            )

            fig.update_layout(
                showlegend=False,
                xaxis_title="Hourly rate (USD)",
                yaxis_title=None,
                bargap=0.4,
            )

            fig.update_xaxes(
                tickprefix="$",
                tickformat=".3f",
            )

            st.plotly_chart(
                style_chart(fig, height=300),
                width="stretch",
                theme=None,
                config={
                    "displayModeBar": False,
                },
            )

    # -----------------------------------------------------
    # Financial transparency
    # -----------------------------------------------------

    with st.expander("Data sources and pricing limitations"):

        st.markdown(
            """
            - Pricing records are retrieved from the Floci
              AWS-compatible Pricing API.
            - All financial values are expressed in USD.
            - Calculators use the first compatible returned
              unit rate, consistent with the original
              implementation.
            - Calculations exclude additional charges unless
              explicitly stated.
            - Annual estimates assume twelve equivalent
              months of usage.
            - Emulator pricing does not represent actual AWS
              expenditure or guaranteed production rates.
            """
        )

except Exception as error:

    st.error(
        "Unable to retrieve pricing information from Floci."
    )

    with st.expander("Diagnostic information"):

        st.exception(error)
