
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import inch

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)

from reportlab.graphics.shapes import (
    Drawing,
    Rect,
    String,
)


# ---------------------------------------------------------
# Report Appearance
# ---------------------------------------------------------

NAVY = colors.HexColor("#17365D")
BLUE = colors.HexColor("#2563EB")
GREEN = colors.HexColor("#15803D")
RED = colors.HexColor("#B91C1C")
GRAY = colors.HexColor("#64748B")
LIGHT_GRAY = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
DARK = colors.HexColor("#1E293B")


# ---------------------------------------------------------
# Formatting Helpers
# ---------------------------------------------------------

def format_currency(value):

    if value is None or pd.isna(value):

        return "N/A"

    value = float(value)

    if 0 < abs(value) < 0.01:

        return f"${value:,.12f}"

    return f"${value:,.2f}"


def format_percentage(value):

    if value is None or pd.isna(value):

        return "N/A"

    return f"{float(value):,.2f}%"


def format_date(value):

    if value is None or pd.isna(value):

        return "N/A"

    return pd.Timestamp(value).strftime(
        "%Y-%m-%d"
    )


def format_boolean(value):

    return "Yes" if value else "No"


# ---------------------------------------------------------
# Report Styles
# ---------------------------------------------------------

def create_report_styles():

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=29,
            textColor=NAVY,
            spaceAfter=14,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportSubtitle",
            fontName="Helvetica",
            fontSize=11,
            leading=15,
            textColor=GRAY,
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=10,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SubsectionHeading",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=7,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportBody",
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=DARK,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportNote",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=GRAY,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=DARK,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=colors.white,
        )
    )

    return styles


# ---------------------------------------------------------
# Paragraph Helper
# ---------------------------------------------------------

def make_paragraph(
    value,
    styles,
    style_name="ReportBody",
):

    if value is None:

        value = "N/A"

    return Paragraph(
        escape(str(value)),
        styles[style_name],
    )


# ---------------------------------------------------------
# Table Helper
# ---------------------------------------------------------

def create_report_table(
    headers,
    rows,
    styles,
    column_widths=None,
):

    table_data = [
        [
            make_paragraph(
                header,
                styles,
                "TableHeader",
            )
            for header in headers
        ]
    ]

    for row in rows:

        table_data.append([
            make_paragraph(
                value,
                styles,
                "TableCell",
            )
            for value in row
        ])

    table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                NAVY,
            ),
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [
                    colors.white,
                    LIGHT_GRAY,
                ],
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.35,
                BORDER,
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP",
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                7,
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                7,
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
        ])
    )

    return table


# ---------------------------------------------------------
# DataFrame Table Helper
# ---------------------------------------------------------

def create_dataframe_table(
    dataframe,
    columns,
    styles,
    column_widths=None,
    currency_columns=None,
    percentage_columns=None,
    boolean_columns=None,
):

    currency_columns = currency_columns or []

    percentage_columns = percentage_columns or []

    boolean_columns = boolean_columns or []

    rows = []

    for _, record in dataframe.iterrows():

        row = []

        for column in columns:

            value = record[column]

            if column in currency_columns:

                value = format_currency(value)

            elif column in percentage_columns:

                value = format_percentage(value)

            elif column in boolean_columns:

                value = format_boolean(value)

            elif pd.isna(value):

                value = "N/A"

            row.append(value)

        rows.append(row)

    return create_report_table(
        headers=columns,
        rows=rows,
        styles=styles,
        column_widths=column_widths,
    )


# ---------------------------------------------------------
# Horizontal Bar Chart
# ---------------------------------------------------------

def create_cost_bar_chart(
    labels,
    values,
    width=480,
    bar_color=BLUE,
):

    if len(labels) != len(values):

        raise ValueError(
            "Chart labels and values must match."
        )

    if not labels:

        return Drawing(width, 30)

    row_height = 30

    height = len(labels) * row_height + 15

    drawing = Drawing(
        width,
        height,
    )

    maximum = max(values)

    label_width = 160

    value_width = 100

    available_width = (
        width - label_width - value_width
    )

    for index, (label, value) in enumerate(
        zip(labels, values)
    ):

        y = height - (
            index + 1
        ) * row_height

        bar_width = (
            value / maximum * available_width
            if maximum > 0
            else 0
        )

        drawing.add(
            String(
                0,
                y + 6,
                str(label)[:30],
                fontName="Helvetica",
                fontSize=8,
                fillColor=DARK,
            )
        )

        drawing.add(
            Rect(
                label_width,
                y,
                available_width,
                17,
                fillColor=LIGHT_GRAY,
                strokeColor=None,
            )
        )

        if bar_width > 0:

            drawing.add(
                Rect(
                    label_width,
                    y,
                    bar_width,
                    17,
                    fillColor=bar_color,
                    strokeColor=None,
                )
            )

        drawing.add(
            String(
                width - value_width + 8,
                y + 6,
                format_currency(value),
                fontName="Helvetica-Bold",
                fontSize=8,
                fillColor=DARK,
            )
        )

    return drawing


