"""Shared visual design system for the Cloud FinOps Platform."""

import streamlit as st


COLORS = {
    "primary": "#4774B6",
    "background": "#F8F9FB",
    "surface": "#FFFFFF",
    "text": "#172033",
    "muted": "#64748B",
    "border": "#E5E7EB",
    "success": "#16805B",
    "warning": "#B45309",
    "danger": "#DC2626",
}

CHART_COLORS = [
    "#4774B6",
    "#91A9CA",
    "#16805B",
    "#94A3B8",
    "#D4A373",
    "#64748B",
    "#7C83B8",
]


def apply_theme():
    """Apply consistent application-wide visual styling."""

    st.html(
        """
        <style>

        /* Main content */

        .stApp {
            background-color: #F8F9FB;
        }

        .block-container {
            max-width: 1600px;
            padding-top: 4.5rem;
            padding-bottom: 2rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }

        /* Typography */

        h1, h2, h3, h4 {
            color: #172033;
            letter-spacing: -0.025em;
            font-weight: 600;
        }

        h1 {
            font-size: 1.85rem !important;
            padding-bottom: 0.25rem;
        }

        h2 {
            font-size: 1.3rem !important;
        }

        h3 {
            font-size: 1.05rem !important;
        }

        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {
            color: #64748B !important;
        }

        /* Sidebar */

        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E5E7EB;
        }

        [data-testid="stSidebarContent"] {
            padding-top: 0.5rem;
        }

        [data-testid="stSidebarNavLink"] {
            border-radius: 6px;
            font-size: 0.875rem;
        }

        [data-testid="stSidebarNavLink"]:hover {
            background-color: #F1F4F8;
        }

        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background-color: #EAF0F8;
            color: #315B94;
            font-weight: 600;
        }

        /* Financial metric cards */

        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 8px;
            padding: 1rem 1.15rem;
            min-height: 108px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.025);
        }

        [data-testid="stMetricLabel"] {
            color: #64748B;
            font-size: 0.82rem;
            font-weight: 500;
        }

        [data-testid="stMetricValue"] {
            color: #172033;
            font-size: 1.65rem;
            font-weight: 600;
            letter-spacing: -0.045em;
            font-variant-numeric: tabular-nums;
        }

        [data-testid="stMetricDelta"] {
            font-size: 0.75rem;
        }

        /* Bordered containers */

        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stVerticalBlock"][style*="border"] {
            background-color: #FFFFFF;
            border-color: #E5E7EB;
            border-radius: 8px;
        }

        /* Buttons */

        .stButton button,
        .stDownloadButton button,
        .stLinkButton a {
            border-radius: 6px;
            font-size: 0.85rem;
            font-weight: 500;
            min-height: 2.35rem;
            transition: background-color 0.15s ease;
        }

        /* Tabs */

        .stTabs [data-baseweb="tab-list"] {
            gap: 1.25rem;
            border-bottom: 1px solid #E5E7EB;
        }

        .stTabs [data-baseweb="tab"] {
            font-size: 0.85rem;
            font-weight: 500;
            padding-top: 0.75rem;
            padding-bottom: 0.75rem;
        }

        /* Data tables */

        [data-testid="stDataFrame"] {
            border-radius: 8px;
            overflow: hidden;
        }

        /* Expanders */

        [data-testid="stExpander"] {
            background-color: #FFFFFF;
            border-radius: 8px;
        }

        /* Dividers */

        hr {
            border-color: #E5E7EB;
            margin-top: 1.25rem;
            margin-bottom: 1.25rem;
        }

        /* Responsive layout */

        @media (max-width: 768px) {
            .block-container {
                padding-left: 1rem;
                padding-right: 1rem;
            }

            [data-testid="stMetricValue"] {
                font-size: 1.4rem;
            }
        }


        /* Dashboard refinements */

        [data-testid="stAppDeployButton"] {
            display: none !important;
        }

        [data-testid="stHeading"] a {
            display: none !important;
        }

        [data-testid="stMainBlockContainer"] {
            padding-top: 3.5rem;
        }

        [data-testid="stMainBlockContainer"]
        [data-testid="stVerticalBlock"] {
            gap: 0.8rem;
        }

        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] * {
            color: #64748B !important;
            opacity: 1 !important;
        }

        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stVerticalBlockBorderWrapper"] > div,
        [data-testid="stLayoutWrapper"]:has(
            > [data-testid="stVerticalBlock"]
        )[style*="border"] {
            background-color: #FFFFFF !important;
        }

        h1, h2, h3 {
            margin-top: 0 !important;
            margin-bottom: 0 !important;
            padding-top: 0.2rem !important;
            padding-bottom: 0.2rem !important;
        }



        /* Centralized sidebar navigation */

        [data-testid="stSidebar"][aria-expanded="true"] {
            width: 260px !important;
            min-width: 260px !important;
        }

        [data-testid="stSidebarUserContent"] {
            padding: 1rem 1rem 1.25rem;
        }

        [data-testid="stSidebar"]
        [data-testid="stVerticalBlock"] {
            gap: 0.2rem;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink"] {
            margin: 0;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink-NavLink"] {
            min-height: 32px;
            padding: 5px 9px;
            border-radius: 6px;
            font-size: 0.85rem;
            color: #475569;
            transition: background-color 0.15s ease;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink-NavLink"]:hover {
            background-color: #F1F4F8;
            color: #172033;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink-NavLink"][aria-current="page"] {
            background-color: #EAF0F8 !important;
            color: #315B94 !important;
            font-weight: 600;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink-NavLink"] p {
            font-size: 0.85rem;
        }

        [data-testid="stSidebar"]
        [data-testid="stPageLink-NavLink"] span {
            font-size: 1rem;
        }

        [data-testid="stSidebar"] hr {
            margin-top: 0.8rem;
            margin-bottom: 0.8rem;
        }

        /* White dashboard panel surfaces */

        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stVerticalBlockBorderWrapper"] > div,
        [data-testid="stVerticalBlock"][style*="border"],
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
        }



        /* Final layout spacing */

        [data-testid="stMainBlockContainer"] {
            padding-top: 3.75rem !important;
        }

        [data-testid="stSidebarContent"] {
            padding-top: 0 !important;
        }

        [data-testid="stSidebarHeader"] {
            padding-top: 0.5rem !important;
            padding-bottom: 0.25rem !important;
        }

        [data-testid="stSidebarUserContent"] {
            padding-top: 0 !important;
        }

        [data-testid="stSidebar"]
        [data-testid="stMarkdownContainer"] {
            line-height: 1.4;
        }


        </style>
        """,
    )


