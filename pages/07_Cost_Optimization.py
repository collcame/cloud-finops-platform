"""Cloud cost optimization workspace."""


import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services.ui_theme import (
    apply_theme,
    page_header,
    style_chart,
    CHART_COLORS,
)

from services.optimization_engine import (
    load_optimization_resources,
    run_optimization_analysis,
)

from services.optimization_service import (
    load_optimization_assumptions,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Cost Optimization",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    title="Cost optimization",
    description=(
        "Identify savings opportunities, evaluate implementation "
        "risk and build a financially optimized infrastructure plan."
    ),
    section="Infrastructure optimization / Cost optimization",
)


# ---------------------------------------------------------
# Load Dataset and Assumptions
# ---------------------------------------------------------

try:

    dataset = load_optimization_resources()

    assumptions = load_optimization_assumptions()

except (OSError, ValueError, KeyError) as error:

    st.error(f"Unable to load optimization data: {error}")

    st.stop()


# ---------------------------------------------------------
# Optimization Controls
# ---------------------------------------------------------

with st.container(border=True):
    st.subheader("Optimization configuration")

    control_col1, control_col2, control_col3 = st.columns(3)

    with control_col1:

        maximum_risk = st.selectbox(
            "Maximum implementation risk",
            ["Low", "Medium", "High"],
            index=1,
            help=(
                "Recommendations exceeding this risk level "
                "will be excluded from the selected plan."
            ),
        )

    with control_col2:

        monthly_budget = st.number_input(
            "Monthly budget (USD)",
            min_value=1.0,
            value=float(dataset["monthly_budget"]),
            step=100.0,
        )

    with control_col3:

        st.metric(
            "Cost reduction target",
            f"{assumptions['optimization_target_percentage']}%",
        )

    dataset["monthly_budget"] = monthly_budget

    st.caption(
        f"Organization: {dataset['organization']} | "
        f"Reference region: {dataset['region']}"
    )

    st.caption(
        "Synthetic infrastructure evidence · Cached Floci pricing · "
        "Illustrative assumptions · Production validation required"
    )


# ---------------------------------------------------------
# Run Optimization Analysis
# ---------------------------------------------------------

try:

    with st.spinner(
        "Evaluating cloud optimization opportunities..."
    ):

        result = run_optimization_analysis(
            maximum_implementation_risk=maximum_risk,
            dataset=dataset,
        )

except (ValueError, KeyError, OSError) as error:

    st.error(f"Optimization analysis failed: {error}")

    st.stop()


recommendations = result["recommendations"]

selected = result["selected_recommendations"]

inventory = result["resource_inventory"]

service_summary = result["service_summary"]

department_summary = result["department_summary"]


# ---------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------

st.caption("Optimization results")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Current monthly cost",
    f"${result['baseline_monthly_cost']:,.2f}",
)

col2.metric(
    "Optimized monthly cost",
    f"${result['optimized_monthly_cost']:,.2f}",
    delta=f"-${result['monthly_savings']:,.2f}",
    delta_color="inverse",
)

col3.metric(
    "Monthly savings",
    f"${result['monthly_savings']:,.2f}",
)

col4.metric(
    "Cost reduction",
    f"{result['savings_percentage']:.2f}%",
)

with st.expander("Additional financial metrics"):
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Annualized savings",
        f"${result['annual_savings']:,.2f}",
    )

    col2.metric(
        "First-year net savings",
        f"${result['first_year_net_savings']:,.2f}",
    )

    col3.metric(
        "Transition costs",
        f"${result['transition_costs']:,.2f}",
    )

    col4.metric(
        "Selected recommendations",
        f"{result['selected_count']}",
    )

budget_panel, target_panel = st.columns(2)

