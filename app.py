import streamlit as st
from pathlib import Path


# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Intelligent Cloud FinOps Platform",
    page_icon="\u2601\ufe0f",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ---------------------------------------------------------
# Module Directory
# ---------------------------------------------------------

MODULES = [
    {
        "number": 1,
        "name": "Cloud Service Pricing Explorer",
        "file": "01_Pricing_Explorer.py",
        "category": "Cloud Financial Intelligence",
        "description": (
            "Explore AWS service pricing, compare resource "
            "rates and retrieve pricing information from Floci."
        )
    },
    {
        "number": 2,
        "name": "Cloud Cost Explorer",
        "file": "02_Cost_Explorer.py",
        "category": "Cloud Financial Intelligence",
        "description": (
            "Analyze historical cloud expenditure by service, "
            "region, department and reporting period."
        )
    },
    {
        "number": 3,
        "name": "Infrastructure Configuration Builder",
        "file": "03_Infrastructure_Builder.py",
        "category": "Infrastructure Planning",
        "description": (
            "Create, modify and persist hypothetical cloud "
            "infrastructure configurations."
        )
    },
    {
        "number": 4,
        "name": "Infrastructure Cost Estimator",
        "file": "04_Cost_Estimator.py",
        "category": "Infrastructure Planning",
        "description": (
            "Estimate hourly, daily, monthly and annual "
            "infrastructure costs using resource-level pricing."
        )
    },
    {
        "number": 5,
        "name": "Pricing Model Comparison",
        "file": "05_Pricing_Model_Comparison.py",
        "category": "Infrastructure Planning",
        "description": (
            "Compare On-Demand, Reserved Instances, Savings "
            "Plans and Spot pricing strategies."
        )
    },
    {
        "number": 6,
        "name": "Cloud Workload Simulator",
        "file": "06_Workload_Simulator.py",
        "category": "Infrastructure Planning",
        "description": (
            "Simulate normal, peak, seasonal and sudden "
            "traffic demand and estimate infrastructure costs."
        )
    },
    {
        "number": 7,
        "name": "Intelligent Cost Optimization Engine",
        "file": "07_Cost_Optimization.py",
        "category": "Infrastructure Optimization",
        "description": (
            "Generate prioritized, quantified optimization "
            "recommendations with implementation risk and "
            "performance considerations."
        )
    },
    {
        "number": 8,
        "name": "Cost Reporting and Visualization",
        "file": "08_Cost_Reporting.py",
        "category": "Cloud Financial Intelligence",
        "description": (
            "Generate consolidated management reports, "
            "interactive visualizations and PDF or CSV exports."
        )
    },
    {
        "number": 9,
        "name": "Cloud Budget Management",
        "file": "09_Budget_Management.py",
        "category": "Financial Governance",
        "description": (
            "Manage departmental budgets, monitor spending, "
            "forecast expenditure and identify budget overruns."
        )
    },
    {
        "number": 10,
        "name": "Resource Utilization and Rightsizing",
        "file": "10_Resource_Utilization.py",
        "category": "Infrastructure Optimization",
        "description": (
            "Analyze CPU and memory utilization and evaluate "
            "performance-aware infrastructure rightsizing."
        )
    },
    {
        "number": 11,
        "name": "Cost Allocation and Tagging",
        "file": "11_Cost_Allocation.py",
        "category": "Financial Governance",
        "description": (
            "Manage resource tags, evaluate tagging compliance "
            "and allocate costs through showback and chargeback."
        )
    },
    {
        "number": 12,
        "name": "Scaling Cost Analysis",
        "file": "12_Scaling_Cost_Analysis.py",
        "category": "Infrastructure Optimization",
        "description": (
            "Compare fixed capacity, reactive auto scaling "
            "and scheduled scaling strategies."
        )
    },
    {
        "number": 13,
        "name": "Storage Lifecycle and Backup Optimization",
        "file": "13_Storage_Optimization.py",
        "category": "Infrastructure Optimization",
        "description": (
            "Optimize storage classes, lifecycle policies "
            "and backup retention while preserving modeled "
            "access and recovery requirements."
        )
    }
]


# ---------------------------------------------------------
# Project Configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent

TOTAL_MODULES = len(MODULES)

AVAILABLE_MODULES = sum(
    (PROJECT_ROOT / "pages" / module["file"]).is_file()
    for module in MODULES
)

VERIFIED_TEST_COUNT = 1427

GITHUB_URL = (
    "https://github.com/collcame/cloud-finops-platform"
)


# ---------------------------------------------------------
# Header
# ---------------------------------------------------------

st.title(
    "\u2601\ufe0f Intelligent Cloud FinOps Platform"
)

