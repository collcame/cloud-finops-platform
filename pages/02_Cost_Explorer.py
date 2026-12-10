
import pandas as pd
import plotly.express as px
import streamlit as st

from services.cost_service import (
    get_floci_costs,
    load_simulated_costs,
)


# --------------------------------------------------
# Page Configuration
# --------------------------------------------------

st.set_page_config(
    page_title="Cloud Cost Explorer",
    page_icon="💰",
    layout="wide",
)

st.title("💰 Cloud Cost Explorer")

st.write(
    "Analyze cloud expenditure by service, region, "
    "department, and time period."
)


# --------------------------------------------------
# Cached Data Loading
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_floci_data(days):
    return get_floci_costs(days=days)


@st.cache_data(ttl=300)
def load_sample_data():
    return load_simulated_costs()


# --------------------------------------------------
# Data Source Selection
# --------------------------------------------------

st.sidebar.header("Cost Explorer Filters")

data_source = st.sidebar.radio(
    "Billing Data Source",
    [
        "Simulated Organization",
        "Floci Cost Explorer API",
    ],
)

is_floci = data_source == "Floci Cost Explorer API"

try:
    if is_floci:
        df = load_floci_data(180)

        st.info(
            "Data source: Floci Cost Explorer API. "
            "These are local emulator billing records, "
            "not actual AWS account charges."
        )

    else:
        df = load_sample_data()

        st.info(
            "Data source: Simulated Billing Data. "
            "All expenditure is fictional and "
            "intended for FinOps analysis."
        )

except Exception as error:
    st.error("Unable to load billing data.")
    st.exception(error)
    st.stop()


if df.empty:
    st.warning("No billing records are available.")
    st.stop()


# --------------------------------------------------
# Data Preparation
# --------------------------------------------------

df["Date"] = pd.to_datetime(
    df["Date"],
    utc=True,
).dt.tz_localize(None)

df["CostUSD"] = pd.to_numeric(
    df["CostUSD"],
    errors="coerce",
).fillna(0)

df = df.dropna(subset=["Date"])

df = df.sort_values("Date").reset_index(drop=True)


# --------------------------------------------------
# Sidebar Filters
# --------------------------------------------------

minimum_date = df["Date"].min().date()
maximum_date = df["Date"].max().date()

date_range = st.sidebar.date_input(
    "Date Range",
    value=(minimum_date, maximum_date),
    min_value=minimum_date,
    max_value=maximum_date,
    key=f"date_range_{data_source}",
)

services = sorted(
    df["Service"].dropna().unique().tolist()
)

regions = sorted(
    df["Region"].dropna().unique().tolist()
)

departments = sorted(
    df["Department"].dropna().unique().tolist()
)

selected_services = st.sidebar.multiselect(
    "Services",
    services,
    default=services,
    key=f"services_{data_source}",
)

selected_regions = st.sidebar.multiselect(
    "Regions",
    regions,
    default=regions,
    key=f"regions_{data_source}",
)

selected_departments = st.sidebar.multiselect(
    "Departments",
    departments,
    default=departments,
    key=f"departments_{data_source}",
)

if len(date_range) != 2:
    st.warning(
        "Please select both a start date and an end date."
    )
    st.stop()

start_date, end_date = date_range

if start_date > end_date:
    st.error("Start date cannot be after end date.")
    st.stop()


# --------------------------------------------------
# Apply Filters
# --------------------------------------------------

filtered_df = df[
    (df["Date"].dt.date >= start_date)
    & (df["Date"].dt.date <= end_date)
    & (df["Service"].isin(selected_services))
    & (df["Region"].isin(selected_regions))
    & (df["Department"].isin(selected_departments))
].copy()


if filtered_df.empty:
    st.warning(
        "No billing records match the selected filters."
    )
    st.stop()


# --------------------------------------------------
# Display Formatting Helpers
# --------------------------------------------------