# ---------------------------------------------------------
# Page Header and Footer
# ---------------------------------------------------------

def draw_page_header_footer(
    canvas,
    document,
):

    page_width, page_height = A4

    canvas.saveState()

    canvas.setStrokeColor(BORDER)

    canvas.line(
        45,
        page_height - 35,
        page_width - 45,
        page_height - 35,
    )

    canvas.setFont(
        "Helvetica",
        8,
    )

    canvas.setFillColor(GRAY)

    canvas.drawString(
        45,
        page_height - 25,
        "Cloud FinOps Platform",
    )

    canvas.drawRightString(
        page_width - 45,
        page_height - 25,
        "Management Report",
    )

    canvas.line(
        45,
        40,
        page_width - 45,
        40,
    )

    canvas.drawString(
        45,
        26,
        "Academic FinOps Analysis | USD",
    )

    canvas.drawRightString(
        page_width - 45,
        26,
        f"Page {document.page}",
    )

    canvas.restoreState()


# ---------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------

def add_executive_summary(
    story,
    report,
    styles,
):

    metadata = report["metadata"]

    historical = report["historical"]["summary"]

    optimization = report["optimization"]["summary"]

    infrastructure = report["infrastructure"]

    story.append(
        make_paragraph(
            metadata["report_title"],
            styles,
            "ReportTitle",
        )
    )

    story.append(
        make_paragraph(
            optimization["organization"],
            styles,
            "ReportSubtitle",
        )
    )

    story.append(
        make_paragraph(
            f"Generated: {metadata['generated_at']}",
            styles,
            "ReportNote",
        )
    )

    story.append(
        make_paragraph(
            "1. Executive Summary",
            styles,
            "SectionHeading",
        )
    )

    story.append(
        make_paragraph(
            "This report consolidates historical cloud "
            "spending, hypothetical infrastructure "
            "estimates and modeled optimization outcomes. "
            "These are independent financial scenarios "
            "and must not be added together.",
            styles,
        )
    )

    story.append(
        make_paragraph(
            "Historical Billing",
            styles,
            "SubsectionHeading",
        )
    )

    historical_rows = [
        [
            "Reporting period",
            (
                f"{format_date(historical['start_date'])}"
                " to "
                f"{format_date(historical['end_date'])}"
            ),
        ],
        [
            "Total recorded spending",
            format_currency(
                historical["total_cost"]
            ),
        ],
        [
            "Average daily spending",
            format_currency(
                historical["average_daily_cost"]
            ),
        ],
        [
            "Projected 30-day spending",
            format_currency(
                historical["projected_monthly_cost"]
            ),
        ],
        [
            "Annualized spending run rate",
            format_currency(
                historical["annualized_cost"]
            ),
        ],
        [
            "Billing records",
            historical["record_count"],
        ],
    ]

    story.append(
        create_report_table(
            ["Metric", "Result"],
            historical_rows,
            styles,
            [240, 240],
        )
    )

    story.append(
        make_paragraph(
            "Optimization Scenario",
            styles,
            "SubsectionHeading",
        )
    )

    optimization_rows = [
        [
            "Monthly budget",
            format_currency(
                optimization["monthly_budget"]
            ),
        ],
        [
            "Baseline monthly cost",
            format_currency(
                optimization["baseline_monthly_cost"]
            ),
        ],
        [
            "Optimized monthly cost",
            format_currency(
                optimization["optimized_monthly_cost"]
            ),
        ],
        [
            "Potential monthly savings",
            format_currency(
                optimization["monthly_savings"]
            ),
        ],
        [
            "Annual recurring savings",
            format_currency(
                optimization["annual_savings"]
            ),
        ],
        [
            "First-year net savings",
            format_currency(
                optimization["first_year_net_savings"]
            ),
        ],
        [
            "Modeled cost reduction",
            format_percentage(
                optimization["savings_percentage"]
            ),
        ],
        [
            "Optimization target achieved",
            format_boolean(
                optimization["target_achieved"]
            ),
        ],
        [
            "Optimized cost within budget",
            format_boolean(
                optimization["optimized_within_budget"]
            ),
        ],
        [
            "Maximum implementation risk",
            optimization["maximum_implementation_risk"],
        ],
    ]

    story.append(
        create_report_table(
            ["Metric", "Result"],
            optimization_rows,
            styles,
            [240, 240],
        )
    )

    story.append(Spacer(1, 12))

    story.append(
        make_paragraph(
            f"Saved infrastructure configurations: "
            f"{infrastructure['configuration_count']}. "
            f"Complete estimates: "
            f"{infrastructure['complete_configuration_count']}. "
            f"Incomplete estimates: "
            f"{infrastructure['incomplete_configuration_count']}.",
            styles,
        )
    )


