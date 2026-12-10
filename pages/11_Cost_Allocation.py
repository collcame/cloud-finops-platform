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

from services.tagging_service import (
    load_tagging_assumptions,
    load_tagging_billing_data,
    load_persistent_tagging_inventory,
    seed_tagging_resources,
    get_tagging_resource,
    set_resource_tag,
    delete_resource_tag,
    replace_resource_tags,
    generate_tagging_report
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Cost Allocation",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    "Cost allocation",
    "Manage resource tags, evaluate financial accountability "
    "and allocate cloud expenditure across organizational units.",
    "Financial Governance / Cost Allocation",
)

st.caption(
    "Synthetic historical billing · Persistent tagging inventory "
    "· Tag changes stored in SQLite"
)


# ---------------------------------------------------------
# Formatting Helpers
# ---------------------------------------------------------

def format_currency(value):

    return f"${value:,.2f}"


def format_percentage(value):

    return f"{value:,.2f}%"


def display_table(data):

    st.dataframe(
        data,
        width="stretch",
        hide_index=True
    )


def download_csv(data, label, filename, key):

    st.download_button(
        label=label,
        data=data.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
        width="stretch"
    )


def show_operation_result(result):

    st.session_state["tagging_operation_message"] = result

    st.rerun()


# ---------------------------------------------------------
# Initialize Data
# ---------------------------------------------------------

try:

    assumptions = load_tagging_assumptions()

    seed_tagging_resources()

    inventory = load_persistent_tagging_inventory()

    billing = load_tagging_billing_data()

except Exception as error:

    st.error(
        f"Unable to initialize tagging module: {error}"
    )

    st.stop()


if "tagging_operation_message" in st.session_state:

    st.success(
        st.session_state.pop(
            "tagging_operation_message"
        )
    )


required_tags = assumptions["required_tags"]

dimensions = assumptions["allocation_dimensions"]

allowed_values = assumptions["allowed_tag_values"]

department_cost_centers = assumptions[
    "department_cost_centers"
]


# ---------------------------------------------------------
# Sidebar Filters
# ---------------------------------------------------------

with st.expander("Allocation configuration", expanded=False):

    st.caption(
        "Financial filters affect expenditure analysis only. "
        "Compliance always covers the complete inventory."
    )

    minimum_date = billing["Date"].min().date()
    maximum_date = billing["Date"].max().date()

    date_col, method_col = st.columns(2)

    with date_col:
        selected_dates = st.date_input(
            "Billing date range",
            value=(minimum_date, maximum_date),
            min_value=minimum_date,
            max_value=maximum_date,
            key="tagging_date_range",
        )

    if len(selected_dates) != 2:
        st.warning("Select a complete billing date range.")
        st.stop()

    start_date, end_date = selected_dates

    with method_col:
        allocation_method = st.selectbox(
            "Chargeback method",
            options=["Direct", "Proportional"],
            help=(
                "Direct retains unallocated expenditure separately. "
                "Proportional redistributes it according to existing "
                "departmental expenditure shares."
            ),
        )

    available_services = sorted(
        billing["Service"].unique().tolist()
    )

    available_regions = sorted(
        billing["Region"].unique().tolist()
    )

    available_resources = sorted(
        billing["ResourceId"].unique().tolist()
    )

    service_col, region_col = st.columns(2)

    with service_col:
        selected_services = st.multiselect(
            "Services",
            options=available_services,
            default=available_services,
            key="tagging_services",
        )

    with region_col:
        selected_regions = st.multiselect(
            "Regions",
            options=available_regions,
            default=available_regions,
            key="tagging_regions",
        )

    selected_resources = st.multiselect(
        "Billing resources",
        options=available_resources,
        default=available_resources,
        key="tagging_billing_resources",
    )

    if st.button(
        "Refresh allocation report",
        icon=":material/refresh:",
    ):
        st.rerun()

st.caption(
    f"Billing period: {start_date} to {end_date} "
    f"· Chargeback: {allocation_method} · Currency: USD"
)


# ---------------------------------------------------------
# Generate Consolidated Report
# ---------------------------------------------------------