def format_cost(amount):
    """
    Format simulated costs in dollars and preserve
    precision for very small Floci amounts.
    """

    if is_floci and 0 < abs(amount) < 0.01:
        return f"${amount:,.10f}"

    return f"${amount:,.2f}"


def make_cost_chart(
    data,
    x,
    title,
    chart_type="bar",
):
    """
    Create charts using USD for simulated data
    and micro-USD for Floci billing data.
    """

    chart_data = data.copy()

    if is_floci:
        chart_data["DisplayCost"] = (
            chart_data["CostUSD"] * 1_000_000
        )

        cost_label = "Cost (micro-USD)"

    else:
        chart_data["DisplayCost"] = chart_data["CostUSD"]

        cost_label = "Cost (USD)"

    if chart_type == "line":
        fig = px.line(
            chart_data,
            x=x,
            y="DisplayCost",
            title=title,
            labels={
                x: x,
                "DisplayCost": cost_label,
            },
            markers=True,
        )

    else:
        fig = px.bar(
            chart_data,
            x=x,
            y="DisplayCost",
            title=title,
            labels={
                x: x,
                "DisplayCost": cost_label,
            },
        )

    fig.update_layout(
        hovermode="x unified",
        margin=dict(
            l=20,
            r=20,
            t=60,
            b=20,
        ),
    )

    fig.update_yaxes(
        rangemode="tozero",
    )

    return fig


# --------------------------------------------------
# Expenditure Overview
# --------------------------------------------------

st.subheader("Expenditure Overview")

total_cost = filtered_df["CostUSD"].sum()

days_selected = (
    end_date - start_date
).days + 1

daily_average = total_cost / days_selected

service_totals = (
    filtered_df.groupby("Service")["CostUSD"]
    .sum()
    .sort_values(ascending=False)
)

highest_service = service_totals.index[0]

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Expenditure",
    format_cost(total_cost),
)

col2.metric(
    "Average Daily Cost",
    format_cost(daily_average),
)

col3.metric(
    "Services",
    filtered_df["Service"].nunique(),
)

col4.metric(
    "Highest-Cost Service",
    highest_service,
)

if is_floci:
    st.caption(
        "Floci reports extremely small emulator costs. "
        "Values below $0.01 are displayed with additional "
        "decimal precision. Charts use micro-USD "
        "(1 micro-USD = $0.000001)."
    )

else:
    st.caption(
        f"Showing {len(filtered_df):,} simulated billing "
        f"records across {days_selected} calendar days."
    )


# --------------------------------------------------
# Daily Expenditure Trend
# --------------------------------------------------

st.divider()
st.subheader("Daily Expenditure Trend")

daily_costs = (
    filtered_df.groupby(
        "Date",
        as_index=False,
    )["CostUSD"].sum()
)

fig_daily = make_cost_chart(
    daily_costs,
    x="Date",
    title="Daily Cloud Expenditure",
    chart_type="line",
)

st.plotly_chart(
    fig_daily,
    use_container_width=True,
)


# --------------------------------------------------
# Monthly Expenditure Trend
# --------------------------------------------------

st.subheader("Monthly Expenditure Trend")

monthly_costs = filtered_df.copy()

monthly_costs["Month"] = (
    monthly_costs["Date"]
    .dt.to_period("M")
    .astype(str)
)

monthly_summary = (
    monthly_costs.groupby(
        "Month",
        as_index=False,
    )["CostUSD"].sum()
)

fig_monthly = make_cost_chart(
    monthly_summary,
    x="Month",
    title="Monthly Cloud Expenditure",
)

st.plotly_chart(
    fig_monthly,
    use_container_width=True,
)

st.caption(
    "Monthly totals reflect the selected date range. "
    "Partial months are not normalized."
)


# --------------------------------------------------
# Monthly Average Daily Cost
# --------------------------------------------------

st.subheader("Monthly Average Daily Cost")

monthly_daily = daily_costs.copy()