with budget_panel:
    with st.container(border=True):
        st.subheader("Budget compliance")

        budget_col1, budget_col2 = st.columns(2)

        budget_col1.metric(
            "Monthly budget",
            f"${result['monthly_budget']:,.2f}",
        )

        budget_col2.metric(
            "Current utilization",
            f"{result['current_budget_utilization']:.2f}%",
        )

        st.metric(
            "Optimized utilization",
            f"{result['optimized_budget_utilization']:.2f}%",
        )

        if result["currently_over_budget"]:

            st.warning(
                f"Current infrastructure exceeds the monthly "
                f"budget by "
                f"${abs(result['current_budget_variance']):,.2f}."
            )

        else:

            st.success(
                "Current infrastructure is within the monthly budget."
            )

        if result["optimized_within_budget"]:

            st.success(
                f"The selected optimization plan is within budget, "
                f"with "
                f"${result['optimized_budget_variance']:,.2f} "
                f"in remaining monthly budget."
            )

        else:

            st.warning(
                f"The optimized infrastructure remains "
                f"${abs(result['optimized_budget_variance']):,.2f} "
                f"over budget."
            )

with target_panel:
    with st.container(border=True):
        st.subheader("Cost reduction target")

        target_col1, target_col2 = st.columns(2)

        target_col1.metric(
            "Required savings",
            f"${result['target_monthly_savings']:,.2f}",
        )

        target_col2.metric(
            "Achieved savings",
            f"${result['monthly_savings']:,.2f}",
        )

        st.metric(
            "Additional savings required",
            f"${result['remaining_target_savings']:,.2f}",
        )

        target_progress = min(
            1.0,
            max(
                0.0,
                result["target_progress_percentage"] / 100,
            ),
        )

        st.progress(target_progress)

        st.caption(
            f"Target progress: "
            f"{result['target_progress_percentage']:.2f}%"
        )

        if result["target_achieved"]:

            st.success(
                f"The modeled optimization plan achieves "
                f"a {result['savings_percentage']:.2f}% "
                f"cost reduction, meeting or exceeding the "
                f"{result['target_percentage']}% target."
            )

        else:

            st.warning(
                f"The selected risk tolerance does not achieve "
                f"the {result['target_percentage']}% "
                f"cost reduction target."
            )

(
    overview_tab,
    plan_tab,
    recommendations_tab,
    inventory_tab,
    risk_tab,
    exports_tab,
) = st.tabs([
    "Expenditure",
    "Optimization plan",
    "All recommendations",
    "Resource inventory",
    "Risk analysis",
    "Exports & methodology",
])

with overview_tab:
    with st.container(border=True):
        st.subheader("Expenditure overview")

        cost_comparison = pd.DataFrame({
            "Scenario": [
                "Current Infrastructure",
                "Optimized Infrastructure",
            ],
            "Monthly Cost (USD)": [
                result["baseline_monthly_cost"],
                result["optimized_monthly_cost"],
            ],
        })

        cost_figure = px.bar(
            cost_comparison,
            x="Scenario",
            y="Monthly Cost (USD)",
            color="Scenario",
            color_discrete_map={
                "Current Infrastructure": "#94A3B8",
                "Optimized Infrastructure": "#16805B",
            },
            text_auto=".2f",
            title="Current vs Optimized Monthly Expenditure",
        )

        cost_figure.add_hline(
            y=result["monthly_budget"],
            line_dash="dash",
            line_color="red",
            annotation_text="Monthly Budget",
        )

        cost_figure.add_hline(
            y=(
                result["baseline_monthly_cost"]
                - result["target_monthly_savings"]
            ),
            line_dash="dot",
            line_color="green",
            annotation_text="Cost Reduction Target",
        )

        cost_figure.update_layout(
            showlegend=False,
            yaxis_tickprefix="$",
        )

        st.plotly_chart(
            style_chart(cost_figure, height=340),
            width="stretch",
        )

    with st.container(border=True):
        st.subheader("Expenditure by service")

        service_chart_data = service_summary.melt(
            id_vars=["Service"],
            value_vars=[
                "Monthly Cost (USD)",
                "Optimized Monthly Cost (USD)",
            ],
            var_name="Cost Scenario",
            value_name="Cost (USD)",
        )

        service_figure = px.bar(
            service_chart_data,
            x="Service",
            y="Cost (USD)",
            color="Cost Scenario",
            color_discrete_map={
                "Monthly Cost (USD)": "#94A3B8",
                "Optimized Monthly Cost (USD)": "#4774B6",
            },
            barmode="group",
            title="Monthly Expenditure by Cloud Service",
        )

        service_figure.update_layout(
            yaxis_tickprefix="$",
        )

        st.plotly_chart(
            style_chart(service_figure, height=340),
            width="stretch",
        )

        st.dataframe(
            service_summary.round(2),
            width="stretch",
            hide_index=True,
        )

    with st.container(border=True):
        st.subheader("Expenditure by department")

        department_chart_data = department_summary.melt(
            id_vars=["Department"],
            value_vars=[
                "Monthly Cost (USD)",
                "Optimized Monthly Cost (USD)",
            ],
            var_name="Cost Scenario",
            value_name="Cost (USD)",
        )

        department_figure = px.bar(
            department_chart_data,
            x="Department",
            y="Cost (USD)",
            color="Cost Scenario",
            color_discrete_map={
                "Monthly Cost (USD)": "#94A3B8",
                "Optimized Monthly Cost (USD)": "#4774B6",
            },
            barmode="group",
            title="Monthly Expenditure by Department",
        )

        department_figure.update_layout(
            yaxis_tickprefix="$",
        )

        st.plotly_chart(
            style_chart(department_figure, height=340),
            width="stretch",
        )

        st.dataframe(
            department_summary.round(2),
            width="stretch",
            hide_index=True,
        )

