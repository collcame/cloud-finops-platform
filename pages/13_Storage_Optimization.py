import streamlit as st
import pandas as pd
import plotly.express as px

from services.storage_service import (
    load_storage_resources,
    generate_storage_optimization_report,
    simulate_storage_lifecycle,
    evaluate_backup_policy,
    get_lifecycle_policies
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Storage and Backup Optimization",
    page_icon="🗄️",
    layout="wide"
)

st.title("🗄️ Storage Lifecycle and Backup Optimization")

st.markdown(
    """
    Analyze storage consumption, evaluate lifecycle policies,
    optimize backup retention and identify cost-saving
    opportunities while preserving modeled access and
    recovery requirements.
    """
)


# ---------------------------------------------------------
# Data Loading
# ---------------------------------------------------------

@st.cache_data(ttl=300)
def load_report():
    return generate_storage_optimization_report()


try:

    report = load_report()

    inventory = load_storage_resources()

except Exception as error:

    st.error(
        f"Unable to generate storage optimization report: "
        f"{error}"
    )

    st.stop()


lifecycle = report["lifecycle"]

backup = report["backup"]

summary = report["inventory_summary"]

recommendations = report["recommendations"]

assumptions = report["assumptions"]


# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------

def money(value):
    return f"${value:,.2f}"


def number(value):
    return f"{value:,.0f}"


def percentage(value):
    return f"{value:.2f}%"


def display_table(dataframe):

    if dataframe.empty:

        st.info("No records are available.")

        return

    formatting = {}

    for column in dataframe.columns:

        if "(USD)" in column:

            formatting[column] = "${:,.2f}"

        elif "(%)" in column:

            formatting[column] = "{:.2f}%"

        elif "(GB)" in column:

            formatting[column] = "{:,.2f}"

    st.dataframe(
        dataframe.style.format(
            formatting,
            na_rep="—"
        ),
        width="stretch",
        hide_index=True
    )


def download_csv(
    dataframe,
    label,
    filename,
    key
):

    st.download_button(
        label=label,
        data=dataframe.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
        width="stretch"
    )


def cost_comparison_chart(
    dataframe,
    category,
    current_column,
    optimized_column,
    title
):

    chart_data = dataframe[
        [
            category,
            current_column,
            optimized_column
        ]
    ].copy()

    chart_data = chart_data.rename(
        columns={
            current_column: "Current Cost",
            optimized_column: "Optimized Cost"
        }
    )

    chart_data = chart_data.melt(
        id_vars=category,
        var_name="Cost Scenario",
        value_name="Monthly Cost (USD)"
    )

    figure = px.bar(
        chart_data,
        x=category,
        y="Monthly Cost (USD)",
        color="Cost Scenario",
        barmode="group",
        title=title,
        color_discrete_map={
            "Current Cost": "#64748b",
            "Optimized Cost": "#16a34a"
        }
    )

    figure.update_layout(
        legend_title_text="",
        xaxis_title=None
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

st.sidebar.header("Storage Optimization")

st.sidebar.caption(
    "Analyze lifecycle and backup policies using "
    "the demonstration inventory."
)

st.sidebar.metric(
    "Resources",
    report["total_resource_count"]
)

st.sidebar.metric(
    "Candidate Policies",
    report["candidate_policy_count"]
)

st.sidebar.metric(
    "Currency",
    report["currency"]
)

if st.sidebar.button(
    "Refresh Optimization Analysis",
    width="stretch"
):

    load_report.clear()

    st.rerun()


st.sidebar.divider()

st.sidebar.markdown("**Data source**")

st.sidebar.caption(report["data_source"])

st.sidebar.markdown("**Pricing source**")

st.sidebar.caption(
    "Cached Floci S3 pricing and illustrative "
    "storage and backup pricing assumptions."
)

st.sidebar.warning(
    "All policies are simulated. No AWS resources "
    "are modified."
)


# ---------------------------------------------------------
# Data Source Disclosure
# ---------------------------------------------------------

st.info(
    "This module uses synthetic storage and backup "
    "inventory data. Financial estimates combine "
    "cached Floci pricing with illustrative assumptions. "
    "Recovery performance requires production validation."
)


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    lifecycle_tab,
    backup_tab,
    recommendations_tab,
    financial_tab,
    exports_tab

) = st.tabs([
    "Executive Overview",
    "Storage Lifecycle Analysis",
    "Backup Optimization",
    "Optimization Recommendations",
    "Financial Analysis",
    "Data and Exports"
])


