"""Cloud workload simulation workspace."""


import pandas as pd
import plotly.express as px
import streamlit as st

from services.ui_theme import (
    apply_theme,
    page_header,
    style_chart,
    CHART_COLORS,
)

from services.workload_service import (
    load_workload_scenarios,
    simulate_workload,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Workload Simulator",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    title="Workload simulator",
    description=(
        "Model changing demand, infrastructure capacity "
        "and cloud expenditure across workload scenarios."
    ),
    section="Infrastructure planning / Workload simulator",
)


# ---------------------------------------------------------
# Load Assumptions
# ---------------------------------------------------------

assumptions = load_workload_scenarios()
defaults = assumptions["default_workload"]
scenarios = assumptions["scenarios"]


# ---------------------------------------------------------
# Simulation Configuration
# ---------------------------------------------------------

with st.container(border=True):
    st.subheader("Simulation configuration")
    st.caption(
        "Configure workload demand and infrastructure capacity."
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        scenario_name = st.selectbox(
            "Workload scenario",
            options=list(scenarios.keys()),
        )

    with col2:

        daily_requests = st.number_input(
            "Baseline daily requests",
            min_value=1000,
            max_value=100000000,
            value=defaults["daily_requests"],
            step=10000,
        )

    with col3:

        simulation_days = st.number_input(
            "Simulation duration (days)",
            min_value=1,
            max_value=365,
            value=assumptions["simulation_days"],
        )

    st.caption(
        scenarios[scenario_name]["description"]
    )

    if scenario_name == "Sudden Traffic Spike":

        spike_start = scenarios[scenario_name]["spike_start_day"]

        spike_duration = scenarios[scenario_name][
            "spike_duration_days"
        ]

        st.caption(
            f"Traffic spike occurs on days "
            f"{spike_start}–"
            f"{spike_start + spike_duration - 1}."
        )

        if simulation_days < spike_start:

            st.warning(
                "The selected simulation duration ends "
                "before the traffic spike begins."
            )


    # ---------------------------------------------------------
    # Infrastructure Configuration
    # ---------------------------------------------------------

    st.subheader("Infrastructure capacity")

    col1, col2, col3 = st.columns(3)

    with col1:

        instance_type = st.selectbox(
            "EC2 instance type",
            ["t3.micro", "m5.large", "c5.large"],
            index=1,
        )

    with col2:

        operating_system = st.selectbox(
            "Operating system",
            ["Linux", "Windows"],
        )

    with col3:

        region = st.selectbox(
            "AWS region",
            [
                "us-east-1",
                "us-east-2",
                "us-west-1",
                "us-west-2",
                "eu-west-1",
                "eu-central-1",
                "ap-southeast-1",
            ],
        )

    col1, col2 = st.columns(2)

    with col1:

        requests_per_instance = st.number_input(
            "Requests per instance per hour",
            min_value=100,
            max_value=1000000,
            value=defaults[
                "requests_per_instance_per_hour"
            ],
            step=500,
        )

    with col2:

        target_utilization = st.slider(
            "Target utilization (%)",
            min_value=10,
            max_value=100,
            value=int(
                defaults["target_utilization"] * 100
            ),
            step=5,
        )

    col1, col2 = st.columns(2)

    with col1:

        minimum_instances = st.number_input(
            "Minimum instances",
            min_value=1,
            max_value=100,
            value=defaults["minimum_instances"],
        )

    with col2:

        maximum_instances = st.number_input(
            "Maximum instances",
            min_value=int(minimum_instances),
            max_value=1000,
            value=max(
                int(minimum_instances),
                defaults["maximum_instances"],
            ),
        )

    st.caption(
        "Request-processing capacity is a user-defined modeling "
        "assumption, not an AWS benchmark. Changing the instance "
        "type does not automatically change its assumed capacity."
    )


    # ---------------------------------------------------------
    # Advanced Service Configuration
    # ---------------------------------------------------------

    with st.expander(
        "Advanced service configuration",
        icon=":material/tune:",
    ):

        st.subheader("AWS Lambda")

        col1, col2, col3 = st.columns(3)

        with col1:

            lambda_memory = st.selectbox(
                "Lambda Memory (MB)",
                [128, 256, 512, 1024, 2048, 4096, 10240],
                index=2,
            )

        with col2:

            lambda_duration = st.number_input(
                "Execution Duration (ms)",
                min_value=1,
                max_value=900000,
                value=defaults["lambda_duration_ms"],
            )

        with col3:

            lambda_invocations = st.number_input(
                "Lambda Invocations per Served Request",
                min_value=0.0,
                max_value=100.0,
                value=float(
                    defaults["lambda_invocations_per_request"]
                ),
                step=0.5,
            )

        st.subheader("Amazon S3")

        col1, col2 = st.columns(2)

        with col1:

            s3_baseline_storage = st.number_input(
                "Initial S3 Storage (GB)",
                min_value=0.0,
                max_value=1000000.0,
                value=float(
                    defaults["s3_baseline_storage_gb"]
                ),
            )

        with col2:

            s3_storage_growth = st.number_input(
                "Storage Growth per 1,000 Served Requests (GB)",
                min_value=0.0,
                max_value=100.0,
                value=float(
                    defaults[
                        "s3_storage_growth_gb_per_1000_requests"
                    ]
                ),
                step=0.001,
                format="%.4f",
            )

    st.caption(
        "Synthetic workload demand · Modeled capacity · "
        "Cached Floci pricing and illustrative assumptions"
    )


# ---------------------------------------------------------
# Execute Simulation
# ---------------------------------------------------------

simulation_options = {
    "daily_requests": int(daily_requests),
    "simulation_days": int(simulation_days),
    "requests_per_instance_per_hour": (
        requests_per_instance
    ),
    "target_utilization": target_utilization / 100,
    "minimum_instances": int(minimum_instances),
    "maximum_instances": int(maximum_instances),
    "instance_type": instance_type,
    "operating_system": operating_system,
    "region": region,
    "lambda_memory_mb": lambda_memory,
    "lambda_duration_ms": lambda_duration,
    "lambda_invocations_per_request": lambda_invocations,
    "s3_baseline_storage_gb": s3_baseline_storage,
    "s3_storage_growth_gb_per_1000_requests": (
        s3_storage_growth
    ),
}

try:

    with st.spinner("Running workload simulation..."):

        result = simulate_workload(
            scenario_name,
            **simulation_options,
        )

        baseline = (
            result
            if scenario_name == "Normal Demand"
            else simulate_workload(
                "Normal Demand",
                **simulation_options,
            )
        )

except (ValueError, KeyError) as error:

    st.error(f"Simulation failed: {error}")
    st.stop()

df = result["daily_results"]
breakdown = result["cost_breakdown"]

baseline_cost = baseline["total_cost"]

cost_difference = (
    result["total_cost"] - baseline_cost
)

cost_change_percentage = (
    cost_difference / baseline_cost * 100
    if baseline_cost > 0
    else 0.0
)


# ---------------------------------------------------------
# Simulation Summary
# ---------------------------------------------------------

st.caption("Simulation results")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Estimated total cost",
    f"${result['total_cost']:,.2f}",
    delta=f"{cost_change_percentage:+.2f}% vs. normal",
    delta_color="inverse",
)

