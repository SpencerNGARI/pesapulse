import plotly.express as px
import streamlit as st

from app.components.db import get_churn_scores
from app.components.ui import render_page_header, render_styles


st.set_page_config(page_title="Churn Watchlist | PesaPulse", layout="wide")
render_styles()
render_page_header(
    "Churn Risk & SME Watchlist",
    "Prioritize valuable customers who need timely retention outreach.",
)

scores = get_churn_scores()
scores["account_tier"] = scores["account_tier"].astype(str)
scores["risk_tier"] = scores["risk_tier"].astype(str)

top, bottom = st.columns([1, 2])
with top:
    sme_only = st.toggle("SME Merchant only", value=False)
    risk_filter = st.multiselect(
        "Risk tier",
        ["Critical", "At-Risk", "Healthy"],
        default=["Critical", "At-Risk", "Healthy"],
    )
with bottom:
    search = st.text_input("Search customer, region, reason, or recommended action")

counts = (
    scores["risk_tier"]
    .value_counts()
    .reindex(["Healthy", "At-Risk", "Critical"], fill_value=0)
    .rename_axis("risk_tier")
    .reset_index(name="customers")
)
chart = px.bar(
    counts,
    x="risk_tier",
    y="customers",
    color="risk_tier",
    color_discrete_map={"Healthy": "#0F766E", "At-Risk": "#2563EB", "Critical": "#DC2626"},
    title="Customer risk distribution",
    labels={"risk_tier": "Risk tier", "customers": "Customers"},
)
chart.update_layout(
    height=300,
    showlegend=False,
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font={"color": "#0F172A"},
    margin={"l": 12, "r": 12, "t": 55, "b": 24},
    yaxis={"gridcolor": "#E2E8F0"},
)
st.plotly_chart(chart, use_container_width=True)

filtered = scores.loc[scores["risk_tier"].isin(risk_filter)].copy()
if sme_only:
    filtered = filtered.loc[filtered["account_tier"].eq("SME Merchant")]
if search.strip():
    search_text = search.strip().lower()
    searchable = (
        filtered["customer_id"].astype(str)
        + " "
        + filtered["county_region"].astype(str)
        + " "
        + filtered["shap_reason_code"].astype(str)
        + " "
        + filtered["recommended_action"].astype(str)
    ).str.lower()
    filtered = filtered.loc[searchable.str.contains(search_text, regex=False)]

filtered = filtered.sort_values(
    ["risk_tier", "revenue_at_risk_kes", "net_rev_total_kes"],
    ascending=[True, False, False],
)
display_columns = [
    "customer_id",
    "account_tier",
    "county_region",
    "net_rev_total_kes",
    "churn_prob",
    "risk_tier",
    "revenue_at_risk_kes",
    "shap_reason_code",
    "recommended_action",
]
st.caption(f"{len(filtered):,} accounts match the current filters.")
st.download_button(
    "Export call list (CSV)",
    data=filtered[display_columns].to_csv(index=False).encode("utf-8"),
    file_name="pesapulse_churn_call_list.csv",
    mime="text/csv",
    disabled=filtered.empty,
)
st.dataframe(
    filtered[display_columns].head(1000),
    use_container_width=True,
    hide_index=True,
    column_config={
        "net_rev_total_kes": st.column_config.NumberColumn("Net revenue (KES)", format="KES %,.2f"),
        "churn_prob": st.column_config.NumberColumn("Churn probability", format="%.1%"),
        "revenue_at_risk_kes": st.column_config.NumberColumn("Revenue at risk (KES)", format="KES %,.2f"),
    },
)
