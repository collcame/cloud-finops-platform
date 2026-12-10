import sqlite3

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

from services.budget_service import (
    load_budget_assumptions,
    load_reporting_data,
    list_budgets,
    create_budget,
    update_budget,
    delete_budget,
    seed_default_budgets,
    generate_budget_monitoring_report,
    calculate_aggregate_budget_summary,
)


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Cloud FinOps | Budget Management",
    page_icon=":material/cloud:",
    layout="wide",
)

apply_theme()

page_header(
    "Budget management",
    "Manage cloud spending allocations, monitor budget performance "
    "and forecast potential expenditure overruns.",
    "Financial Governance / Budget Management",
)


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

assumptions = load_budget_assumptions()

STATUS_COLORS = {
    "Normal": COLORS["success"],
    "Warning": "#D4A373",
    "High": COLORS["warning"],
    "Critical": COLORS["danger"],
    "Over Budget": "#991B1B",
    "Unavailable": COLORS["muted"],
}

STATUS_ORDER = [
    "Normal",
    "Warning",
    "High",
    "Critical",
    "Over Budget",
    "Unavailable",
]


# ---------------------------------------------------------
# Utility Functions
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
        width="stretch",
    )


def display_status(status):

    if status == "Normal":
        st.success(status)

    elif status in ["Warning", "High"]:
        st.warning(status)

    elif status in ["Critical", "Over Budget"]:
        st.error(status)

    else:
        st.info(status)


@st.cache_data(ttl=60, show_spinner=False)
def get_billing_data(data_source, days):

    return load_reporting_data(
        data_source=data_source,
        days=days,
    )


# ---------------------------------------------------------
# Session Feedback
# ---------------------------------------------------------

if "budget_feedback" in st.session_state:

    st.success(
        st.session_state.pop("budget_feedback")
    )


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

with st.expander("Monitoring configuration", expanded=False):

    source_col, retrieval_col = st.columns(2)

    with source_col:
        data_source = st.selectbox(
            "Billing data source",
            [
                "Simulated Billing Data",
                "Floci Cost Explorer API",
            ],
        )

    with retrieval_col:
        if data_source == "Floci Cost Explorer API":
            retrieval_days = st.selectbox(
                "Billing retrieval period",
                [30, 60, 90, 180],
                index=2,
                format_func=lambda value: f"{value} days",
            )
        else:
            retrieval_days = 180
            st.caption("Historical dataset: 180 days")

    if st.button(
        "Refresh billing data",
        icon=":material/refresh:",
    ):
        get_billing_data.clear()
        st.rerun()

    try:
        billing_data = get_billing_data(
            data_source,
            retrieval_days,
        )
    except Exception as error:
        st.error(f"Unable to retrieve billing data: {error}")
        st.stop()

    latest_billing_date = (
        billing_data["Date"].max()
        if not billing_data.empty
        else pd.Timestamp.today().normalize()
    )

    cutoff_col, year_col, month_col, scope_col = st.columns(4)

    with cutoff_col:
        reporting_date = st.date_input(
            "Reporting cutoff date",
            value=latest_billing_date.date(),
            key=f"budget_cutoff_{data_source}_{retrieval_days}",
        )

    available_years = sorted(
        set(
            billing_data["Date"].dt.year.tolist()
            + [
                reporting_date.year,
                reporting_date.year + 1,
            ]
        )
    )

    with year_col:
        selected_year = st.selectbox(
            "Budget year",
            available_years,
            index=available_years.index(reporting_date.year),
        )

    month_names = {
        1: "January",
        2: "February",
        3: "March",
        4: "April",
        5: "May",
        6: "June",
        7: "July",
        8: "August",
        9: "September",
        10: "October",
        11: "November",
        12: "December",
    }

    with month_col:
        selected_month = st.selectbox(
            "Budget month",
            list(month_names.keys()),
            index=reporting_date.month - 1,
            format_func=lambda value: month_names[value],
        )

    with scope_col:
        selected_scope = st.selectbox(
            "Budget scope",
            ["Department", "Organization"],
        )

    st.caption(
        f"Latest billing date: "
        f"{latest_billing_date.strftime('%Y-%m-%d')} "
        "· Currency: USD"
    )


