"""Cloud expenditure analysis and financial intelligence."""

import pandas as pd
import plotly.express as px
import streamlit as st

from services.cost_service import (
    get_floci_costs,
    load_simulated_costs,
)

from services.ui_theme import (
    COLORS,
    CHART_COLORS,
    page_header,
    section_header,
    style_chart,
)


# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Cost Explorer",
    page_icon=":material/monitoring:",
    layout="wide",
)

page_header(
    "Cost explorer",
    "Analyze cloud expenditure, spending trends and financial allocation.",
    section="Financial intelligence / Cost explorer",
)


# ---------------------------------------------------------
# Cached data loading
# ---------------------------------------------------------

@st.cache_data(ttl=300)
def load_floci_data(days):
    return get_floci_costs(days=days)


@st.cache_data(ttl=300)
def load_sample_data():
    return load_simulated_costs()


# ---------------------------------------------------------
# Billing configuration
# ---------------------------------------------------------

with st.container(border=True):

    section_header("Billing configuration")

    source_col, date_col = st.columns([1, 1])

    with source_col:

        data_source = st.selectbox(
            "Billing data source",
            [
                "Simulated Organization",
                "Floci Cost Explorer API",
            ],
        )

    is_floci = data_source == "Floci Cost Explorer API"

    try:

        if is_floci:
            df = load_floci_data(180)
        else:
            df = load_sample_data()

    except Exception as error:

        st.error("Unable to load billing data.")
        st.exception(error)
        st.stop()

    if df.empty:

        st.warning("No billing records are available.")
        st.stop()

    df = df.copy()

    df["Date"] = pd.to_datetime(
        df["Date"],
        utc=True,
        errors="coerce",
    ).dt.tz_localize(None)

    df["CostUSD"] = pd.to_numeric(
        df["CostUSD"],
        errors="coerce",
    ).fillna(0)

    df = (
        df.dropna(subset=["Date"])
        .sort_values("Date")
        .reset_index(drop=True)
    )

    if df.empty:

        st.warning("No valid billing dates are available.")
        st.stop()

    minimum_date = df["Date"].min().date()
    maximum_date = df["Date"].max().date()

    with date_col:

        date_range = st.date_input(
            "Billing period",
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

    service_col, region_col, department_col = st.columns(3)

    with service_col:

        selected_services = st.multiselect(
            "Services",
            services,
            default=services,
            key=f"services_{data_source}",
        )

    with region_col:

        selected_regions = st.multiselect(
            "Regions",
            regions,
            default=regions,
            key=f"regions_{data_source}",
        )

    with department_col:

        selected_departments = st.multiselect(
            "Departments",
            departments,
            default=departments,
            key=f"departments_{data_source}",
        )

    if is_floci:

        st.caption(
            "Source: Floci Cost Explorer API · Local emulator "
            "billing records · Not actual AWS account charges"
        )

    else:

        st.caption(
            "Source: Simulated billing dataset · USD · "
            "Fictional organizational expenditure"
        )


# ---------------------------------------------------------
# Apply filters
# ---------------------------------------------------------

if len(date_range) != 2:

    st.warning("Select both a start date and an end date.")
    st.stop()

start_date, end_date = date_range

if start_date > end_date:

    st.error("Start date cannot be after end date.")
    st.stop()

filtered_df = df[
    (df["Date"].dt.date >= start_date)
    & (df["Date"].dt.date <= end_date)
    & (df["Service"].isin(selected_services))
    & (df["Region"].isin(selected_regions))
    & (df["Department"].isin(selected_departments))
].copy()

if filtered_df.empty:

    st.warning("No billing records match the selected filters.")
    st.stop()


# ---------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------

SERVICE_NAMES = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
    "AmazonRDS": "Amazon RDS",
    "AmazonDynamoDB": "DynamoDB",
    "AmazonCloudWatch": "CloudWatch",
    "AmazonAthena": "Athena",
    "AWSBackup": "AWS Backup",
    "AWSELB": "Elastic Load Balancing",
    "AmazonELB": "Elastic Load Balancing",
}


