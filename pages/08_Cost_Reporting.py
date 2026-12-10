
import pandas as pd
import plotly.express as px
import streamlit as st

from services.ui_theme import (
    apply_theme,
    page_header,
    section_header,
    style_chart,
    COLORS,
    CHART_COLORS,
)

from services.reporting_service import (
    load_reporting_data,
    generate_management_report,
    generate_configuration_breakdown,
)

from services.pdf_report_service import (
    generate_pdf_report,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Cost Reporting",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    "Cost reporting",
    "Generate consolidated financial reports, analyze spending "
    "and evaluate infrastructure optimization opportunities.",
    "Financial Intelligence / Cost Reporting",
)


# ---------------------------------------------------------
# Formatting Helpers
# ---------------------------------------------------------

def format_currency(value):

    if value is None or pd.isna(value):
        return "N/A"

    if 0 < abs(value) < 0.01:
        return f"${value:,.12f}"

    return f"${value:,.2f}"


def format_percentage(value):

    if value is None or pd.isna(value):
        return "N/A"

    return f"{value:,.2f}%"


def display_dataframe(dataframe):

    st.dataframe(
        dataframe,
        width="stretch",
        hide_index=True,
    )


def download_csv(dataframe, label, filename, key):

    st.download_button(
        label=label,
        data=dataframe.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
        disabled=dataframe.empty,
        width="stretch",
    )


def display_cost_chart(
    dataframe,
    category,
    value,
    title,
):

    if dataframe.empty:

        st.info("No data available for this chart.")

        return

    chart = px.bar(
        dataframe,
        x=value,
        y=category,
        orientation="h",
        title=title,
        color=value,
        color_continuous_scale=["#DCE6F3", COLORS["primary"]],
    )

    chart.update_layout(
        yaxis={
            "categoryorder": "total ascending"
        },
        coloraxis_showscale=False,
        xaxis_title=value,
        yaxis_title=None,
    )

    st.plotly_chart(
        style_chart(chart),
        width="stretch",
        theme=None,
    )


# ---------------------------------------------------------
# Reporting Settings
# ---------------------------------------------------------

with st.expander("Reporting configuration", expanded=False):

    source_col, comparison_col = st.columns(2)

    with source_col:
        data_source = st.selectbox(
            "Historical billing source",
            [
                "Simulated Billing Data",
                "Floci Cost Explorer API",
            ],
        )

        if data_source == "Floci Cost Explorer API":
            retrieval_days = st.selectbox(
                "Billing retrieval period",
                [30, 60, 90, 180],
                index=1,
            )
        else:
            retrieval_days = 180

    with comparison_col:
        comparison_days = st.selectbox(
            "Historical comparison period",
            [7, 14, 30],
            index=2,
            format_func=lambda days: f"{days} days",
        )

    st.divider()

    section_header("Optimization settings")

    budget_col, risk_col = st.columns(2)

    with budget_col:
        monthly_budget = st.number_input(
            "Monthly optimization budget (USD)",
            min_value=1.0,
            value=5000.0,
            step=100.0,
        )

    with risk_col:
        maximum_risk = st.selectbox(
            "Maximum implementation risk",
            ["Low", "Medium", "High"],
            index=1,
        )

    st.caption(
        "Optimization settings apply to the independent "
        "synthetic infrastructure portfolio."
    )

    refresh_billing = st.button(
        "Refresh billing data",
        icon=":material/refresh:",
    )


# ---------------------------------------------------------
# Load Historical Data
# ---------------------------------------------------------

@st.cache_data(ttl=60, show_spinner=False)
def get_reporting_data(source, days):

    return load_reporting_data(
        data_source=source,
        days=days,
    )


if refresh_billing:

    get_reporting_data.clear()

try:

    with st.spinner("Loading historical billing data..."):

        billing_data = get_reporting_data(
            data_source,
            retrieval_days,
        )

except Exception as error:

    st.error(
        f"Unable to load billing data: {error}"
    )

    st.info(
        "If using Floci, verify that the local "
        "container and Cost Explorer endpoint are running."
    )

    st.stop()


# ---------------------------------------------------------
# Historical Reporting Filters
# ---------------------------------------------------------

