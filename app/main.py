import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
import streamlit as st

from app.components.ui import render_styles


st.set_page_config(
    page_title="PesaPulse | Executive Intelligence",
    page_icon="P",
    layout="wide",
    initial_sidebar_state="expanded",
)
render_styles()

pages = [
    st.Page(
        "pages/01_command_center.py",
        title="Executive Command Center",
        icon=":material/dashboard:",
        default=True,
    ),
    st.Page(
        "pages/02_cohort_matrix.py",
        title="Cohort Retention",
        icon=":material/grid_view:",
    ),
    st.Page(
        "pages/03_churn_watchlist.py",
        title="Churn Watchlist",
        icon=":material/priority_high:",
    ),
    st.Page(
        "pages/04_what_if_simulator.py",
        title="What-If Simulator",
        icon=":material/query_stats:",
    ),
]
navigation = st.navigation(pages)
navigation.run()