col2.metric(
    "Average daily cost",
    f"${result['average_daily_cost']:,.2f}",
)

col3.metric(
    "Peak EC2 instances",
    f"{result['peak_instances']:,}",
)

col4.metric(
    "Request success rate",
    f"{result['request_success_rate']:.2f}%",
)

with st.expander("Additional simulation metrics"):
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Requests",
        f"{result['total_requests']:,}",
    )

    col2.metric(
        "Served Requests",
        f"{result['served_requests']:,}",
    )

    col3.metric(
        "Unmet Requests",
        f"{result['unmet_requests']:,}",
    )

    col4.metric(
        "Peak modeled utilization",
        f"{result['peak_utilization']:.2f}%",
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Annualized cost",
        f"${result['annualized_cost']:,.2f}",
    )

    col2.metric(
        "Total instance hours",
        f"{result['total_instance_hours']:,}",
    )

    col3.metric(
        "Final S3 storage",
        f"{result['final_storage_gb']:,.2f} GB",
    )

    cost_per_1000 = result[
        "cost_per_1000_served_requests"
    ]

    col4.metric(
        "Cost per 1,000 requests",
        (
            f"${cost_per_1000:.4f}"
            if cost_per_1000 is not None
            else "N/A"
        ),
    )

    st.caption(
        "Annualized cost extrapolates average daily expenditure "
        "over 365 days. It is not a separate annual forecast."
    )