try:

    report = generate_tagging_report(
        billing_data=billing,
        inventory=inventory,
        start_date=start_date,
        end_date=end_date,
        services=selected_services,
        regions=selected_regions,
        resource_ids=selected_resources,
        allocation_method=allocation_method,
        assumptions=assumptions
    )

except Exception as error:

    st.error(
        f"Unable to generate tagging report: {error}"
    )

    st.stop()


summary = report["summary"]

compliance = report["compliance"]

weighted = report["weighted_compliance"]

coverage = report["allocation_coverage"]

chargeback = report["chargeback"]

resource_summary = report["resource_financial_summary"]


if not summary["has_billing_data"]:

    st.warning(
        "No billing records match the selected filters. "
        "Resource inventory and tag management remain available."
    )


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    management_tab,
    compliance_tab,
    allocation_tab,
    chargeback_tab,
    exports_tab
) = st.tabs([
    "Overview",
    "Manage tags",
    "Compliance",
    "Allocation",
    "Showback & chargeback",
    "Exports & methodology"
])


# =========================================================
# TAB 1: EXECUTIVE OVERVIEW
# =========================================================

with overview_tab:

    section_header("Financial governance overview")

    st.caption(summary["organization"])

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Historical expenditure",
        format_currency(summary["total_cost"]),
    )

    col2.metric(
        "Fully allocated cost",
        format_currency(summary["fully_allocated_cost"]),
    )

    col3.metric(
        "Resource compliance",
        format_percentage(
            summary["resource_compliance_percentage"]
        ),
    )

    col4.metric(
        "Cost-weighted compliance",
        format_percentage(
            summary["cost_weighted_compliance_percentage"]
        ),
    )

    with st.expander("Additional governance metrics"):

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Inventory resources",
            summary["inventory_resource_count"],
        )

        col2.metric(
            "Noncompliant cost",
            format_currency(summary["noncompliant_cost"]),
        )

        col3.metric(
            "Valid tag coverage",
            format_percentage(
                summary["valid_tag_coverage_percentage"]
            ),
        )

        col4.metric(
            "Remediation issues",
            summary["remediation_issue_count"],
        )

    st.divider()

    section_header("Organizational tagging target")

    target = summary[
        "compliance_target_percentage"
    ]

    actual = summary[
        "resource_compliance_percentage"
    ]

    st.progress(
        min(1.0, max(0.0, actual / 100))
    )

    st.write(
        f"Current resource compliance: "
        f"**{actual:.2f}%** | "
        f"Target: **{target:.2f}%**"
    )

    if actual >= target:

        st.success(
            "The organizational tagging target has been achieved."
        )

    else:

        st.warning(
            f"Resource tagging compliance is "
            f"{target - actual:.2f} percentage points "
            f"below the organizational target."
        )

    left, right = st.columns(2)

    with left:

        section_header("Resource compliance distribution")

        status_data = compliance["status_summary"]

        if not status_data.empty:

            fig = px.pie(
                status_data,
                names="Compliance Status",
                values="Resource Count",
                color="Compliance Status",
                color_discrete_map={
                    "Compliant": COLORS["success"],
                    "Partially Tagged": "#D4A373",
                    "Invalid Tags": COLORS["danger"],
                    "Untagged": COLORS["muted"],
                },
                hole=0.45
            )

            st.plotly_chart(
                style_chart(fig, height=380),
                width="stretch",
                theme=None,
                key="tagging_overview_resource_pie",
            )

    with right:

        section_header("Financial allocation completeness")

        completeness = pd.DataFrame({
            "Allocation": [
                "Fully Allocated",
                "Partially Allocated",
                "Completely Unallocated"
            ],
            "Cost (USD)": [
                weighted["fully_allocated_cost"],
                weighted["partially_allocated_cost"],
                weighted["completely_unallocated_cost"]
            ]
        })

        if summary["total_cost"] > 0:

            fig = px.pie(
                completeness,
                names="Allocation",
                values="Cost (USD)",
                color="Allocation",
                color_discrete_map={
                    "Fully Allocated": COLORS["success"],
                    "Partially Allocated": "#D4A373",
                    "Completely Unallocated": COLORS["danger"],
                },
                hole=0.45
            )

            st.plotly_chart(
                style_chart(fig, height=380),
                width="stretch",
                theme=None,
                key="tagging_overview_financial_pie",
            )

        else:

            st.info(
                "No positive expenditure is available."
            )

    section_header("Allocation coverage by tag")

    fig = px.bar(
        coverage,
        x="Allocation Dimension",
        y=[
            "Allocated Cost (USD)",
            "Unallocated Cost (USD)"
        ],
        color_discrete_sequence=[
            COLORS["primary"],
            "#D4A373",
        ],
        barmode="stack",
        labels={
            "value": "Historical Cost (USD)",
            "variable": "Allocation Status"
        }
    )

    st.plotly_chart(
        style_chart(fig, height=380),
        width="stretch",
        theme=None,
        key="tagging_overview_coverage_bar",
    )

    strongest = summary[
        "strongest_allocation_dimension"
    ]

    weakest = summary[
        "weakest_allocation_dimension"
    ]

    if strongest is not None and weakest is not None:

        left, right = st.columns(2)

        left.metric(
            "Strongest allocation dimension",
            strongest["dimension"],
            delta=format_percentage(
                strongest["coverage_percentage"]
            ),
            delta_color="off"
        )

        right.metric(
            "Weakest allocation dimension",
            weakest["dimension"],
            delta=format_percentage(
                weakest["coverage_percentage"]
            ),
            delta_color="off"
        )

        st.warning(
            f"{weakest['dimension']} has "
            f"{format_currency(weakest['unallocated_cost'])} "
            f"in unallocated historical expenditure."
        )

    if report["financial_integrity_verified"]:

        st.success(
            "Financial integrity verified: all allocation "
            "and chargeback totals reconcile with the "
            "selected billing expenditure."
        )