def create_category_filter(column, label):

    options = sorted(
        billing_data[column]
        .dropna()
        .unique()
        .tolist()
    )

    return st.multiselect(
        label,
        options=options,
        default=options,
        key=f"report_{column}_{data_source}",
    )


start_date = None
end_date = None

with st.expander("Historical billing filters", expanded=False):

    if not billing_data.empty:

        minimum_date = billing_data["Date"].min().date()
        maximum_date = billing_data["Date"].max().date()

        selected_dates = st.date_input(
            "Reporting date range",
            value=(minimum_date, maximum_date),
            min_value=minimum_date,
            max_value=maximum_date,
            key=f"report_dates_{data_source}_{retrieval_days}",
        )

        if len(selected_dates) != 2:
            st.info("Select both a start date and an end date.")
            st.stop()

        start_date, end_date = selected_dates

    service_col, region_col = st.columns(2)

    with service_col:
        selected_services = create_category_filter(
            "Service",
            "Services",
        )

    with region_col:
        selected_regions = create_category_filter(
            "Region",
            "Regions",
        )

    department_col, project_col = st.columns(2)

    with department_col:
        selected_departments = create_category_filter(
            "Department",
            "Departments",
        )

    with project_col:
        selected_projects = create_category_filter(
            "Project",
            "Projects",
        )

    st.caption(
        "These filters affect historical billing only. "
        "Infrastructure estimates and optimization projections "
        "remain independent."
    )


# ---------------------------------------------------------
# Generate Consolidated Report
# ---------------------------------------------------------

try:

    with st.spinner("Generating management report..."):

        report = generate_management_report(
            data_source=data_source,
            start_date=start_date,
            end_date=end_date,
            services=selected_services,
            regions=selected_regions,
            departments=selected_departments,
            projects=selected_projects,
            comparison_days=comparison_days,
            maximum_implementation_risk=maximum_risk,
            monthly_budget=monthly_budget,
            billing_data=billing_data,
        )

except Exception as error:

    st.error(
        f"Unable to generate management report: {error}"
    )

    st.stop()


metadata = report["metadata"]

historical = report["historical"]

infrastructure = report["infrastructure"]

optimization = report["optimization"]

historical_summary = historical["summary"]

optimization_summary = optimization["summary"]


# ---------------------------------------------------------
# Data Transparency
# ---------------------------------------------------------

st.caption(
    "Historical billing, saved infrastructure estimates, "
    "and optimization projections represent independent "
    "financial scenarios. Their costs must not be added "
    "together."
)

st.caption(
    f"Report generated: {metadata['generated_at']} | "
    f"Currency: {metadata['currency']}"
)


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    historical_tab,
    infrastructure_tab,
    optimization_tab,
    exports_tab,
) = st.tabs([
    "Overview",
    "Historical spending",
    "Infrastructure estimates",
    "Optimization",
    "Exports & methodology",
])


# ---------------------------------------------------------
# Executive Overview
# ---------------------------------------------------------

