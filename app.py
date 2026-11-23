
import streamlit as st

st.set_page_config(
    page_title="Cloud FinOps Platform",
    page_icon="☁️",
    layout="wide",
)

st.title("☁️ Intelligent Cloud FinOps Platform")

st.markdown(
    """
    ### Cloud Cost Management and Infrastructure Optimization

    Welcome to the Cloud FinOps Platform.

    This application helps organizations:

    - Explore AWS cloud service pricing
    - Analyze infrastructure expenditure
    - Estimate cloud resource costs
    - Compare cloud pricing models
    - Simulate workload growth
    - Monitor departmental budgets
    - Identify infrastructure optimization opportunities
    - Generate financial and optimization reports

    **Data Sources:** Floci AWS Emulator and clearly
    labeled simulated datasets.
    """
)

st.info(
    "Select Pricing Explorer from the sidebar "
    "to begin exploring AWS pricing information."
)

st.divider()

st.subheader("Project Status")

col1, col2, col3 = st.columns(3)

col1.metric("Planned Modules", 13)
col2.metric("Modules Under Development", 1)
col3.metric("Floci Pricing Connection", "Verified")