with plan_tab:
    with st.container(border=True):
        st.subheader("Selected optimization plan")

        st.markdown(
            """
            The selected plan contains the highest-saving eligible
            recommendation from each independent conflict group,
            subject to the configured implementation risk tolerance.
            Overlapping savings are not counted more than once.
            """
        )

        if selected.empty:

            st.warning(
                "No recommendations satisfy the current "
                "eligibility and risk requirements."
            )

        else:

            selected_columns = [
                "Resource Name",
                "Category",
                "Recommendation",
                "Current Monthly Cost (USD)",
                "Optimized Monthly Cost (USD)",
                "Monthly Savings (USD)",
                "Annual Savings (USD)",
                "Savings (%)",
                "Priority",
                "Implementation Risk",
            ]

            st.dataframe(
                selected[selected_columns].round(2),
                width="stretch",
                hide_index=True,
            )

            savings_chart = selected.sort_values(
                "Monthly Savings (USD)",
                ascending=True,
            )

            savings_figure = px.bar(
                savings_chart,
                x="Monthly Savings (USD)",
                y="Resource Name",
                color="Implementation Risk",
                color_discrete_map={
                    "Low": "#16805B",
                    "Medium": "#4774B6",
                    "High": "#D97706",
                },
                orientation="h",
                text_auto=".2f",
                title="Selected Monthly Savings by Resource",
                hover_data=["Recommendation", "Priority"],
            )

            savings_figure.update_layout(
                xaxis_tickprefix="$",
                height=450,
            )

            st.plotly_chart(
                style_chart(savings_figure, height=450),
                width="stretch",
            )

            category_savings = (
                selected.groupby(
                    "Category",
                    as_index=False,
                )["Monthly Savings (USD)"]
                .sum()
            )

            category_savings_figure = px.pie(
                category_savings,
                names="Category",
                values="Monthly Savings (USD)",
                hole=0.4,
                title="Selected Savings by Optimization Category",
                color_discrete_sequence=CHART_COLORS,
            )

            st.plotly_chart(
                style_chart(category_savings_figure, height=340),
                width="stretch",
            )

    with st.container(border=True):
        st.subheader("Implementation recommendations")

        for _, recommendation in selected.iterrows():

            label = (
                f"{recommendation['Priority']} Priority | "
                f"{recommendation['Resource Name']} | "
                f"${recommendation['Monthly Savings (USD)']:,.2f}"
                f"/month"
            )

            with st.expander(label):

                st.markdown(
                    f"### {recommendation['Recommendation']}"
                )

                st.write(
                    f"**Resource:** "
                    f"{recommendation['Resource ID']}"
                )

                st.write(
                    f"**Department:** "
                    f"{recommendation['Department']}"
                )

                st.write(
                    f"**Category:** "
                    f"{recommendation['Category']}"
                )

                detail_col1, detail_col2, detail_col3 = st.columns(3)

                detail_col1.metric(
                    "Current monthly cost",
                    f"${recommendation['Current Monthly Cost (USD)']:,.2f}",
                )

                detail_col2.metric(
                    "Optimized monthly cost",
                    f"${recommendation['Optimized Monthly Cost (USD)']:,.2f}",
                )

                detail_col3.metric(
                    "Monthly savings",
                    f"${recommendation['Monthly Savings (USD)']:,.2f}",
                )

                st.markdown("**Justification**")

                st.write(recommendation["Justification"])

                st.markdown("**Performance Considerations**")

                st.write(
                    recommendation["Performance Considerations"]
                )

                st.write(
                    f"**Implementation Risk:** "
                    f"{recommendation['Implementation Risk']}"
                )

                st.write(
                    f"**Pricing Source:** "
                    f"{recommendation['Pricing Source']}"
                )

                st.write(
                    f"**Evidence Source:** "
                    f"{recommendation['Evidence Source']}"
                )

                st.write(
                    f"**Selection Reason:** "
                    f"{recommendation['Selection Reason']}"
                )

                # Display category-specific evidence.

                evidence_fields = {
                    "EC2 Rightsizing": [
                        "Current Instance Type",
                        "Candidate Instance Type",
                        "Current CPU Utilization (%)",
                        "Current Memory Utilization (%)",
                        "Projected CPU Utilization (%)",
                        "Projected Memory Utilization (%)",
                        "Observation Days",
                    ],
                    "Reserved Instances": [
                        "Instance Type",
                        "Pricing Model",
                        "Discount (%)",
                        "Commitment (Years)",
                        "Total Commitment Cost (USD)",
                        "Monthly Usage Hours",
                        "Monthly Billable Hours",
                        "Expected Workload Months",
                    ],
                    "Savings Plans": [
                        "Instance Type",
                        "Pricing Model",
                        "Discount (%)",
                        "Commitment (Years)",
                        "Total Commitment Cost (USD)",
                        "Monthly Usage Hours",
                        "Monthly Billable Hours",
                        "Expected Workload Months",
                    ],
                    "Spot Instances": [
                        "Instance Type",
                        "Pricing Model",
                        "Discount (%)",
                        "Interruption Tolerant",
                        "Monthly Usage Hours",
                    ],
                    "S3 Storage Optimization": [
                        "Current Storage Class",
                        "Candidate Storage Class",
                        "Total Storage (GB)",
                        "Infrequent Storage (GB)",
                        "Monthly Retrieval Cost (USD)",
                        "Transition Cost (USD)",
                        "First Year Savings (USD)",
                        "Payback Period (Months)",
                        "Expected Retention (Days)",
                        "Immediate Access Required",
                    ],
                    "Lambda Optimization": [
                        "Monthly Invocations",
                        "Current Memory (MB)",
                        "Candidate Memory (MB)",
                        "Current Duration (ms)",
                        "Candidate Duration (ms)",
                        "Duration Change (%)",
                        "Current GB-Seconds",
                        "Candidate GB-Seconds",
                        "Benchmark Validated",
                    ],
                    "Infrastructure Scaling": [
                        "Workload Scenario",
                        "Fixed Instance Count",
                        "Average Scaled Instances",
                        "Peak Scaled Instances",
                        "Peak Required Instances",
                        "Additional Scaling Cost (USD)",
                        "Total Requests",
                        "Served Requests",
                        "Unmet Requests",
                        "Request Success Rate (%)",
                        "Peak Utilization (%)",
                        "Scaling Limit Days",
                        "Target Exceeded Days",
                    ],
                }

                fields = evidence_fields.get(
                    recommendation["Category"],
                    [],
                )

                evidence = []

                for field in fields:

                    if (
                        field in recommendation.index
                        and pd.notna(recommendation[field])
                    ):

                        value = recommendation[field]

                        if isinstance(value, float):

                            value = f"{value:,.2f}"

                        evidence.append({
                            "Evidence": field,
                            "Value": str(value),
                        })

                if evidence:

                    st.markdown("**Supporting Optimization Evidence**")

                    st.dataframe(
                        pd.DataFrame(evidence),
                        width="stretch",
                        hide_index=True,
                    )