with overview_tab:

    section_header("Executive overview")

    section_header("Historical billing")

    st.caption(
        "Data source: "
        + (
            ", ".join(
                historical_summary["data_sources"]
            )
            or "No matching billing records"
        )
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Recorded Spending",
        format_currency(
            historical_summary["total_cost"]
        ),
    )

    col2.metric(
        "Average Daily Spending",
        format_currency(
            historical_summary["average_daily_cost"]
        ),
    )

    col3.metric(
        "Projected 30-Day Spending",
        format_currency(
            historical_summary["projected_monthly_cost"]
        ),
    )

    col4.metric(
        "Annualized Run Rate",
        format_currency(
            historical_summary["annualized_cost"]
        ),
    )

    comparison = historical["period_comparison"]

    if comparison is not None:

        col1, col2, col3 = st.columns(3)

        col1.metric(
            f"Current {comparison_days}-Day Cost",
            format_currency(
                comparison["current_cost"]
            ),
        )

        col2.metric(
            f"Previous {comparison_days}-Day Cost",
            format_currency(
                comparison["previous_cost"]
            ),
        )

        col3.metric(
            "Spending Change",
            format_percentage(
                comparison["percentage_change"]
            ),
            delta=format_currency(
                comparison["cost_change"]
            ),
            delta_color="inverse",
        )

        if not comparison["comparison_complete"]:

            st.warning(
                "The historical comparison has incomplete "
                "daily billing coverage."
            )

    st.divider()

    section_header("Infrastructure estimates")

    st.caption(
        infrastructure["data_source"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Saved Configurations",
        infrastructure["configuration_count"],
    )

    col2.metric(
        "Complete Estimates",
        infrastructure["complete_configuration_count"],
    )

    col3.metric(
        "Incomplete Estimates",
        infrastructure["incomplete_configuration_count"],
    )

    if not infrastructure[
        "configuration_summary"
    ].empty:

        display_dataframe(
            infrastructure["configuration_summary"]
        )

    else:

        st.info(
            "No saved infrastructure configurations."
        )

    st.divider()

    section_header("Optimization scenario")

    st.caption(
        optimization["data_source"]
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Monthly Budget",
        format_currency(
            optimization_summary["monthly_budget"]
        ),
    )

    col2.metric(
        "Baseline Monthly Cost",
        format_currency(
            optimization_summary["baseline_monthly_cost"]
        ),
    )

    col3.metric(
        "Optimized Monthly Cost",
        format_currency(
            optimization_summary["optimized_monthly_cost"]
        ),
    )

    col4.metric(
        "Potential Monthly Savings",
        format_currency(
            optimization_summary["monthly_savings"]
        ),
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Modeled Cost Reduction",
        format_percentage(
            optimization_summary["savings_percentage"]
        ),
    )

    col2.metric(
        "Annual Recurring Savings",
        format_currency(
            optimization_summary["annual_savings"]
        ),
    )

    col3.metric(
        "First-Year Net Savings",
        format_currency(
            optimization_summary["first_year_net_savings"]
        ),
    )

    col4.metric(
        "Selected Recommendations",
        optimization_summary["selected_count"],
    )

    if optimization_summary["target_achieved"]:

        st.success(
            f"The modeled optimization achieves the "
            f"{optimization_summary['target_percentage']}% "
            f"cost reduction target."
        )

    else:

        st.warning(
            "The selected implementation risk setting "
            "does not achieve the optimization target."
        )

    if optimization_summary["optimized_within_budget"]:

        st.success(
            "The optimized infrastructure is projected "
            "to remain within the monthly budget."
        )

    else:

        st.warning(
            "The optimized infrastructure remains "
            "above the monthly budget."
        )

    comparison_chart = pd.DataFrame({
        "Scenario": [
            "Baseline",
            "Monthly Budget",
            "Optimized",
        ],
        "Monthly Cost (USD)": [
            optimization_summary["baseline_monthly_cost"],
            optimization_summary["monthly_budget"],
            optimization_summary["optimized_monthly_cost"],
        ],
    })

    figure = px.bar(
        comparison_chart,
        x="Scenario",
        y="Monthly Cost (USD)",
        color="Scenario",
        text_auto=".2f",
        title="Monthly Infrastructure Cost Comparison",
        color_discrete_map={
            "Baseline": COLORS["muted"],
            "Monthly Budget": COLORS["primary"],
            "Optimized": COLORS["success"],
        },
    )

    figure.update_layout(
        showlegend=False,
    )

    st.plotly_chart(
        style_chart(figure),
        width="stretch",
        theme=None,
    )


# ---------------------------------------------------------
# Historical Spending
# ---------------------------------------------------------

with historical_tab:

    section_header("Historical spending analysis")

    st.caption(
        f"Selected source: {data_source}"
    )

    if historical["billing_records"].empty:

        st.warning(
            "No billing records match the selected filters."
        )

    else:

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Billing Records",
            historical_summary["record_count"],
        )

        col2.metric(
            "Reporting Days",
            historical_summary["reporting_days"],
        )

        col3.metric(
            "Cloud Services",
            historical_summary["service_count"],
        )

        col4.metric(
            "Peak Daily Spending",
            format_currency(
                historical_summary["peak_daily_cost"]
            ),
        )

        section_header("Daily spending trend")

        daily_costs = historical["daily_costs"]

        daily_chart = px.line(
            daily_costs,
            x="Date",
            y=[
                "Cost (USD)",
                "7-Day Moving Average (USD)",
            ],
            labels={
                "value": "Daily Cost (USD)",
                "variable": "Metric",
            },
            title="Daily Spending and Moving Average",
        )

        st.plotly_chart(
            style_chart(daily_chart),
            width="stretch",
            theme=None,
        )

        cumulative_chart = px.area(
            daily_costs,
            x="Date",
            y="Cumulative Cost (USD)",
            title="Cumulative Historical Spending",
        )

        st.plotly_chart(
            style_chart(cumulative_chart),
            width="stretch",
            theme=None,
        )

        section_header("Monthly spending trend")

        monthly_costs = historical["monthly_costs"]

        monthly_chart = px.bar(
            monthly_costs,
            x="Month",
            y="Cost (USD)",
            color="Complete Month",
            title="Monthly Spending by Calendar Month",
            color_discrete_map={
                True: COLORS["primary"],
                False: "#94A3B8",
            },
            hover_data=[
                "Observed Days",
                "Calendar Days",
                "Month-over-Month Change (%)",
            ],
        )

        st.plotly_chart(
            style_chart(monthly_chart),
            width="stretch",
            theme=None,
        )

        st.caption(
            "Incomplete months are not directly comparable "
            "with complete calendar months."
        )

        display_dataframe(monthly_costs)

        section_header("Historical period comparison")

        comparison = historical["period_comparison"]

        if comparison is not None:

            period_data = pd.DataFrame([
                {
                    "Period": "Previous",
                    "Start": comparison["previous_start"],
                    "End": comparison["previous_end"],
                    "Cost (USD)": comparison["previous_cost"],
                    "Observed Days": comparison[
                        "previous_observed_days"
                    ],
                },
                {
                    "Period": "Current",
                    "Start": comparison["current_start"],
                    "End": comparison["current_end"],
                    "Cost (USD)": comparison["current_cost"],
                    "Observed Days": comparison[
                        "current_observed_days"
                    ],
                },
            ])

            figure = px.bar(
                period_data,
                x="Period",
                y="Cost (USD)",
                color="Period",
                title="Historical Spending Comparison",
            )

            figure.update_layout(
                showlegend=False
            )

            st.plotly_chart(
                style_chart(figure),
                width="stretch",
                theme=None,
            )

            display_dataframe(period_data)

            st.caption(
                "Comparison periods may include dates "
                "outside the selected reporting window."
            )

        section_header("Cost breakdown")

        breakdown_options = {
            "Service": "service_breakdown",
            "Region": "region_breakdown",
            "Department": "department_breakdown",
            "Project": "project_breakdown",
            "ResourceId": "resource_breakdown",
            "Source": "source_breakdown",
        }

        breakdown_category = st.selectbox(
            "Group historical spending by",
            list(breakdown_options.keys()),
            key="historical_report_group",
        )

        breakdown = historical[
            breakdown_options[breakdown_category]
        ]

        display_cost_chart(
            breakdown,
            breakdown_category,
            "Cost (USD)",
            f"Historical Spending by {breakdown_category}",
        )

        display_dataframe(breakdown)

        section_header("Detailed billing records")

        display_dataframe(
            historical["billing_records"]
        )