def service_name(value):

    return SERVICE_NAMES.get(value, value)


def format_cost(amount):

    if is_floci and 0 < abs(amount) < 0.01:

        return f"${amount:,.10f}"

    return f"${amount:,.2f}"


def make_cost_chart(
    data,
    x,
    chart_type="bar",
    height=320,
    horizontal=False,
):

    chart_data = data.copy()

    if x == "Service":

        chart_data[x] = chart_data[x].map(service_name)

    if is_floci:

        chart_data["DisplayCost"] = (
            chart_data["CostUSD"] * 1_000_000
        )

        cost_label = "Cost (micro-USD)"

    else:

        chart_data["DisplayCost"] = chart_data["CostUSD"]

        cost_label = "Cost (USD)"

    labels = {
        x: x,
        "DisplayCost": cost_label,
    }

    if chart_type == "line":

        fig = px.area(
            chart_data,
            x=x,
            y="DisplayCost",
            labels=labels,
        )

        fig.update_traces(
            line=dict(
                color=COLORS["primary"],
                width=2.5,
            ),
            fillcolor="rgba(71,116,182,0.10)",
        )

    elif horizontal:

        fig = px.bar(
            chart_data,
            x="DisplayCost",
            y=x,
            orientation="h",
            labels=labels,
        )

        fig.update_traces(
            marker_color=COLORS["primary"],
            marker_line_width=0,
        )

        fig.update_yaxes(
            autorange="reversed",
        )

    else:

        fig = px.bar(
            chart_data,
            x=x,
            y="DisplayCost",
            labels=labels,
        )

        fig.update_traces(
            marker_color=COLORS["primary"],
            marker_line_width=0,
        )

    fig = style_chart(fig, height=height)

    fig.update_layout(
        margin=dict(l=15, r=15, t=15, b=15),
        hovermode="closest" if horizontal else "x unified",
        showlegend=False,
    )

    if horizontal:

        fig.update_xaxes(
            rangemode="tozero",
            tickprefix="" if is_floci else "$",
            title=None,
        )

        fig.update_yaxes(
            title=None,
            showgrid=False,
        )

    else:

        fig.update_yaxes(
            rangemode="tozero",
            tickprefix="" if is_floci else "$",
            title=None,
        )

        fig.update_xaxes(
            title=None,
            showgrid=False,
        )

    return fig


# ---------------------------------------------------------
# Financial overview
# ---------------------------------------------------------

total_cost = filtered_df["CostUSD"].sum()

days_selected = (end_date - start_date).days + 1

daily_average = total_cost / days_selected

service_totals = (
    filtered_df.groupby("Service")["CostUSD"]
    .sum()
    .sort_values(ascending=False)
)

highest_service = service_totals.index[0]

highest_service_share = (
    service_totals.iloc[0] / total_cost * 100
    if total_cost > 0
    else 0.0
)

st.caption(
    f"{len(filtered_df):,} billing records · "
    f"{days_selected} calendar days · "
    f"{start_date:%b %d, %Y} – {end_date:%b %d, %Y}"
)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total expenditure",
    format_cost(total_cost),
)

col2.metric(
    "Average daily cost",
    format_cost(daily_average),
)

col3.metric(
    "Active services",
    filtered_df["Service"].nunique(),
)

col4.metric(
    "Highest-cost service",
    service_name(highest_service),
    delta=f"{highest_service_share:.1f}% of expenditure",
    delta_color="off",
)

if is_floci:

    st.caption(
        "Charts use micro-USD (1 micro-USD = $0.000001). "
        "Small emulator costs retain additional decimal precision."
    )


# ---------------------------------------------------------
# Prepare analytical summaries
# ---------------------------------------------------------

daily_costs = (
    filtered_df.groupby(
        "Date",
        as_index=False,
    )["CostUSD"].sum()
)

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


# ---------------------------------------------------------
# Analytical workspace
# ---------------------------------------------------------