st.subheader(
    "Cloud Cost Management and Infrastructure Optimization"
)

st.markdown(
    """
    A comprehensive cloud financial management platform
    designed to help organizations understand, manage,
    forecast and optimize cloud infrastructure expenditure.

    The platform combines cloud pricing information,
    financial analytics, infrastructure simulation,
    resource utilization analysis and optimization
    recommendations within a unified dashboard.
    """
)

st.caption(
    "Cloud Economics | Fall 2026 | Term Project"
)

st.divider()


# ---------------------------------------------------------
# Platform Overview
# ---------------------------------------------------------

st.header("Platform Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Available Modules",
    f"{AVAILABLE_MODULES}/{TOTAL_MODULES}"
)

col2.metric(
    "Verified Automated Tests",
    f"{VERIFIED_TEST_COUNT:,}"
)

col3.metric(
    "Latest Regression Failures",
    0
)

col4.metric(
    "Target Cloud Provider",
    "AWS"
)

st.progress(
    AVAILABLE_MODULES / TOTAL_MODULES
)

if AVAILABLE_MODULES == TOTAL_MODULES:

    st.success(
        "All 13 functional modules are available."
    )

else:

    st.warning(
        "One or more expected dashboard files are missing."
    )

st.caption(
    "Testing results reflect the verified regression run "
    "completed on November 24, 2026: "
    "1,427 passed, 2 warnings, 0 failures."
)

st.divider()


# ---------------------------------------------------------
# Business Demonstration Scenario
# ---------------------------------------------------------

st.header("Business Demonstration Scenario")

st.markdown(
    """
    The platform supports a demonstration organization
    experiencing increasing cloud infrastructure costs.

    The objective is to identify financially beneficial
    infrastructure changes while maintaining appropriate
    performance, availability and operational requirements.
    """
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Monthly Cloud Budget",
    "$5,000"
)

col2.metric(
    "Cost Reduction Target",
    "15%"
)

col3.metric(
    "Optimization Approach",
    "Risk-Aware"
)

st.info(
    "The optimization engine evaluates potential savings "
    "alongside workload capacity, resource utilization, "
    "storage access, recovery requirements and "
    "implementation risk."
)

if (
    PROJECT_ROOT
    / "pages"
    / "07_Cost_Optimization.py"
).is_file():

    st.page_link(
        "pages/07_Cost_Optimization.py",
        label="Open Intelligent Cost Optimization Engine"
    )

st.caption(
    "The platform contains multiple independent demonstration "
    "datasets. Their costs and savings must not be combined "
    "without reconciling resource overlap and scenario "
    "assumptions."
)

st.divider()


# ---------------------------------------------------------
# Module Navigation
# ---------------------------------------------------------

st.header("Platform Modules")

st.markdown(
    """
    Select a module below or use the navigation sidebar
    to explore the platform.
    """
)

categories = [
    "Cloud Financial Intelligence",
    "Infrastructure Planning",
    "Financial Governance",
    "Infrastructure Optimization"
]

for category in categories:

    st.subheader(category)

    category_modules = [
        module
        for module in MODULES
        if module["category"] == category
    ]

    columns = st.columns(2)

    for index, module in enumerate(category_modules):

        with columns[index % 2]:

            with st.container(border=True):

                st.markdown(
                    f"**Module {module['number']:02d} "
                    f"- {module['name']}**"
                )

                st.write(module["description"])

                page_path = (
                    PROJECT_ROOT
                    / "pages"
                    / module["file"]
                )

                if page_path.is_file():

                    st.page_link(
                        f"pages/{module['file']}",
                        label="Open Module"
                    )

                else:

                    st.warning(
                        "Dashboard file not available."
                    )

st.divider()


# ---------------------------------------------------------
# Suggested Workflow
# ---------------------------------------------------------

st.header("Suggested FinOps Workflow")

workflow = [
    (
        "1. Discover",
        "Explore cloud pricing and historical expenditure "
        "to understand current infrastructure costs."
    ),
    (
        "2. Plan",
        "Build infrastructure configurations, estimate costs "
        "and compare available pricing models."
    ),
    (
        "3. Simulate",
        "Evaluate workload demand, resource capacity "
        "and alternative scaling strategies."
    ),
    (
        "4. Optimize",
        "Identify savings through rightsizing, pricing "
        "commitments, storage lifecycle management and "
        "backup optimization."
    ),
    (
        "5. Govern",
        "Monitor budgets, enforce tagging policies "
        "and allocate expenditure across departments."
    ),
    (
        "6. Report",
        "Generate financial summaries and communicate "
        "optimization opportunities to stakeholders."
    )
]