# ---------------------------------------------------------
# Infrastructure Estimates
# ---------------------------------------------------------

with infrastructure_tab:

    section_header("Infrastructure cost estimates")

    st.caption(
        infrastructure["data_source"]
    )

    if infrastructure["configuration_count"] == 0:

        st.info(
            "Create an infrastructure configuration "
            "using the Infrastructure Builder module."
        )

    else:

        configuration_summary = infrastructure[
            "configuration_summary"
        ]

        display_dataframe(configuration_summary)

        figure = px.bar(
            configuration_summary,
            x="Configuration",
            y="Monthly Cost (USD)",
            color="Estimate Complete",
            title="Estimated Monthly Configuration Costs",
            hover_data=[
                "Resource Units",
                "Annual Cost (USD)",
                "Warning Count",
            ],
        )

        st.plotly_chart(
            style_chart(figure),
            width="stretch",
            theme=None,
        )

        configurations = {
            details["configuration_id"]: details
            for details in infrastructure[
                "configuration_details"
            ]
        }

        configuration_id = st.selectbox(
            "Select infrastructure configuration",
            options=list(configurations.keys()),
            format_func=lambda identifier: (
                configurations[identifier][
                    "configuration_name"
                ]
            ),
            key="report_configuration_id",
        )

        details = configurations[configuration_id]

        estimate = details["estimate"]

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Hourly Estimate",
            format_currency(
                estimate["hourly_cost"]
            ),
        )

        col2.metric(
            "Daily Estimate",
            format_currency(
                estimate["daily_cost"]
            ),
        )

        col3.metric(
            "Monthly Estimate",
            format_currency(
                estimate["monthly_cost"]
            ),
        )

        col4.metric(
            "Annual Estimate",
            format_currency(
                estimate["annual_cost"]
            ),
        )

        if not details["is_complete"]:

            st.warning(
                "This configuration has an incomplete "
                "cost estimate."
            )

        group_by = st.selectbox(
            "Group estimated costs by",
            [
                "Service",
                "Region",
                "Resource Type",
                "Cost Component",
                "Pricing Source",
            ],
            key="configuration_report_group",
        )

        breakdown = generate_configuration_breakdown(
            infrastructure,
            configuration_id,
            group_by=group_by,
        )

        display_cost_chart(
            breakdown,
            group_by,
            "Monthly Cost (USD)",
            f"Estimated Monthly Cost by {group_by}",
        )

        display_dataframe(breakdown)

        section_header("Pricing source breakdown")

        pricing_breakdown = (
            generate_configuration_breakdown(
                infrastructure,
                configuration_id,
                group_by="Pricing Source",
            )
        )

        if (
            not pricing_breakdown.empty
            and pricing_breakdown[
                "Monthly Cost (USD)"
            ].sum() > 0
        ):

            figure = px.pie(
                pricing_breakdown,
                names="Pricing Source",
                values="Monthly Cost (USD)",
                hole=0.45,
                title="Estimated Costs by Pricing Source",
            )

            st.plotly_chart(
                style_chart(figure),
                width="stretch",
                theme=None,
            )

        display_dataframe(pricing_breakdown)

        section_header("Detailed cost components")

        display_dataframe(
            estimate["breakdown"]
        )

        if infrastructure["warnings"]:

            section_header("Estimation warnings")

            for warning in infrastructure["warnings"]:

                st.warning(warning)