trends_tab, allocation_tab, comparison_tab, records_tab = st.tabs([
    "Spending trends",
    "Cost allocation",
    "Period comparison",
    "Billing records",
])


# ---------------------------------------------------------
# Spending trends
# ---------------------------------------------------------

with trends_tab:

    with st.container(border=True):

        section_header(
            "Daily expenditure",
            "Cloud spending across the selected billing period.",
        )

        st.plotly_chart(
            make_cost_chart(
                daily_costs,
                x="Date",
                chart_type="line",
                height=320,
            ),
            width="stretch",
            theme=None,
        )

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            section_header(
                "Monthly expenditure",
                "Total spending by calendar month.",
            )

            st.plotly_chart(
                make_cost_chart(
                    monthly_summary,
                    x="Month",
                    height=290,
                ),
                width="stretch",
                theme=None,
            )

            st.caption(
                "Partial months are not normalized."
            )

    with right:

        with st.container(border=True):

            section_header(
                "Monthly daily average",
                "Average expenditure per recorded day.",
            )

            st.plotly_chart(
                make_cost_chart(
                    monthly_average,
                    x="Month",
                    height=290,
                ),
                width="stretch",
                theme=None,
            )

            st.caption(
                "Only days present in the data are included."
            )


# ---------------------------------------------------------
# Cost allocation
# ---------------------------------------------------------

with allocation_tab:

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            section_header(
                "Expenditure by service",
                "Cloud services ranked by total cost.",
            )

            st.plotly_chart(
                make_cost_chart(
                    service_summary,
                    x="Service",
                    horizontal=True,
                    height=350,
                ),
                width="stretch",
                theme=None,
            )

    with right:

        with st.container(border=True):

            section_header(
                "Department allocation",
                "Distribution of organizational expenditure.",
            )

            if is_floci:

                st.info(
                    "Department allocation is unavailable "
                    "because the Floci API query does not "
                    "return department tags."
                )

                st.dataframe(
                    department_summary,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "CostUSD": st.column_config.NumberColumn(
                            "Cost (USD)",
                            format="$%.10f",
                        ),
                    },
                )

            elif total_cost > 0:

                fig_departments = px.pie(
                    department_summary,
                    names="Department",
                    values="CostUSD",
                    hole=0.65,
                    color_discrete_sequence=CHART_COLORS,
                )

                fig_departments.update_traces(
                    textposition="inside",
                    textinfo="percent",
                    marker=dict(
                        line=dict(
                            color="#FFFFFF",
                            width=2,
                        ),
                    ),
                )

                fig_departments = style_chart(
                    fig_departments,
                    height=350,
                )

                fig_departments.update_layout(
                    margin=dict(l=15, r=15, t=15, b=15),
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.05,
                        xanchor="center",
                        x=0.5,
                    ),
                    annotations=[
                        dict(
                            text=(
                                f"<b>{format_cost(total_cost)}</b>"
                                "<br>Total cost"
                            ),
                            x=0.5,
                            y=0.5,
                            showarrow=False,
                            font=dict(
                                size=14,
                                color=COLORS["text"],
                            ),
                        )
                    ],
                )

                st.plotly_chart(
                    fig_departments,
                    width="stretch",
                    theme=None,
                )

            else:

                st.caption(
                    "No positive total expenditure is available "
                    "for the allocation chart."
                )

    with st.container(border=True):

        section_header(
            "Regional expenditure",
            "Geographic distribution of filtered cloud costs.",
        )

        if is_floci:

            st.info(
                "Regional attribution is unavailable "
                "because the current Floci API query "
                "does not return regional allocation."
            )

        else:

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Regions",
                filtered_df["Region"].nunique(),
            )

            col2.metric(
                "Highest-cost region",
                region_summary.iloc[0]["Region"],
            )

            col3.metric(
                "Highest regional expenditure",
                format_cost(
                    region_summary.iloc[0]["CostUSD"]
                ),
            )

            st.plotly_chart(
                make_cost_chart(
                    region_summary,
                    x="Region",
                    horizontal=True,
                    height=230,
                ),
                width="stretch",
                theme=None,
            )

        st.dataframe(
            region_summary,
            width="stretch",
            hide_index=True,
            column_config={
                "CostUSD": st.column_config.NumberColumn(
                    "Total cost (USD)",
                    format=(
                        "$%.10f"
                        if is_floci
                        else "$%.2f"
                    ),
                ),
                "Cost Share (%)": st.column_config.NumberColumn(
                    "Cost share (%)",
                    format="%.2f%%",
                ),
            },
        )

        st.download_button(
            "Export regional breakdown",
            data=region_summary.to_csv(index=False),
            file_name=(
                "floci_regional_costs.csv"
                if is_floci
                else "simulated_regional_costs.csv"
            ),
            mime="text/csv",
            key="regional_cost_export",
            icon=":material/download:",
        )

        st.caption(
            "Regional shares are calculated relative to "
            "the total filtered expenditure."
        )