# ---------------------------------------------------------
# Historical Spending Section
# ---------------------------------------------------------

def add_historical_section(
    story,
    report,
    styles,
):

    historical = report["historical"]

    summary = historical["summary"]

    story.append(PageBreak())

    story.append(
        make_paragraph(
            "2. Historical Spending Analysis",
            styles,
            "SectionHeading",
        )
    )

    story.append(
        make_paragraph(
            "Data source: "
            + ", ".join(summary["data_sources"]),
            styles,
            "ReportNote",
        )
    )

    if historical["billing_records"].empty:

        story.append(
            make_paragraph(
                "No billing records match the "
                "selected reporting filters.",
                styles,
            )
        )

        return

    comparison = historical["period_comparison"]

    if comparison is not None:

        story.append(
            make_paragraph(
                "Historical Period Comparison",
                styles,
                "SubsectionHeading",
            )
        )

        rows = [
            [
                "Current period",
                (
                    f"{format_date(comparison['current_start'])}"
                    " to "
                    f"{format_date(comparison['current_end'])}"
                ),
                format_currency(
                    comparison["current_cost"]
                ),
            ],
            [
                "Previous period",
                (
                    f"{format_date(comparison['previous_start'])}"
                    " to "
                    f"{format_date(comparison['previous_end'])}"
                ),
                format_currency(
                    comparison["previous_cost"]
                ),
            ],
            [
                "Cost change",
                format_percentage(
                    comparison["percentage_change"]
                ),
                format_currency(
                    comparison["cost_change"]
                ),
            ],
        ]

        story.append(
            create_report_table(
                ["Period", "Date Range / Change", "Cost"],
                rows,
                styles,
                [115, 245, 120],
            )
        )

        if not comparison["comparison_complete"]:

            story.append(
                make_paragraph(
                    "Warning: One or both comparison "
                    "periods have incomplete daily coverage.",
                    styles,
                    "ReportNote",
                )
            )

    story.append(
        make_paragraph(
            "Monthly Spending",
            styles,
            "SubsectionHeading",
        )
    )

    monthly = historical["monthly_costs"]

    story.append(
        create_dataframe_table(
            monthly,
            [
                "Month",
                "Cost (USD)",
                "Observed Days",
                "Complete Month",
                "Month-over-Month Change (%)",
            ],
            styles,
            [70, 110, 80, 95, 125],
            currency_columns=[
                "Cost (USD)"
            ],
            percentage_columns=[
                "Month-over-Month Change (%)"
            ],
            boolean_columns=[
                "Complete Month"
            ],
        )
    )

    story.append(Spacer(1, 12))

    story.append(
        create_cost_bar_chart(
            monthly["Month"].tolist(),
            monthly["Cost (USD)"].tolist(),
        )
    )

    story.append(
        make_paragraph(
            "Incomplete calendar months are not directly "
            "comparable with complete months.",
            styles,
            "ReportNote",
        )
    )

    breakdowns = [
        (
            "Spending by Service",
            "service_breakdown",
            "Service",
        ),
        (
            "Spending by Region",
            "region_breakdown",
            "Region",
        ),
        (
            "Spending by Department",
            "department_breakdown",
            "Department",
        ),
        (
            "Spending by Project",
            "project_breakdown",
            "Project",
        ),
    ]

    for title, key, group in breakdowns:

        story.append(
            make_paragraph(
                title,
                styles,
                "SubsectionHeading",
            )
        )

        breakdown = historical[key]

        story.append(
            create_dataframe_table(
                breakdown,
                [
                    group,
                    "Cost (USD)",
                    "Cost Share (%)",
                ],
                styles,
                [240, 130, 110],
                currency_columns=[
                    "Cost (USD)"
                ],
                percentage_columns=[
                    "Cost Share (%)"
                ],
            )
        )

        story.append(Spacer(1, 8))