monthly_daily["Month"] = (
    monthly_daily["Date"]
    .dt.to_period("M")
    .astype(str)
)

monthly_average = (
    monthly_daily.groupby(
        "Month",
        as_index=False,
    )["CostUSD"].mean()
)

fig_monthly_average = make_cost_chart(
    monthly_average,
    x="Month",
    title="Average Daily Expenditure by Month",
)

st.plotly_chart(
    fig_monthly_average,
    use_container_width=True,
)

st.caption(
    "Average daily expenditure helps compare months "
    "with different numbers of recorded days. "
    "Only days present in the selected data are included."
)


# --------------------------------------------------
# Cost by Service
# --------------------------------------------------

st.divider()

left, right = st.columns(2)

service_summary = (
    filtered_df.groupby(
        "Service",
        as_index=False,
    )["CostUSD"].sum()
    .sort_values(
        "CostUSD",
        ascending=False,
    )
)

with left:
    st.subheader("Cost by Service")

    fig_services = make_cost_chart(
        service_summary,
        x="Service",
        title="Service Expenditure",
    )

    fig_services.update_layout(
        xaxis_tickangle=-35,
    )

    st.plotly_chart(
        fig_services,
        use_container_width=True,
    )


# --------------------------------------------------
# Cost by Department
# --------------------------------------------------

department_summary = (
    filtered_df.groupby(
        "Department",
        as_index=False,
    )["CostUSD"].sum()
    .sort_values(
        "CostUSD",
        ascending=False,
    )
)

with right:
    st.subheader("Cost by Department")

    if is_floci:
        st.info(
            "Department allocation is unavailable "
            "for these Floci records because the "
            "API query does not return department tags."
        )

        st.dataframe(
            department_summary,
            use_container_width=True,
            hide_index=True,
        )

    else:
        fig_departments = px.pie(
            department_summary,
            names="Department",
            values="CostUSD",
            title="Department Cost Allocation",
            hole=0.25,
        )

        fig_departments.update_traces(
            textposition="inside",
            textinfo="percent",
        )

        st.plotly_chart(
            fig_departments,
            use_container_width=True,
        )


# --------------------------------------------------
# Cost by Region
# --------------------------------------------------

st.divider()
st.subheader("Regional Cost Analysis")

region_summary = (
    filtered_df.groupby(
        "Region",
        as_index=False,
    )["CostUSD"].sum()
    .sort_values(
        "CostUSD",
        ascending=False,
    )
)

region_summary["Cost Share (%)"] = (
    region_summary["CostUSD"] / total_cost * 100
    if total_cost > 0
    else 0.0
)

if is_floci:

    st.info(
        "Regional cost allocation is unavailable for "
        "these Floci records because the current API "
        "query does not return regional attribution."
    )

else:

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Regions",
        filtered_df["Region"].nunique(),
    )

    col2.metric(
        "Highest-Cost Region",
        region_summary.iloc[0]["Region"],
    )

    col3.metric(
        "Highest Regional Expenditure",
        format_cost(
            region_summary.iloc[0]["CostUSD"]
        ),
    )

    fig_regions = make_cost_chart(
        region_summary,
        x="Region",
        title="Cloud Expenditure by Region",
    )

    st.plotly_chart(
        fig_regions,
        width="stretch",
    )

st.dataframe(
    region_summary,
    width="stretch",
    hide_index=True,
    column_config={
        "CostUSD": st.column_config.NumberColumn(
            "Total Cost (USD)",
            format=(
                "$%.10f"
                if is_floci
                else "$%.2f"
            ),
        ),
        "Cost Share (%)": st.column_config.NumberColumn(
            "Cost Share (%)",
            format="%.2f%%",
        ),
    },
)

st.download_button(
    label="Download Regional Cost Breakdown (CSV)",
    data=region_summary.to_csv(index=False),
    file_name=(
        "floci_regional_costs.csv"
        if is_floci
        else "simulated_regional_costs.csv"
    ),
    mime="text/csv",
    key="regional_cost_export",
)

