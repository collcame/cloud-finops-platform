import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services.ui_theme import (
    apply_theme,
    page_header,
    section_header,
    style_chart,
    COLORS,
    CHART_COLORS,
)

from services.utilization_service import (
    load_utilization_data,
    load_utilization_assumptions,
    generate_utilization_report
)

from services.estimation_service import load_pricing_data


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Resource Utilization",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    "Resource utilization",
    "Analyze compute utilization, identify capacity bottlenecks "
    "and evaluate cost-efficient instance configurations.",
    "Infrastructure Optimization / Resource Utilization",
)

st.caption(
    "Synthetic utilization telemetry · Cached Floci pricing "
    "and illustrative assumptions · Performance validation required"
)


# ---------------------------------------------------------
# Cached Data Loading
# ---------------------------------------------------------

@st.cache_data
def get_utilization_data():
    return load_utilization_data()


@st.cache_data
def get_pricing_data():
    return load_pricing_data()


@st.cache_data
def get_assumptions():
    return load_utilization_assumptions()


@st.cache_data
def get_report(data, start, end, allow_burstable, pricing):
    return generate_utilization_report(
        utilization_data=data,
        observation_start=start,
        observation_end=end,
        allow_burstable=allow_burstable,
        pricing_data=pricing
    )


try:

    data = get_utilization_data()

    pricing_data = get_pricing_data()

    assumptions = get_assumptions()

except Exception as error:

    st.error(f"Unable to load utilization data: {error}")

    st.stop()


if data.empty:

    st.warning("No utilization telemetry is available.")

    st.stop()


thresholds = assumptions["utilization_thresholds"]

constraints = assumptions["rightsizing_constraints"]


# ---------------------------------------------------------
# Sidebar Configuration
# ---------------------------------------------------------

with st.expander("Analysis configuration", expanded=False):

    minimum_date = data["Timestamp"].min().date()
    maximum_date = data["Timestamp"].max().date()

    date_col, policy_col = st.columns(2)

    with date_col:
        date_range = st.date_input(
            "Observation period (UTC)",
            value=(minimum_date, maximum_date),
            min_value=minimum_date,
            max_value=maximum_date,
        )

    if len(date_range) != 2:
        st.warning("Select a complete observation date range.")
        st.stop()

    start_date, end_date = date_range

    observation_start = max(
        pd.Timestamp(start_date, tz="UTC"),
        data["Timestamp"].min(),
    )

    observation_end = min(
        pd.Timestamp(end_date, tz="UTC")
        + pd.Timedelta(hours=23),
        data["Timestamp"].max(),
    )

    with policy_col:
        allow_burstable = st.checkbox(
            "Evaluate burstable candidates",
            value=False,
            help=(
                "Burstable candidates require CPU credit validation "
                "and are excluded from selected savings."
            ),
        )

    st.caption(
        f"Minimum observation: "
        f"{assumptions['minimum_observation_days']} days"
        f" · Minimum coverage: "
        f"{constraints['minimum_data_coverage_percentage']}%"
        f" · Minimum savings: "
        f"{constraints['minimum_savings_percentage']}%"
    )

    if st.button(
        "Refresh analysis",
        icon=":material/refresh:",
    ):
        st.cache_data.clear()
        st.rerun()


# ---------------------------------------------------------
# Generate Report
# ---------------------------------------------------------

try:

    with st.spinner("Analyzing resource utilization and candidates..."):

        report = get_report(
            data,
            observation_start,
            observation_end,
            allow_burstable,
            pricing_data
        )

except Exception as error:

    st.error(f"Unable to generate utilization report: {error}")

    st.stop()


resources = report["resource_summary"]

recommendations = report["recommendations"]

candidates = report["candidate_evaluations"]

telemetry = report["telemetry"]


# ---------------------------------------------------------
# Chart Configuration
# ---------------------------------------------------------

CLASSIFICATION_COLORS = {
    "Underutilized": "#D4A373",
    "Appropriately Sized": COLORS["success"],
    "Overutilized": COLORS["danger"],
    "Insufficient Data": COLORS["muted"],
}

CPU_COLOR = COLORS["primary"]

MEMORY_COLOR = "#7C83B8"


def money(value):

    return f"${value:,.2f}"


def percentage(value):

    return f"{value:.2f}%"


def download_csv(dataframe, label, filename, key):

    st.download_button(
        label=label,
        data=dataframe.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        width="stretch",
        key=key
    )


# ---------------------------------------------------------
# Observation Information
# ---------------------------------------------------------

