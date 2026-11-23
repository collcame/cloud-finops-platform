
import streamlit as st

from services.pricing_service import (
    get_available_services,
    get_pricing_products,
)


st.set_page_config(
    page_title="Cloud Pricing Explorer",
    page_icon="☁️",
    layout="wide",
)

st.title("☁️ Cloud Service Pricing Explorer")

st.write(
    "Explore cloud service pricing retrieved "
    "from the local Floci AWS emulator."
)


@st.cache_data(ttl=300)
def load_services():
    return get_available_services()


@st.cache_data(ttl=300)
def load_prices(service):
    return get_pricing_products(service)


try:
    services = load_services()

    selected_service = st.selectbox(
        "Select AWS Service",
        services,
    )

    df = load_prices(selected_service)


    from pathlib import Path

    pricing_directory = Path("data/pricing")
    pricing_directory.mkdir(parents=True, exist_ok=True)

    pricing_file = (
        pricing_directory / f"{selected_service}_pricing.csv"
    )

    df.to_csv(pricing_file, index=False)


    if df.empty:
        st.warning(
            "No On-Demand pricing records were returned "
            "for this service."
        )
        st.stop()

    regions = sorted(
        region
        for region in df["Region"].dropna().unique()
        if region
    )

    selected_region = st.selectbox(
        "Select Region",
        ["All Regions"] + regions,
    )

    if selected_region != "All Regions":
        df = df[df["Region"] == selected_region]

    st.divider()

    col1, col2, col3 = st.columns(3)

    col1.metric("Pricing Records", len(df))
    col2.metric(
        "Services",
        df["Service"].nunique(),
    )
    col3.metric(
        "Regions",
        df["Region"].nunique(),
    )

    st.subheader("Pricing Information")

    
    # Display only relevant pricing columns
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
        use_container_width=True,
        hide_index=True,
    )


    st.subheader("Quick Cost Calculator")

    if selected_service == "AmazonEC2":
        instance_types = sorted(
            df["Instance Type"].dropna().unique()
        )

        selected_instance = st.selectbox(
            "Select EC2 Instance",
            instance_types,
        )

        hours = st.number_input(
            "Operating Hours per Month",
            min_value=0,
            max_value=744,
            value=730,
        )

        quantity = st.number_input(
            "Number of Instances",
            min_value=1,
            value=1,
        )

        instance_data = df[
            (df["Instance Type"] == selected_instance)
            & (df["Unit"] == "Hrs")
        ]

        if not instance_data.empty:
            hourly_rate = instance_data.iloc[0]["Price (USD)"]

            monthly_cost = hourly_rate * hours * quantity
            annual_cost = monthly_cost * 12

            col1, col2 = st.columns(2)

            col1.metric(
                "Estimated Monthly Cost",
                f"${monthly_cost:,.2f}",
            )

            col2.metric(
                "Estimated Annual Cost",
                f"${annual_cost:,.2f}",
            )

            st.caption(
                "Compute-only estimate using Floci On-Demand "
                "pricing. Excludes storage, networking, taxes, "
                "and additional AWS charges."
            )

    elif selected_service == "AWSLambda":
        requests = st.number_input(
            "Monthly Invocations",
            min_value=0,
            value=1_000_000,
            step=100_000,
        )

        request_prices = df[df["Unit"] == "Requests"]

        if not request_prices.empty:
            rate = request_prices.iloc[0]["Price (USD)"]

            st.metric(
                "Estimated Monthly Request Cost",
                f"${requests * rate:,.2f}",
            )

            st.caption(
                "Request charges only. Excludes Lambda "
                "duration, provisioned concurrency, and "
                "other applicable charges."
            )

    elif selected_service == "AmazonS3":
        storage_gb = st.number_input(
            "Storage (GB)",
            min_value=0.0,
            value=500.0,
            step=50.0,
        )

        storage_prices = df[
            df["Unit"].isin(["GB-Mo", "GB-Month"])
        ]

        if not storage_prices.empty:
            rate = storage_prices.iloc[0]["Price (USD)"]

            st.metric(
                "Estimated Monthly Storage Cost",
                f"${storage_gb * rate:,.2f}",
            )

            st.caption(
                "Storage-only estimate. Excludes requests, "
                "retrieval, data transfer, and other charges."
            )
        else:
            st.info(
                "No compatible GB-month storage rate "
                "was returned for this service."
            )


    st.subheader("Price Comparison")

    chart_df = df[
        (df["Unit"] == "Hrs")
        & (df["Instance Type"] != "")
    ].copy()

    if not chart_df.empty:
        chart_df = chart_df.sort_values(
            "Price (USD)",
            ascending=False,
        )

        st.bar_chart(
            chart_df,
            x="Instance Type",
            y="Price (USD)",
        )
    else:
        st.info(
            "Hourly instance pricing is not available "
            "for the selected service."
        )

    st.download_button(
        "Download Pricing Data (CSV)",
        data=df.to_csv(index=False),
        file_name=f"{selected_service}_pricing.csv",
        mime="text/csv",
    )

    st.caption(
        "Source: Floci Pricing API. Prices are emulator "
        "records and do not represent actual expenditure."
    )

except Exception as error:
    st.error(
        "Unable to retrieve pricing information from Floci."
    )
    st.exception(error)