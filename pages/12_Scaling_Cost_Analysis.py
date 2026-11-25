import pandas as pd
import plotly.express as px
import streamlit as st

from services.scaling_service import (
    load_scaling_assumptions,
    generate_scaling_report,
    SUPPORTED_FORECAST_MODES
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Scaling Cost Analysis",
    page_icon="📈",
    layout="wide"
)

st.title("📈 Scaling Cost Analysis")

st.markdown(
    """
    Compare fixed infrastructure, reactive auto scaling,
    and scheduled scaling to identify cost-efficient
    infrastructure configurations while maintaining
    workload performance.
    """
)


# ---------------------------------------------------------
# Constants and Assumptions
# ---------------------------------------------------------

assumptions = load_scaling_assumptions()

defaults = assumptions["default_workload"]

policies = assumptions["scaling_policies"]

lb_settings = assumptions["load_balancer"]

additional_costs = assumptions["additional_costs"]

constraints = assumptions["optimization_constraints"]

STRATEGIES = [
    "Fixed Capacity",
    "Reactive Auto Scaling",
    "Scheduled Scaling"
]

SCENARIOS = [
    "Normal Demand",
    "Peak Demand",
    "Seasonal Demand",
    "Sudden Traffic Spike"
]

PROFILES = [
    "Uniform",
    "Business Hours",
    "Evening Peak"
]

REGIONS = [
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "eu-west-1",
    "eu-central-1",
    "ap-southeast-1"
]

STRATEGY_COLORS = {
    "Fixed Capacity": "#636EFA",
    "Reactive Auto Scaling": "#EF553B",
    "Scheduled Scaling": "#00CC96"
}


# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------

def currency(value):

    if value is None or pd.isna(value):
        return "N/A"

    return f"${value:,.2f}"


def percentage(value):

    if value is None or pd.isna(value):
        return "N/A"

    return f"{value:,.2f}%"


def download_csv(label, dataframe, filename):

    st.download_button(
        label=label,
        data=dataframe.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=filename
    )


@st.cache_data(show_spinner=False, ttl=300)
def load_report(parameters):

    return generate_scaling_report(**parameters)


# ---------------------------------------------------------
# Sidebar Configuration
# ---------------------------------------------------------

st.sidebar.header("Scaling Configuration")