# =========================================================
# TAB 2: RESOURCE TAG MANAGEMENT
# =========================================================

with management_tab:

    section_header("Resource tag management")

    st.caption(
        "Changes are saved persistently in SQLite and "
        "reflected immediately in subsequent reports."
    )

    section_header("Resource inventory")

    inventory_columns = [
        "Resource ID",
        "Resource Name",
        "Service",
        "Region",
        *required_tags,
        "Compliance Status"
    ]

    display_table(
        resource_summary[inventory_columns]
    )

    resource_options = {
        resource["resource_id"]: (
            f"{resource['resource_id']} — "
            f"{resource['resource_name']}"
        )
        for resource in inventory["resources"]
    }

    if not resource_options:

        st.info(
            "No resources exist in the tagging inventory."
        )

    else:

        selected_resource_id = st.selectbox(
            "Select Resource",
            options=list(resource_options),
            format_func=lambda value: (
                resource_options[value]
            ),
            key="tagging_manage_resource"
        )

        resource = get_tagging_resource(
            selected_resource_id
        )

        resource_tags = resource["tags"]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Service",
            resource["service"]
        )

        col2.metric(
            "Region",
            resource["region"]
        )

        col3.metric(
            "Current tags",
            len(resource_tags)
        )

        section_header("Current resource tags")

        current_tags = pd.DataFrame(
            [
                {
                    "Tag Key": key,
                    "Tag Value": value,
                    "Required": key in required_tags
                }
                for key, value in resource_tags.items()
            ],
            columns=[
                "Tag Key",
                "Tag Value",
                "Required"
            ]
        )

        if current_tags.empty:

            st.warning(
                "This resource has no tags."
            )

        else:

            display_table(current_tags)

        st.divider()

        # -------------------------------------------------
        # Add or Update Individual Tag
        # -------------------------------------------------

        with st.expander("Add or update a tag", expanded=False):

            tag_options = list(
                dict.fromkeys(
                    required_tags
                    + list(resource_tags.keys())
                    + ["Custom Tag"]
                )
            )

            selected_tag = st.selectbox(
                "Tag Key",
                options=tag_options,
                key=f"tag_key_{selected_resource_id}"
            )

            with st.form(
                f"set_tag_form_{selected_resource_id}"
            ):

                if selected_tag == "Custom Tag":

                    tag_key = st.text_input(
                        "Custom Tag Key"
                    )

                else:

                    tag_key = selected_tag

                existing_value = resource_tags.get(
                    tag_key,
                    ""
                )

                if tag_key in allowed_values:

                    options = allowed_values[tag_key]

                    default_index = (
                        options.index(existing_value)
                        if existing_value in options
                        else 0
                    )

                    tag_value = st.selectbox(
                        "Tag Value",
                        options=options,
                        index=default_index,
                        key=(
                            f"tag_value_{selected_resource_id}"
                            f"_{tag_key}"
                        )
                    )

                else:

                    tag_value = st.text_input(
                        "Tag Value",
                        value=existing_value,
                        key=(
                            f"tag_value_{selected_resource_id}"
                            f"_{tag_key}"
                        )
                    )

                if tag_key == "CostCenter":

                    department = resource_tags.get(
                        "Department"
                    )

                    expected_center = (
                        department_cost_centers.get(
                            department
                        )
                    )

                    if expected_center:

                        st.caption(
                            f"Expected cost center for "
                            f"{department}: {expected_center}"
                        )

                submitted = st.form_submit_button(
                    "Save tag",
                    type="primary",
                )

                if submitted:

                    try:

                        result = set_resource_tag(
                            selected_resource_id,
                            tag_key,
                            tag_value
                        )

                        show_operation_result(
                            f"Tag {result['action'].lower()}: "
                            f"{result['tag_key']} = "
                            f"{result['tag_value']}"
                        )

                    except Exception as error:

                        st.error(str(error))

        # -------------------------------------------------
        # Delete Individual Tag
        # -------------------------------------------------

        with st.expander("Delete a tag", expanded=False):

            if resource_tags:

                with st.form(
                    f"delete_tag_form_{selected_resource_id}"
                ):

                    delete_key = st.selectbox(
                        "Tag to Delete",
                        options=sorted(resource_tags)
                    )

                    confirm_delete = st.checkbox(
                        "Confirm tag deletion"
                    )

                    delete_submitted = st.form_submit_button(
                        "Delete tag"
                    )

                    if delete_submitted:

                        if not confirm_delete:

                            st.warning(
                                "Confirm deletion before proceeding."
                            )

                        else:

                            try:

                                result = delete_resource_tag(
                                    selected_resource_id,
                                    delete_key
                                )

                                show_operation_result(
                                    f"Tag operation: "
                                    f"{result['action']} — "
                                    f"{delete_key}"
                                )

                            except Exception as error:

                                st.error(str(error))

            else:

                st.info(
                    "There are no tags to delete."
                )

        # -------------------------------------------------
        # Update Required Tags Together
        # -------------------------------------------------

        st.divider()

        with st.expander("Update required tags together", expanded=False):

            st.caption(
                "Update all five required tags in one operation. "
                "Existing custom tags are preserved."
            )

            with st.form(
                f"bulk_tag_form_{selected_resource_id}"
            ):

                replacement_tags = {
                    key: value
                    for key, value in resource_tags.items()
                    if key not in required_tags
                }

                for tag in required_tags:

                    existing = resource_tags.get(
                        tag,
                        ""
                    )

                    if tag in allowed_values:

                        options = [
                            "",
                            *allowed_values[tag]
                        ]

                        if existing and existing not in options:

                            options.append(existing)

                        selected_value = st.selectbox(
                            tag,
                            options=options,
                            index=options.index(existing),
                            format_func=lambda value: (
                                value if value else "Not Assigned"
                            ),
                            key=(
                                f"bulk_{selected_resource_id}_{tag}"
                            )
                        )

                    else:

                        selected_value = st.text_input(
                            tag,
                            value=existing,
                            key=(
                                f"bulk_{selected_resource_id}_{tag}"
                            )
                        )

                    if selected_value.strip():

                        replacement_tags[tag] = (
                            selected_value.strip()
                        )

                confirm_replace = st.checkbox(
                    "Confirm replacement of required tags"
                )

                replace_submitted = st.form_submit_button(
                    "Save required tags",
                    type="primary",
                )

                if replace_submitted:

                    if not confirm_replace:

                        st.warning(
                            "Confirm replacement before saving."
                        )

                    else:

                        try:

                            result = replace_resource_tags(
                                selected_resource_id,
                                replacement_tags
                            )

                            show_operation_result(
                                "Resource tags saved. "
                                f"Created: {result['created_count']}, "
                                f"Updated: {result['updated_count']}, "
                                f"Deleted: {result['deleted_count']}."
                            )

                        except Exception as error:

                            st.error(str(error))