# ---------------------------------------------------------
# Generate Monitoring Report
# ---------------------------------------------------------

try:

    report = generate_budget_monitoring_report(
        billing_data=billing_data,
        year=selected_year,
        month=selected_month,
        as_of_date=reporting_date,
    )

    summary = calculate_aggregate_budget_summary(
        monitoring_report=report,
        scope=selected_scope,
    )

except Exception as error:

    st.error(
        f"Unable to generate budget monitoring report: {error}"
    )

    st.stop()

details = report["budget_details"]

scope_details = details[
    details["Scope"] == selected_scope
].copy()

scope_alerts = report["alerts"][
    report["alerts"]["Scope"] == selected_scope
].copy()

saved_budgets = list_budgets()

default_departments = [
    item["department"]
    for item in assumptions["department_budgets"]
]

billing_departments = [
    department
    for department in billing_data["Department"].unique()
    if department not in ["Unallocated", "Not provided"]
]

saved_departments = [
    budget["department"]
    for budget in saved_budgets
    if budget["department"] is not None
]

departments = sorted(
    set(
        default_departments
        + billing_departments
        + saved_departments
    )
)


# ---------------------------------------------------------
# Reporting Context
# ---------------------------------------------------------

st.caption(
    f"Reporting period: "
    f"{month_names[selected_month]} {selected_year} | "
    f"Cutoff: {reporting_date} | "
    f"Scope: {selected_scope} | Source: {data_source}"
)

if data_source == "Floci Cost Explorer API":

    st.info(
        "Floci billing records may not contain departmental "
        "metadata. Department-level spending and forecasts "
        "will be unavailable when matching records do not exist."
    )

st.caption(
    "Organization-wide and departmental budgets are evaluated "
    "separately to prevent double-counting. Departmental totals "
    "include only departments with configured budgets."
)


# ---------------------------------------------------------
# Dashboard Tabs
# ---------------------------------------------------------

(
    overview_tab,
    management_tab,
    alerts_tab,
    exports_tab,
) = st.tabs([
    "Overview",
    "Manage budgets",
    "Alerts & forecasts",
    "Exports & methodology",
])


# =========================================================
# TAB 1: BUDGET OVERVIEW
# =========================================================