# ---------------------------------------------------------
# Infrastructure Estimation Section
# ---------------------------------------------------------

def add_infrastructure_section(
    story,
    report,
    styles,
):

    infrastructure = report["infrastructure"]

    story.append(PageBreak())

    story.append(
        make_paragraph(
            "3. Infrastructure Cost Estimates",
            styles,
            "SectionHeading",
        )
    )

    story.append(
        make_paragraph(
            infrastructure["data_source"],
            styles,
            "ReportNote",
        )
    )

    story.append(
        make_paragraph(
            "Saved configurations represent hypothetical "
            "infrastructure designs. Their costs are "
            "reported independently.",
            styles,
        )
    )

    if infrastructure["configuration_count"] == 0:

        story.append(
            make_paragraph(
                "No saved configurations are available.",
                styles,
            )
        )

        return

    story.append(
        create_dataframe_table(
            infrastructure["configuration_summary"],
            [
                "Configuration",
                "Resource Units",
                "Monthly Cost (USD)",
                "Annual Cost (USD)",
                "Estimate Complete",
            ],
            styles,
            [155, 65, 90, 90, 80],
            currency_columns=[
                "Monthly Cost (USD)",
                "Annual Cost (USD)",
            ],
            boolean_columns=[
                "Estimate Complete"
            ],
        )
    )

    for details in infrastructure[
        "configuration_details"
    ]:

        estimate = details["estimate"]

        story.append(
            make_paragraph(
                details["configuration_name"],
                styles,
                "SubsectionHeading",
            )
        )

        story.append(
            make_paragraph(
                f"Monthly estimate: "
                f"{format_currency(estimate['monthly_cost'])}. "
                f"Annual estimate: "
                f"{format_currency(estimate['annual_cost'])}. "
                f"Complete: "
                f"{format_boolean(details['is_complete'])}.",
                styles,
            )
        )

        components = estimate["breakdown"]

        if components.empty:

            story.append(
                make_paragraph(
                    "No estimated cost components.",
                    styles,
                    "ReportNote",
                )
            )

            continue

        service_costs = (
            components
            .groupby("Service")[
                "Monthly Cost (USD)"
            ]
            .sum()
            .reset_index()
            .sort_values(
                "Monthly Cost (USD)",
                ascending=False,
            )
        )

        story.append(
            create_dataframe_table(
                service_costs,
                [
                    "Service",
                    "Monthly Cost (USD)",
                ],
                styles,
                [300, 180],
                currency_columns=[
                    "Monthly Cost (USD)"
                ],
            )
        )

        pricing_sources = (
            components
            .groupby("Pricing Source")[
                "Monthly Cost (USD)"
            ]
            .sum()
            .reset_index()
        )

        story.append(Spacer(1, 8))

        story.append(
            create_dataframe_table(
                pricing_sources,
                [
                    "Pricing Source",
                    "Monthly Cost (USD)",
                ],
                styles,
                [300, 180],
                currency_columns=[
                    "Monthly Cost (USD)"
                ],
            )
        )

    if infrastructure["warnings"]:

        story.append(
            make_paragraph(
                "Estimation Warnings",
                styles,
                "SubsectionHeading",
            )
        )

        for warning in infrastructure["warnings"]:

            story.append(
                make_paragraph(
                    warning,
                    styles,
                    "ReportNote",
                )
            )


# ---------------------------------------------------------
# Optimization Section
# ---------------------------------------------------------