# ---------------------------------------------------------
# Optimization Analysis
# ---------------------------------------------------------

with optimization_tab:

    section_header("Optimization analysis")

    st.caption(
        optimization["data_source"]
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Baseline Monthly Cost",
        format_currency(
            optimization_summary["baseline_monthly_cost"]
        ),
    )

    col2.metric(
        "Optimized Monthly Cost",
        format_currency(
            optimization_summary["optimized_monthly_cost"]
        ),
    )

    col3.metric(
        "Monthly Savings",
        format_currency(
            optimization_summary["monthly_savings"]
        ),
    )

    col4.metric(
        "Savings Percentage",
        format_percentage(
            optimization_summary["savings_percentage"]
        ),
    )

    section_header("Budget compliance")

    display_dataframe(
        optimization["budget_comparison"]
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Current Budget Variance",
        format_currency(
            optimization_summary["current_budget_variance"]
        ),
    )

    col2.metric(
        "Optimized Budget Variance",
        format_currency(
            optimization_summary["optimized_budget_variance"]
        ),
    )

    section_header("Optimization target")

    target_percentage = optimization_summary[
        "target_percentage"
    ]

    savings_percentage = optimization_summary[
        "savings_percentage"
    ]

    progress = min(
        max(
            savings_percentage / target_percentage,
            0.0,
        ),
        1.0,
    )

    st.progress(
        progress,
        text=(
            f"Modeled reduction: {savings_percentage:.2f}% "
            f"| Target: {target_percentage:.2f}%"
        ),
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Required Monthly Savings",
        format_currency(
            optimization_summary["target_monthly_savings"]
        ),
    )

    col2.metric(
        "Remaining Target Savings",
        format_currency(
            optimization_summary["remaining_target_savings"]
        ),
    )

    col3.metric(
        "First-Year Net Savings",
        format_currency(
            optimization_summary["first_year_net_savings"]
        ),
    )

    section_header("Recommendation status")

    status = optimization[
        "recommendation_status"
    ]

    status_chart = px.bar(
        status,
        x="Status",
        y="Count",
        color="Status",
        text_auto=True,
        title="Optimization Recommendation Outcomes",
    )

    status_chart.update_layout(
        showlegend=False,
    )

    st.plotly_chart(
        style_chart(status_chart),
        width="stretch",
        theme=None,
    )

    display_dataframe(status)

    section_header("Savings by optimization category")

    category_savings = optimization[
        "category_savings"
    ]

    display_cost_chart(
        category_savings,
        "Category",
        "Monthly Savings (USD)",
        "Potential Monthly Savings by Category",
    )

    display_dataframe(category_savings)

    section_header("Selected recommendations")

    selected = optimization[
        "selected_recommendations"
    ]

    if selected.empty:

        st.info(
            "No recommendations meet the selected "
            "eligibility and implementation risk requirements."
        )

    else:

        selected_columns = [
            "Recommendation",
            "Resource ID",
            "Category",
            "Monthly Savings (USD)",
            "Annual Savings (USD)",
            "Priority",
            "Implementation Risk",
        ]

        display_dataframe(
            selected[selected_columns]
        )

        for _, recommendation in selected.iterrows():

            title = (
                f"{recommendation['Recommendation']} | "
                f"{format_currency(recommendation['Monthly Savings (USD)'])}"
                "/month"
            )

            with st.expander(title):

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Monthly Savings",
                    format_currency(
                        recommendation[
                            "Monthly Savings (USD)"
                        ]
                    ),
                )

                col2.metric(
                    "Annual Savings",
                    format_currency(
                        recommendation[
                            "Annual Savings (USD)"
                        ]
                    ),
                )

                col3.metric(
                    "Implementation Risk",
                    recommendation[
                        "Implementation Risk"
                    ],
                )

                st.markdown("**Resource**")

                st.write(
                    recommendation["Resource ID"]
                )

                st.markdown("**Justification**")

                st.write(
                    recommendation["Justification"]
                )

                st.markdown(
                    "**Performance Considerations**"
                )

                st.write(
                    recommendation[
                        "Performance Considerations"
                    ]
                )

                st.markdown("**Pricing Source**")

                st.write(
                    recommendation["Pricing Source"]
                )

                st.markdown("**Evidence Source**")

                st.write(
                    recommendation["Evidence Source"]
                )

    section_header("Service-level optimization")

    display_dataframe(
        optimization["service_summary"]
    )

    section_header("Department-level optimization")

    display_dataframe(
        optimization["department_summary"]
    )

    section_header("Optimization coverage")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Portfolio Resources",
        optimization_summary["resource_count"],
    )

    col2.metric(
        "Analyzed Baseline Cost",
        format_currency(
            optimization_summary["analyzed_baseline_cost"]
        ),
    )

    col3.metric(
        "Unanalyzed Baseline Cost",
        format_currency(
            optimization_summary["unanalyzed_baseline_cost"]
        ),
    )

    with st.expander("Complete Resource Inventory"):

        display_dataframe(
            optimization["resource_inventory"]
        )

    with st.expander("All Optimization Recommendations"):

        display_dataframe(
            optimization["recommendations"]
        )

    st.warning(
        "Optimization savings are modeled estimates. "
        "Validate workload performance, availability, "
        "pricing, and operational requirements before "
        "implementing recommendations."
    )