# =========================================================
# TAB 3: TAGGING COMPLIANCE
# =========================================================

with compliance_tab:

    section_header("Tagging compliance analysis")

    st.caption(
        "Resource compliance is calculated across the "
        "complete inventory, independently of billing filters."
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Compliant resources",
        compliance["compliant_resource_count"]
    )

    col2.metric(
        "Partially tagged",
        compliance["partially_tagged_resource_count"]
    )

    col3.metric(
        "Invalid tags",
        compliance["invalid_resource_count"]
    )

    col4.metric(
        "Untagged resources",
        compliance["untagged_resource_count"]
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Required tag assignments",
        compliance["required_tag_assignments"]
    )

    col2.metric(
        "Valid assignments",
        compliance["valid_tag_assignments"]
    )

    col3.metric(
        "Missing assignments",
        compliance["missing_tag_assignments"]
    )

    col4.metric(
        "Invalid assignments",
        compliance["invalid_tag_assignments"]
    )

    section_header("Required tag coverage")

    tag_coverage = compliance[
        "tag_coverage_summary"
    ]

    fig = px.bar(
        tag_coverage,
        x="Tag",
        y=[
            "Valid Assignments",
            "Missing Assignments",
            "Invalid Assignments"
        ],
        color_discrete_sequence=[
            COLORS["success"],
            "#D4A373",
            COLORS["danger"],
        ],
        barmode="stack",
        labels={
            "value": "Tag Assignments",
            "variable": "Assignment Status"
        }
    )

    st.plotly_chart(
        style_chart(fig, height=380),
        width="stretch",
        theme=None,
        key="tagging_required_coverage",
    )

    display_table(
        tag_coverage.round(2)
    )

    section_header("Resource compliance details")

    compliance_options = sorted(
        resource_summary[
            "Compliance Status"
        ].unique().tolist()
    )

    selected_statuses = st.multiselect(
        "Filter Compliance Status",
        options=compliance_options,
        default=compliance_options,
        key="tagging_compliance_filter"
    )

    filtered_resources = resource_summary.loc[
        resource_summary["Compliance Status"].isin(
            selected_statuses
        )
    ]

    filtered_display = filtered_resources.copy()

    numeric_columns = filtered_display.select_dtypes(
        include="number"
    ).columns

    filtered_display[numeric_columns] = (
        filtered_display[numeric_columns].round(2)
    )

    display_table(filtered_display)

    section_header("Financial impact of noncompliance")

    compliance_costs = report[
        "compliance_costs"
    ]

    fig = px.bar(
        compliance_costs,
        x="Compliance Status",
        y="Cost (USD)",
        color="Compliance Status",
        color_discrete_map={
            "Compliant": COLORS["success"],
            "Partially Tagged": "#D4A373",
            "Invalid Tags": COLORS["danger"],
            "Untagged": COLORS["muted"],
        },
    )

    st.plotly_chart(
        style_chart(fig, height=380),
        width="stretch",
        theme=None,
        key="tagging_compliance_cost_bar",
    )

    display_table(
        compliance_costs.round(2)
    )

    section_header("Prioritized remediation recommendations")

    st.caption(
        "Issues are prioritized by historical resource "
        "expenditure. Repeated issues may reference the "
        "same expenditure; these amounts are not savings."
    )

    priorities = report[
        "remediation_priorities"
    ]

    if priorities.empty:

        st.success(
            "No tagging remediation issues were identified."
        )

    else:

        display_table(
            priorities.round(2)
        )

        download_csv(
            priorities,
            "Download Remediation Priorities",
            "tagging_remediation_priorities.csv",
            "tagging_remediation_download"
        )