def add_optimization_section(
    story,
    report,
    styles,
):

    optimization = report["optimization"]

    summary = optimization["summary"]

    story.append(PageBreak())

    story.append(
        make_paragraph(
            "4. Cost Optimization Analysis",
            styles,
            "SectionHeading",
        )
    )

    story.append(
        make_paragraph(
            optimization["data_source"],
            styles,
            "ReportNote",
        )
    )

    story.append(
        make_paragraph(
            "Budget Compliance",
            styles,
            "SubsectionHeading",
        )
    )

    story.append(
        create_dataframe_table(
            optimization["budget_comparison"],
            [
                "Scenario",
                "Monthly Cost (USD)",
                "Monthly Budget (USD)",
                "Budget Variance (USD)",
                "Within Budget",
            ],
            styles,
            [145, 90, 90, 90, 65],
            currency_columns=[
                "Monthly Cost (USD)",
                "Monthly Budget (USD)",
                "Budget Variance (USD)",
            ],
            boolean_columns=[
                "Within Budget"
            ],
        )
    )

    story.append(Spacer(1, 12))

    story.append(
        create_cost_bar_chart(
            [
                "Baseline infrastructure",
                "Monthly budget",
                "Optimized infrastructure",
            ],
            [
                summary["baseline_monthly_cost"],
                summary["monthly_budget"],
                summary["optimized_monthly_cost"],
            ],
        )
    )

    story.append(
        make_paragraph(
            "Optimization Target",
            styles,
            "SubsectionHeading",
        )
    )

    target_rows = [
        [
            "Target cost reduction",
            format_percentage(
                summary["target_percentage"]
            ),
        ],
        [
            "Modeled cost reduction",
            format_percentage(
                summary["savings_percentage"]
            ),
        ],
        [
            "Required monthly savings",
            format_currency(
                summary["target_monthly_savings"]
            ),
        ],
        [
            "Modeled monthly savings",
            format_currency(
                summary["monthly_savings"]
            ),
        ],
        [
            "Target achieved",
            format_boolean(
                summary["target_achieved"]
            ),
        ],
        [
            "One-time transition costs",
            format_currency(
                summary["transition_costs"]
            ),
        ],
        [
            "First-year net savings",
            format_currency(
                summary["first_year_net_savings"]
            ),
        ],
    ]

    story.append(
        create_report_table(
            ["Metric", "Result"],
            target_rows,
            styles,
            [240, 240],
        )
    )

    story.append(
        make_paragraph(
            "Recommendation Status",
            styles,
            "SubsectionHeading",
        )
    )

    story.append(
        create_dataframe_table(
            optimization["recommendation_status"],
            ["Status", "Count"],
            styles,
            [360, 120],
        )
    )

    category_savings = optimization[
        "category_savings"
    ]

    if not category_savings.empty:

        story.append(
            make_paragraph(
                "Potential Savings by Category",
                styles,
                "SubsectionHeading",
            )
        )

        story.append(
            create_dataframe_table(
                category_savings,
                [
                    "Category",
                    "Recommendations",
                    "Monthly Savings (USD)",
                    "Annual Savings (USD)",
                ],
                styles,
                [170, 90, 110, 110],
                currency_columns=[
                    "Monthly Savings (USD)",
                    "Annual Savings (USD)",
                ],
            )
        )

        story.append(Spacer(1, 12))

        story.append(
            create_cost_bar_chart(
                category_savings[
                    "Category"
                ].tolist(),
                category_savings[
                    "Monthly Savings (USD)"
                ].tolist(),
                bar_color=GREEN,
            )
        )


# ---------------------------------------------------------
# Selected Recommendations Section
# ---------------------------------------------------------

def add_recommendations_section(
    story,
    report,
    styles,
):

    selected = report["optimization"][
        "selected_recommendations"
    ]

    story.append(PageBreak())

    story.append(
        make_paragraph(
            "5. Recommended Optimization Actions",
            styles,
            "SectionHeading",
        )
    )

    story.append(
        make_paragraph(
            "Recommendations are ranked by modeled "
            "monthly savings. Mutually exclusive "
            "alternatives are not counted together.",
            styles,
        )
    )

    if selected.empty:

        story.append(
            make_paragraph(
                "No recommendations meet the selected "
                "eligibility and risk requirements.",
                styles,
            )
        )

        return

    for index, (_, recommendation) in enumerate(
        selected.iterrows(),
        start=1,
    ):

        heading = make_paragraph(
            f"{index}. "
            f"{recommendation['Recommendation']}",
            styles,
            "SubsectionHeading",
        )

        rows = [
            [
                "Resource",
                recommendation["Resource ID"],
            ],
            [
                "Category",
                recommendation["Category"],
            ],
            [
                "Monthly savings",
                format_currency(
                    recommendation[
                        "Monthly Savings (USD)"
                    ]
                ),
            ],
            [
                "Annual recurring savings",
                format_currency(
                    recommendation[
                        "Annual Savings (USD)"
                    ]
                ),
            ],
            [
                "Priority",
                recommendation["Priority"],
            ],
            [
                "Implementation risk",
                recommendation["Implementation Risk"],
            ],
            [
                "Pricing source",
                recommendation["Pricing Source"],
            ],
            [
                "Evidence source",
                recommendation["Evidence Source"],
            ],
        ]

        table = create_report_table(
            ["Attribute", "Details"],
            rows,
            styles,
            [145, 335],
        )

        story.append(
            KeepTogether([
                heading,
                table,
                Spacer(1, 8),
            ])
        )

        story.append(
            make_paragraph(
                "Justification: "
                + str(
                    recommendation["Justification"]
                ),
                styles,
            )
        )

        story.append(
            make_paragraph(
                "Performance considerations: "
                + str(
                    recommendation[
                        "Performance Considerations"
                    ]
                ),
                styles,
            )
        )