with recommendations_tab:
    with st.container(border=True):
        st.subheader("Recommendation overview")

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric(
            "Generated",
            result["total_recommendations"],
        )

        col2.metric(
            "Selected",
            result["selected_count"],
        )

        col3.metric(
            "Alternatives",
            result["alternative_count"],
        )

        col4.metric(
            "Ineligible",
            result["ineligible_count"],
        )

        col5.metric(
            "Risk excluded",
            result["risk_excluded_count"],
        )

        if not recommendations.empty:

            chart_col1, chart_col2 = st.columns(2)

            status_counts = (
                recommendations["Selection Status"]
                .value_counts()
                .rename_axis("Selection Status")
                .reset_index(name="Count")
            )

            with chart_col1:

                status_figure = px.pie(
                    status_counts,
                    names="Selection Status",
                    values="Count",
                    hole=0.45,
                    title="Recommendation Selection Status",
                )

                st.plotly_chart(
                    style_chart(status_figure, height=340),
                    width="stretch",
                )

            with chart_col2:

                category_counts = (
                    recommendations.groupby(
                        ["Category", "Selection Status"],
                        as_index=False,
                    )
                    .size()
                    .rename(columns={"size": "Count"})
                )

                category_figure = px.bar(
                    category_counts,
                    x="Count",
                    y="Category",
                    color="Selection Status",
                    orientation="h",
                    title="Recommendations by Category",
                )

                st.plotly_chart(
                    style_chart(category_figure, height=340),
                    width="stretch",
                )

    with st.container(border=True):
        st.subheader("Explore recommendations")

        if not recommendations.empty:

            filter_col1, filter_col2, filter_col3 = st.columns(3)

            with filter_col1:

                category_filter = st.multiselect(
                    "Optimization Categories",
                    sorted(
                        recommendations["Category"].unique()
                    ),
                    default=[],
                )

            with filter_col2:

                status_filter = st.multiselect(
                    "Selection Status",
                    sorted(
                        recommendations["Selection Status"].unique()
                    ),
                    default=[],
                )

            with filter_col3:

                department_filter = st.multiselect(
                    "Departments",
                    sorted(
                        recommendations["Department"].unique()
                    ),
                    default=[],
                )

            filtered = recommendations.copy()

            if category_filter:

                filtered = filtered[
                    filtered["Category"].isin(category_filter)
                ]

            if status_filter:

                filtered = filtered[
                    filtered["Selection Status"].isin(status_filter)
                ]

            if department_filter:

                filtered = filtered[
                    filtered["Department"].isin(department_filter)
                ]

            st.caption(
                f"Displaying {len(filtered)} of "
                f"{len(recommendations)} recommendations."
            )

            display_columns = [
                "Resource Name",
                "Category",
                "Recommendation",
                "Monthly Savings (USD)",
                "Savings (%)",
                "Priority",
                "Implementation Risk",
                "Eligible",
                "Selection Status",
                "Eligibility Restrictions",
                "Selection Reason",
            ]

            available_columns = [
                column
                for column in display_columns
                if column in filtered.columns
            ]

            st.dataframe(
                filtered[available_columns].round(2),
                width="stretch",
                hide_index=True,
            )

            st.download_button(
                "Download Filtered Recommendations (CSV)",
                data=filtered.to_csv(index=False),
                file_name="filtered_optimization_recommendations.csv",
                mime="text/csv",
            )

