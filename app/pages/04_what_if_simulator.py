import plotly.graph_objects as go
import streamlit as st

from app.components.db import get_churn_scores, get_monthly_revenue
from app.components.ui import render_page_header, render_styles
from ml.simulator import simulate_retention_roi


st.set_page_config(page_title="What-If Simulator | PesaPulse", layout="wide")
render_styles()
render_page_header(
    "What-If Retention Simulator",
    "Estimate the revenue impact and cost of alternative retention interventions.",
)

monthly_revenue = get_monthly_revenue()
baseline_revenue = (
    float(monthly_revenue.iloc[-1]["net_revenue_kes"])
    if not monthly_revenue.empty
    else 0.0
)
scores = get_churn_scores()
targeted_user_count = int((scores["risk_tier"] != "Healthy").sum())

control_col, results_col = st.columns([0.85, 1.55], gap="large")
with control_col:
    st.subheader("Intervention assumptions")
    churn_rate = st.slider("Monthly Churn Rate (%)", 0.0, 20.0, 4.0, 0.5)
    target_pct = st.slider("Target % of At-Risk SMEs/Users", 0, 100, 70, 5)
    fee_waiver = st.slider("Fee Waiver Offer (%)", 0, 100, 50, 5)
    retention_lift = st.slider("Expected Retention Lift (%)", 0, 100, 25, 5)
    outreach_cost = st.number_input(
        "Outreach Cost per Targeted User (KES)",
        min_value=0.0,
        value=100.0,
        step=25.0,
    )
    st.caption(f"Latest monthly net revenue baseline: KES {baseline_revenue:,.0f}")
    st.caption(f"At-risk/critical customer pool: {targeted_user_count:,}")

simulation = simulate_retention_roi(
    baseline_monthly_rev_kes=baseline_revenue,
    churn_rate_pct=churn_rate,
    target_pct_at_risk=target_pct,
    fee_waiver_pct=fee_waiver,
    retention_lift_pct=retention_lift,
    outreach_cost_per_user_kes=outreach_cost,
    targeted_user_count=targeted_user_count,
    months=12,
)

with results_col:
    st.subheader("Projected impact · 12 months")
    metrics = st.columns(4)
    metrics[0].metric("Incremental Revenue (KES)", f"{simulation['incremental_revenue_kes']:,.0f}")
    metrics[1].metric("Intervention Cost (KES)", f"{simulation['intervention_cost_kes']:,.0f}")
    metrics[2].metric("Net ROI (KES)", f"{simulation['net_roi_kes']:,.0f}")
    metrics[3].metric("ROI", f"{simulation['roi_pct']:.1f}%")

    figure = go.Figure()
    months = list(range(1, 13))
    figure.add_trace(
        go.Scatter(
            x=months,
            y=simulation["baseline_trajectory"],
            mode="lines+markers",
            name="Baseline Revenue Trajectory",
            line={"color": "#64748B", "width": 3},
        )
    )
    figure.add_trace(
        go.Scatter(
            x=months,
            y=simulation["simulated_trajectory"],
            mode="lines+markers",
            name="Simulated Growth Trajectory",
            line={"color": "#0F766E", "width": 3},
            fill="tonexty",
            fillcolor="rgba(15, 118, 110, 0.08)",
        )
    )
    figure.update_layout(
        title="Baseline vs simulated revenue",
        xaxis={"title": "Month", "dtick": 1, "gridcolor": "#E2E8F0"},
        yaxis={"title": "Revenue (KES)", "tickprefix": "KES ", "tickformat": ",.0f", "gridcolor": "#E2E8F0"},
        height=430,
        hovermode="x unified",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0F172A"},
        margin={"l": 12, "r": 16, "t": 58, "b": 24},
        legend={"orientation": "h", "y": -0.2},
    )
    st.plotly_chart(figure, use_container_width=True)