with overview_tab:

    section_header("Budget overview")

    if summary["budget_count"] == 0:

        st.warning(
            f"No {selected_scope.lower()} budgets are configured. "
            "Use the Manage budgets tab to create budgets."
        )

    else:

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Monthly allocation",
            format_currency(
                summary["total_monthly_allocation"]
            ),
        )

        col2.metric(
            "Actual spending",
            format_currency(
                summary["total_actual_spending"]
            ),
        )

        col3.metric(
            "Remaining budget",
            format_currency(
                summary["total_remaining_budget"]
            ),
        )

        col4.metric(
            "Actual utilization",
            format_percentage(
                summary["aggregate_utilization_percentage"]
            ),
        )

        with st.expander("Additional financial metrics"):
            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Projected spending",
                format_currency(
                    summary["total_projected_spending"]
                ),
            )

            col2.metric(
                "Projected utilization",
                format_percentage(
                    summary["projected_utilization_percentage"]
                ),
            )

            col3.metric(
                "Projected net overrun",
                format_currency(
                    summary["net_projected_overrun"]
                ),
            )

            col4.metric(
                "Budgets monitored",
                summary["budget_count"],
            )

        st.divider()

        section_header("Aggregate budget status")

        status_col1, status_col2 = st.columns(2)

        with status_col1:

            st.markdown("**Actual Budget Status**")

            display_status(
                summary["aggregate_status"]
            )

            utilization = summary[
                "aggregate_utilization_percentage"
            ]

            if utilization is not None:

                st.progress(
                    min(max(utilization / 100, 0), 1.0),
                    text=format_percentage(utilization),
                )

        with status_col2:

            st.markdown("**Projected Budget Status**")

            display_status(
                summary["projected_status"]
            )

            utilization = summary[
                "projected_utilization_percentage"
            ]

            if utilization is not None:

                st.progress(
                    min(max(utilization / 100, 0), 1.0),
                    text=format_percentage(utilization),
                )

        if summary["projected_over_budget"] is True:

            st.error(
                "Projected spending exceeds the monthly "
                f"allocation by "
                f"{format_currency(summary['net_projected_overrun'])}."
            )

        elif summary["projected_over_budget"] is False:

            st.success(
                "Projected spending remains within the "
                "configured monthly allocation."
            )

        for warning in summary["warnings"]:

            st.warning(warning)

        st.divider()

        section_header("Budget and spending comparison")

        comparison = scope_details[[
            "Budget Name",
            "Monthly Budget (USD)",
            "Actual Spending (USD)",
            "Projected Monthly Spending (USD)",
        ]].melt(
            id_vars="Budget Name",
            var_name="Cost Category",
            value_name="Cost (USD)",
        )

        comparison["Cost (USD)"] = pd.to_numeric(
            comparison["Cost (USD)"],
            errors="coerce",
        )

        comparison = comparison.dropna(
            subset=["Cost (USD)"]
        )

        figure = px.bar(
            comparison,
            x="Budget Name",
            y="Cost (USD)",
            color="Cost Category",
            barmode="group",
            color_discrete_map={
                "Monthly Budget (USD)": COLORS["primary"],
                "Actual Spending (USD)": COLORS["success"],
                "Projected Monthly Spending (USD)": "#D4A373",
            },
        )

        figure.update_layout(
            xaxis_title="Budget",
            yaxis_title="Monthly Cost (USD)",
            legend_title_text="",
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        section_header("Budget utilization by allocation")

        utilization_data = scope_details.dropna(
            subset=["Budget Utilization (%)"]
        )

        if not utilization_data.empty:

            figure = px.bar(
                utilization_data,
                x="Budget Utilization (%)",
                y="Budget Name",
                color="Status",
                orientation="h",
                color_discrete_map=STATUS_COLORS,
                category_orders={
                    "Status": STATUS_ORDER,
                },
            )

            for threshold in assumptions[
                "alert_thresholds"
            ].values():

                figure.add_vline(
                    x=threshold,
                    line_dash="dash",
                    annotation_text=f"{threshold}%",
                    annotation_position="top right",
                    annotation_font_size=10,
                    line_color=COLORS["muted"],
                )

            st.plotly_chart(
                style_chart(figure, height=380),
                width="stretch",
                theme=None,
            )

        else:

            st.info(
                "No actual utilization data is available."
            )

        section_header("Budget status distribution")

        status_counts = (
            scope_details["Status"]
            .value_counts()
            .rename_axis("Status")
            .reset_index(name="Budget Count")
        )

        figure = px.pie(
            status_counts,
            names="Status",
            values="Budget Count",
            hole=0.45,
            color="Status",
            color_discrete_map=STATUS_COLORS,
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

        section_header("Budget performance details")

        display_dataframe(
            scope_details[[
                "Budget Name",
                "Monthly Budget (USD)",
                "Actual Spending (USD)",
                "Remaining Budget (USD)",
                "Budget Utilization (%)",
                "Status",
                "Projected Monthly Spending (USD)",
                "Forecast Alert",
            ]].round(2)
        )


# =========================================================
# TAB 2: BUDGET MANAGEMENT
# =========================================================

with management_tab:

    section_header("Budget administration")

    st.caption(
        "Budget definitions are recurring monthly allocations "
        "stored persistently in SQLite."
    )

    section_header("Default departmental budgets")

    default_budget_table = pd.DataFrame(
        assumptions["department_budgets"]
    ).rename(columns={
        "department": "Department",
        "monthly_budget": "Monthly Budget (USD)",
    })

    display_dataframe(default_budget_table)

    if st.button("Provision missing default budgets"):

        try:

            result = seed_default_budgets()

            st.session_state["budget_feedback"] = (
                f"Created {result['created_count']} budget(s). "
                f"Preserved {result['skipped_count']} "
                "existing budget(s)."
            )

            st.rerun()

        except Exception as error:

            st.error(f"Budget provisioning failed: {error}")

    st.divider()

    section_header("Create budget")

    create_scope = st.selectbox(
        "New budget scope",
        ["Department", "Organization"],
        key="create_budget_scope",
    )

    with st.form("create_budget_form"):

        name = st.text_input(
            "Budget name",
        )

        department = None

        if create_scope == "Department":

            department = st.selectbox(
                "Department",
                departments,
            )

        monthly_budget = st.number_input(
            "Monthly budget (USD)",
            min_value=0.01,
            value=1000.0,
            step=100.0,
        )

        description = st.text_area(
            "Budget description",
        )

        submitted = st.form_submit_button(
            "Create budget",
            type="primary",
        )

        if submitted:

            try:

                create_budget(
                    name=name,
                    scope=create_scope,
                    monthly_budget=monthly_budget,
                    department=department,
                    description=description,
                )

                st.session_state["budget_feedback"] = (
                    "Budget created successfully."
                )

                st.rerun()

            except sqlite3.IntegrityError:

                st.error(
                    "A budget already exists for this "
                    "department or organization."
                )

            except ValueError as error:

                st.error(str(error))

    st.divider()

    section_header("Saved budgets")

    if not saved_budgets:

        st.info("No budgets have been created.")

    else:

        saved_table = pd.DataFrame(saved_budgets)

        display_dataframe(
            saved_table[[
                "id",
                "name",
                "scope",
                "department",
                "monthly_budget",
                "description",
            ]].rename(columns={
                "id": "Budget ID",
                "name": "Budget Name",
                "scope": "Scope",
                "department": "Department",
                "monthly_budget": "Monthly Budget (USD)",
                "description": "Description",
            })
        )

        budget_lookup = {
            budget["id"]: budget
            for budget in saved_budgets
        }

        selected_budget_id = st.selectbox(
            "Select budget to manage",
            list(budget_lookup.keys()),
            format_func=lambda budget_id: (
                f"{budget_lookup[budget_id]['name']} "
                f"(ID {budget_id})"
            ),
        )

        selected_budget = budget_lookup[
            selected_budget_id
        ]

        section_header("Edit budget")

        edit_scope = st.selectbox(
            "Budget scope",
            ["Department", "Organization"],
            index=(
                0
                if selected_budget["scope"] == "Department"
                else 1
            ),
            key=f"edit_scope_{selected_budget_id}",
        )

        with st.form(
            f"edit_budget_form_{selected_budget_id}"
        ):

            edited_name = st.text_input(
                "Budget name",
                value=selected_budget["name"],
            )

            edited_department = None

            if edit_scope == "Department":

                department_index = (
                    departments.index(
                        selected_budget["department"]
                    )
                    if selected_budget["department"]
                    in departments
                    else 0
                )

                edited_department = st.selectbox(
                    "Department",
                    departments,
                    index=department_index,
                )

            edited_amount = st.number_input(
                "Monthly budget (USD)",
                min_value=0.01,
                value=float(
                    selected_budget["monthly_budget"]
                ),
                step=100.0,
            )

            edited_description = st.text_area(
                "Budget description",
                value=selected_budget["description"],
            )

            update_submitted = st.form_submit_button(
                "Save changes",
                type="primary",
            )

            if update_submitted:

                try:

                    updated = update_budget(
                        budget_id=selected_budget_id,
                        name=edited_name,
                        scope=edit_scope,
                        monthly_budget=edited_amount,
                        department=edited_department,
                        description=edited_description,
                    )

                    if updated:

                        st.session_state[
                            "budget_feedback"
                        ] = "Budget updated successfully."

                        st.rerun()

                    else:

                        st.error("Budget no longer exists.")

                except sqlite3.IntegrityError:

                    st.error(
                        "Another budget already exists "
                        "for the selected scope."
                    )

                except ValueError as error:

                    st.error(str(error))

        with st.popover("Delete budget"):

            st.warning(
                f"Delete '{selected_budget['name']}'? "
                "This operation cannot be undone."
            )

            if st.button(
                "Confirm deletion",
                key=f"delete_budget_{selected_budget_id}",
            ):

                if delete_budget(selected_budget_id):

                    st.session_state["budget_feedback"] = (
                        "Budget deleted successfully."
                    )

                    st.rerun()

                else:

                    st.error("Budget no longer exists.")


# =========================================================
# TAB 3: ALERTS AND FORECASTS
# =========================================================

with alerts_tab:

    section_header("Budget alerts and spending forecasts")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Active alerts",
        len(scope_alerts),
    )

    col2.metric(
        "Currently over budget",
        summary["over_budget_count"],
    )

    col3.metric(
        "Projected overruns",
        summary["projected_overrun_count"],
    )

    col4.metric(
        "Available forecasts",
        summary["forecast_available_count"],
    )

    section_header("Budget thresholds")

    threshold_table = pd.DataFrame([
        {
            "Threshold": "Below 50%",
            "Status": "Normal",
        },
        {
            "Threshold": "50% to below 80%",
            "Status": "Warning",
        },
        {
            "Threshold": "80% to below 100%",
            "Status": "High",
        },
        {
            "Threshold": "Exactly 100%",
            "Status": "Critical",
        },
        {
            "Threshold": "Above 100%",
            "Status": "Over Budget",
        },
    ])

    display_dataframe(threshold_table)

    section_header("Active budget alerts")

    if scope_alerts.empty:

        st.info(
            "No active alerts for the selected budget scope."
        )

    else:

        for _, alert in scope_alerts.iterrows():

            with st.expander(
                f"{alert['Budget Name']} — "
                f"{alert['Forecast Alert']}"
            ):

                display_status(alert["Status"])

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Monthly Budget",
                    format_currency(
                        alert["Monthly Budget (USD)"]
                    ),
                )

                col2.metric(
                    "Actual spending",
                    format_currency(
                        alert["Actual Spending (USD)"]
                    ),
                )

                col3.metric(
                    "Projected spending",
                    format_currency(
                        alert["Projected Monthly Spending (USD)"]
                    ),
                )

                st.write(
                    "**Actual utilization:** "
                    + format_percentage(
                        alert["Budget Utilization (%)"]
                    )
                )

                st.write(
                    "**Projected utilization:** "
                    + format_percentage(
                        alert["Projected Utilization (%)"]
                    )
                )

                st.write(
                    "**Projected overrun:** "
                    + format_currency(
                        alert["Projected Overrun (USD)"]
                    )
                )

                st.write(
                    "**Forecast alert:** "
                    + alert["Forecast Alert"]
                )

                st.write(
                    "**Observed billing days:** "
                    f"{alert['Observed Days']} / "
                    f"{alert['Elapsed Days']}"
                )

                if alert["Missing Days"] > 0:

                    st.warning(
                        "Billing coverage is incomplete. "
                        "Actual spending may be understated."
                    )

                if not alert["Forecast Available"]:

                    st.info(
                        "A forecast cannot be calculated "
                        "with the available billing data."
                    )

    st.divider()

    section_header("Projected budget overruns")

    projected_overruns = scope_details[
        scope_details["Projected Overrun (USD)"] > 0
    ].copy()

    if not projected_overruns.empty:

        figure = px.bar(
            projected_overruns.sort_values(
                "Projected Overrun (USD)"
            ),
            x="Projected Overrun (USD)",
            y="Budget Name",
            orientation="h",
            color_discrete_sequence=[COLORS["danger"]],
        )

        st.plotly_chart(
            style_chart(figure, height=380),
            width="stretch",
            theme=None,
        )

    else:

        st.info(
            "No projected overruns have been identified "
            "from the available forecasts."
        )

    section_header("Forecast details")

    display_dataframe(
        scope_details[[
            "Budget Name",
            "Calendar Days",
            "Elapsed Days",
            "Observed Days",
            "Missing Days",
            "Remaining Days",
            "Average Daily Spending (USD)",
            "Projected Monthly Spending (USD)",
            "Projected Overrun (USD)",
            "Forecast Status",
            "Forecast Alert",
        ]].round(2)
    )

    with st.expander("Forecast methodology"):

        st.markdown(
            """
            Monthly spending is projected using the average
            observed daily expenditure.

            Forecasts are withheld when billing records are
            missing for one or more elapsed days.

            Completed historical months return actual monthly
            spending instead of a future projection.

            This method assumes a constant daily spending rate
            and does not account for future workload changes,
            seasonality, or unexpected expenses.
            """
        )

        st.latex(
            r"\text{Projected Spending} = "
            r"\frac{\text{Actual Spending}}"
            r"{\text{Observed Days}}"
            r"\times \text{Calendar Days}"
        )