# =========================================================
# TAB 4: COST ALLOCATION
# =========================================================

with allocation_tab:

    section_header("Cloud cost allocation")

    st.caption(
        "Analyze expenditure by Department, Project, "
        "Environment, Owner or CostCenter."
    )

    selected_dimension = st.selectbox(
        "Allocation Dimension",
        options=dimensions,
        key="tagging_allocation_dimension"
    )

    dimension_summary = coverage.loc[
        coverage["Allocation Dimension"]
        == selected_dimension
    ].iloc[0]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total expenditure",
        format_currency(
            dimension_summary["Total Cost (USD)"]
        )
    )

    col2.metric(
        "Allocated expenditure",
        format_currency(
            dimension_summary["Allocated Cost (USD)"]
        )
    )

    col3.metric(
        "Unallocated expenditure",
        format_currency(
            dimension_summary["Unallocated Cost (USD)"]
        )
    )

    col4.metric(
        "Financial coverage",
        format_percentage(
            dimension_summary["Cost Coverage (%)"]
        )
    )

    breakdown = report[
        "allocation_breakdowns"
    ][selected_dimension]

    status_breakdown = report[
        "allocation_status_breakdowns"
    ][selected_dimension]

    trends = report[
        "daily_allocation_trends"
    ][selected_dimension]

    section_header(
        f"Expenditure by {selected_dimension}"
    )

    left, right = st.columns(2)

    with left:

        if not breakdown.empty:

            fig = px.bar(
                breakdown,
                x="Tag Value",
                y="Cost (USD)",
                color="Allocation Status"
            )

            st.plotly_chart(
                style_chart(fig, height=380),
                width="stretch",
                theme=None,
                key="tagging_dimension_bar",
            )

    with right:

        if summary["total_cost"] > 0:

            fig = px.pie(
                breakdown,
                names="Tag Value",
                values="Cost (USD)",
                hole=0.4
            )

            st.plotly_chart(
                style_chart(fig, height=380),
                width="stretch",
                theme=None,
                key="tagging_dimension_pie",
            )

    display_table(
        breakdown.round(2)
    )

    section_header("Allocation status breakdown")

    display_table(
        status_breakdown.round(2)
    )

    section_header("Daily allocation trends")

    if not trends.empty:

        fig = px.area(
            trends,
            x="Date",
            y=[
                "Allocated Cost (USD)",
                "Unallocated Cost (USD)"
            ],
            labels={
                "value": "Daily Cost (USD)",
                "variable": "Allocation Status"
            }
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_daily_allocation",
        )

        fig = px.line(
            trends,
            x="Date",
            y=[
                "Cumulative Allocated Cost (USD)",
                "Cumulative Unallocated Cost (USD)"
            ],
            labels={
                "value": "Cumulative Cost (USD)",
                "variable": "Allocation Status"
            }
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_cumulative_allocation",
        )

    section_header("Coverage across all dimensions")

    fig = px.bar(
        coverage,
        x="Allocation Dimension",
        y=[
            "Cost Coverage (%)",
            "Resource Coverage (%)"
        ],
        barmode="group",
        labels={
            "value": "Coverage (%)",
            "variable": "Coverage Type"
        }
    )

    fig.update_yaxes(
        range=[0, 105]
    )

    st.plotly_chart(
        style_chart(fig, height=380),
        width="stretch",
        theme=None,
        key="tagging_dimension_coverage",
    )

    display_table(
        coverage.round(2)
    )

    st.warning(
        "Allocation dimensions overlap. Do not sum "
        "unallocated expenditure across different dimensions."
    )


