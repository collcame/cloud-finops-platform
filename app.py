"""Application shell for the Cloud FinOps Platform."""

import streamlit as st

from services.ui_theme import apply_theme


st.set_page_config(
    page_title="Cloud FinOps",
    page_icon=":material/cloud:",
    layout="wide",
    initial_sidebar_state="expanded",
)



# ---------------------------------------------------------
# Navigation
# ---------------------------------------------------------

navigation = {
    "Workspace": [
        st.Page(
            "overview.py",
            title="Overview",
            icon=":material/dashboard:",
            default=True,
        ),
    ],
    "Financial intelligence": [
        st.Page(
            "pages/01_Pricing_Explorer.py",
            title="Pricing Explorer",
            icon=":material/sell:",
        ),
        st.Page(
            "pages/02_Cost_Explorer.py",
            title="Cost Explorer",
            icon=":material/monitoring:",
        ),
        st.Page(
            "pages/08_Cost_Reporting.py",
            title="Cost Reporting",
            icon=":material/description:",
        ),
    ],
    "Infrastructure planning": [
        st.Page(
            "pages/03_Infrastructure_Builder.py",
            title="Infrastructure Builder",
            icon=":material/layers:",
        ),
        st.Page(
            "pages/04_Cost_Estimator.py",
            title="Cost Estimator",
            icon=":material/calculate:",
        ),
        st.Page(
            "pages/05_Pricing_Model_Comparison.py",
            title="Pricing Models",
            icon=":material/payments:",
        ),
        st.Page(
            "pages/06_Workload_Simulator.py",
            title="Workload Simulator",
            icon=":material/show_chart:",
        ),
    ],
    "Optimization": [
        st.Page(
            "pages/07_Cost_Optimization.py",
            title="Cost Optimization",
            icon=":material/trending_down:",
        ),
        st.Page(
            "pages/10_Resource_Utilization.py",
            title="Resource Utilization",
            icon=":material/memory:",
        ),
        st.Page(
            "pages/12_Scaling_Cost_Analysis.py",
            title="Scaling Analysis",
            icon=":material/open_in_full:",
        ),
        st.Page(
            "pages/13_Storage_Optimization.py",
            title="Storage Optimization",
            icon=":material/storage:",
        ),
    ],
    "Governance": [
        st.Page(
            "pages/09_Budget_Management.py",
            title="Budget Management",
            icon=":material/account_balance_wallet:",
        ),
        st.Page(
            "pages/11_Cost_Allocation.py",
            title="Cost Allocation",
            icon=":material/label:",
        ),
    ],
}


# ---------------------------------------------------------
# Branded sidebar
# ---------------------------------------------------------

current_page = st.navigation(
    navigation,
    position="hidden",
)

apply_theme()

with st.sidebar:

    st.markdown(
        """
        <div style="
            display:flex;
            align-items:center;
            gap:12px;
            padding:8px 0 16px 0;
        ">
            <div style="
                width:38px;
                height:38px;
                background:#4774B6;
                border-radius:9px;
                display:flex;
                align-items:center;
                justify-content:center;
                flex-shrink:0;
            ">
                <svg width="24" height="24"
                     viewBox="0 0 24 24"
                     fill="none"
                     stroke="white"
                     stroke-width="1.8"
                     stroke-linecap="round"
                     stroke-linejoin="round">
                    <path d="M20 16.2a4.5 4.5 0 0 0-1.5-8.7
                             6 6 0 0 0-11.6 1.2
                             A4 4 0 0 0 7 16.7h12"/>
                </svg>
            </div>
            <div>
                <div style="
                    font-size:17px;
                    font-weight:650;
                    color:#172033;
                ">Cloud FinOps</div>
                <div style="
                    font-size:11px;
                    color:#64748B;
                ">Management workspace</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for section, pages in navigation.items():

        st.markdown(
            f"""
            <div style="
                font-size:10px;
                font-weight:600;
                letter-spacing:0.06em;
                color:#64748B;
                margin-top:12px;
                margin-bottom:2px;
            ">{section.upper()}</div>
            """,
            unsafe_allow_html=True,
        )

        for page in pages:
            st.page_link(
                page,
                label=page.title,
                icon=page.icon,
                width="stretch",
            )

    st.divider()

    st.caption("AWS / Floci")
    st.caption("Demonstration environment")

    st.link_button(
        "Project repository",
        "https://github.com/collcame/cloud-finops-platform",
        icon=":material/code:",
        width="stretch",
    )


# ---------------------------------------------------------
# Render selected page
# ---------------------------------------------------------

current_page.run()