# ---------------------------------------------------------
# Data Sources and Limitations
# ---------------------------------------------------------

def add_limitations_section(
    story,
    report,
    styles,
):

    metadata = report["metadata"]

    story.append(PageBreak())

    story.append(
        make_paragraph(
            "6. Data Sources and Limitations",
            styles,
            "SectionHeading",
        )
    )

    rows = [
        [
            "Historical billing",
            ", ".join(
                metadata["historical_data_sources"]
            ) or "No matching records",
        ],
        [
            "Infrastructure estimates",
            metadata["infrastructure_data_source"],
        ],
        [
            "Optimization analysis",
            metadata["optimization_data_source"],
        ],
        [
            "Currency",
            metadata["currency"],
        ],
        [
            "Implementation risk",
            metadata["maximum_implementation_risk"],
        ],
        [
            "Comparison period",
            f"{metadata['comparison_days']} days",
        ],
    ]

    story.append(
        create_report_table(
            ["Reporting Component", "Data Source / Setting"],
            rows,
            styles,
            [160, 320],
        )
    )

    story.append(
        make_paragraph(
            "Historical Reporting Filters",
            styles,
            "SubsectionHeading",
        )
    )

    filter_rows = []

    for key, value in metadata[
        "historical_filters"
    ].items():

        if value is None:

            display_value = "All available"

        elif isinstance(value, (list, tuple)):

            display_value = (
                ", ".join(map(str, value))
                if value
                else "None selected"
            )

        else:

            display_value = str(value)

        filter_rows.append([
            key.replace("_", " ").title(),
            display_value,
        ])

    story.append(
        create_report_table(
            ["Filter", "Selection"],
            filter_rows,
            styles,
            [160, 320],
        )
    )

    story.append(
        make_paragraph(
            "Methodology and Limitations",
            styles,
            "SubsectionHeading",
        )
    )

    for index, limitation in enumerate(
        metadata["limitations"],
        start=1,
    ):

        story.append(
            make_paragraph(
                f"{index}. {limitation}",
                styles,
            )
        )

    story.append(
        make_paragraph(
            "This report is intended for academic "
            "FinOps analysis. It does not constitute "
            "an AWS invoice, a guaranteed pricing quote "
            "or a guarantee of realized savings.",
            styles,
            "ReportNote",
        )
    )


# ---------------------------------------------------------
# Generate PDF Management Report
# ---------------------------------------------------------

def generate_pdf_report(report):

    required_sections = [
        "metadata",
        "historical",
        "infrastructure",
        "optimization",
    ]

    for section in required_sections:

        if section not in report:

            raise ValueError(
                f"Missing report section: {section}"
            )

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=50,
        bottomMargin=55,
        title="Cloud FinOps Management Report",
        author="Cloud FinOps Platform",
        subject=(
            "Cloud cost management and "
            "infrastructure optimization"
        ),
    )

    styles = create_report_styles()

    story = []

    add_executive_summary(
        story,
        report,
        styles,
    )

    add_historical_section(
        story,
        report,
        styles,
    )

    add_infrastructure_section(
        story,
        report,
        styles,
    )

    add_optimization_section(
        story,
        report,
        styles,
    )

    add_recommendations_section(
        story,
        report,
        styles,
    )

    add_limitations_section(
        story,
        report,
        styles,
    )

    document.build(
        story,
        onFirstPage=draw_page_header_footer,
        onLaterPages=draw_page_header_footer,
    )

    pdf_bytes = buffer.getvalue()

    buffer.close()

    return pdf_bytes