for start in range(0, len(workflow), 3):

    columns = st.columns(3)

    for column, (name, description) in zip(
        columns,
        workflow[start:start + 3]
    ):

        with column:

            with st.container(border=True):

                st.markdown(f"**{name}**")

                st.write(description)

st.divider()


# ---------------------------------------------------------
# Data Sources and Transparency
# ---------------------------------------------------------

st.header("Data Sources and Financial Transparency")

col1, col2, col3 = st.columns(3)

with col1:

    st.subheader("Floci AWS Emulator")

    st.write(
        "AWS-compatible Pricing and Cost Explorer APIs "
        "provide locally retrieved cloud pricing and "
        "available billing information."
    )

    st.caption(
        "Emulator-derived data is not equivalent to "
        "live production AWS billing."
    )

with col2:

    st.subheader("Synthetic Datasets")

    st.write(
        "Reproducible billing, workload, utilization, "
        "tagging, storage and backup datasets support "
        "realistic academic demonstration scenarios."
    )

    st.caption(
        "Synthetic observations are not measurements "
        "from a production cloud environment."
    )

with col3:

    st.subheader("Illustrative Pricing")

    st.write(
        "Documented pricing assumptions support services "
        "and cost components that are not available "
        "through the emulator."
    )

    st.caption(
        "Illustrative rates must be validated against "
        "current provider pricing before production use."
    )

st.warning(
    "All financial estimates and optimization recommendations "
    "are decision-support outputs. Actual savings depend on "
    "workload behavior, current pricing, implementation costs "
    "and production validation."
)

st.divider()


# ---------------------------------------------------------
# Technical Architecture
# ---------------------------------------------------------

st.header("Technical Architecture")

architecture = [
    {
        "Layer": "Presentation",
        "Technology": "Streamlit, Plotly",
        "Responsibility": (
            "Interactive dashboards, visualizations "
            "and user input"
        )
    },
    {
        "Layer": "Business Logic",
        "Technology": "Python",
        "Responsibility": (
            "Cost estimation, optimization, simulation "
            "and financial analysis"
        )
    },
    {
        "Layer": "Cloud Integration",
        "Technology": "Boto3, Floci",
        "Responsibility": (
            "AWS-compatible pricing and "
            "Cost Explorer API access"
        )
    },
    {
        "Layer": "Data Processing",
        "Technology": "Pandas, NumPy",
        "Responsibility": (
            "Financial aggregation, statistical analysis "
            "and workload modeling"
        )
    },
    {
        "Layer": "Persistence",
        "Technology": "SQLite, CSV, JSON",
        "Responsibility": (
            "Infrastructure configurations, budgets, "
            "resource tags and demonstration datasets"
        )
    },
    {
        "Layer": "Reporting",
        "Technology": "ReportLab, Pandas",
        "Responsibility": (
            "PDF management reports and CSV exports"
        )
    },
    {
        "Layer": "Testing",
        "Technology": "Pytest",
        "Responsibility": (
            "Automated validation, edge cases "
            "and regression testing"
        )
    },
    {
        "Layer": "Development Environment",
        "Technology": "Docker, Git, GitHub",
        "Responsibility": (
            "Local cloud emulation, version control "
            "and source code management"
        )
    }
]

st.dataframe(
    architecture,
    width="stretch",
    hide_index=True
)

st.divider()


# ---------------------------------------------------------
# Project Information
# ---------------------------------------------------------

st.header("Project Information")

col1, col2 = st.columns(2)

with col1:

    st.markdown(
        """
        **Project:** Intelligent Cloud FinOps Platform

        **Developer:** Cameron Collins

        **Course:** Cloud Economics

        **Academic Term:** Fall 2026

        **Institution:** Sheridan College
        """
    )

with col2:

    st.markdown(
        """
        **Implementation:** Python and Streamlit

        **Cloud Environment:** AWS-compatible Floci emulator

        **Functional Modules:** 13

        **Development Approach:** Incremental milestones
        with automated regression testing
        """
    )

    st.link_button(
        "View GitHub Repository",
        GITHUB_URL,
        width="stretch"
    )


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

st.sidebar.divider()

st.sidebar.header("Cloud FinOps Platform")

st.sidebar.metric(
    "Available Modules",
    f"{AVAILABLE_MODULES}/{TOTAL_MODULES}"
)

st.sidebar.caption(
    "Cloud Economics - Fall 2026"
)

st.sidebar.caption(
    "Developed by Cameron Collins"
)

st.sidebar.link_button(
    "GitHub Repository",
    GITHUB_URL,
    width="stretch"
)