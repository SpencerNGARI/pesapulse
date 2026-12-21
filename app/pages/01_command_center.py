import plotly.express as px
import streamlit as st

from app.components.db import (
    get_command_kpis,
    get_revenue_by_type,
    get_revenue_waterfall_movements,
)
from app.components.trust_badge import render_data_trust_badge
from app.components.ui import render_page_header, render_styles
from app.components.waterfall import build_revenue_waterfall


st.set_page_config(page_title="Executive Command Center | PesaPulse", layout="wide")
render_styles()
render_page_header(
    "Executive Command Center",
    "Revenue performance, customer engagement, and churn exposure at a glance.",
)

kpis = get_command_kpis()
cards = st.columns(4)
cards[0].metric("Active Transacting Users", f"{kpis['active_users']:,}")
cards[1].metric("Total Net Revenue (KES)", f"{kpis['net_revenue']:,.0f}")
cards[2].metric("30-Day Dormancy Rate", f"{kpis['dormancy_rate']:.1f}%")
cards[3].metric("Revenue at Risk (KES)", f"{kpis['revenue_at_risk']:,.0f}")

render_data_trust_badge()

left, right = st.columns([1.2, 1])
with left:
    waterfall = get_revenue_waterfall_movements()
    st.plotly_chart(build_revenue_waterfall(waterfall), use_container_width=True)
with right:
    breakdown = get_revenue_by_type()
    order = ["Merchant Till", "Cash-Out", "P2P Transfer", "Bill Pay", "Cash-In"]
    breakdown["txn_type"] = breakdown["txn_type"].astype(str)
    breakdown["txn_type"] = breakdown["txn_type"].astype("category")
    breakdown["txn_type"] = breakdown["txn_type"].cat.set_categories(order, ordered=True)
    breakdown = breakdown.sort_values("txn_type")
    chart = px.bar(
        breakdown,
        x="txn_type",
        y="net_revenue_kes",
        color="txn_type",
        custom_data=["gtv_kes"],
        color_discrete_sequence=["#0F766E", "#2563EB", "#14B8A6", "#64748B", "#CBD5E1"],
        labels={"txn_type": "Transaction type", "net_revenue_kes": "Net revenue (KES)"},
        title="Net Revenue & GTV by Transaction Type",
    )
    chart.update_traces(
        hovertemplate="%{x}<br>Net revenue: KES %{y:,.0f}<br>GTV: KES %{customdata[0]:,.0f}<extra></extra>"
    )
    chart.update_layout(
        height=360,
        showlegend=False,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0F172A"},
        margin={"l": 12, "r": 12, "t": 58, "b": 24},
        yaxis={"tickprefix": "KES ", "tickformat": ",.0f", "gridcolor": "#E2E8F0"},
        xaxis={"categoryorder": "array", "categoryarray": order},
    )
    st.plotly_chart(chart, use_container_width=True)