# ---------------------------------------------------------
# Period-over-period comparison
# ---------------------------------------------------------

with comparison_tab:

    with st.container(border=True):

        section_header(
            "Period-over-period comparison",
            "Compare equivalent billing periods to identify "
            "changes in cloud expenditure.",
        )

        period_col, _ = st.columns([1, 2])

        with period_col:

            comparison_days = st.selectbox(
                "Comparison period",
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

        # Preserve non-date filters while allowing access
        # to records preceding the selected billing period.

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
                change / previous_cost * 100
                if previous_cost > 0
                else None
            )

            a, b, c = st.columns(3)

            a.metric(
                "Current period",
                format_cost(current_cost),
            )

            b.metric(
                "Previous period",
                format_cost(previous_cost),
            )

            c.metric(
                "Cost change",
                format_cost(change),
                delta=(
                    f"{percentage_change:+.2f}%"
                    if percentage_change is not None
                    else None
                ),
                delta_color="inverse",
            )

            comparison_summary = pd.DataFrame({
                "Period": [
                    "Previous period",
                    "Current period",
                ],
                "CostUSD": [
                    previous_cost,
                    current_cost,
                ],
            })

            st.plotly_chart(
                make_cost_chart(
                    comparison_summary,
                    x="Period",
                    height=280,
                ),
                width="stretch",
                theme=None,
            )

            st.caption(
                f"Current: {current_start.date()} "
                f"to {comparison_end.date()} | "
                f"Previous: {previous_start.date()} "
                f"to {previous_end.date()}"
            )


# ---------------------------------------------------------
# Detailed billing records
# ---------------------------------------------------------

with records_tab:

    with st.container(border=True):

        section_header(
            "Billing records",
            f"{len(filtered_df):,} records matching "
            "the current billing filters.",
        )

        display_df = filtered_df.copy()

        display_df["Date"] = (
            display_df["Date"]
            .dt.strftime("%Y-%m-%d")
        )

        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            height=420,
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

        st.download_button(
            "Export filtered billing data",
            data=display_df.to_csv(index=False),
            file_name=(
                "floci_cost_explorer.csv"
                if is_floci
                else "simulated_cost_explorer.csv"
            ),
            mime="text/csv",
            icon=":material/download:",
        )


# ---------------------------------------------------------
# Data methodology
# ---------------------------------------------------------

with st.expander("Data sources and methodology"):

    st.markdown(
        """
        - Simulated billing records represent fictional
          organizational expenditure.
        - Floci billing records reflect local emulator activity,
          not actual AWS account charges.
        - All financial calculations use USD.
        - Floci charts display micro-USD to preserve visibility
          of very small costs.
        - Average daily cost divides total expenditure by the
          number of selected calendar days.
        - Monthly daily averages include only recorded days.
        - Period comparisons preserve service, region and
          department filters while accessing preceding dates.
        - Regional and departmental attribution depends on
          the information available from the billing source.
        """
    )