with inventory_tab:
    with st.container(border=True):
        st.subheader("Infrastructure inventory")

        coverage_col1, coverage_col2, coverage_col3 = st.columns(3)

        coverage_col1.metric(
            "Infrastructure Resources",
            result["resource_count"],
        )

        coverage_col2.metric(
            "Analyzed Monthly Expenditure",
            f"${result['analyzed_baseline_cost']:,.2f}",
        )

        coverage_col3.metric(
            "Unanalyzed Monthly Expenditure",
            f"${result['unanalyzed_baseline_cost']:,.2f}",
        )

        coverage = (
            result["analyzed_baseline_cost"]
            / result["baseline_monthly_cost"]
            * 100
        )

        st.progress(
            min(1.0, max(0.0, coverage / 100))
        )

        st.caption(
            f"Optimization recommendation coverage: "
            f"{coverage:.2f}% of baseline expenditure."
        )

        st.dataframe(
            inventory.round(2),
            width="stretch",
            hide_index=True,
        )

        st.caption(
            "Resources outside the supported optimization "
            "algorithms remain part of the infrastructure "
            "baseline and retain their original costs."
        )

with risk_tab:
    with st.container(border=True):
        st.subheader("Risk tolerance comparison")

        st.markdown(
            """
            Compare alternative optimization strategies to
            determine how implementation risk influences
            achievable cost savings.
            """
        )

        risk_rows = []

        try:

            for risk in ["Low", "Medium", "High"]:

                if risk == maximum_risk:

                    analysis = result

                else:

                    analysis = run_optimization_analysis(
                        maximum_implementation_risk=risk,
                        dataset=dataset,
                    )

                risk_rows.append({
                    "Maximum Risk": risk,
                    "Selected Recommendations": (
                        analysis["selected_count"]
                    ),
                    "Monthly Savings (USD)": (
                        analysis["monthly_savings"]
                    ),
                    "Optimized Monthly Cost (USD)": (
                        analysis["optimized_monthly_cost"]
                    ),
                    "Annual Savings (USD)": (
                        analysis["annual_savings"]
                    ),
                    "Cost Reduction (%)": (
                        analysis["savings_percentage"]
                    ),
                    "Target Achieved": (
                        analysis["target_achieved"]
                    ),
                    "Within Budget": (
                        analysis["optimized_within_budget"]
                    ),
                })

        except (ValueError, KeyError, OSError) as error:

            st.warning(
                f"Risk comparison could not be completed: {error}"
            )

        risk_comparison = pd.DataFrame(risk_rows)

        if not risk_comparison.empty:

            st.dataframe(
                risk_comparison.round(2),
                width="stretch",
                hide_index=True,
            )

            risk_figure = go.Figure()

            risk_figure.add_trace(
                go.Bar(
                    x=risk_comparison["Maximum Risk"],
                    y=risk_comparison["Cost Reduction (%)"],
                    text=[
                        f"{value:.2f}%"
                        for value in risk_comparison[
                            "Cost Reduction (%)"
                        ]
                    ],
                    textposition="auto",
                    name="Cost Reduction",
                )
            )

            risk_figure.add_hline(
                y=result["target_percentage"],
                line_dash="dash",
                line_color="green",
                annotation_text="Required Cost Reduction",
            )

            risk_figure.update_layout(
                title="Cost Reduction by Risk Tolerance",
                xaxis_title="Maximum Implementation Risk",
                yaxis_title="Cost Reduction (%)",
                yaxis_ticksuffix="%",
            )

            st.plotly_chart(
                style_chart(risk_figure, height=340),
                width="stretch",
            )

            qualifying = risk_comparison[
                risk_comparison["Target Achieved"]
                & risk_comparison["Within Budget"]
            ]

            if not qualifying.empty:

                preferred = qualifying.iloc[0]

                st.success(
                    f"The lowest evaluated risk tolerance that "
                    f"satisfies both the cost reduction target "
                    f"and monthly budget is "
                    f"{preferred['Maximum Risk']}. "
                    f"This strategy provides a modeled "
                    f"{preferred['Cost Reduction (%)']:.2f}% "
                    f"cost reduction."
                )

            else:

                st.warning(
                    "None of the evaluated risk tolerance settings "
                    "satisfy both financial objectives."
                )