# ---------------------------------------------------------
# Report Exports
# ---------------------------------------------------------

with exports_tab:

    section_header("Management report exports")

    st.markdown(
        "Download a consolidated PDF management report "
        "or individual CSV datasets for further analysis."
    )

    section_header("PDF management report")

    st.write(
        "The PDF includes the executive summary, historical "
        "spending analysis, infrastructure estimates, "
        "optimization results, selected recommendations, "
        "data sources, and methodology limitations."
    )

    try:

        with st.spinner("Preparing PDF report..."):

            pdf_bytes = generate_pdf_report(report)

        st.download_button(
            label="Download Management Report (PDF)",
            data=pdf_bytes,
            file_name="cloud_finops_management_report.pdf",
            mime="application/pdf",
            type="primary",
            key="download_management_pdf",
        )

        st.caption(
            f"PDF size: {len(pdf_bytes) / 1024:,.2f} KB"
        )

    except Exception as error:

        st.error(
            f"Unable to generate PDF report: {error}"
        )

    st.divider()

    section_header("Historical billing CSV exports")

    historical_exports = [
        (
            "Billing Records",
            "billing_records",
        ),
        (
            "Daily Spending",
            "daily_costs",
        ),
        (
            "Monthly Spending",
            "monthly_costs",
        ),
        (
            "Service Breakdown",
            "service_breakdown",
        ),
        (
            "Region Breakdown",
            "region_breakdown",
        ),
        (
            "Department Breakdown",
            "department_breakdown",
        ),
        (
            "Project Breakdown",
            "project_breakdown",
        ),
        (
            "Resource Breakdown",
            "resource_breakdown",
        ),
        (
            "Source Breakdown",
            "source_breakdown",
        ),
    ]

    export_columns = st.columns(3)

    for index, (label, key) in enumerate(
        historical_exports
    ):

        with export_columns[index % 3]:

            download_csv(
                historical[key],
                f"Download {label}",
                f"historical_{key}.csv",
                f"export_historical_{key}",
            )

    st.divider()

    section_header("Infrastructure CSV exports")

    col1, col2 = st.columns(2)

    with col1:

        download_csv(
            infrastructure["configuration_summary"],
            "Download Configuration Summary",
            "infrastructure_configurations.csv",
            "export_configuration_summary",
        )

    with col2:

        download_csv(
            infrastructure["cost_components"],
            "Download Cost Components",
            "infrastructure_cost_components.csv",
            "export_cost_components",
        )

    st.divider()

    section_header("Optimization CSV exports")

    optimization_exports = [
        (
            "Executive Summary",
            pd.DataFrame([
                optimization_summary
            ]),
            "summary",
        ),
        (
            "Selected Recommendations",
            optimization["selected_recommendations"],
            "selected_recommendations",
        ),
        (
            "All Recommendations",
            optimization["recommendations"],
            "recommendations",
        ),
        (
            "Savings by Category",
            optimization["category_savings"],
            "category_savings",
        ),
        (
            "Budget Comparison",
            optimization["budget_comparison"],
            "budget_comparison",
        ),
        (
            "Service Summary",
            optimization["service_summary"],
            "service_summary",
        ),
        (
            "Department Summary",
            optimization["department_summary"],
            "department_summary",
        ),
        (
            "Resource Inventory",
            optimization["resource_inventory"],
            "resource_inventory",
        ),
        (
            "Recommendation Status",
            optimization["recommendation_status"],
            "recommendation_status",
        ),
    ]

    export_columns = st.columns(3)

    for index, (label, dataframe, key) in enumerate(
        optimization_exports
    ):

        with export_columns[index % 3]:

            download_csv(
                dataframe,
                f"Download {label}",
                f"optimization_{key}.csv",
                f"export_optimization_{key}",
            )

    st.divider()

    section_header("Data sources and methodology")

    provenance = pd.DataFrame([
        {
            "Reporting Component": "Historical Billing",
            "Data Source": (
                ", ".join(
                    metadata["historical_data_sources"]
                )
                or "No matching records"
            ),
        },
        {
            "Reporting Component": "Infrastructure estimates",
            "Data Source": metadata[
                "infrastructure_data_source"
            ],
        },
        {
            "Reporting Component": "Optimization",
            "Data Source": metadata[
                "optimization_data_source"
            ],
        },
    ])

    display_dataframe(provenance)

    with st.expander("Historical Reporting Filters"):

        st.json(
            metadata["historical_filters"]
        )

    with st.expander(
        "Methodology and Report Limitations",
        expanded=True,
    ):

        for index, limitation in enumerate(
            metadata["limitations"],
            start=1,
        ):

            st.markdown(
                f"{index}. {limitation}"
            )

    with st.expander("Complete Report Metadata"):

        st.json(metadata)


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

st.divider()

st.caption(
    "Cloud FinOps · Cost reporting · USD"
)