with st.sidebar.form("scaling_configuration"):

    st.subheader("Workload")

    scenario = st.selectbox(
        "Workload scenario",
        SCENARIOS
    )

    profile = st.selectbox(
        "Hourly demand profile",
        PROFILES,
        index=1
    )

    daily_requests = st.number_input(
        "Baseline daily requests",
        min_value=0,
        max_value=100000000,
        value=defaults["daily_requests"],
        step=10000
    )

    simulation_days = st.number_input(
        "Simulation days",
        min_value=1,
        max_value=90,
        value=defaults["simulation_days"]
    )

    st.divider()

    st.subheader("Infrastructure")

    instance_type = st.selectbox(
        "EC2 instance type",
        ["t3.micro", "m5.large", "c5.large"],
        index=1
    )

    operating_system = st.selectbox(
        "Operating system",
        ["Linux", "Windows"]
    )

    region = st.selectbox(
        "AWS region",
        REGIONS
    )

    requests_per_instance = st.number_input(
        "Requests per instance per hour",
        min_value=1,
        value=defaults[
            "requests_per_instance_per_hour"
        ],
        step=500
    )

    target_utilization = st.slider(
        "Target utilization (%)",
        min_value=10,
        max_value=100,
        value=int(
            policies["target_utilization_percentage"]
        )
    )

    minimum_instances = st.number_input(
        "Minimum instances",
        min_value=1,
        max_value=100,
        value=policies["minimum_instances"]
    )

    maximum_instances = st.number_input(
        "Maximum dynamic instances",
        min_value=1,
        max_value=500,
        value=policies["maximum_instances"]
    )

    st.divider()

    st.subheader("Fixed Capacity")

    automatic_fixed_capacity = st.checkbox(
        "Size fixed capacity for peak demand",
        value=True
    )

    manual_fixed_instances = st.number_input(
        "Manual fixed instance count",
        min_value=1,
        max_value=10000,
        value=3
    )

    st.caption(
        "Manual capacity is ignored when automatic "
        "peak sizing is enabled."
    )

    st.divider()

    st.subheader("Reactive Auto Scaling")

    scale_out_threshold = st.slider(
        "Scale-out threshold (%)",
        min_value=1,
        max_value=100,
        value=int(
            policies["scale_out_threshold_percentage"]
        )
    )

    scale_in_threshold = st.slider(
        "Scale-in threshold (%)",
        min_value=0,
        max_value=99,
        value=int(
            policies["scale_in_threshold_percentage"]
        )
    )

    scale_out_increment = st.number_input(
        "Instances added per scaling event",
        min_value=1,
        max_value=100,
        value=policies["scale_out_increment"]
    )

    scale_in_increment = st.number_input(
        "Instances removed per scaling event",
        min_value=1,
        max_value=100,
        value=policies["scale_in_increment"]
    )

    cooldown_hours = st.number_input(
        "Scaling cooldown (hours)",
        min_value=0,
        max_value=24,
        value=policies["cooldown_hours"]
    )

    st.divider()

    st.subheader("Scheduled Scaling")

    forecast_mode = st.selectbox(
        "Forecast mode",
        SUPPORTED_FORECAST_MODES
    )

    forecast_error = st.slider(
        "Forecast error (%)",
        min_value=0,
        max_value=100,
        value=25
    )

    st.caption(
        "Forecast error applies to underestimated "
        "and overestimated demand modes."
    )

    capacity_buffer = st.slider(
        "Scheduled capacity buffer (%)",
        min_value=0,
        max_value=100,
        value=int(
            policies[
                "scheduled_capacity_buffer_percentage"
            ]
        )
    )

    st.divider()

    st.subheader("Infrastructure Costs")

    load_balancer_enabled = st.checkbox(
        "Include Application Load Balancer",
        value=lb_settings["enabled"]
    )

    lb_hourly_rate = st.number_input(
        "ALB hourly rate (USD)",
        min_value=0.0,
        value=float(
            lb_settings["hourly_rate_usd"]
        ),
        step=0.001,
        format="%.4f"
    )

    lcu_hourly_rate = st.number_input(
        "LCU hourly rate (USD)",
        min_value=0.0,
        value=float(
            lb_settings["lcu_hourly_rate_usd"]
        ),
        step=0.001,
        format="%.4f"
    )

    estimated_lcus = st.number_input(
        "Estimated LCUs per hour",
        min_value=0.0,
        value=float(
            lb_settings["estimated_lcus_per_hour"]
        ),
        step=0.5
    )

    monitoring_cost = st.number_input(
        "Monthly monitoring cost (USD)",
        min_value=0.0,
        value=float(
            additional_costs[
                "monitoring_monthly_cost_usd"
            ]
        )
    )

    autoscaling_cost = st.number_input(
        "Additional monthly scaling cost (USD)",
        min_value=0.0,
        value=float(
            additional_costs[
                "autoscaling_service_monthly_cost_usd"
            ]
        )
    )

    st.divider()

    st.subheader("Optimization Constraints")

    strict_performance = st.checkbox(
        "Require target utilization compliance",
        value=True
    )

    minimum_savings = st.slider(
        "Minimum acceptable savings (%)",
        min_value=0,
        max_value=100,
        value=int(
            constraints["minimum_savings_percentage"]
        )
    )

    submitted = st.form_submit_button(
        "Run Scaling Analysis",
        type="primary",
        use_container_width=True
    )


# ---------------------------------------------------------
# Prepare Report Parameters
# ---------------------------------------------------------

parameters = {
    "scenario_name": scenario,
    "daily_requests": int(daily_requests),
    "simulation_days": int(simulation_days),
    "profile_name": profile,
    "requests_per_instance_per_hour": int(
        requests_per_instance
    ),
    "target_utilization_percentage": target_utilization,
    "minimum_instances": int(minimum_instances),
    "maximum_instances": int(maximum_instances),
    "fixed_instances": (
        None
        if automatic_fixed_capacity
        else int(manual_fixed_instances)
    ),
    "scale_out_threshold_percentage": scale_out_threshold,
    "scale_in_threshold_percentage": scale_in_threshold,
    "scale_out_increment": int(scale_out_increment),
    "scale_in_increment": int(scale_in_increment),
    "cooldown_hours": int(cooldown_hours),
    "capacity_buffer_percentage": capacity_buffer,
    "forecast_mode": forecast_mode,
    "forecast_error_percentage": forecast_error,
    "instance_type": instance_type,
    "operating_system": operating_system,
    "region": region,
    "load_balancer_enabled": load_balancer_enabled,
    "load_balancer_hourly_rate": lb_hourly_rate,
    "lcu_hourly_rate": lcu_hourly_rate,
    "estimated_lcus_per_hour": estimated_lcus,
    "monitoring_monthly_cost": monitoring_cost,
    "autoscaling_monthly_cost": autoscaling_cost,
    "require_target_utilization": strict_performance,
    "minimum_savings_percentage": minimum_savings
}