# =========================================================
# TAB 5: SHOWBACK AND CHARGEBACK
# =========================================================

with chargeback_tab:

    section_header("Departmental showback and chargeback")

    st.markdown(
        """
        **Showback** provides visibility into departmental
        cloud expenditure.

        **Chargeback** models the internal assignment of
        financial responsibility for cloud expenditure.
        """
    )

    section_header("Departmental showback")

    showback = report[
        "department_showback"
    ]

    if not showback.empty:

        fig = px.bar(
            showback,
            x="Department",
            y=[
                "Compliant Cost (USD)",
                "Noncompliant Cost (USD)"
            ],
            barmode="stack",
            labels={
                "value": "Historical Cost (USD)",
                "variable": "Compliance Status"
            }
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_showback_bar",
        )

    display_table(
        showback.round(2)
    )

    section_header("Departmental service expenditure")

    service_breakdown = report[
        "department_service_breakdown"
    ]

    if not service_breakdown.empty:

        fig = px.bar(
            service_breakdown,
            x="Department",
            y="Cost (USD)",
            color="Service",
            barmode="stack"
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_department_services",
        )

    display_table(
        service_breakdown.round(2)
    )

    section_header("Original vs tag-based attribution")

    comparison = report[
        "attribution_comparison"
    ]

    if not comparison.empty:

        fig = px.bar(
            comparison,
            x="Department",
            y=[
                "Original Billing Cost (USD)",
                "Tag-Based Cost (USD)"
            ],
            barmode="group",
            labels={
                "value": "Historical Cost (USD)",
                "variable": "Attribution Method"
            }
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_attribution_comparison",
        )

    display_table(
        comparison.round(2)
    )

    st.caption(
        "Attribution changes redistribute financial "
        "responsibility without changing total expenditure."
    )

    st.divider()

    section_header(
        f"{allocation_method} Chargeback Analysis"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Directly allocated",
        format_currency(
            chargeback["directly_allocated_cost"]
        )
    )

    col2.metric(
        "Redistributed cost",
        format_currency(
            chargeback["redistributed_cost"]
        )
    )

    col3.metric(
        "Remaining unallocated",
        format_currency(
            chargeback["remaining_unallocated_cost"]
        )
    )

    col4.metric(
        "Chargeback coverage",
        format_percentage(
            chargeback["chargeback_coverage_percentage"]
        )
    )

    chargeback_details = chargeback[
        "chargeback_details"
    ]

    if not chargeback_details.empty:

        fig = px.bar(
            chargeback_details,
            x="Department",
            y=[
                "Direct Cost (USD)",
                "Redistributed Cost (USD)"
            ],
            barmode="stack",
            labels={
                "value": "Chargeback Cost (USD)",
                "variable": "Cost Component"
            }
        )

        st.plotly_chart(
            style_chart(fig, height=380),
            width="stretch",
            theme=None,
            key="tagging_chargeback_bar",
        )

    display_table(
        chargeback_details.round(2)
    )

    st.metric(
        "Total departmental chargeback",
        format_currency(
            chargeback["total_chargeback"]
        )
    )

    for warning in chargeback["warnings"]:

        st.warning(warning)

    if chargeback["fully_reconciled"]:

        st.success(
            "Departmental chargeback plus remaining "
            "unallocated expenditure reconciles to "
            f"{format_currency(chargeback['total_cost'])}."
        )

    st.info(
        "Chargeback is an illustrative internal accounting "
        "simulation. Redistribution does not improve actual "
        "resource tagging compliance or reduce cloud costs."
    )


