"""Executive dashboard for the Cloud FinOps Platform."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from services.optimization_engine import run_optimization_analysis
from services.ui_theme import (
    COLORS,
    page_header,
    style_chart,
)




PROJECT_ROOT = Path(__file__).resolve().parent

GITHUB_URL = (
    "https://github.com/collcame/cloud-finops-platform"
)

MODULES = {
    "Financial intelligence": [
        ("Pricing Explorer", "01_Pricing_Explorer.py"),
        ("Cost Explorer", "02_Cost_Explorer.py"),
        ("Cost Reporting", "08_Cost_Reporting.py"),
    ],
    "Infrastructure planning": [
        ("Infrastructure Builder", "03_Infrastructure_Builder.py"),
        ("Cost Estimator", "04_Cost_Estimator.py"),
        ("Pricing Models", "05_Pricing_Model_Comparison.py"),
        ("Workload Simulator", "06_Workload_Simulator.py"),
    ],
    "Optimization": [
        ("Cost Optimization", "07_Cost_Optimization.py"),
        ("Resource Utilization", "10_Resource_Utilization.py"),
        ("Scaling Analysis", "12_Scaling_Cost_Analysis.py"),
        ("Storage Optimization", "13_Storage_Optimization.py"),
    ],
    "Governance": [
        ("Budget Management", "09_Budget_Management.py"),
        ("Cost Allocation", "11_Cost_Allocation.py"),
    ],
}


@st.cache_data(ttl=300, show_spinner=False)
def load_financial_summary(risk):
    return run_optimization_analysis(
        maximum_implementation_risk=risk
    )


@st.cache_data(ttl=300, show_spinner=False)
def load_historical_billing():
    data = pd.read_csv(
        PROJECT_ROOT / "data" / "sample_billing.csv"
    )

    data["Date"] = pd.to_datetime(data["Date"])

    return data


def money(value):
    return f"${value:,.2f}"


def module_link(filename, label):
    if (PROJECT_ROOT / "pages" / filename).is_file():
        st.page_link(
            f"pages/{filename}",
            label=label,
        )


# ---------------------------------------------------------
# Page header and controls
# ---------------------------------------------------------

header, controls = st.columns([3, 1])

with header:
    page_header(
        "Financial overview",
        "Cloud expenditure, budget health and optimization insights.",
        section="Workspace / Overview",
    )

with controls:
    risk = st.selectbox(
        "Implementation risk",
        ["Low", "Medium", "High"],
        index=1,
        key="overview_risk",
    )

st.caption(
    "Optimization demonstration scenario | USD | "
    "Monthly estimates"
)


# ---------------------------------------------------------
# Executive financial dashboard
# ---------------------------------------------------------

try:
    summary = load_financial_summary(risk)

    budget = float(summary["monthly_budget"])
    baseline = float(summary["baseline_monthly_cost"])
    optimized = float(summary["optimized_monthly_cost"])

    savings = baseline - optimized

    reduction = (
        savings / baseline * 100
        if baseline > 0 else 0.0
    )

    target = 15.0
    target_cost = baseline * (1 - target / 100)
    remaining = budget - optimized
    utilization = optimized / budget * 100

    selected = summary["selected_recommendations"]

    # Primary financial indicators

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Baseline monthly cost",
        money(baseline),
        delta=f"{money(abs(budget - baseline))} "
              f"{'over' if baseline > budget else 'under'} budget",
        delta_color=(
            "inverse" if baseline > budget else "off"
        ),
        delta_arrow="off",
    )

    col2.metric(
        "Optimized monthly cost",
        money(optimized),
        delta=f"-{money(savings)}",
        delta_color="inverse",
    )

    col3.metric(
        "Monthly savings",
        money(savings),
        delta=f"{len(selected)} recommendations",
        delta_color="off",
        delta_arrow="off",
    )

    col4.metric(
        "Cost reduction",
        f"{reduction:.2f}%",
        delta=f"{reduction - target:+.2f} pp vs. target",
    )

    # Historical expenditure and budget health

    history_col, budget_col = st.columns([2, 1])

    with history_col:
        with st.container(border=True):
            st.subheader("Historical expenditure")

            st.caption(
                "Independent simulated billing dataset | "
                "Complete calendar months"
            )

            try:
                billing = load_historical_billing()

                billing["Month"] = (
                    billing["Date"].dt.to_period("M")
                )

                monthly = (
                    billing.groupby("Month")["CostUSD"]
                    .sum()
                    .sort_index()
                )

                first_date = billing["Date"].min()
                last_date = billing["Date"].max()

                complete_months = [
                    month for month in monthly.index
                    if month.start_time.normalize()
                    >= first_date.normalize()
                    and month.end_time.normalize()
                    <= last_date.normalize()
                ]

                monthly = monthly.loc[complete_months]

                if monthly.empty:
                    st.info(
                        "No complete billing months available."
                    )
                else:
                    fig = go.Figure()

                    fig.add_trace(
                        go.Scatter(
                            x=[
                                month.strftime("%b %Y")
                                for month in monthly.index
                            ],
                            y=monthly.values,
                            mode="lines+markers",
                            line=dict(
                                color=COLORS["primary"],
                                width=2.5,
                            ),
                            marker=dict(size=6),
                            fill="tozeroy",
                            fillcolor="rgba(71,116,182,0.10)",
                            hovertemplate=(
                                "%{x}<br>$%{y:,.2f}"
                                "<extra></extra>"
                            ),
                        )
                    )

                    style_chart(fig, height=270)

                    fig.update_layout(
                        margin=dict(l=10, r=10, t=10, b=10),
                        showlegend=False,
                    )

                    fig.update_yaxes(
                        tickprefix="$",
                        tickformat=",.0f",
                        rangemode="tozero",
                    )

                    st.plotly_chart(
                        fig,
                        width="stretch",
                        config={"displayModeBar": False},
                    )

            except Exception:
                st.warning(
                    "Historical billing data is unavailable."
                )

    with budget_col:
        with st.container(border=True):
            st.subheader("Budget health")
            st.caption("Optimized scenario")

            used = min(max(optimized, 0), budget)
            unused = max(budget - used, 0)

            budget_color = (
                COLORS["primary"]
                if optimized <= budget
                else COLORS["danger"]
            )

            fig = go.Figure(
                go.Pie(
                    values=[used, unused],
                    labels=["Allocated", "Remaining"],
                    hole=0.82,
                    sort=False,
                    direction="clockwise",
                    marker=dict(
                        colors=[
                            budget_color,
                            COLORS["border"],
                        ]
                    ),
                    textinfo="none",
                    hovertemplate=(
                        "%{label}<br>$%{value:,.2f}"
                        "<extra></extra>"
                    ),
                )
            )

            style_chart(fig, height=205)

            fig.update_layout(
                showlegend=False,
                margin=dict(l=10, r=10, t=10, b=10),
                annotations=[
                    dict(
                        text=(
                            f"<b>{utilization:.1f}%</b>"
                            "<br>Utilization"
                        ),
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font=dict(
                            size=18,
                            color=COLORS["text"],
                        ),
                    )
                ],
            )

            st.plotly_chart(
                fig,
                width="stretch",
                config={"displayModeBar": False},
            )

            left, right = st.columns(2)

            with left:
                st.caption("Monthly budget")
                st.markdown(f"**{money(budget)}**")

            with right:
                st.caption(
                    "Remaining" if remaining >= 0 else "Over budget"
                )
                st.markdown(f"**{money(abs(remaining))}**")

    # Scenario comparison and financial objectives

    comparison_col, objectives_col = st.columns([2, 1])

    with comparison_col:
        with st.container(border=True):
            st.subheader("Expenditure comparison")
            st.caption("Monthly optimization scenario")

            labels = [
                "Baseline",
                "Monthly budget",
                "Required target",
                "Optimized",
            ]

            values = [
                baseline,
                budget,
                target_cost,
                optimized,
            ]

            fig = go.Figure(
                go.Bar(
                    x=values,
                    y=labels,
                    orientation="h",
                    marker_color=[
                        "#94A3B8",
                        "#CBD5E1",
                        "#91A9CA",
                        COLORS["primary"],
                    ],
                    text=[
                        money(value)
                        for value in values
                    ],
                    textposition="auto",
                    hovertemplate=(
                        "%{y}<br>$%{x:,.2f}"
                        "<extra></extra>"
                    ),
                )
            )

            style_chart(fig, height=250)

            fig.update_layout(
                margin=dict(l=10, r=15, t=10, b=10),
                showlegend=False,
                bargap=0.45,
            )

            fig.update_yaxes(
                autorange="reversed",
                showgrid=False,
            )

            fig.update_xaxes(
                tickprefix="$",
                tickformat=",.0f",
            )

            st.plotly_chart(
                fig,
                width="stretch",
                config={"displayModeBar": False},
            )

    with objectives_col:
        with st.container(border=True):
            st.subheader("Financial objectives")

            st.caption("Required cost reduction")
            st.markdown(
                f"**{reduction:.2f}%** / {target:.0f}% target"
            )

            st.progress(
                min(max(reduction / target, 0.0), 1.0)
            )

            if reduction >= target:
                st.markdown(":green[Target achieved]")
            else:
                st.markdown(":orange[Below target]")

            st.divider()

            st.caption("Annual recurring savings")
            st.markdown(
                f"### {money(savings * 12)}"
            )

            st.caption("Excludes one-time implementation costs.")

            if optimized <= budget:
                st.markdown(":green[Within monthly budget]")
            else:
                st.markdown(":red[Above monthly budget]")

            module_link(
                "07_Cost_Optimization.py",
                "Explore recommendations",
            )

    # Service-level financial analysis

    with st.container(border=True):
        st.subheader("Expenditure by service")

        st.caption(
            "Baseline and optimized monthly costs "
            "from the optimization scenario"
        )

        service_data = summary["service_summary"]

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                name="Baseline",
                x=service_data["Service"],
                y=service_data["Monthly Cost (USD)"],
                marker_color="#CBD5E1",
                hovertemplate="$%{y:,.2f}<extra></extra>",
            )
        )

        fig.add_trace(
            go.Bar(
                name="Optimized",
                x=service_data["Service"],
                y=service_data[
                    "Optimized Monthly Cost (USD)"
                ],
                marker_color=COLORS["primary"],
                hovertemplate="$%{y:,.2f}<extra></extra>",
            )
        )

        style_chart(fig, height=300)

        fig.update_layout(
            barmode="group",
            bargap=0.35,
        )

        fig.update_yaxes(
            tickprefix="$",
            tickformat=",.0f",
        )

        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
        )

    # Selected savings opportunities

    with st.container(border=True):
        title_col, action_col = st.columns([3, 1])

        with title_col:
            st.subheader("Savings opportunities")
            st.caption(
                "Selected, non-overlapping recommendations"
            )

        with action_col:
            module_link(
                "07_Cost_Optimization.py",
                "View full analysis",
            )

        if selected.empty:
            st.info(
                "No recommendations selected at this risk level."
            )
        else:
            available_columns = [
                column for column in [
                    "Resource Name",
                    "Category",
                    "Recommendation",
                    "Implementation Risk",
                    "Monthly Savings (USD)",
                ]
                if column in selected.columns
            ]

            display = (
                selected.sort_values(
                    "Monthly Savings (USD)",
                    ascending=False,
                )[available_columns]
            )

            st.dataframe(
                display,
                hide_index=True,
                width="stretch",
                column_config={
                    "Monthly Savings (USD)":
                        st.column_config.NumberColumn(
                            "Monthly savings",
                            format="$%.2f",
                        )
                },
            )

except Exception as error:
    st.warning(
        "The financial overview is temporarily unavailable. "
        "Other platform modules remain accessible."
    )

    with st.expander("Diagnostic information"):
        st.code(f"{type(error).__name__}: {error}")


# ---------------------------------------------------------
# Module directory
# ---------------------------------------------------------

st.subheader("Workspace tools")
st.caption("Explore the complete FinOps platform.")

columns = st.columns(4)

for column, (category, modules) in zip(
    columns, MODULES.items()
):
    with column:
        with st.container(border=True):
            st.markdown(f"**{category}**")

            for label, filename in modules:
                module_link(filename, label)


# ---------------------------------------------------------
# Secondary project information
# ---------------------------------------------------------

with st.expander("Data sources and methodology"):
    st.markdown(
        """
        - **Floci AWS emulator:** AWS-compatible pricing
          and available cost retrieval.
        - **Synthetic datasets:** Billing, utilization,
          workload, storage and optimization scenarios.
        - **Illustrative pricing:** Documented assumptions
          for unsupported emulator pricing components.

        Historical billing and optimization scenarios are
        independent datasets and must not be combined
        without reconciliation.

        Financial results are modeled estimates, not actual
        production AWS billing or guaranteed savings.
        Production performance, availability and savings
        require independent validation.
        """
    )

with st.expander("About this platform"):
    st.markdown(
        """
        **Intelligent Cloud FinOps Platform**

        Developed by Cameron Collins.

        Sheridan College | Cloud Economics | Fall 2026

        Python, Streamlit, Plotly, Pandas, SQLite,
        Boto3, Floci and Docker.
        """
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Functional modules", "13")
    col2.metric("Verified tests", "1,427")
    col3.metric("Regression failures", "0")

    st.caption(
        "Verified regression results from the completed "
        "v1.0.0 academic release."
    )

    st.link_button(
        "View project repository",
        GITHUB_URL,
    )

st.divider()

st.caption(
    "Cloud FinOps Platform | Demonstration environment | USD"
)