# ---------------------------------------------------------
# Validate Configuration
# ---------------------------------------------------------

if maximum_instances < minimum_instances:

    st.error(
        "Maximum instances must be greater than "
        "or equal to minimum instances."
    )

    st.stop()

if not (
    scale_in_threshold
    < target_utilization
    <= scale_out_threshold
):

    st.error(
        "Scaling thresholds must satisfy: "
        "scale-in threshold < target utilization "
        "<= scale-out threshold."
    )

    st.stop()

if (
    not automatic_fixed_capacity
    and manual_fixed_instances < minimum_instances
):

    st.error(
        "Fixed capacity cannot be below "
        "the minimum instance count."
    )

    st.stop()


# ---------------------------------------------------------
# Generate Scaling Report
# ---------------------------------------------------------

try:

    with st.spinner("Generating scaling analysis..."):

        report = load_report(parameters)

except (ValueError, RuntimeError) as error:

    st.error(f"Scaling analysis failed: {error}")

    st.stop()


comparison = report["comparison"]

recommendation = report["recommendation"]

summaries = report["summaries"]

hourly = report["combined_hourly_results"]

daily = report["combined_daily_results"]

cost_breakdown = report["cost_breakdown"]

forecast = report["forecast_analysis"]

workload = report["workload_summary"]

selected_strategy = recommendation[
    "recommended_strategy"
]


# ---------------------------------------------------------
# Data Source Information
# ---------------------------------------------------------

st.info(
    "Workload and capacity measurements are synthetic. "
    "EC2 pricing uses cached Floci prices where available. "
    "Load balancing and additional infrastructure charges "
    "use illustrative assumptions."
)

st.caption(
    f"Scenario: {report['scenario']} | "
    f"Profile: {report['hourly_profile']} | "
    f"Duration: {workload['simulation_days']} days | "
    f"Currency: {report['currency']}"
)


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    capacity_tab,
    financial_tab,
    performance_tab,
    forecast_tab,
    exports_tab
) = st.tabs(
    [
        "Executive Overview",
        "Capacity and Scaling",
        "Financial Analysis",
        "Performance Analysis",
        "Forecast Analysis",
        "Data and Exports"
    ]
)


# =========================================================
# TAB 1: EXECUTIVE OVERVIEW
# =========================================================