# =========================================================
# TAB 6: DATA AND EXPORTS
# =========================================================

with exports_tab:

    section_header("Data and report exports")

    section_header("Reporting metadata")

    metadata = pd.DataFrame([
        {
            "Property": "Organization",
            "Value": summary["organization"]
        },
        {
            "Property": "Currency",
            "Value": summary["currency"]
        },
        {
            "Property": "Billing Sources",
            "Value": ", ".join(
                report["billing_sources"]
            )
        },
        {
            "Property": "Tagging Source",
            "Value": report["tagging_source"]
        },
        {
            "Property": "Selected Start Date",
            "Value": str(start_date)
        },
        {
            "Property": "Selected End Date",
            "Value": str(end_date)
        },
        {
            "Property": "Billing Records",
            "Value": str(
                summary["billing_record_count"]
            )
        },
        {
            "Property": "Chargeback Method",
            "Value": allocation_method
        },
        {
            "Property": "Financial Integrity",
            "Value": str(
                report["financial_integrity_verified"]
            )
        }
    ])

    display_table(metadata)

    section_header("Integrated billing records")

    display_table(
        report["integrated_billing"]
    )

    section_header("Inventory and attribution exceptions")

    exception_reports = {
        "Unmatched Billing Resources": (
            report["unmatched_resources"]
        ),
        "Inventory Metadata Mismatches": (
            report["metadata_mismatches"]
        ),
        "Billing Attribution Mismatches": (
            report["attribution_mismatches"]
        )
    }

    for label, data in exception_reports.items():

        with st.expander(
            f"{label} ({len(data)})"
        ):

            if data.empty:

                st.success(
                    "No exceptions identified."
                )

            else:

                display_table(data)

    st.divider()

    section_header("Download financial and compliance reports")

    executive_summary = pd.DataFrame([
        {
            "Metric": key,
            "Value": str(value)
        }
        for key, value in summary.items()
    ])

    export_reports = [
        (
            "Executive Summary",
            executive_summary,
            "tagging_executive_summary.csv"
        ),
        (
            "Resource Financial Summary",
            resource_summary,
            "tagging_resource_financial_summary.csv"
        ),
        (
            "Resource Compliance",
            compliance["resource_summary"],
            "tagging_resource_compliance.csv"
        ),
        (
            "Tag Coverage",
            compliance["tag_coverage_summary"],
            "tagging_required_tag_coverage.csv"
        ),
        (
            "Remediation Priorities",
            report["remediation_priorities"],
            "tagging_remediation_priorities.csv"
        ),
        (
            "Allocation Coverage",
            coverage,
            "tagging_allocation_coverage.csv"
        ),
        (
            "Compliance Expenditure",
            report["compliance_costs"],
            "tagging_compliance_expenditure.csv"
        ),
        (
            "Departmental Showback",
            report["department_showback"],
            "tagging_department_showback.csv"
        ),
        (
            "Departmental Service Costs",
            report["department_service_breakdown"],
            "tagging_department_services.csv"
        ),
        (
            "Attribution Comparison",
            report["attribution_comparison"],
            "tagging_attribution_comparison.csv"
        ),
        (
            "Departmental Chargeback",
            chargeback["chargeback_details"],
            "tagging_department_chargeback.csv"
        ),
        (
            "Integrated Billing Records",
            report["integrated_billing"],
            "tagging_integrated_billing.csv"
        ),
        (
            "Original Billing Records",
            report["billing_records"],
            "tagging_original_billing.csv"
        ),
        (
            "Unmatched Resources",
            report["unmatched_resources"],
            "tagging_unmatched_resources.csv"
        ),
        (
            "Inventory Metadata Mismatches",
            report["metadata_mismatches"],
            "tagging_metadata_mismatches.csv"
        ),
        (
            "Attribution Mismatches",
            report["attribution_mismatches"],
            "tagging_attribution_mismatches.csv"
        )
    ]

    export_columns = st.columns(3)

    for index, (
        label,
        data,
        filename
    ) in enumerate(export_reports):

        with export_columns[index % 3]:

            download_csv(
                data,
                f"Download {label}",
                filename,
                f"tagging_export_{index}"
            )

    section_header("Dimension-specific reports")

    export_dimension = st.selectbox(
        "Select Export Dimension",
        options=dimensions,
        key="tagging_export_dimension"
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        download_csv(
            report["allocation_breakdowns"][
                export_dimension
            ],
            "Download Allocation Breakdown",
            f"allocation_{export_dimension}.csv",
            "tagging_dimension_export_breakdown"
        )

    with col2:

        download_csv(
            report["allocation_status_breakdowns"][
                export_dimension
            ],
            "Download Allocation Status",
            f"allocation_status_{export_dimension}.csv",
            "tagging_dimension_export_status"
        )

    with col3:

        download_csv(
            report["daily_allocation_trends"][
                export_dimension
            ],
            "Download Daily Trends",
            f"allocation_trends_{export_dimension}.csv",
            "tagging_dimension_export_trends"
        )

    st.divider()

    section_header("Tagging policy and methodology")

    with st.expander(
        "Required Tags and Allowed Values"
    ):

        st.write(
            "Required tags:",
            required_tags
        )

        st.json(
            allowed_values
        )

    with st.expander(
        "Department Cost Center Mapping"
    ):

        mapping = pd.DataFrame([
            {
                "Department": department,
                "CostCenter": cost_center
            }
            for department, cost_center
            in department_cost_centers.items()
        ])

        display_table(mapping)

    with st.expander(
        "Compliance Thresholds"
    ):

        st.json(
            assumptions["compliance_thresholds"]
        )

    with st.expander(
        "Allocation and Reporting Policies"
    ):

        st.json(
            assumptions["allocation_policy"]
        )

        st.json(
            assumptions["reporting_policy"]
        )

    with st.expander(
        "Reporting Limitations and Warnings"
    ):

        for warning in report["warnings"]:

            st.markdown(
                f"- {warning}"
            )


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

st.divider()

st.caption(
    "Cloud FinOps · Cost allocation · Synthetic demonstration data"
)