# =========================================================
# TAB 1: EXECUTIVE OVERVIEW
# =========================================================

with overview_tab:

    st.header("Executive Overview")

    st.caption(
        "Consolidated financial and operational impact "
        "of the selected storage and backup policies."
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current Monthly Cost",
        money(report["current_monthly_cost"])
    )

    col2.metric(
        "Optimized Monthly Cost",
        money(report["optimized_monthly_cost"]),
        delta=money(-report["monthly_savings"]),
        delta_color="inverse"
    )

    col3.metric(
        "Monthly Savings",
        money(report["monthly_savings"])
    )

    col4.metric(
        "Cost Reduction",
        percentage(report["savings_percentage"])
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Annual Recurring Savings",
        money(report["annual_savings"])
    )

    col2.metric(
        "First-Year Modeled Net Savings",
        money(report["first_year_net_savings"])
    )

    col3.metric(
        "Resources Optimized",
        (
            f"{report['optimized_resource_count']}"
            f"/{report['total_resource_count']}"
        )
    )

    col4.metric(
        "One-Time Transition Costs",
        money(report["transition_cost"])
    )

    if report["requirements_satisfied"]:

        st.success(
            "All selected policies satisfy the modeled "
            "storage access and backup recovery requirements."
        )

    else:

        st.warning(
            "Some resources require additional "
            "compliance remediation."
        )

    if report["financial_integrity_verified"]:

        st.caption(
            "Financial integrity verified: component, "
            "department and resource totals reconcile."
        )

    st.divider()

    st.subheader("Financial Impact by Component")

    cost_comparison_chart(
        report["component_summary"],
        category="Component",
        current_column="Current Monthly Cost (USD)",
        optimized_column="Optimized Monthly Cost (USD)",
        title="Current vs Optimized Monthly Costs"
    )

    display_table(
        report["component_summary"]
    )

    st.divider()

    st.subheader("Storage and Backup Inventory")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "S3 Storage Resources",
        summary["storage_resource_count"]
    )

    col2.metric(
        "Backup Resources",
        summary["backup_resource_count"]
    )

    col3.metric(
        "Candidate Policies Evaluated",
        report["candidate_policy_count"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total S3 Storage",
        f"{number(summary['total_storage_gb'])} GB"
    )

    col2.metric(
        "Stored Objects",
        number(summary["total_object_count"])
    )

    col3.metric(
        "Protected Backup Data",
        f"{number(summary['total_protected_data_gb'])} GB"
    )

    st.subheader("Operational Impact")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "S3 Storage Transitioned",
        f"{number(report['storage_transitioned_gb'])} GB"
    )

    col2.metric(
        "Backup Storage Reduction",
        f"{number(report['backup_storage_reduction_gb'])} GB"
    )

    col3.metric(
        "Cold Backup Storage",
        (
            f"{number(report['optimized_cold_backup_storage_gb'])}"
            " GB"
        )
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Storage Access Compliance",
        percentage(
            report["storage_access_compliance_percentage"]
        )
    )

    col2.metric(
        "Modeled Backup Recovery Compliance",
        percentage(
            report["backup_recovery_compliance_percentage"]
        )
    )

    st.divider()

    st.subheader("Highest-Value Optimization Opportunities")

    top_recommendations = report[
        "selected_recommendations"
    ].head(5)

    if not top_recommendations.empty:

        figure = px.bar(
            top_recommendations.sort_values(
                "Monthly Savings (USD)"
            ),
            x="Monthly Savings (USD)",
            y="Resource Name",
            color="Component",
            orientation="h",
            title="Top Five Monthly Savings Opportunities"
        )

        figure.update_layout(
            yaxis_title=None,
            legend_title_text=""
        )

        st.plotly_chart(
            figure,
            width="stretch"
        )


# =========================================================
# TAB 2: STORAGE LIFECYCLE ANALYSIS
# =========================================================