st.caption(
    "Regional expenditure reflects the selected date, "
    "service, region and department filters. "
    "Regional cost shares are calculated relative to "
    "the total filtered expenditure."
)


# --------------------------------------------------
# Period-over-Period Comparison
# --------------------------------------------------

st.divider()
st.subheader("Period-over-Period Comparison")

comparison_days = st.selectbox(
    "Comparison Period",
    [7, 14, 30],
    index=2,
    format_func=lambda days: f"Last {days} days",
)

comparison_end = pd.Timestamp(end_date)

current_start = (
    comparison_end
    - pd.Timedelta(days=comparison_days - 1)
)

previous_end = (
    current_start
    - pd.Timedelta(days=1)
)

previous_start = (
    previous_end
    - pd.Timedelta(days=comparison_days - 1)
)

# Preserve service, region and department filters.
# Do not apply the main date-range restriction,
# because historical comparison requires access
# to the preceding period.

comparison_df = df[
    df["Service"].isin(selected_services)
    & df["Region"].isin(selected_regions)
    & df["Department"].isin(selected_departments)
].copy()

current_period = comparison_df[
    (comparison_df["Date"] >= current_start)
    & (comparison_df["Date"] <= comparison_end)
]

previous_period = comparison_df[
    (comparison_df["Date"] >= previous_start)
    & (comparison_df["Date"] <= previous_end)
]

current_days_available = (
    current_period["Date"].nunique()
)

previous_days_available = (
    previous_period["Date"].nunique()
)

if (
    current_days_available < comparison_days
    or previous_days_available < comparison_days
):
    st.info(
        "Insufficient historical records for a "
        "complete period-over-period comparison. "
        "Choose a shorter period or a later end date."
    )

else:
    current_cost = current_period["CostUSD"].sum()
    previous_cost = previous_period["CostUSD"].sum()

    change = current_cost - previous_cost

    percentage_change = (
        (change / previous_cost) * 100
        if previous_cost > 0
        else None
    )

    a, b, c = st.columns(3)

    a.metric(
        "Current Period",
        format_cost(current_cost),
    )

    b.metric(
        "Previous Period",
        format_cost(previous_cost),
    )

    c.metric(
        "Cost Change",
        format_cost(change),
        delta=(
            f"{percentage_change:+.2f}%"
            if percentage_change is not None
            else None
        ),
        delta_color="inverse",
    )

    st.caption(
        f"Current: {current_start.date()} "
        f"to {comparison_end.date()} | "
        f"Previous: {previous_start.date()} "
        f"to {previous_end.date()}"
    )


# --------------------------------------------------
# Detailed Billing Records
# --------------------------------------------------

st.divider()
st.subheader("Detailed Billing Records")

display_df = filtered_df.copy()

display_df["Date"] = (
    display_df["Date"]
    .dt.strftime("%Y-%m-%d")
)

st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True,
    column_config={
        "CostUSD": st.column_config.NumberColumn(
            "Cost (USD)",
            format=(
                "$%.10f"
                if is_floci
                else "$%.4f"
            ),
        ),
    },
)


# --------------------------------------------------
# CSV Export
# --------------------------------------------------

st.subheader("Export Billing Data")

export_df = filtered_df.copy()

export_df["Date"] = (
    export_df["Date"]
    .dt.strftime("%Y-%m-%d")
)

st.download_button(
    label="Download Filtered Billing Data (CSV)",
    data=export_df.to_csv(index=False),
    file_name=(
        "floci_cost_explorer.csv"
        if is_floci
        else "simulated_cost_explorer.csv"
    ),
    mime="text/csv",
)

st.caption(
    "Cost Explorer is for analytical purposes. "
    "Simulated records are not actual cloud charges. "
    "Floci records reflect local emulator activity."
)