# =========================================================
# TAB 4: DATA AND EXPORTS
# =========================================================

with exports_tab:

    section_header("Budget data and exports")

    section_header("Detailed budget monitoring records")

    display_dataframe(
        scope_details.round(2)
    )

    download_csv(
        scope_details,
        "Download Budget Monitoring CSV",
        "budget_monitoring.csv",
        "download_budget_monitoring",
    )

    section_header("Aggregate financial summary")

    summary_export = pd.DataFrame([{
        key: value
        for key, value in summary.items()
        if key != "warnings"
    }])

    summary_display = summary_export.T.reset_index().rename(
        columns={
            "index": "Metric",
            0: "Value",
        }
    )

    summary_display["Value"] = (
        summary_display["Value"].astype(str)
    )

    display_dataframe(summary_display)

    download_csv(
        summary_export,
        "Download Aggregate Budget Summary CSV",
        "budget_summary.csv",
        "download_budget_summary",
    )

    section_header("Budget alerts")

    display_dataframe(
        scope_alerts.round(2)
    )

    download_csv(
        scope_alerts,
        "Download Budget Alerts CSV",
        "budget_alerts.csv",
        "download_budget_alerts",
    )

    section_header("Saved budget definitions")

    if saved_budgets:

        download_csv(
            pd.DataFrame(saved_budgets),
            "Download Saved Budgets CSV",
            "saved_budgets.csv",
            "download_saved_budgets",
        )

    else:

        st.info("No saved budget definitions to export.")

    section_header("Data sources and limitations")

    st.write(
        "**Billing source:**",
        data_source,
    )

    st.write(
        "**Reporting cutoff:**",
        str(reporting_date),
    )

    st.write(
        "**Selected budget scope:**",
        selected_scope,
    )

    st.write(
        "**Currency:**",
        report["currency"],
    )

    st.markdown(
        """
        - Simulated billing records represent an academic
          demonstration rather than actual AWS charges.
        - Floci billing records may have limited spending
          and departmental information.
        - Current budget definitions are applied to historical
          reporting periods; historical budget versions
          are not maintained.
        - Organization and departmental allocations are
          evaluated independently.
        - Departmental summaries exclude departments without
          configured budgets.
        - Forecasts assume a constant average daily
          spending rate.
        - Daily billing coverage does not guarantee that
          every individual resource charge is present.
        - Budget alerts are informational and do not
          automatically restrict infrastructure usage.
        """
    )

    if report["warnings"]:

        with st.expander("Billing coverage warnings"):

            for warning in report["warnings"]:

                st.warning(warning)

    with st.expander("Budget assumptions"):

        st.json(assumptions)

st.divider()

st.caption(
    "Cloud FinOps · Budget management · USD"
)