with lifecycle_tab:

    st.header("Storage Lifecycle Analysis")

    st.markdown(
        """
        Compare storage classes and lifecycle policies
        using object age, retrieval activity, retention
        requirements, transition charges and minimum
        billable object sizes.
        """
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current Monthly Cost",
        money(lifecycle["current_monthly_cost"])
    )

    col2.metric(
        "Optimized Monthly Cost",
        money(lifecycle["optimized_monthly_cost"])
    )

    col3.metric(
        "Monthly Savings",
        money(lifecycle["monthly_savings"])
    )

    col4.metric(
        "Cost Reduction",
        percentage(lifecycle["savings_percentage"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Transitioned Storage",
        f"{number(lifecycle['transitioned_storage_gb'])} GB"
    )

    col2.metric(
        "Transition Costs",
        money(lifecycle["transition_cost"])
    )

    col3.metric(
        "First-Year Net Savings",
        money(lifecycle["first_year_net_savings"])
    )

    st.subheader("Storage Class Pricing")

    storage_class_records = []

    for name, details in assumptions[
        "storage_classes"
    ].items():

        storage_class_records.append({
            "Storage Class": name,
            "Display Name": details["display_name"],
            "Storage Rate (USD/GB-Month)": details[
                "storage_per_gb_month"
            ],
            "Retrieval Rate (USD/GB)": details[
                "retrieval_per_gb"
            ],
            "Minimum Storage Days": details[
                "minimum_storage_days"
            ],
            "Minimum Object Size (KB)": details[
                "minimum_billable_object_size_kb"
            ],
            "Immediate Access": details[
                "immediate_access"
            ]
        })

    storage_class_table = pd.DataFrame(
        storage_class_records
    )

    st.caption(
        "Illustrative reference rates. Eligible S3 "
        "Standard calculations use cached Floci prices."
    )

    st.dataframe(
        storage_class_table,
        width="stretch",
        hide_index=True
    )

    st.divider()

    st.subheader("Resource-Level Lifecycle Analysis")

    storage_options = {
        resource["resource_id"]: resource
        for resource in inventory["storage_resources"]
    }

    selected_storage_id = st.selectbox(
        "Select a storage resource",
        options=list(storage_options),
        format_func=lambda resource_id: (
            storage_options[resource_id]["resource_name"]
        ),
        key="storage_resource_selection"
    )

    storage_resource = storage_options[
        selected_storage_id
    ]

    storage_comparison = next(
        comparison
        for comparison in lifecycle[
            "resource_comparisons"
        ]
        if comparison["resource_id"] == selected_storage_id
    )

    selected_storage_policy = storage_comparison[
        "selected_policy"
    ]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Storage Volume",
        f"{number(storage_resource['storage_gb'])} GB"
    )

    col2.metric(
        "Object Count",
        number(storage_resource["object_count"])
    )

    col3.metric(
        "Monthly Retrieval",
        (
            f"{number(storage_resource['monthly_retrieval_gb'])}"
            " GB"
        )
    )

    col4.metric(
        "Required Retention",
        (
            f"{storage_resource['required_retention_days']}"
            " days"
        )
    )

    st.write(
        "**Immediate access required:**",
        "Yes"
        if storage_resource["immediate_access_required"]
        else "No"
    )

    st.write(
        "**Selected policy:**",
        selected_storage_policy["policy_name"]
    )

    if selected_storage_policy["recommended"]:

        st.success(
            f"Estimated monthly savings: "
            f"{money(selected_storage_policy['monthly_savings'])}"
        )

    else:

        st.info(
            "Retaining the current storage configuration "
            "is the preferred modeled outcome."
        )

    comparison_table = storage_comparison[
        "comparison"
    ]

    figure = px.bar(
        comparison_table,
        x="Policy",
        y="Proposed Monthly Cost (USD)",
        color="Selected",
        title="Monthly Cost by Lifecycle Policy",
        color_discrete_map={
            True: "#16a34a",
            False: "#64748b"
        }
    )

    figure.update_layout(
        xaxis_title=None,
        legend_title_text="Selected Policy"
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    display_table(comparison_table)

    st.divider()

    st.subheader("Interactive Lifecycle Policy Simulator")

    policy_names = list(
        get_lifecycle_policies(assumptions)
    )

    simulated_policy = st.selectbox(
        "Lifecycle policy to simulate",
        options=policy_names,
        index=policy_names.index(
            selected_storage_policy["policy_name"]
        ),
        key=f"lifecycle_policy_{selected_storage_id}"
    )

    simulation = simulate_storage_lifecycle(
        resource=storage_resource,
        policy_name=simulated_policy,
        assumptions=assumptions
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Proposed Monthly Cost",
        money(simulation["proposed_monthly_cost"])
    )

    col2.metric(
        "Monthly Savings",
        money(simulation["monthly_savings"])
    )

    col3.metric(
        "Transition Cost",
        money(simulation["transition_cost"])
    )

    col4.metric(
        "First-Year Net Savings",
        money(simulation["first_year_net_savings"])
    )

    if simulation["recommended"]:

        st.success(
            "This policy satisfies the modeled "
            "optimization constraints."
        )

    else:

        st.warning(
            "This policy is not recommended for "
            "automatic optimization."
        )

        for reason in simulation[
            "recommendation_reasons"
        ]:

            st.write(f"• {reason}")

    if simulation["payback_months"] is not None:

        st.caption(
            f"Modeled payback period: "
            f"{simulation['payback_months']:.2f} months."
        )

    st.subheader("Object Age Cohort Analysis")

    cohort_table = simulation[
        "cohort_results"
    ].copy()

    figure = px.bar(
        cohort_table,
        x="minimum_age_days",
        y="storage_gb",
        color="applied_storage_class",
        title="Proposed Storage Distribution by Object Age",
        labels={
            "minimum_age_days": "Minimum Object Age (Days)",
            "storage_gb": "Storage (GB)",
            "applied_storage_class": "Storage Class"
        }
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    display_table(
        cohort_table[
            [
                "minimum_age_days",
                "storage_gb",
                "object_count",
                "monthly_retrieval_gb",
                "current_storage_class",
                "target_storage_class",
                "applied_storage_class",
                "transition_applied",
                "proposed_monthly_cost",
                "monthly_savings",
                "transition_cost"
            ]
        ]
    )

    for cohort in simulation["cohort_details"]:

        if cohort["rejection_reasons"]:

            with st.expander(
                (
                    f"Rejected transition — objects aged "
                    f"{cohort['minimum_age_days']}+ days"
                )
            ):

                for reason in cohort["rejection_reasons"]:

                    st.write(f"• {reason}")

    st.divider()

    st.subheader("All Selected Lifecycle Policies")

    display_table(
        lifecycle["selected_policies"]
    )


# =========================================================
# TAB 3: BACKUP OPTIMIZATION
# =========================================================

with backup_tab:

    st.header("Backup Optimization")

    st.markdown(
        """
        Evaluate incremental backup storage, retention,
        backup frequency, warm and cold storage costs,
        Recovery Point Objectives (RPO) and Recovery Time
        Objectives (RTO).
        """
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current Monthly Cost",
        money(backup["current_monthly_cost"])
    )

    col2.metric(
        "Optimized Monthly Cost",
        money(backup["optimized_monthly_cost"])
    )

    col3.metric(
        "Monthly Savings",
        money(backup["monthly_savings"])
    )

    col4.metric(
        "Cost Reduction",
        percentage(backup["savings_percentage"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current Backup Storage",
        f"{number(backup['current_backup_storage_gb'])} GB"
    )

    col2.metric(
        "Optimized Backup Storage",
        f"{number(backup['optimized_backup_storage_gb'])} GB"
    )

    col3.metric(
        "Storage Reduction",
        f"{number(backup['storage_reduction_gb'])} GB"
    )

    st.caption(
        "RPO represents the maximum acceptable data loss "
        "measured in time. RTO represents the maximum "
        "acceptable recovery duration."
    )

    storage_distribution = pd.DataFrame([
        {
            "Scenario": "Current",
            "Storage Tier": "Warm",
            "Storage (GB)": report[
                "current_backup"
            ]["total_warm_storage_gb"]
        },
        {
            "Scenario": "Current",
            "Storage Tier": "Cold",
            "Storage (GB)": report[
                "current_backup"
            ]["total_cold_storage_gb"]
        },
        {
            "Scenario": "Optimized",
            "Storage Tier": "Warm",
            "Storage (GB)": backup[
                "optimized_warm_storage_gb"
            ]
        },
        {
            "Scenario": "Optimized",
            "Storage Tier": "Cold",
            "Storage (GB)": backup[
                "optimized_cold_storage_gb"
            ]
        }
    ])

    figure = px.bar(
        storage_distribution,
        x="Scenario",
        y="Storage (GB)",
        color="Storage Tier",
        barmode="stack",
        title="Current vs Optimized Backup Storage",
        color_discrete_map={
            "Warm": "#f59e0b",
            "Cold": "#2563eb"
        }
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    st.divider()

    st.subheader("Resource-Level Backup Analysis")

    backup_options = {
        resource["resource_id"]: resource
        for resource in inventory["backup_resources"]
    }

    selected_backup_id = st.selectbox(
        "Select a backup resource",
        options=list(backup_options),
        format_func=lambda resource_id: (
            backup_options[resource_id]["resource_name"]
        ),
        key="backup_resource_selection"
    )

    backup_resource = backup_options[
        selected_backup_id
    ]

    backup_comparison = next(
        comparison
        for comparison in backup[
            "resource_comparisons"
        ]
        if comparison["resource_id"] == selected_backup_id
    )

    selected_backup_policy = backup_comparison[
        "selected_policy"
    ]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Protected Data",
        f"{number(backup_resource['protected_data_gb'])} GB"
    )

    col2.metric(
        "Required Retention",
        f"{backup_resource['required_retention_days']} days"
    )

    col3.metric(
        "Required RPO",
        f"{backup_resource['required_rpo_hours']} hours"
    )

    col4.metric(
        "Required RTO",
        f"{backup_resource['required_rto_hours']} hours"
    )

    st.write(
        "**Selected policy:**",
        selected_backup_policy["policy_name"]
    )

    st.write(
        "**Cold storage permitted:**",
        "Yes"
        if backup_resource["cold_storage_allowed"]
        else "No"
    )

    for change in selected_backup_policy[
        "recommended_changes"
    ]:

        st.write(f"• {change}")

    figure = px.bar(
        backup_comparison["comparison"],
        x="Policy",
        y="Proposed Monthly Cost (USD)",
        color="Selected",
        title="Monthly Cost by Backup Policy",
        color_discrete_map={
            True: "#16a34a",
            False: "#64748b"
        }
    )

    figure.update_layout(
        xaxis_title=None,
        legend_title_text="Selected Policy"
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    display_table(
        backup_comparison["comparison"]
    )

    st.divider()

    st.subheader("Interactive Backup Policy Simulator")

    st.caption(
        "Change the proposed retention, backup interval "
        "and cold storage transition to evaluate financial "
        "and recovery impacts."
    )

    with st.form(
        key=f"backup_simulator_{selected_backup_id}"
    ):

        col1, col2 = st.columns(2)

        proposed_retention = col1.number_input(
            "Proposed Retention (Days)",
            min_value=1,
            max_value=3650,
            value=int(
                selected_backup_policy[
                    "proposed_retention_days"
                ]
            ),
            step=1
        )

        proposed_interval = col2.number_input(
            "Proposed Backup Interval (Hours)",
            min_value=1,
            max_value=24,
            value=int(
                selected_backup_policy[
                    "proposed_backup_interval_hours"
                ]
            ),
            step=1
        )

        enable_cold = st.checkbox(
            "Enable cold backup storage",
            value=(
                selected_backup_policy[
                    "proposed_cold_transition_days"
                ] is not None
            )
        )

        cold_transition = st.number_input(
            "Transition to Cold Storage After (Days)",
            min_value=1,
            max_value=3649,
            value=int(
                selected_backup_policy[
                    "proposed_cold_transition_days"
                ]
                or 30
            ),
            step=1
        )

        st.form_submit_button(
            "Evaluate Backup Policy",
            width="stretch"
        )

    custom_policy = {
        "policy_name": "Custom Backup Policy",
        "retention_days": proposed_retention,
        "backup_interval_hours": proposed_interval,
        "cold_transition_days": (
            cold_transition
            if enable_cold
            else None
        )
    }

    try:

        custom_result = evaluate_backup_policy(
            resource=backup_resource,
            policy=custom_policy,
            assumptions=assumptions
        )

    except ValueError as error:

        st.error(
            f"Invalid backup policy: {error}"
        )

        custom_result = None

    if custom_result is not None:

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Proposed Monthly Cost",
            money(custom_result["proposed_monthly_cost"])
        )

        col2.metric(
            "Monthly Savings",
            money(custom_result["monthly_savings"])
        )

        col3.metric(
            "Proposed Backup Storage",
            (
                f"{number(custom_result['proposed_backup_storage_gb'])}"
                " GB"
            )
        )

        col4.metric(
            "Estimated Recovery Points",
            number(
                custom_result["proposed_recovery_points"]
            )
        )

        if custom_result["proposed_recovery_compliant"]:

            st.success(
                "The proposed policy satisfies the "
                "modeled recovery requirements."
            )

        else:

            st.error(
                "The proposed policy violates one or "
                "more modeled recovery requirements."
            )

        recovery_checks = pd.DataFrame([
            {
                "Requirement": "Retention",
                "Required": (
                    f"{custom_result['required_retention_days']}"
                    " days"
                ),
                "Proposed": (
                    f"{custom_result['proposed_retention_days']}"
                    " days"
                ),
                "Satisfied": custom_result[
                    "retention_compliant"
                ]
            },
            {
                "Requirement": "RPO",
                "Required": (
                    f"{custom_result['required_rpo_hours']}"
                    " hours"
                ),
                "Proposed": (
                    f"{custom_result['estimated_rpo_hours']}"
                    " hours"
                ),
                "Satisfied": custom_result[
                    "rpo_compliant"
                ]
            },
            {
                "Requirement": "RTO",
                "Required": (
                    f"{custom_result['required_rto_hours']}"
                    " hours"
                ),
                "Proposed": (
                    f"{custom_result['estimated_rto_hours']}"
                    " hours"
                ),
                "Satisfied": custom_result[
                    "rto_compliant"
                ]
            },
            {
                "Requirement": "Cold Storage Eligibility",
                "Required": "Permitted",
                "Proposed": (
                    "Enabled"
                    if enable_cold
                    else "Disabled"
                ),
                "Satisfied": custom_result[
                    "cold_storage_compliant"
                ]
            },
            {
                "Requirement": "Minimum Cold Duration",
                "Required": (
                    f"{assumptions['backup_pricing']['minimum_cold_storage_days']}"
                    " days when enabled"
                ),
                "Proposed": (
                    f"{custom_result['proposed_details']['cold_retention_days']}"
                    " days"
                    if enable_cold
                    else "Not applicable"
                ),
                "Satisfied": custom_result[
                    "minimum_cold_duration_satisfied"
                ]
            }
        ])

        display_table(recovery_checks)

        if custom_result["recommended"]:

            st.success(
                "The policy is eligible for modeled "
                "cost optimization."
            )

        else:

            st.warning(
                "The policy is not recommended for "
                "automatic cost optimization."
            )

            for reason in custom_result[
                "recommendation_reasons"
            ]:

                st.write(f"• {reason}")

        st.caption(
            "Estimated RPO assumes successful scheduled "
            "backups. Estimated RTO uses illustrative "
            "warm and cold recovery times."
        )

    st.divider()

    st.subheader("All Selected Backup Policies")

    display_table(
        backup["selected_policies"]
    )


# =========================================================
# TAB 4: OPTIMIZATION RECOMMENDATIONS
# =========================================================

with recommendations_tab:

    st.header("Optimization Recommendations")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Recommended Optimizations",
        report["optimized_resource_count"]
    )

    col2.metric(
        "Unchanged Resources",
        report["unchanged_resource_count"]
    )

    col3.metric(
        "Manual Remediation Required",
        report["manual_remediation_count"]
    )

    st.markdown(
        """
        Recommendations are ranked by monthly savings.
        Only one selected policy is included per resource
        to avoid double-counting financial benefits.
        """
    )

    col1, col2, col3 = st.columns(3)

    component_filter = col1.selectbox(
        "Component",
        options=[
            "All",
            "S3 Object Storage",
            "Backup Storage and Restores"
        ],
        key="recommendation_component"
    )

    department_filter = col2.selectbox(
        "Department",
        options=[
            "All"
        ] + sorted(
            recommendations["Department"].unique()
        ),
        key="recommendation_department"
    )

    status_filter = col3.selectbox(
        "Recommendation Status",
        options=[
            "All"
        ] + sorted(
            recommendations["Status"].unique()
        ),
        key="recommendation_status"
    )

    filtered = recommendations.copy()

    if component_filter != "All":

        filtered = filtered[
            filtered["Component"] == component_filter
        ]

    if department_filter != "All":

        filtered = filtered[
            filtered["Department"] == department_filter
        ]

    if status_filter != "All":

        filtered = filtered[
            filtered["Status"] == status_filter
        ]

    st.metric(
        "Filtered Monthly Savings",
        money(
            filtered["Monthly Savings (USD)"].sum()
        )
    )

    display_table(filtered)

    if not filtered.empty:

        figure = px.bar(
            filtered.sort_values(
                "Monthly Savings (USD)"
            ),
            x="Monthly Savings (USD)",
            y="Resource Name",
            color="Component",
            orientation="h",
            title="Savings by Selected Resource Policy"
        )

        figure.update_layout(
            yaxis_title=None,
            legend_title_text=""
        )

        st.plotly_chart(
            figure,
            width="stretch"
        )

    st.divider()

    st.subheader("Recommendation Details")

    for _, row in filtered.iterrows():

        with st.expander(
            (
                f"{row['Resource Name']} — "
                f"{row['Selected Policy']} — "
                f"{money(row['Monthly Savings (USD)'])}/month"
            )
        ):

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Current Monthly Cost",
                money(row["Current Monthly Cost (USD)"])
            )

            col2.metric(
                "Optimized Monthly Cost",
                money(row["Optimized Monthly Cost (USD)"])
            )

            col3.metric(
                "Savings",
                percentage(row["Savings (%)"])
            )

            st.write(
                "**Status:**",
                row["Status"]
            )

            st.write(
                "**Department:**",
                row["Department"]
            )

            st.write(
                "**Annual Recurring Savings:**",
                money(row["Annual Savings (USD)"])
            )

            st.write(
                "**First-Year Modeled Net Savings:**",
                money(row["First-Year Net Savings (USD)"])
            )

            if row["Component"] == "S3 Object Storage":

                details = next(
                    result
                    for result in lifecycle[
                        "selected_policy_details"
                    ]
                    if result["resource_id"] == row["Resource ID"]
                )

                st.write(
                    "**Storage transitioned:**",
                    (
                        f"{number(details['transitioned_storage_gb'])}"
                        " GB"
                    )
                )

                st.write(
                    "**Transition cost:**",
                    money(details["transition_cost"])
                )

                st.write(
                    "**Access requirements satisfied:**",
                    details["access_compliant"]
                )

            else:

                details = next(
                    result
                    for result in backup[
                        "selected_policy_details"
                    ]
                    if result["resource_id"] == row["Resource ID"]
                )

                st.write(
                    "**Proposed changes:**"
                )

                for change in details[
                    "recommended_changes"
                ]:

                    st.write(f"• {change}")

                st.write(
                    "**Modeled recovery requirements satisfied:**",
                    details["proposed_recovery_compliant"]
                )

            st.caption(
                "Production validation is required "
                "before implementing this policy."
            )

    download_csv(
        filtered,
        "Download Filtered Recommendations",
        "filtered_storage_recommendations.csv",
        "filtered_recommendations_export"
    )


# =========================================================
# TAB 5: FINANCIAL ANALYSIS
# =========================================================

with financial_tab:

    st.header("Financial Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current Annual Cost",
        money(report["current_annual_cost"])
    )

    col2.metric(
        "Optimized Annual Recurring Cost",
        money(report["optimized_annual_cost"])
    )

    col3.metric(
        "Annual Recurring Savings",
        money(report["annual_savings"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Modeled Transition Costs",
        money(report["transition_cost"])
    )

    col2.metric(
        "First-Year Proposed Cost",
        money(report["first_year_proposed_cost"])
    )

    col3.metric(
        "First-Year Modeled Net Savings",
        money(report["first_year_net_savings"])
    )

    st.subheader("Departmental Cost Comparison")

    cost_comparison_chart(
        report["department_summary"],
        category="Department",
        current_column="Current Monthly Cost (USD)",
        optimized_column="Optimized Monthly Cost (USD)",
        title="Monthly Storage and Backup Costs by Department"
    )

    display_table(
        report["department_summary"]
    )

    st.divider()

    st.subheader("Savings Distribution")

    figure = px.bar(
        report["department_summary"].sort_values(
            "Monthly Savings (USD)"
        ),
        x="Monthly Savings (USD)",
        y="Department",
        orientation="h",
        color="Savings (%)",
        title="Monthly Savings by Department"
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    st.divider()

    st.subheader("Cumulative Cost Projection")

    projection_records = []

    for month in range(13):

        current_cost = (
            report["current_monthly_cost"] * month
        )

        optimized_cost = (
            report["optimized_monthly_cost"] * month
            + report["transition_cost"]
        )

        projection_records.extend([
            {
                "Month": month,
                "Scenario": "Current Configuration",
                "Cumulative Cost (USD)": current_cost
            },
            {
                "Month": month,
                "Scenario": "Optimized Configuration",
                "Cumulative Cost (USD)": optimized_cost
            }
        ])

    projection = pd.DataFrame(
        projection_records
    )

    figure = px.line(
        projection,
        x="Month",
        y="Cumulative Cost (USD)",
        color="Scenario",
        markers=True,
        title="Illustrative 12-Month Cost Projection",
        color_discrete_map={
            "Current Configuration": "#64748b",
            "Optimized Configuration": "#16a34a"
        }
    )

    st.plotly_chart(
        figure,
        width="stretch"
    )

    st.warning(
        "The projection assumes immediate realization "
        "of steady-state savings. Actual backup retention "
        "changes may take several months to affect billing. "
        "Backup migration and implementation costs are "
        "not included."
    )

    st.divider()

    st.subheader("Financial Reconciliation")

    reconciliation = pd.DataFrame([
        {
            "Financial Component": "Annual Recurring Savings",
            "Amount (USD)": report["annual_savings"]
        },
        {
            "Financial Component": "Less: S3 Transition Costs",
            "Amount (USD)": -report["transition_cost"]
        },
        {
            "Financial Component": "First-Year Modeled Net Savings",
            "Amount (USD)": report["first_year_net_savings"]
        }
    ])

    display_table(reconciliation)

    if report["financial_integrity_verified"]:

        st.success(
            "Financial totals reconcile across all "
            "storage resources, backup resources, "
            "components and departments."
        )


# =========================================================
# TAB 6: DATA AND EXPORTS
# =========================================================

with exports_tab:

    st.header("Data and Exports")

    st.markdown(
        """
        Inspect underlying inventory data, pricing assumptions,
        policy comparisons and financial calculations.
        Download reports for further analysis.
        """
    )

    st.subheader("Current Storage Inventory")

    display_table(
        report["current_storage"]["resource_costs"]
    )

    st.subheader("Current Backup Inventory")

    display_table(
        report["current_backup"]["resource_costs"]
    )

    st.divider()

    st.subheader("Download Reports")

    exports = [
        (
            "Component Financial Summary",
            report["component_summary"],
            "storage_component_summary.csv"
        ),
        (
            "Department Financial Summary",
            report["department_summary"],
            "storage_department_summary.csv"
        ),
        (
            "All Resource Recommendations",
            report["recommendations"],
            "storage_recommendations.csv"
        ),
        (
            "Selected Optimization Recommendations",
            report["selected_recommendations"],
            "selected_storage_recommendations.csv"
        ),
        (
            "Current Storage Costs",
            report["current_storage"]["resource_costs"],
            "current_storage_costs.csv"
        ),
        (
            "Current Backup Costs",
            report["current_backup"]["resource_costs"],
            "current_backup_costs.csv"
        ),
        (
            "Selected Lifecycle Policies",
            lifecycle["selected_policies"],
            "selected_lifecycle_policies.csv"
        ),
        (
            "All Lifecycle Policy Comparisons",
            lifecycle["policy_comparison"],
            "lifecycle_policy_comparison.csv"
        ),
        (
            "Selected Lifecycle Cohorts",
            lifecycle["cohort_results"],
            "lifecycle_cohort_results.csv"
        ),
        (
            "Selected Backup Policies",
            backup["selected_policies"],
            "selected_backup_policies.csv"
        ),
        (
            "All Backup Policy Comparisons",
            backup["policy_comparison"],
            "backup_policy_comparison.csv"
        ),
        (
            "Storage Class Pricing Assumptions",
            storage_class_table,
            "storage_class_pricing.csv"
        ),
        (
            "Cumulative Cost Projection",
            projection,
            "storage_cost_projection.csv"
        )
    ]

    columns = st.columns(2)

    for index, (
        label,
        dataframe,
        filename
    ) in enumerate(exports):

        with columns[index % 2]:

            download_csv(
                dataframe=dataframe,
                label=f"Download {label}",
                filename=filename,
                key=f"storage_export_{index}"
            )

    st.divider()

    st.subheader("Pricing and Modeling Assumptions")

    with st.expander("Storage and Backup Pricing"):

        st.json(assumptions)

    with st.expander("Synthetic Resource Inventory"):

        st.json(inventory)

    st.subheader("Limitations and Validation Requirements")

    for warning in report["warnings"]:

        st.write(f"• {warning}")

    st.warning(
        "This module is an independent demonstration "
        "scenario. Do not add its savings directly to "
        "other optimization modules without reconciling "
        "overlapping resources."
    )