def page_header(title, description=None, section=None):
    """Render a consistent dashboard page heading."""

    if section:
        st.caption(section.upper())

    st.title(title)

    if description:
        st.caption(description)


def section_header(title, description=None):
    """Render a compact dashboard section heading."""

    st.subheader(title)

    if description:
        st.caption(description)


def style_chart(fig, height=340):
    """Apply consistent, readable styling to Plotly figures."""

    has_title = bool(fig.layout.title.text)

    legend_traces = [
        trace
        for trace in fig.data
        if getattr(trace, "showlegend", None) is not False
    ]

    has_legend = (
        fig.layout.showlegend is not False
        and (
            len(legend_traces) > 1
            or any(
                trace.type in ("pie", "funnelarea")
                or getattr(trace, "showlegend", None) is True
                for trace in legend_traces
            )
        )
    )

    top_margin = 25

    if has_title:
        top_margin += 35

    if has_legend:
        top_margin += 55

    fig.update_layout(
        template="plotly_white",
        height=height + (45 if has_legend else 0),
        paper_bgcolor=COLORS["surface"],
        plot_bgcolor=COLORS["surface"],
        font=dict(
            family="Arial, sans-serif",
            size=12,
            color=COLORS["muted"],
        ),
        title=dict(
            x=0.02,
            y=0.98,
            xanchor="left",
            yanchor="top",
            font=dict(
                family="Arial, sans-serif",
                size=15,
                color=COLORS["text"],
            ),
        ),
        colorway=CHART_COLORS,
        margin=dict(
            l=25,
            r=25,
            t=top_margin,
            b=45,
            autoexpand=True,
        ),
        hoverlabel=dict(
            bgcolor=COLORS["surface"],
            font_color=COLORS["text"],
            font_size=12,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="left",
            x=0,
            title=dict(text=""),
            font=dict(
                size=11,
                color=COLORS["text"],
            ),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            itemsizing="constant",
        ),
    )

    fig.update_xaxes(
        gridcolor="#F1F4F8",
        linecolor=COLORS["border"],
        zeroline=False,
        automargin=True,
        tickfont=dict(size=11),
        title_standoff=12,
    )

    fig.update_yaxes(
        gridcolor=COLORS["border"],
        linecolor=COLORS["border"],
        zeroline=False,
        automargin=True,
        tickfont=dict(size=11),
        title_standoff=12,
    )

    return fig