# ---------------------------------------------------------
# Capacity Warnings
# ---------------------------------------------------------

if result["warnings"]:

    st.subheader("Capacity and performance warnings")

    for warning in result["warnings"]:

        st.warning(warning)

else:

    st.success(
        "No modeled capacity shortages or target utilization "
        "violations were detected."
    )


(
    demand_tab,
    capacity_tab,
    cost_tab,
    storage_tab,
    comparison_tab,
    results_tab,
) = st.tabs([
    "Demand",
    "Infrastructure",
    "Costs",
    "Storage & serverless",
    "Scenario comparison",
    "Results & exports",
])

with demand_tab:
    with st.container(border=True):
        st.subheader("Demand analysis")

        fig = px.line(
            df,
            x="Day",
            y=[
                "Daily Requests",
                "Served Requests",
                "Target Daily Capacity",
                "Maximum Daily Capacity",
            ],
            title="Daily Demand vs. Infrastructure Capacity",
            labels={
                "value": "Requests",
                "variable": "Metric",
            },
            markers=True,
        )

        st.plotly_chart(
            style_chart(fig, height=340),
            width="stretch",
        )

        col1, col2 = st.columns(2)

        with col1:

            fig = px.line(
                df,
                x="Day",
                y="Demand Multiplier",
                title="Workload Demand Multiplier",
                markers=True,
            )

            fig.add_hline(
                y=1.0,
                line_dash="dash",
                annotation_text="Baseline demand",
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        with col2:

            fig = px.line(
                df,
                x="Day",
                y="Cumulative Requests",
                title="Cumulative Workload Demand",
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        if result["unmet_requests"] > 0:

            fig = px.bar(
                df,
                x="Day",
                y="Unmet Requests",
                title="Daily Unmet Requests",
                color_discrete_sequence=["#dc2626"],
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

with capacity_tab:
    with st.container(border=True):
        st.subheader("Infrastructure capacity")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Minimum instances",
            result["minimum_instances"],
        )

        col2.metric(
            "Average instances",
            f"{result['average_instances']:.2f}",
        )

        col3.metric(
            "Peak Required Instances",
            result["peak_required_instances"],
        )

        col4.metric(
            "Scaling limit days",
            result["scaling_limit_days"],
        )

        fig = px.line(
            df,
            x="Day",
            y=[
                "Required Instances",
                "Provisioned Instances",
            ],
            title="Required vs. Provisioned EC2 Instances",
            labels={
                "value": "EC2 Instances",
                "variable": "Infrastructure",
            },
            markers=True,
            line_shape="hv",
        )

        fig.update_yaxes(dtick=1)

        st.plotly_chart(
            style_chart(fig, height=340),
            width="stretch",
        )

        fig = px.line(
            df,
            x="Day",
            y=[
                "Estimated Utilization (%)",
                "Demand Pressure (%)",
            ],
            title="Infrastructure Utilization and Demand Pressure",
            labels={
                "value": "Percentage (%)",
                "variable": "Metric",
            },
            markers=True,
        )

        fig.add_hline(
            y=target_utilization,
            line_dash="dash",
            line_color="orange",
            annotation_text="Target utilization",
        )

        fig.add_hline(
            y=100,
            line_dash="dot",
            line_color="red",
            annotation_text="Maximum capacity",
        )

        st.plotly_chart(
            style_chart(fig, height=340),
            width="stretch",
        )

        st.caption(
            "Estimated utilization represents modeled request-processing "
            "capacity, not measured CPU or memory utilization. Demand "
            "pressure can exceed 100% when incoming demand exceeds "
            "available infrastructure capacity."
        )

with cost_tab:
    with st.container(border=True):
        st.subheader("Cloud expenditure")

        col1, col2 = st.columns(2)

        with col1:

            fig = px.line(
                df,
                x="Day",
                y="Daily Cost (USD)",
                title="Daily Estimated Cloud Cost",
                markers=True,
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        with col2:

            fig = px.line(
                df,
                x="Day",
                y="Cumulative Cost (USD)",
                title="Cumulative Estimated Cloud Cost",
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        fig = px.bar(
            df,
            x="Day",
            y=[
                "EC2 Cost (USD)",
                "Lambda Cost (USD)",
                "S3 Cost (USD)",
            ],
            title="Daily Cost Breakdown by Cloud Service",
            labels={
                "value": "Cost (USD)",
                "variable": "Cloud Service",
            },
            barmode="stack",
        )

        st.plotly_chart(
            style_chart(fig, height=340),
            width="stretch",
        )

        col1, col2 = st.columns(2)

        with col1:

            fig = px.pie(
                breakdown,
                names="Service",
                values="Cost (USD)",
                title="Total Cost Distribution",
                hole=0.4,
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        with col2:

            st.subheader("Service Cost Breakdown")

            st.dataframe(
                breakdown.style.format({
                    "Cost (USD)": "${:,.4f}",
                    "Cost Share (%)": "{:.2f}%",
                }),
                width="stretch",
                hide_index=True,
            )

            st.metric(
                "Peak daily cost",
                f"${result['peak_daily_cost']:,.2f}",
            )

with storage_tab:
    with st.container(border=True):
        st.subheader("Storage and serverless")

        col1, col2 = st.columns(2)

        with col1:

            fig = px.line(
                df,
                x="Day",
                y="S3 Total Storage (GB)",
                title="Accumulated S3 Storage",
                markers=True,
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        with col2:

            fig = px.bar(
                df,
                x="Day",
                y="Lambda Invocations",
                title="Daily Lambda Invocations",
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        st.metric(
            "Total Lambda invocations",
            f"{result['total_lambda_invocations']:,.0f}",
        )

with comparison_tab:
    with st.container(border=True):
        st.subheader("Scenario comparison")

        st.markdown(
            """
            Compare all workload scenarios using the same infrastructure
            configuration, pricing assumptions, and simulation duration.
            """
        )

        comparison_rows = []

        for name in scenarios:

            if name == scenario_name:

                comparison_result = result

            elif name == "Normal Demand":

                comparison_result = baseline

            else:

                comparison_result = simulate_workload(
                    name,
                    **simulation_options,
                )

            comparison_rows.append({
                "Scenario": name,
                "Total Requests": (
                    comparison_result["total_requests"]
                ),
                "Served Requests": (
                    comparison_result["served_requests"]
                ),
                "Unmet Requests": (
                    comparison_result["unmet_requests"]
                ),
                "Success Rate (%)": (
                    comparison_result["request_success_rate"]
                ),
                "Peak Instances": (
                    comparison_result["peak_instances"]
                ),
                "Peak Required Instances": (
                    comparison_result["peak_required_instances"]
                ),
                "Total Cost (USD)": (
                    comparison_result["total_cost"]
                ),
                "Average Daily Cost (USD)": (
                    comparison_result["average_daily_cost"]
                ),
                "Cost Change vs. Normal (%)": (
                    (
                        comparison_result["total_cost"]
                        - baseline_cost
                    ) / baseline_cost * 100
                    if baseline_cost > 0
                    else 0.0
                ),
            })

        comparison = pd.DataFrame(comparison_rows)

        col1, col2 = st.columns(2)

        with col1:

            fig = px.bar(
                comparison,
                x="Scenario",
                y="Total Cost (USD)",
                color="Scenario",
                color_discrete_sequence=CHART_COLORS,
                title="Estimated Cost by Workload Scenario",
                text_auto=".2f",
            )

            fig.update_layout(showlegend=False)

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        with col2:

            fig = px.bar(
                comparison,
                x="Scenario",
                y=[
                    "Peak Required Instances",
                    "Peak Instances",
                ],
                barmode="group",
                title="Peak Infrastructure Requirements",
                labels={
                    "value": "EC2 Instances",
                    "variable": "Infrastructure",
                },
            )

            st.plotly_chart(
                style_chart(fig, height=340),
                width="stretch",
            )

        st.dataframe(
            comparison.style.format({
                "Total Requests": "{:,}",
                "Served Requests": "{:,}",
                "Unmet Requests": "{:,}",
                "Success Rate (%)": "{:.2f}%",
                "Total Cost (USD)": "${:,.2f}",
                "Average Daily Cost (USD)": "${:,.4f}",
                "Cost Change vs. Normal (%)": "{:+.2f}%",
            }),
            width="stretch",
            hide_index=True,
        )

        if (comparison["Unmet Requests"] > 0).any():

            st.warning(
                "One or more scenarios have insufficient infrastructure "
                "capacity. Lower expenditure must not be interpreted "
                "as better performance or successful cost optimization."
            )

with results_tab:
    with st.container(border=True):
        st.subheader("Detailed results")

        display_columns = [
            "Day",
            "Demand Multiplier",
            "Daily Requests",
            "Served Requests",
            "Unmet Requests",
            "Required Instances",
            "Provisioned Instances",
            "Estimated Utilization (%)",
            "EC2 Cost (USD)",
            "Lambda Cost (USD)",
            "S3 Cost (USD)",
            "Daily Cost (USD)",
            "Cumulative Cost (USD)",
            "S3 Total Storage (GB)",
        ]

        st.dataframe(
            df[display_columns].style.format({
                "Demand Multiplier": "{:.3f}",
                "Daily Requests": "{:,.0f}",
                "Served Requests": "{:,.0f}",
                "Unmet Requests": "{:,.0f}",
                "Estimated Utilization (%)": "{:.2f}%",
                "EC2 Cost (USD)": "${:,.4f}",
                "Lambda Cost (USD)": "${:,.4f}",
                "S3 Cost (USD)": "${:,.4f}",
                "Daily Cost (USD)": "${:,.4f}",
                "Cumulative Cost (USD)": "${:,.4f}",
                "S3 Total Storage (GB)": "{:,.2f}",
            }),
            width="stretch",
            hide_index=True,
        )

        col1, col2 = st.columns(2)

        with col1:

            st.download_button(
                label="Download Detailed Simulation CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name=(
                    scenario_name.lower().replace(" ", "_")
                    + "_simulation.csv"
                ),
                mime="text/csv",
            )

        with col2:

            st.download_button(
                label="Download Scenario Comparison CSV",
                data=comparison.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="workload_scenario_comparison.csv",
                mime="text/csv",
            )

    with st.expander("Pricing sources", icon=":material/database:"):
        st.subheader("Pricing sources")

        pricing_sources = pd.DataFrame([
            {
                "Cost Component": "EC2 Compute",
                "Pricing Source": ", ".join(
                    df["EC2 Pricing Source"].unique()
                ),
            },
            {
                "Cost Component": "Lambda Requests",
                "Pricing Source": ", ".join(
                    df["Lambda Request Pricing Source"].unique()
                ),
            },
            {
                "Cost Component": "Lambda Execution",
                "Pricing Source": ", ".join(
                    df["Lambda Execution Pricing Source"].unique()
                ),
            },
            {
                "Cost Component": "S3 Storage",
                "Pricing Source": ", ".join(
                    df["S3 Storage Pricing Source"].unique()
                ),
            },
            {
                "Cost Component": "S3 Requests",
                "Pricing Source": ", ".join(
                    df["S3 Request Pricing Source"].unique()
                ),
            },
        ])

        st.dataframe(
            pricing_sources,
            width="stretch",
            hide_index=True,
        )

    st.subheader("Methodology")

    with st.expander("View Simulation Methodology"):

        st.markdown(
            """
            - Workload demand is generated synthetically.
            - Requests are assumed to be distributed evenly
              throughout each simulation day.
            - EC2 capacity is based on user-defined request
              throughput assumptions.
            - Instances are assumed to have equal capacity.
            - Infrastructure scaling occurs at daily intervals
              without startup delays or scaling overhead.
            - Estimated utilization represents request-processing
              utilization rather than CPU or memory utilization.
            - Lambda and S3 activity are based on served requests.
            - One S3 request is assumed per served request.
            - S3 storage accumulates throughout the simulation.
            - Storage deletion and lifecycle transitions are
              not modeled.
            - S3 storage costs use a standardized 30-day month.
            - Free tiers, network transfer, load balancing,
              additional storage charges, and retry costs
              are excluded.
            - Fallback pricing uses illustrative reference-region
              assumptions rather than verified regional prices.
            - Storage volume pricing tiers are not fully modeled.
            - Annualized costs extrapolate average daily spending.
            - Simulation results are not guarantees of actual
              infrastructure performance or AWS expenditure.
            """
        )

    with st.expander("View Default Workload Assumptions"):

        st.json(assumptions)

    with st.expander("View Current Simulation Configuration"):

        st.json(simulation_options)