with exports_tab:
    with st.container(border=True):
        st.subheader("Export optimization results")

        export_col1, export_col2, export_col3 = st.columns(3)

        with export_col1:

            st.download_button(
                "Download All Recommendations",
                data=recommendations.to_csv(index=False),
                file_name="all_optimization_recommendations.csv",
                mime="text/csv",
            )

        with export_col2:

            st.download_button(
                "Download Selected Optimization Plan",
                data=selected.to_csv(index=False),
                file_name="selected_optimization_plan.csv",
                mime="text/csv",
                disabled=selected.empty,
            )

        with export_col3:

            st.download_button(
                "Download Resource Inventory",
                data=inventory.to_csv(index=False),
                file_name="optimization_resource_inventory.csv",
                mime="text/csv",
            )

        export_col4, export_col5, export_col6 = st.columns(3)

        with export_col4:

            st.download_button(
                "Download Service Summary",
                data=service_summary.to_csv(index=False),
                file_name="optimization_service_summary.csv",
                mime="text/csv",
            )

        with export_col5:

            st.download_button(
                "Download Department Summary",
                data=department_summary.to_csv(index=False),
                file_name="optimization_department_summary.csv",
                mime="text/csv",
            )

        with export_col6:

            st.download_button(
                "Download Risk Comparison",
                data=risk_comparison.to_csv(index=False),
                file_name="optimization_risk_comparison.csv",
                mime="text/csv",
                disabled=risk_comparison.empty,
            )

        summary_fields = [
            "organization",
            "currency",
            "monthly_budget",
            "baseline_monthly_cost",
            "optimized_monthly_cost",
            "monthly_savings",
            "annual_savings",
            "first_year_net_savings",
            "transition_costs",
            "savings_percentage",
            "target_percentage",
            "target_achieved",
            "currently_over_budget",
            "optimized_within_budget",
            "maximum_implementation_risk",
            "total_recommendations",
            "selected_count",
        ]

        financial_summary = pd.DataFrame([
            {
                field: result[field]
                for field in summary_fields
            }
        ])

        st.download_button(
            "Download Executive Financial Summary",
            data=financial_summary.to_csv(index=False),
            file_name="optimization_executive_summary.csv",
            mime="text/csv",
        )

    with st.container(border=True):
        st.subheader("Methodology and assumptions")

        with st.expander("Optimization Methodology"):

            st.markdown(
                """
                ### Optimization Categories

                1. **EC2 Rightsizing:** Evaluates CPU and memory
                   utilization and projected resource capacity.

                2. **Reserved Instances:** Evaluates predictable
                   workloads and commitment-based pricing.

                3. **Savings Plans:** Estimates potential savings
                   using simplified commitment assumptions.

                4. **Spot Instances:** Evaluates interruption-tolerant
                   workloads.

                5. **S3 Storage Optimization:** Evaluates storage
                   access frequency, object age, retention,
                   retrieval costs, and transition costs.

                6. **Lambda Optimization:** Compares memory
                   configurations, execution duration, and
                   benchmark validation evidence.

                7. **Infrastructure Scaling:** Compares fixed
                   capacity with simulated workload-based scaling,
                   including additional scaling costs.

                ### Recommendation Selection

                Recommendations must satisfy financial and
                performance-related eligibility rules.

                Eligible recommendations are filtered by
                implementation risk and grouped into independent
                conflict groups.

                The highest monthly savings recommendation is
                selected from each group. Equal-saving alternatives
                favor lower implementation risk.

                ### Financial Calculations

                - Monthly savings = current cost - optimized cost.
                - Annualized savings = monthly savings × 12.
                - First-year net savings deduct modeled one-time
                  storage transition costs.
                - Cost reduction is measured against the entire
                  infrastructure expenditure baseline.
                - Budget compliance is evaluated independently
                  from the percentage reduction target.
                """
            )

        with st.expander("Limitations and Production Considerations"):

            st.markdown(
                """
                - Infrastructure utilization and workload evidence
                  are synthetic demonstration data.

                - Lambda benchmark validation flags are supplied
                  by the synthetic dataset, not independently
                  verified production benchmarks.

                - Cached Floci pricing and illustrative assumptions
                  are not guaranteed current AWS production rates.

                - Reserved Instance and Savings Plan discounts
                  use simplified commitment models.

                - Spot Instance savings do not include all possible
                  interruption and recovery costs.

                - Storage optimization excludes some request,
                  retrieval, minimum object size, and early
                  deletion charges.

                - Scaling simulations assume idealized daily
                  capacity adjustments and do not fully represent
                  startup delays, failures, or intraday traffic.

                - Rightsizing estimates do not establish actual
                  application performance equivalence.

                - Annualized savings assume recurring monthly
                  savings continue throughout the year.

                - First-year net savings account for modeled
                  transition costs, but not every possible
                  implementation or migration expense.

                - The engine does not combine interacting
                  recommendations within the same conflict group.

                - All recommendations require workload testing,
                  operational review, and appropriate rollback
                  planning before production implementation.
                """
            )

        with st.expander("Optimization Assumptions"):

            st.json(assumptions)

        with st.expander("Demonstration Resource Dataset"):

            st.json(dataset)

        st.caption(
            "Cloud FinOps Platform | Module 7: "
            "Intelligent Cost Optimization Engine"
        )