with overview_tab:

    st.header("Executive Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Workload Requests",
        f"{workload['total_requests']:,}"
    )

    col2.metric(
        "Peak Hourly Requests",
        f"{workload['peak_hourly_requests']:,}"
    )

    col3.metric(
        "Fixed Monthly Cost",
        currency(
            recommendation["baseline_monthly_cost"]
        )
    )

    col4.metric(
        "Recommended Monthly Cost",
        currency(
            recommendation["recommended_monthly_cost"]
        )
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Monthly Savings",
        currency(
            recommendation[
                "recommended_monthly_savings"
            ]
        )
    )

    col2.metric(
        "Annual Savings",
        currency(
            recommendation[
                "recommended_annual_savings"
            ]
        )
    )

    col3.metric(
        "Cost Reduction",
        percentage(
            recommendation[
                "recommended_savings_percentage"
            ]
        )
    )

    col4.metric(
        "Eligible Optimizations",
        recommendation[
            "eligible_optimization_count"
        ]
    )

    st.divider()

    st.subheader("Recommended Scaling Strategy")

    if selected_strategy is None:

        st.warning(
            "No strategy satisfies the configured "
            "recommendation requirements."
        )

    elif selected_strategy == "Fixed Capacity":

        st.info(
            "Retain fixed capacity. No dynamic scaling "
            "alternative satisfies both the performance "
            "and financial requirements."
        )

    else:

        st.success(
            f"Conditional recommendation: "
            f"{selected_strategy}"
        )

        selected_summary = summaries[
            selected_strategy
        ]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Request Success",
            percentage(
                selected_summary[
                    "request_success_percentage"
                ]
            )
        )

        col2.metric(
            "Unmet Requests",
            f"{selected_summary['unmet_requests']:,}"
        )

        col3.metric(
            "Peak Utilization",
            percentage(
                selected_summary["peak_utilization"]
            )
        )

    cheapest = recommendation["cheapest_strategy"]

    if cheapest != selected_strategy:

        st.warning(
            f"The cheapest strategy is {cheapest}, "
            "but the recommendation also considers "
            "performance constraints and minimum savings."
        )

    if (
        selected_strategy == "Scheduled Scaling"
        and report["forecast_mode"] == "Perfect Forecast"
    ):

        st.warning(
            "This recommendation assumes perfect "
            "forecast knowledge. Real-world forecasting "
            "and production load testing are required."
        )

    st.subheader("Monthly Cost Comparison")

    fig = px.bar(
        comparison,
        x="Scaling Strategy",
        y="Monthly Cost (USD)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        text_auto=".2f"
    )

    fig.update_layout(showlegend=False)

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Strategy Comparison")

    overview_columns = [
        "Scaling Strategy",
        "Monthly Cost (USD)",
        "Annual Cost (USD)",
        "Monthly Savings (USD)",
        "Savings (%)",
        "Unmet Requests",
        "Request Success (%)",
        "Performance Status",
        "Recommendation Status"
    ]

    st.dataframe(
        comparison[overview_columns].round(2),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# TAB 2: CAPACITY AND SCALING
# =========================================================

with capacity_tab:

    st.header("Capacity and Scaling Analysis")

    st.markdown(
        "Compare infrastructure provisioning against "
        "hourly workload demand and required capacity."
    )

    selected_day = st.selectbox(
        "Select simulation day",
        sorted(
            report["hourly_demand"]["Day"].unique()
        ),
        key="capacity_day"
    )

    day_demand = report["hourly_demand"][
        report["hourly_demand"]["Day"] == selected_day
    ]

    fig = px.line(
        day_demand,
        x="Hour of Day",
        y="Hourly Requests",
        markers=True,
        title=f"Hourly Workload Demand — Day {selected_day}"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    day_capacity = hourly[
        hourly["Day"] == selected_day
    ]

    fig = px.line(
        day_capacity,
        x="Hour of Day",
        y="Provisioned Instances",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        line_shape="hv",
        markers=True,
        title="Hourly Infrastructure Provisioning"
    )

    required = day_capacity[
        day_capacity["Scaling Strategy"]
        == "Fixed Capacity"
    ]

    fig.add_scatter(
        x=required["Hour of Day"],
        y=required["Required Instances"],
        mode="lines",
        name="Required Instances",
        line={
            "dash": "dash",
            "color": "gray"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Daily Infrastructure Consumption")

    fig = px.line(
        daily,
        x="Day",
        y="Instance Hours",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        markers=True
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    capacity_columns = [
        "Scaling Strategy",
        "Instance Hours",
        "Instance Hour Reduction (%)",
        "Average Instances",
        "Peak Instances",
        "Capacity Efficiency (%)",
        "Scaling Events"
    ]

    st.dataframe(
        comparison[capacity_columns].round(2),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Scaling Event History")

    event_strategy = st.selectbox(
        "Filter scaling events",
        ["All Strategies"] + STRATEGIES,
        key="event_strategy"
    )

    events = report["scaling_events"]

    if event_strategy != "All Strategies":

        events = events[
            events["Scaling Strategy"] == event_strategy
        ]

    if events.empty:

        st.info("No scaling events for this selection.")

    else:

        st.dataframe(
            events,
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# TAB 3: FINANCIAL ANALYSIS
# =========================================================

with financial_tab:

    st.header("Financial Analysis")

    st.caption(
        "Monthly projections use 730 hours. Annual "
        "projections assume the workload pattern repeats."
    )

    cost_period = st.radio(
        "Cost reporting period",
        [
            "Simulation Cost (USD)",
            "Monthly Cost (USD)",
            "Annual Cost (USD)"
        ],
        index=1,
        horizontal=True
    )

    fig = px.bar(
        cost_breakdown,
        x="Scaling Strategy",
        y=cost_period,
        color="Cost Component",
        barmode="stack",
        title="Infrastructure Cost Components"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Cumulative Infrastructure Cost")

    fig = px.line(
        daily,
        x="Day",
        y="Cumulative Cost (USD)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        markers=True
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Daily Infrastructure Cost")

    fig = px.line(
        daily,
        x="Day",
        y="Daily Cost (USD)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Savings Relative to Fixed Capacity")

    fig = px.bar(
        comparison,
        x="Scaling Strategy",
        y="Monthly Savings (USD)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        text_auto=".2f"
    )

    fig.update_layout(showlegend=False)

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    financial_columns = [
        "Scaling Strategy",
        "Simulation Cost (USD)",
        "Monthly Cost (USD)",
        "Annual Cost (USD)",
        "Monthly Savings (USD)",
        "Annual Savings (USD)",
        "Savings (%)",
        "Cost per 1000 Served Requests (USD)"
    ]

    st.dataframe(
        comparison[financial_columns].round(4),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Detailed Cost Breakdown")

    st.dataframe(
        cost_breakdown.round(4),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Pricing Sources")

    pricing_records = []

    for strategy, summary in summaries.items():

        metadata = summary["pricing_metadata"]

        pricing_records.append({
            "Scaling Strategy": strategy,
            "EC2 Instance": summary["instance_type"],
            "Region": summary["region"],
            "EC2 Hourly Rate (USD)": (
                summary["ec2_hourly_rate"]
            ),
            "EC2 Pricing Source": (
                summary["ec2_pricing_source"]
            ),
            "Load Balancer Enabled": (
                metadata["load_balancer"]["enabled"]
            ),
            "Monthly Monitoring (USD)": (
                metadata["monitoring_monthly_cost"]
            ),
            "Monthly Scaling Charge (USD)": (
                metadata["autoscaling_monthly_cost"]
            )
        })

    st.dataframe(
        pd.DataFrame(pricing_records),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# TAB 4: PERFORMANCE ANALYSIS
# =========================================================

with performance_tab:

    st.header("Performance Analysis")

    st.markdown(
        "Cost savings are evaluated alongside "
        "request success, utilization and capacity limits."
    )

    performance_day = st.selectbox(
        "Select simulation day",
        sorted(
            report["hourly_demand"]["Day"].unique()
        ),
        key="performance_day"
    )

    performance_data = hourly[
        hourly["Day"] == performance_day
    ]

    fig = px.line(
        performance_data,
        x="Hour of Day",
        y="Estimated Utilization (%)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        markers=True,
        title="Hourly Infrastructure Utilization"
    )

    fig.add_hline(
        y=target_utilization,
        line_dash="dash",
        annotation_text="Target utilization"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    fig = px.line(
        performance_data,
        x="Hour of Day",
        y="Demand Pressure (%)",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        markers=True,
        title="Hourly Demand Pressure"
    )

    fig.add_hline(
        y=100,
        line_dash="dash",
        annotation_text="Maximum capacity"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Unmet Requests")

    fig = px.bar(
        daily,
        x="Day",
        y="Unmet Requests",
        color="Scaling Strategy",
        color_discrete_map=STRATEGY_COLORS,
        barmode="group"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    performance_columns = [
        "Scaling Strategy",
        "Average Utilization (%)",
        "Peak Utilization (%)",
        "Served Requests",
        "Unmet Requests",
        "Request Success (%)",
        "Target Exceeded Hours",
        "Overloaded Hours",
        "Scaling Limit Hours",
        "Performance Status"
    ]

    st.dataframe(
        comparison[performance_columns].round(4),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Performance Evaluation Details")

    for strategy in STRATEGIES:

        evaluation = recommendation[
            "performance_results"
        ][strategy]

        with st.expander(
            f"{strategy} — "
            f"{evaluation['performance_status']}"
        ):

            if evaluation["performance_eligible"]:

                st.success(
                    "Meets the configured simulated "
                    "performance requirements."
                )

            else:

                st.error(
                    "Does not meet the configured "
                    "performance requirements."
                )

            for reason in evaluation["failure_reasons"]:

                st.write(f"- {reason}")

            for warning in evaluation["warnings"]:

                st.warning(warning)

    st.subheader("Performance Violation History")

    violations = report["performance_violations"]

    if violations.empty:

        st.success(
            "No performance violations were recorded."
        )

    else:

        st.dataframe(
            violations.round(4),
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# TAB 5: FORECAST ANALYSIS
# =========================================================

with forecast_tab:

    st.header("Scheduled Scaling Forecast Analysis")

    scheduled_summary = summaries[
        "Scheduled Scaling"
    ]

    st.caption(
        f"Forecast mode: {report['forecast_mode']} | "
        f"Source: {scheduled_summary['forecast_source']}"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Actual Requests",
        f"{forecast['Hourly Requests'].sum():,}"
    )

    col2.metric(
        "Forecast Requests",
        f"{forecast['Forecast Hourly Requests'].sum():,}"
    )

    col3.metric(
        "Weighted Forecast Error",
        percentage(
            scheduled_summary[
                "weighted_absolute_percentage_error"
            ]
        )
    )

    col4.metric(
        "Scheduled Unmet Requests",
        f"{scheduled_summary['unmet_requests']:,}"
    )

    if report["forecast_mode"] == "Perfect Forecast":

        st.warning(
            "Perfect forecasting is a theoretical "
            "benchmark, not a production forecasting model."
        )

    daily_forecast = forecast.groupby(
        "Day",
        as_index=False
    ).agg({
        "Hourly Requests": "sum",
        "Forecast Hourly Requests": "sum",
        "Buffered Forecast Requests": "sum"
    })

    daily_forecast = daily_forecast.rename(
        columns={
            "Hourly Requests": "Actual Demand",
            "Forecast Hourly Requests": "Forecast Demand",
            "Buffered Forecast Requests": "Buffered Forecast"
        }
    )

    fig = px.line(
        daily_forecast,
        x="Day",
        y=[
            "Actual Demand",
            "Forecast Demand",
            "Buffered Forecast"
        ],
        markers=True,
        title="Daily Actual vs Forecast Demand"
    )

    fig.update_layout(
        yaxis_title="Requests",
        legend_title="Demand Type"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    forecast_day = st.selectbox(
        "Select simulation day",
        sorted(forecast["Day"].unique()),
        key="forecast_day"
    )

    day_forecast = forecast[
        forecast["Day"] == forecast_day
    ]

    fig = px.line(
        day_forecast,
        x="Hour of Day",
        y=[
            "Hourly Requests",
            "Forecast Hourly Requests",
            "Buffered Forecast Requests"
        ],
        markers=True,
        title="Hourly Forecast Accuracy"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    fig = px.line(
        day_forecast,
        x="Hour of Day",
        y=[
            "Required Instances",
            "Scheduled Required Instances",
            "Provisioned Instances"
        ],
        markers=True,
        line_shape="hv",
        title="Forecast-Based Capacity Planning"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Forecast Error Details")

    st.dataframe(
        forecast.round(4),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# TAB 6: DATA AND EXPORTS
# =========================================================

with exports_tab:

    st.header("Data and Exports")

    col1, col2 = st.columns(2)

    if report["financial_integrity_verified"]:

        col1.success("Financial integrity verified")

    if report["workload_integrity_verified"]:

        col2.success("Workload integrity verified")

    st.subheader("Export Scaling Analysis")

    export_datasets = {
        "Strategy Comparison": (
            comparison,
            "scaling_strategy_comparison.csv"
        ),
        "Hourly Workload Demand": (
            report["hourly_demand"],
            "scaling_hourly_demand.csv"
        ),
        "Combined Hourly Results": (
            hourly,
            "scaling_hourly_results.csv"
        ),
        "Combined Daily Results": (
            daily,
            "scaling_daily_results.csv"
        ),
        "Cost Breakdown": (
            cost_breakdown,
            "scaling_cost_breakdown.csv"
        ),
        "Scaling Events": (
            report["scaling_events"],
            "scaling_events.csv"
        ),
        "Performance Violations": (
            report["performance_violations"],
            "scaling_performance_violations.csv"
        ),
        "Forecast Demand": (
            report["forecast_demand"],
            "scaling_forecast_demand.csv"
        ),
        "Forecast Analysis": (
            forecast,
            "scaling_forecast_analysis.csv"
        )
    }

    for label, dataset in export_datasets.items():

        dataframe, filename = dataset

        col1, col2 = st.columns([2, 1])

        col1.write(
            f"**{label}** — {len(dataframe):,} records"
        )

        with col2:

            download_csv(
                f"Download {label}",
                dataframe,
                filename
            )

    st.divider()

    st.subheader("Raw Data Preview")

    preview_name = st.selectbox(
        "Select dataset",
        list(export_datasets.keys())
    )

    preview = export_datasets[
        preview_name
    ][0]

    st.dataframe(
        preview,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Active Configuration")

    st.json(parameters)

    st.subheader("Scaling Assumptions")

    with st.expander("View assumptions"):

        st.json(report["assumptions"])

    st.subheader("Limitations and Considerations")

    for warning in report["warnings"]:

        st.warning(warning)


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

st.divider()

st.caption(
    "Cloud FinOps Platform | Module 12 — "
    "Scaling Cost Analysis | Academic Simulation"
)