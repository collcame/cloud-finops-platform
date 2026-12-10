import streamlit as st

from services.ui_theme import (
    apply_theme,
    page_header,
    section_header,
    style_chart,
    COLORS,
    CHART_COLORS,
)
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
    page_title="Cloud FinOps | Storage Optimization",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    "Storage optimization",
    "Optimize object storage lifecycle policies and backup "
    "retention while maintaining modeled access and "
    "recovery requirements.",
    "Infrastructure Optimization / Storage Optimization",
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
            "Current Cost": "#94A3B8",
            "Optimized Cost": COLORS["success"]
        }
    )

    figure.update_layout(
        legend_title_text="",
        xaxis_title=None
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

st.caption(
    "Synthetic storage and backup inventory · "
    "Cached Floci S3 pricing and illustrative assumptions · "
    "Production recovery validation required"
)

with st.expander("Analysis configuration", expanded=False):

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Resources",
        report["total_resource_count"],
    )

    col2.metric(
        "Candidate policies",
        report["candidate_policy_count"],
    )

    col3.metric(
        "Currency",
        report["currency"],
    )

    st.caption(
        f"Data source: {report['data_source']}"
    )

    st.caption(
        "Pricing source: Cached Floci S3 pricing and "
        "illustrative storage and backup pricing assumptions."
    )

    if st.button(
        "Refresh optimization analysis",
        width="stretch",
        type="primary",
    ):

        load_report.clear()
        st.rerun()

    st.info(
        "All policies are simulated. "
        "No AWS resources are modified."
    )

st.caption(
    f"Resources evaluated: {report['total_resource_count']} | "
    f"Candidate policies: {report['candidate_policy_count']} | "
    f"Currency: {report['currency']}"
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
    "Overview",
    "Storage lifecycle",
    "Backup optimization",
    "Recommendations",
    "Financial analysis",
    "Exports & methodology"
])


# =========================================================
# TAB 1: EXECUTIVE OVERVIEW
# =========================================================

with overview_tab:

    section_header("Storage optimization overview")

    st.caption(
        "Consolidated financial and operational impact "
        "of the selected storage and backup policies."
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current monthly cost",
        money(report["current_monthly_cost"])
    )

    col2.metric(
        "Optimized monthly cost",
        money(report["optimized_monthly_cost"])
    )

    col3.metric(
        "Monthly savings",
        money(report["monthly_savings"])
    )

    col4.metric(
        "Cost reduction",
        percentage(report["savings_percentage"])
    )

    with st.expander("Additional financial metrics"):

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Annual recurring savings",
            money(report["annual_savings"])
        )

        col2.metric(
            "First-year modeled net savings",
            money(report["first_year_net_savings"])
        )

        col3.metric(
            "Resources optimized",
            (
                f"{report['optimized_resource_count']}"
                f"/{report['total_resource_count']}"
            )
        )

        col4.metric(
            "One-time transition costs",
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

    section_header("Financial impact by component")

    cost_comparison_chart(
        report["component_summary"],
        category="Component",
        current_column="Current Monthly Cost (USD)",
        optimized_column="Optimized Monthly Cost (USD)",
        title="Current vs optimized monthly costs"
    )

    display_table(
        report["component_summary"]
    )

    st.divider()

    with st.expander("Storage and backup inventory"):


        col1, col2, col3 = st.columns(3)

        col1.metric(
            "S3 storage resources",
            summary["storage_resource_count"]
        )

        col2.metric(
            "Backup resources",
            summary["backup_resource_count"]
        )

        col3.metric(
            "Candidate policies evaluated",
            report["candidate_policy_count"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total S3 storage",
            f"{number(summary['total_storage_gb'])} GB"
        )

        col2.metric(
            "Stored objects",
            number(summary["total_object_count"])
        )

        col3.metric(
            "Protected backup data",
            f"{number(summary['total_protected_data_gb'])} GB"
        )

    section_header("Operational impact")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "S3 storage transitioned",
        f"{number(report['storage_transitioned_gb'])} GB"
    )

    col2.metric(
        "Backup storage reduction",
        f"{number(report['backup_storage_reduction_gb'])} GB"
    )

    col3.metric(
        "Cold backup storage",
        (
            f"{number(report['optimized_cold_backup_storage_gb'])}"
            " GB"
        )
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Storage access compliance",
        percentage(
            report["storage_access_compliance_percentage"]
        )
    )

    col2.metric(
        "Modeled backup recovery compliance",
        percentage(
            report["backup_recovery_compliance_percentage"]
        )
    )

    st.divider()

    section_header("Highest-value optimization opportunities")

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
            color_discrete_sequence=CHART_COLORS,
            orientation="h",
            title="Top five monthly savings opportunities"
        )

        figure.update_layout(
            yaxis_title=None,
            legend_title_text=""
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )


# =========================================================
# TAB 2: STORAGE LIFECYCLE ANALYSIS
# =========================================================

with lifecycle_tab:

    section_header("Storage lifecycle analysis")

    st.caption(
        """
        Compare storage classes and lifecycle policies
        using object age, retrieval activity, retention
        requirements, transition charges and minimum
        billable object sizes.
        """
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current monthly cost",
        money(lifecycle["current_monthly_cost"])
    )

    col2.metric(
        "Optimized monthly cost",
        money(lifecycle["optimized_monthly_cost"])
    )

    col3.metric(
        "Monthly savings",
        money(lifecycle["monthly_savings"])
    )

    col4.metric(
        "Cost reduction",
        percentage(lifecycle["savings_percentage"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Transitioned storage",
        f"{number(lifecycle['transitioned_storage_gb'])} GB"
    )

    col2.metric(
        "Transition costs",
        money(lifecycle["transition_cost"])
    )

    col3.metric(
        "First-year net savings",
        money(lifecycle["first_year_net_savings"])
    )

    section_header("Storage class pricing")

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

    section_header("Resource-level lifecycle analysis")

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
        "Storage volume",
        f"{number(storage_resource['storage_gb'])} GB"
    )

    col2.metric(
        "Object count",
        number(storage_resource["object_count"])
    )

    col3.metric(
        "Monthly retrieval",
        (
            f"{number(storage_resource['monthly_retrieval_gb'])}"
            " GB"
        )
    )

    col4.metric(
        "Required retention",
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
        title="Monthly cost by lifecycle policy",
        color_discrete_map={
            True: COLORS["success"],
            False: "#94A3B8"
        }
    )

    figure.update_layout(
        xaxis_title=None,
        legend_title_text="Selected policy"
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    display_table(comparison_table)

    st.divider()

    section_header("Interactive lifecycle policy simulator")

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
        "Proposed monthly cost",
        money(simulation["proposed_monthly_cost"])
    )

    col2.metric(
        "Monthly savings",
        money(simulation["monthly_savings"])
    )

    col3.metric(
        "Transition cost",
        money(simulation["transition_cost"])
    )

    col4.metric(
        "First-year net savings",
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

    section_header("Object age cohort analysis")

    cohort_table = simulation[
        "cohort_results"
    ].copy()

    figure = px.bar(
        cohort_table,
        x="minimum_age_days",
        y="storage_gb",
        color="applied_storage_class",
        color_discrete_sequence=CHART_COLORS,
        title="Proposed storage distribution by object age",
        labels={
            "minimum_age_days": "Minimum Object Age (Days)",
            "storage_gb": "Storage (GB)",
            "applied_storage_class": "Storage Class"
        }
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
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

    section_header("All selected lifecycle policies")

    display_table(
        lifecycle["selected_policies"]
    )


# =========================================================
# TAB 3: BACKUP OPTIMIZATION
# =========================================================

with backup_tab:

    section_header("Backup optimization")

    st.caption(
        """
        Evaluate incremental backup storage, retention,
        backup frequency, warm and cold storage costs,
        Recovery Point Objectives (RPO) and Recovery Time
        Objectives (RTO).
        """
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Current monthly cost",
        money(backup["current_monthly_cost"])
    )

    col2.metric(
        "Optimized monthly cost",
        money(backup["optimized_monthly_cost"])
    )

    col3.metric(
        "Monthly savings",
        money(backup["monthly_savings"])
    )

    col4.metric(
        "Cost reduction",
        percentage(backup["savings_percentage"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current backup storage",
        f"{number(backup['current_backup_storage_gb'])} GB"
    )

    col2.metric(
        "Optimized backup storage",
        f"{number(backup['optimized_backup_storage_gb'])} GB"
    )

    col3.metric(
        "Storage reduction",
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
        title="Current vs optimized backup storage",
        color_discrete_map={
            "Warm": "#D4A373",
            "Cold": COLORS["primary"]
        }
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    st.divider()

    section_header("Resource-level backup analysis")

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
        "Protected data",
        f"{number(backup_resource['protected_data_gb'])} GB"
    )

    col2.metric(
        "Required retention",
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
        title="Monthly cost by backup policy",
        color_discrete_map={
            True: COLORS["success"],
            False: "#94A3B8"
        }
    )

    figure.update_layout(
        xaxis_title=None,
        legend_title_text="Selected policy"
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    display_table(
        backup_comparison["comparison"]
    )

    st.divider()

    section_header("Interactive backup policy simulator")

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
            "Evaluate backup policy",
            width="stretch",
            type="primary"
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
            "Proposed monthly cost",
            money(custom_result["proposed_monthly_cost"])
        )

        col2.metric(
            "Monthly savings",
            money(custom_result["monthly_savings"])
        )

        col3.metric(
            "Proposed backup storage",
            (
                f"{number(custom_result['proposed_backup_storage_gb'])}"
                " GB"
            )
        )

        col4.metric(
            "Estimated recovery points",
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

    section_header("All selected backup policies")

    display_table(
        backup["selected_policies"]
    )


# =========================================================
# TAB 4: OPTIMIZATION RECOMMENDATIONS
# =========================================================

with recommendations_tab:

    section_header("Optimization recommendations")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Recommended optimizations",
        report["optimized_resource_count"]
    )

    col2.metric(
        "Unchanged resources",
        report["unchanged_resource_count"]
    )

    col3.metric(
        "Manual remediation required",
        report["manual_remediation_count"]
    )

    st.caption(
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
        "Filtered monthly savings",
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
            color_discrete_sequence=CHART_COLORS,
            orientation="h",
            title="Savings by selected resource policy"
        )

        figure.update_layout(
            yaxis_title=None,
            legend_title_text=""
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    st.divider()

    section_header("Recommendation details")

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
                "Current monthly cost",
                money(row["Current Monthly Cost (USD)"])
            )

            col2.metric(
                "Optimized monthly cost",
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

    section_header("Financial analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current annual cost",
        money(report["current_annual_cost"])
    )

    col2.metric(
        "Optimized annual recurring cost",
        money(report["optimized_annual_cost"])
    )

    col3.metric(
        "Annual recurring savings",
        money(report["annual_savings"])
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Modeled transition costs",
        money(report["transition_cost"])
    )

    col2.metric(
        "First-year proposed cost",
        money(report["first_year_proposed_cost"])
    )

    col3.metric(
        "First-year modeled net savings",
        money(report["first_year_net_savings"])
    )

    section_header("Departmental cost comparison")

    cost_comparison_chart(
        report["department_summary"],
        category="Department",
        current_column="Current Monthly Cost (USD)",
        optimized_column="Optimized Monthly Cost (USD)",
        title="Monthly storage and backup costs by department"
    )

    display_table(
        report["department_summary"]
    )

    st.divider()

    section_header("Savings distribution")

    figure = px.bar(
        report["department_summary"].sort_values(
            "Monthly Savings (USD)"
        ),
        x="Monthly Savings (USD)",
        y="Department",
        orientation="h",
        color="Savings (%)",
        color_continuous_scale=[
            "#DCE7F5",
            COLORS["primary"],
        ],
        title="Monthly savings by department"
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    st.divider()

    section_header("Cumulative cost projection")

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
        title="Illustrative 12-month cost projection",
        color_discrete_map={
            "Current Configuration": "#94A3B8",
            "Optimized Configuration": COLORS["success"]
        }
    )

    st.plotly_chart(
        style_chart(figure, height=380),
        width="stretch",
        theme=None,
    )

    st.warning(
        "The projection assumes immediate realization "
        "of steady-state savings. Actual backup retention "
        "changes may take several months to affect billing. "
        "Backup migration and implementation costs are "
        "not included."
    )

    st.divider()

    section_header("Financial reconciliation")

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

    section_header("Data and exports")

    st.caption(
        """
        Inspect underlying inventory data, pricing assumptions,
        policy comparisons and financial calculations.
        Download reports for further analysis.
        """
    )

    section_header("Current storage inventory")

    display_table(
        report["current_storage"]["resource_costs"]
    )

    section_header("Current backup inventory")

    display_table(
        report["current_backup"]["resource_costs"]
    )

    st.divider()

    section_header("Download reports")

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

    section_header("Pricing and modeling assumptions")

    with st.expander("Storage and Backup Pricing"):

        st.json(assumptions)

    with st.expander("Synthetic Resource Inventory"):

        st.json(inventory)

    section_header("Limitations and validation requirements")

    for warning in report["warnings"]:

        st.write(f"• {warning}")

    st.warning(
        "This module is an independent demonstration "
        "scenario. Do not add its savings directly to "
        "other optimization modules without reconciling "
        "overlapping resources."
    )

st.divider()

st.caption(
    "Cloud FinOps · Storage optimization · USD"
)