st.caption(
    f"Organization: {report['organization']} | "
    f"Observation period: "
    f"{report['observation_start']:%Y-%m-%d %H:%M} to "
    f"{report['observation_end']:%Y-%m-%d %H:%M} UTC | "
    f"Currency: {report['currency']}"
)

if report["missing_resource_count"] > 0:

    st.warning(
        f"{report['missing_resource_count']} inventory resources "
        "have no observations in the selected period and are "
        "excluded from the analysis."
    )

if report["insufficient_data_resource_count"] > 0:

    st.warning(
        f"{report['insufficient_data_resource_count']} resource "
        "groups have insufficient telemetry for rightsizing."
    )


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    utilization_tab,
    rightsizing_tab,
    candidate_tab,
    financial_tab,
    exports_tab
) = st.tabs([
    "Overview",
    "Utilization",
    "Rightsizing",
    "Candidate analysis",
    "Financial impact",
    "Exports & methodology"
])


# =========================================================
# TAB 1 — EXECUTIVE OVERVIEW
# =========================================================

with overview_tab:

    section_header("Infrastructure overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Weighted CPU",
        percentage(report["weighted_cpu_utilization"])
    )

    col2.metric(
        "Weighted memory",
        percentage(report["weighted_memory_utilization"])
    )

    col3.metric(
        "Telemetry coverage",
        percentage(report["overall_coverage_percentage"])
    )

    col4.metric(
        "Observations",
        f"{report['total_actual_samples']:,}"
    )

    with st.expander("Provisioned infrastructure"):
        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Resource groups",
            report["resource_count"]
        )

        col2.metric(
            "EC2 Instances",
            report["total_instances"]
        )

        col3.metric(
            "Provisioned vCPU",
            f"{report['total_vcpu']:,.0f}"
        )

        col4.metric(
            "Provisioned memory",
            f"{report['total_memory_gb']:,.0f} GB"
        )

    st.caption(
        "Fleet-wide utilization is weighted by provisioned "
        "CPU and memory capacity."
    )

    st.divider()

    section_header("Resource classification")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Underutilized",
        report["underutilized_resource_count"]
    )

    col2.metric(
        "Appropriately Sized",
        report["appropriately_sized_resource_count"]
    )

    col3.metric(
        "Overutilized",
        report["overutilized_resource_count"]
    )

    col4.metric(
        "Insufficient Data",
        report["insufficient_data_resource_count"]
    )

    classification_summary = report[
        "classification_summary"
    ]

    left, right = st.columns(2)

    with left:

        figure = px.pie(
            classification_summary,
            names="Classification",
            values="ResourceGroups",
            color="Classification",
            color_discrete_map=CLASSIFICATION_COLORS,
            hole=0.45,
            title="Classification by Resource Group"
        )

        figure.update_traces(
            textposition="inside",
            textinfo="percent+value"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    with right:

        figure = px.bar(
            classification_summary,
            x="Classification",
            y="Instances",
            color="Classification",
            color_discrete_map=CLASSIFICATION_COLORS,
            text="Instances",
            title="Classification by Instance Count"
        )

        figure.update_layout(
            showlegend=False
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    st.divider()

    section_header("Optimization opportunities")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Monthly compute cost",
        money(report["current_monthly_cost"])
    )

    col2.metric(
        "Gross monthly savings",
        money(report["gross_monthly_savings"])
    )

    col3.metric(
        "Additional capacity cost",
        money(report["additional_monthly_capacity_cost"])
    )

    col4.metric(
        "Net monthly savings",
        money(report["net_monthly_savings"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Rightsizing opportunities",
        report["rightsizing_recommendation_count"]
    )

    col2.metric(
        "Capacity improvements",
        report["capacity_improvement_count"]
    )

    col3.metric(
        "Unresolved bottlenecks",
        report["unresolved_capacity_count"]
    )

    if report["unresolved_capacity_count"] > 0:

        st.warning(
            "Some resource bottlenecks cannot be resolved using "
            "the current instance catalog. Further capacity "
            "analysis may increase infrastructure costs."
        )

    section_header("Resource overview")

    overview_columns = [
        "Resource Name",
        "Instance Type",
        "Quantity",
        "CPU Average (%)",
        "Memory Average (%)",
        "CPU P95 (%)",
        "Memory P95 (%)",
        "Classification",
        "Bottleneck",
        "Monthly Cost (USD)"
    ]

    st.dataframe(
        resources[overview_columns].round(2),
        width="stretch",
        hide_index=True
    )


# =========================================================
# TAB 2 — RESOURCE UTILIZATION
# =========================================================

with utilization_tab:

    section_header("Resource utilization analysis")

    with st.expander("Resource filters", expanded=False):
        col1, col2, col3 = st.columns(3)

        departments = sorted(
            resources["Department"].unique()
        )

        environments = sorted(
            resources["Environment"].unique()
        )

        classifications = sorted(
            resources["Classification"].unique()
        )

        selected_departments = col1.multiselect(
            "Department",
            departments,
            default=departments,
            key="utilization_departments"
        )

        selected_environments = col2.multiselect(
            "Environment",
            environments,
            default=environments,
            key="utilization_environments"
        )

        selected_classifications = col3.multiselect(
            "Classification",
            classifications,
            default=classifications,
            key="utilization_classifications"
        )

    filtered_resources = resources[
        resources["Department"].isin(selected_departments)
        & resources["Environment"].isin(selected_environments)
        & resources["Classification"].isin(selected_classifications)
    ].copy()

    st.caption(
        f"Displaying {len(filtered_resources)} of "
        f"{len(resources)} resource groups."
    )

    if filtered_resources.empty:

        st.info("No resources match the selected filters.")

    else:

        section_header("CPU and memory comparison")

        figure = go.Figure()

        figure.add_trace(
            go.Bar(
                name="Average CPU",
                x=filtered_resources["Resource Name"],
                y=filtered_resources["CPU Average (%)"],
                marker_color=CPU_COLOR
            )
        )

        figure.add_trace(
            go.Bar(
                name="Average Memory",
                x=filtered_resources["Resource Name"],
                y=filtered_resources["Memory Average (%)"],
                marker_color=MEMORY_COLOR
            )
        )

        figure.update_layout(
            barmode="group",
            yaxis_title="Utilization (%)",
            xaxis_title="Resource",
            xaxis_tickangle=-25,
            yaxis_range=[0, 105]
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        left, right = st.columns(2)

        with left:

            figure = px.bar(
                filtered_resources,
                x="Resource Name",
                y="CPU P95 (%)",
                color="Classification",
                color_discrete_map=CLASSIFICATION_COLORS,
                title="CPU P95 Utilization"
            )

            figure.add_hline(
                y=thresholds[
                    "overutilized_cpu_p95_percentage"
                ],
                line_dash="dash",
                line_color=COLORS["danger"],
                annotation_text="Threshold",
                annotation_position="top right",
                annotation_font_size=10
            )

            figure.update_layout(
                xaxis_tickangle=-35,
                yaxis_range=[0, 105],
                showlegend=False
            )

            st.plotly_chart(
                style_chart(figure, height=380),
                width="stretch",
                theme=None,
            )

        with right:

            figure = px.bar(
                filtered_resources,
                x="Resource Name",
                y="Memory P95 (%)",
                color="Classification",
                color_discrete_map=CLASSIFICATION_COLORS,
                title="Memory P95 Utilization"
            )

            figure.add_hline(
                y=thresholds[
                    "overutilized_memory_p95_percentage"
                ],
                line_dash="dash",
                line_color=COLORS["danger"],
                annotation_text="Threshold",
                annotation_position="top right",
                annotation_font_size=10
            )

            figure.update_layout(
                xaxis_tickangle=-35,
                yaxis_range=[0, 105],
                showlegend=False
            )

            st.plotly_chart(
                style_chart(figure, height=380),
                width="stretch",
                theme=None,
            )

        section_header("CPU and memory utilization distribution")

        figure = px.scatter(
            filtered_resources,
            x="CPU Average (%)",
            y="Memory Average (%)",
            size="Quantity",
            color="Classification",
            color_discrete_map=CLASSIFICATION_COLORS,
            hover_name="Resource Name",
            hover_data=[
                "Instance Type",
                "CPU P95 (%)",
                "Memory P95 (%)",
                "Bottleneck"
            ],
            size_max=40
        )

        figure.add_vline(
            x=thresholds[
                "underutilized_cpu_average_percentage"
            ],
            line_dash="dash"
        )

        figure.add_hline(
            y=thresholds[
                "underutilized_memory_average_percentage"
            ],
            line_dash="dash"
        )

        figure.update_layout(
            xaxis_range=[0, 105],
            yaxis_range=[0, 105]
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        st.caption(
            "The dashed lines identify the average utilization "
            "thresholds for underutilization. Overutilization "
            "classification is determined separately using P95."
        )

        section_header("Detailed resource statistics")

        st.dataframe(
            filtered_resources.round(2),
            width="stretch",
            hide_index=True
        )

        st.divider()

        # -------------------------------------------------
        # Individual Resource Analysis
        # -------------------------------------------------

        section_header("Individual resource analysis")

        resource_options = dict(
            zip(
                filtered_resources["Resource ID"],
                filtered_resources["Resource Name"]
            )
        )

        selected_resource = st.selectbox(
            "Select a resource",
            options=list(resource_options),
            format_func=lambda resource_id: (
                resource_options[resource_id]
            ),
            key="individual_resource"
        )

        details = report["resource_details"][
            selected_resource
        ]

        statistics = details["statistics"]

        classification = details["classification"]

        resource_telemetry = telemetry[
            telemetry["ResourceId"] == selected_resource
        ].sort_values("Timestamp")

        st.markdown(
            f"**Instance type:** {statistics['instance_type']} | "
            f"**Quantity:** {statistics['quantity']} | "
            f"**Classification:** "
            f"{classification['classification']}"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "CPU Average",
            percentage(
                statistics["cpu_statistics"]["average"]
            )
        )

        col2.metric(
            "CPU P95",
            percentage(
                statistics["cpu_statistics"]["p95"]
            )
        )

        col3.metric(
            "Memory Average",
            percentage(
                statistics["memory_statistics"]["average"]
            )
        )

        col4.metric(
            "Memory P95",
            percentage(
                statistics["memory_statistics"]["p95"]
            )
        )

        figure = go.Figure()

        figure.add_trace(
            go.Scatter(
                x=resource_telemetry["Timestamp"],
                y=resource_telemetry["CPUUtilizationPct"],
                mode="lines",
                name="CPU Utilization",
                line=dict(color=CPU_COLOR)
            )
        )

        figure.add_trace(
            go.Scatter(
                x=resource_telemetry["Timestamp"],
                y=resource_telemetry["MemoryUtilizationPct"],
                mode="lines",
                name="Memory Utilization",
                line=dict(color=MEMORY_COLOR)
            )
        )

        figure.update_layout(
            title="Historical CPU and Memory Utilization",
            xaxis_title="Timestamp (UTC)",
            yaxis_title="Utilization (%)",
            yaxis_range=[0, 105],
            hovermode="x unified"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        statistics_table = pd.DataFrame([
            {
                "Metric": "CPU",
                **statistics["cpu_statistics"]
            },
            {
                "Metric": "Memory",
                **statistics["memory_statistics"]
            }
        ])

        st.dataframe(
            statistics_table.round(2),
            width="stretch",
            hide_index=True
        )

        st.markdown("**Classification rationale**")

        for reason in classification["reasons"]:

            st.write(f"- {reason}")

        for warning in classification["peak_warnings"]:

            st.warning(warning)

        st.info(
            classification["recommended_action"]
        )

        section_header("Telemetry quality")

        coverage = statistics["coverage"]

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Observation Days",
            f"{coverage['observation_days']:.1f}"
        )

        col2.metric(
            "Expected Samples",
            coverage["expected_samples"]
        )

        col3.metric(
            "Missing Samples",
            coverage["missing_samples"]
        )

        col4.metric(
            "Coverage",
            percentage(coverage["coverage_percentage"])
        )

        for warning in coverage["warnings"]:

            st.warning(warning)


# =========================================================
# TAB 3 — RIGHTSIZING RECOMMENDATIONS
# =========================================================

with rightsizing_tab:

    section_header("Intelligent rightsizing recommendations")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Candidates evaluated",
        report["candidate_count"]
    )

    col2.metric(
        "Selected recommendations",
        report["selected_candidate_count"]
    )

    col3.metric(
        "Downsizing instances",
        report["rightsizing_instance_count"]
    )

    col4.metric(
        "Capacity increase instances",
        report["capacity_improvement_instance_count"]
    )

    section_header("Cost optimization recommendations")

    cost_optimization = report["cost_optimization"]

    recommendation_columns = [
        "Resource Name",
        "Current Instance",
        "Recommended Instance",
        "Quantity",
        "Current Monthly Cost (USD)",
        "Recommended Monthly Cost (USD)",
        "Monthly Savings (USD)",
        "Annual Savings (USD)",
        "Savings (%)"
    ]

    if cost_optimization.empty:

        st.info("No eligible cost optimization opportunities.")

    else:

        st.dataframe(
            cost_optimization[
                recommendation_columns
            ].round(2),
            width="stretch",
            hide_index=True
        )

        figure = px.bar(
            cost_optimization.sort_values(
                "Monthly Savings (USD)"
            ),
            x="Monthly Savings (USD)",
            y="Resource Name",
            orientation="h",
            text_auto=".2f",
            title="Potential Monthly Rightsizing Savings"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    st.divider()

    section_header("Capacity improvement recommendations")

    capacity_improvements = report[
        "capacity_improvements"
    ]

    if capacity_improvements.empty:

        st.info("No eligible capacity improvement candidates.")

    else:

        st.dataframe(
            capacity_improvements[[
                "Resource Name",
                "Bottleneck",
                "Current Instance",
                "Recommended Instance",
                "Quantity",
                "Current Monthly Cost (USD)",
                "Recommended Monthly Cost (USD)",
                "Monthly Additional Cost (USD)",
                "Annual Additional Cost (USD)"
            ]].round(2),
            width="stretch",
            hide_index=True
        )

        st.caption(
            "Capacity improvements may increase costs to "
            "address existing performance bottlenecks."
        )

    section_header("Unresolved capacity bottlenecks")

    unresolved = report["unresolved_capacity"]

    if unresolved.empty:

        st.success(
            "No unresolved capacity bottlenecks were identified."
        )

    else:

        st.warning(
            "These resources require further investigation "
            "beyond the currently supported instance catalog."
        )

        st.dataframe(
            unresolved[[
                "Resource Name",
                "Current Instance",
                "Bottleneck",
                "Recommendation"
            ]],
            width="stretch",
            hide_index=True
        )

    section_header("Conditional burstable candidates")

    if report["conditional_candidates"].empty:

        st.info(
            "No eligible conditional burstable candidates "
            "are included in the current analysis."
        )

    else:

        st.dataframe(
            report["conditional_candidates"][[
                "Resource Name",
                "Current Instance",
                "Candidate Instance",
                "Monthly Savings (USD)",
                "Projected CPU P95 (%)",
                "Projected Memory P95 (%)",
                "Selection Status"
            ]].round(2),
            width="stretch",
            hide_index=True
        )

        st.warning(
            "Conditional savings are excluded from selected "
            "recommendations until CPU credit behavior and "
            "sustained performance are validated."
        )

    st.divider()

    section_header("All resource recommendations")

    st.dataframe(
        recommendations.round(2),
        width="stretch",
        hide_index=True
    )

    section_header("Recommendation details")

    for resource_id, details in report[
        "resource_details"
    ].items():

        recommendation = details["recommendation"]

        selected = recommendation["selected_candidate"]

        with st.expander(
            f"{recommendation['resource_name']} — "
            f"{recommendation['recommendation_status']}"
        ):

            st.write(
                recommendation["recommendation_message"]
            )

            st.write(
                f"Current instance: "
                f"{recommendation['current_instance_type']}"
            )

            st.write(
                f"Recommended instance: "
                f"{recommendation['recommended_instance_type']}"
            )

            if selected is not None:

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Projected CPU P95",
                    percentage(
                        selected["projected_cpu_p95"]
                    )
                )

                col2.metric(
                    "Projected Memory P95",
                    percentage(
                        selected["projected_memory_p95"]
                    )
                )

                col3.metric(
                    "Implementation Risk",
                    selected["implementation_risk"]
                )

                st.markdown(
                    "**Performance considerations**"
                )

                for warning in selected["warnings"]:

                    st.write(f"- {warning}")


# =========================================================
# TAB 4 — CANDIDATE EVALUATION
# =========================================================

with candidate_tab:

    section_header("EC2 instance candidate evaluation")

    resource_options = dict(
        zip(
            resources["Resource ID"],
            resources["Resource Name"]
        )
    )

    selected_resource = st.selectbox(
        "Resource to evaluate",
        options=list(resource_options),
        format_func=lambda resource_id: (
            resource_options[resource_id]
        ),
        key="candidate_resource"
    )

    resource_candidates = candidates[
        candidates["Resource ID"] == selected_resource
    ].copy()

    status_options = sorted(
        resource_candidates["Selection Status"].unique()
    )

    selected_statuses = st.multiselect(
        "Candidate selection status",
        options=status_options,
        default=status_options,
        key="candidate_status"
    )

    visible_candidates = resource_candidates[
        resource_candidates["Selection Status"].isin(
            selected_statuses
        )
    ]

    section_header("Candidate comparison")

    st.dataframe(
        visible_candidates[[
            "Current Instance",
            "Candidate Instance",
            "Change Type",
            "Projected CPU P95 (%)",
            "Projected Memory P95 (%)",
            "Projected CPU Peak (%)",
            "Projected Memory Peak (%)",
            "Candidate Monthly Cost (USD)",
            "Monthly Savings (USD)",
            "Capacity Safe",
            "Eligible",
            "Selection Status"
        ]].round(2),
        width="stretch",
        hide_index=True
    )

    if not visible_candidates.empty:

        figure = go.Figure()

        figure.add_trace(
            go.Bar(
                name="Projected CPU P95",
                x=visible_candidates["Candidate Instance"],
                y=visible_candidates["Projected CPU P95 (%)"],
                marker_color=CPU_COLOR
            )
        )

        figure.add_trace(
            go.Bar(
                name="Projected Memory P95",
                x=visible_candidates["Candidate Instance"],
                y=visible_candidates["Projected Memory P95 (%)"],
                marker_color=MEMORY_COLOR
            )
        )

        figure.add_hline(
            y=constraints[
                "maximum_projected_cpu_p95_percentage"
            ],
            line_dash="dash",
            line_color=CPU_COLOR,
            annotation_text="CPU limit",
            annotation_position="top left",
            annotation_font_size=10
        )

        figure.add_hline(
            y=constraints[
                "maximum_projected_memory_p95_percentage"
            ],
            line_dash="dot",
            line_color=MEMORY_COLOR,
            annotation_text="Memory limit",
            annotation_position="bottom right",
            annotation_font_size=10
        )

        figure.update_layout(
            barmode="group",
            title="Projected Utilization by Candidate",
            yaxis_title="Projected Utilization (%)"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        st.caption(
            "Projected utilization can exceed 100%, indicating "
            "that estimated workload demand exceeds available "
            "candidate capacity."
        )

        figure = px.bar(
            visible_candidates,
            x="Candidate Instance",
            y="Candidate Monthly Cost (USD)",
            color="Selection Status",
            title="Estimated Monthly Candidate Costs",
            text_auto=".2f"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    st.divider()

    section_header("Individual candidate assessment")

    selected_instance = st.selectbox(
        "Candidate instance type",
        options=resource_candidates[
            "Candidate Instance"
        ].tolist(),
        key="candidate_instance"
    )

    selected_candidate = resource_candidates[
        resource_candidates["Candidate Instance"]
        == selected_instance
    ].iloc[0]

    st.markdown(
        f"**Status:** {selected_candidate['Status']}"
    )

    if selected_candidate["Selection Status"] == "Selected":

        st.success(
            "This candidate was selected for further "
            "performance validation."
        )

    elif selected_candidate["Eligible"]:

        st.info(
            "This candidate is eligible but was not selected "
            "as the preferred recommendation."
        )

    elif selected_candidate["Status"] == "Current Configuration":

        st.info("This is the existing resource configuration.")

    else:

        st.warning(
            "This candidate does not satisfy the current "
            "recommendation policy."
        )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current monthly cost",
        money(
            selected_candidate["Current Monthly Cost (USD)"]
        )
    )

    col2.metric(
        "Candidate monthly cost",
        money(
            selected_candidate["Candidate Monthly Cost (USD)"]
        )
    )

    col3.metric(
        "Monthly Savings",
        money(
            selected_candidate["Monthly Savings (USD)"]
        )
    )

    comparison = pd.DataFrame([
        {
            "Metric": "vCPU",
            "Current": selected_candidate["Current vCPU"],
            "Candidate": selected_candidate["Candidate vCPU"]
        },
        {
            "Metric": "Memory (GB)",
            "Current": selected_candidate["Current Memory GB"],
            "Candidate": selected_candidate["Candidate Memory GB"]
        },
        {
            "Metric": "CPU P95 (%)",
            "Current": selected_candidate["Current CPU P95 (%)"],
            "Candidate": selected_candidate["Projected CPU P95 (%)"]
        },
        {
            "Metric": "Memory P95 (%)",
            "Current": selected_candidate["Current Memory P95 (%)"],
            "Candidate": selected_candidate["Projected Memory P95 (%)"]
        }
    ])

    st.dataframe(
        comparison.round(2),
        width="stretch",
        hide_index=True
    )

    st.write(
        f"**Current pricing source:** "
        f"{selected_candidate['Current Pricing Source']}"
    )

    st.write(
        f"**Candidate pricing source:** "
        f"{selected_candidate['Candidate Pricing Source']}"
    )

    if selected_candidate["Rejection Reasons"]:

        st.markdown("**Rejection reasons**")

        for reason in selected_candidate[
            "Rejection Reasons"
        ].split(" | "):

            st.write(f"- {reason}")

    if selected_candidate["Warnings"]:

        st.markdown("**Performance and pricing considerations**")

        for warning in selected_candidate[
            "Warnings"
        ].split(" | "):

            st.write(f"- {warning}")


# =========================================================
# TAB 5 — FINANCIAL IMPACT
# =========================================================

with financial_tab:

    section_header("Financial impact analysis")

    st.caption(
        "All values are estimated monthly or annual EC2 compute "
        "costs. Storage, networking, licensing and migration "
        "expenses are not included."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current monthly cost",
        money(report["current_monthly_cost"])
    )

    col2.metric(
        "Downsizing-Only Cost",
        money(report["downsizing_only_monthly_cost"])
    )

    col3.metric(
        "Recommended monthly cost",
        money(report["recommended_monthly_cost"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Gross monthly savings",
        money(report["gross_monthly_savings"])
    )

    col2.metric(
        "Additional capacity cost",
        money(report["additional_monthly_capacity_cost"])
    )

    col3.metric(
        "Net monthly savings",
        money(report["net_monthly_savings"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Gross Annual Savings",
        money(report["gross_annual_savings"])
    )

    col2.metric(
        "Net Annual Savings",
        money(report["net_annual_savings"])
    )

    col3.metric(
        "Net cost reduction",
        percentage(report["net_savings_percentage"])
    )

    section_header("Monthly cost reconciliation")

    figure = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=[
                "absolute",
                "relative",
                "relative",
                "total"
            ],
            x=[
                "Current Cost",
                "Rightsizing Savings",
                "Capacity Improvements",
                "Recommended Cost"
            ],
            y=[
                report["current_monthly_cost"],
                -report["gross_monthly_savings"],
                report["additional_monthly_capacity_cost"],
                0
            ],
            text=[
                money(report["current_monthly_cost"]),
                f"-{money(report['gross_monthly_savings'])}",
                f"+{money(report['additional_monthly_capacity_cost'])}",
                money(report["recommended_monthly_cost"])
            ],
            textposition="outside",
            decreasing={
                "marker": {"color": COLORS["success"]}
            },
            increasing={
                "marker": {"color": COLORS["danger"]}
            },
            totals={
                "marker": {"color": COLORS["primary"]}
            }
        )
    )

    figure.update_layout(
        yaxis_title="Monthly Cost (USD)",
        showlegend=False
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    section_header("Current vs. recommended resource costs")

    figure = go.Figure()

    figure.add_trace(
        go.Bar(
            name="Current Cost",
            x=recommendations["Resource Name"],
            y=recommendations[
                "Current Monthly Cost (USD)"
            ]
        )
    )

    figure.add_trace(
        go.Bar(
            name="Recommended Cost",
            x=recommendations["Resource Name"],
            y=recommendations[
                "Recommended Monthly Cost (USD)"
            ]
        )
    )

    figure.update_layout(
        barmode="group",
        xaxis_tickangle=-25,
        yaxis_title="Monthly Cost (USD)"
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    section_header("Department financial impact")

    department_summary = report["department_summary"]

    figure = px.bar(
        department_summary,
        x="Department",
        y=[
            "CurrentMonthlyCostUSD",
            "RecommendedMonthlyCostUSD"
        ],
        barmode="group",
        labels={
            "value": "Monthly Cost (USD)",
            "variable": "Cost Scenario"
        }
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    st.dataframe(
        department_summary.round(2),
        width="stretch",
        hide_index=True
    )

    section_header("Pricing source breakdown")

    pricing_summary = report["pricing_summary"]

    left, right = st.columns(2)

    with left:

        figure = px.pie(
            pricing_summary,
            names="Pricing Source",
            values="MonthlyCostUSD",
            hole=0.4,
            title="Current Compute Cost by Pricing Source"
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    with right:

        st.dataframe(
            pricing_summary.round(2),
            width="stretch",
            hide_index=True
        )

        st.info(
            "Cached Floci prices are used where available. "
            "Unsupported prices are estimated using documented "
            "illustrative assumptions."
        )

    st.warning(
        "This module uses an expanded compute inventory. "
        "Do not add its savings directly to Module 7 savings "
        "without reconciling overlapping resources."
    )

    if report["unresolved_capacity_count"] > 0:

        st.warning(
            "Net savings exclude potential additional costs "
            "associated with unresolved capacity bottlenecks."
        )


# =========================================================
# TAB 6 — DATA AND EXPORTS
# =========================================================

with exports_tab:

    section_header("Utilization data and report exports")

    section_header("Download reports")

    export_options = [
        (
            "Resource Utilization Summary",
            "resource_summary",
            "resource_utilization_summary.csv"
        ),
        (
            "Rightsizing Recommendations",
            "recommendations",
            "rightsizing_recommendations.csv"
        ),
        (
            "All Candidate Evaluations",
            "candidate_evaluations",
            "rightsizing_candidate_evaluations.csv"
        ),
        (
            "Selected Candidates",
            "selected_candidates",
            "selected_rightsizing_candidates.csv"
        ),
        (
            "Conditional Candidates",
            "conditional_candidates",
            "conditional_rightsizing_candidates.csv"
        ),
        (
            "Classification Summary",
            "classification_summary",
            "utilization_classification_summary.csv"
        ),
        (
            "Department Financial Summary",
            "department_summary",
            "rightsizing_department_summary.csv"
        ),
        (
            "Pricing Source Summary",
            "pricing_summary",
            "utilization_pricing_summary.csv"
        ),
        (
            "Capacity Improvement Recommendations",
            "capacity_improvements",
            "capacity_improvements.csv"
        ),
        (
            "Unresolved Capacity Bottlenecks",
            "unresolved_capacity",
            "unresolved_capacity.csv"
        ),
        (
            "Raw Utilization Telemetry",
            "telemetry",
            "resource_utilization_telemetry.csv"
        )
    ]

    columns = st.columns(2)

    for index, (label, field, filename) in enumerate(
        export_options
    ):

        with columns[index % 2]:

            download_csv(
                report[field],
                f"Download {label}",
                filename,
                key=f"utilization_export_{field}"
            )

    financial_summary = pd.DataFrame([
        {
            "Metric": "Current Monthly Cost",
            "Value": report["current_monthly_cost"]
        },
        {
            "Metric": "Gross Monthly Savings",
            "Value": report["gross_monthly_savings"]
        },
        {
            "Metric": "Additional Monthly Capacity Cost",
            "Value": report["additional_monthly_capacity_cost"]
        },
        {
            "Metric": "Recommended Monthly Cost",
            "Value": report["recommended_monthly_cost"]
        },
        {
            "Metric": "Net Monthly Savings",
            "Value": report["net_monthly_savings"]
        },
        {
            "Metric": "Net Annual Savings",
            "Value": report["net_annual_savings"]
        }
    ])

    download_csv(
        financial_summary,
        "Download Financial Summary",
        "rightsizing_financial_summary.csv",
        key="utilization_financial_export"
    )

    st.divider()

    section_header("Raw telemetry preview")

    st.caption(
        f"Total observations: {len(telemetry):,}. "
        "The CSV export contains all observations."
    )

    st.dataframe(
        telemetry.head(500),
        width="stretch",
        hide_index=True
    )

    section_header("Report warnings")

    for warning in report["warnings"]:

        st.warning(warning)

    section_header("Methodology and assumptions")

    with st.expander(
        "Utilization classification policy",
        expanded=False
    ):

        st.markdown(
            f"""
            **Underutilized**

            - Average CPU below
              {thresholds['underutilized_cpu_average_percentage']}%.
            - Average memory below
              {thresholds['underutilized_memory_average_percentage']}%.
            - Both conditions must be satisfied.

            **Overutilized**

            - CPU P95 at or above
              {thresholds['overutilized_cpu_p95_percentage']}%.
            - Memory P95 at or above
              {thresholds['overutilized_memory_p95_percentage']}%.
            - Either condition is sufficient.

            **Appropriately Sized**

            - Does not meet the underutilization or
              overutilization criteria.

            **Insufficient Data**

            - Fewer than
              {assumptions['minimum_observation_days']}
              observation days, or
            - Telemetry coverage below
              {constraints['minimum_data_coverage_percentage']}%.
            """
        )

    with st.expander("Rightsizing safety constraints"):

        st.markdown(
            f"""
            - Maximum projected CPU P95:
              {constraints['maximum_projected_cpu_p95_percentage']}%.
            - Maximum projected memory P95:
              {constraints['maximum_projected_memory_p95_percentage']}%.
            - Maximum projected CPU peak:
              {constraints['maximum_projected_cpu_peak_percentage']}%.
            - Maximum projected memory peak:
              {constraints['maximum_projected_memory_peak_percentage']}%.
            - Minimum cost savings:
              {constraints['minimum_savings_percentage']}%.
            - Burstable candidates require separate CPU credit review.
            - Performance validation is required before implementation.
            """
        )

    with st.expander("Supported EC2 instance catalog"):

        catalog_rows = []

        for instance_type, specification in assumptions[
            "instance_catalog"
        ].items():

            catalog_rows.append({
                "Instance Type": instance_type,
                "Family": specification["family"],
                "vCPU": specification["vcpu"],
                "Memory GB": specification["memory_gb"],
                "Burstable": specification["burstable"],
                "Illustrative Hourly Rate (USD)": specification[
                    "illustrative_linux_hourly_rate"
                ]
            })

        st.dataframe(
            pd.DataFrame(catalog_rows),
            width="stretch",
            hide_index=True
        )

    with st.expander("Complete analysis assumptions"):

        st.json(assumptions)


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

st.divider()

st.caption(
    "Cloud FinOps · Resource utilization · Academic demonstration"
)