import streamlit as st

from app.components.cohort_heatmap import build_cohort_heatmap
from app.components.db import get_cohort_retention
from app.components.ui import render_page_header, render_styles


st.set_page_config(page_title="Cohort Retention | PesaPulse", layout="wide")
render_styles()
render_page_header(
    "Cohort Retention & Segment Matrix",
    "Track monthly customer survival, transaction value, and net revenue by signup cohort.",
)

data = get_cohort_retention()
filter_columns = st.columns(3)

def options(column: str) -> list[str]:
    return sorted(data[column].dropna().astype(str).unique().tolist())

with filter_columns[0]:
    selected_tiers = st.multiselect("Account tier", options("account_tier"), default=options("account_tier"))
with filter_columns[1]:
    selected_channels = st.multiselect(
        "Acquisition channel",
        options("acquisition_channel"),
        default=options("acquisition_channel"),
    )
with filter_columns[2]:
    selected_regions = st.multiselect(
        "County / region",
        options("county_region"),
        default=options("county_region"),
    )

filtered = data.loc[
    data["account_tier"].astype(str).isin(selected_tiers)
    & data["acquisition_channel"].astype(str).isin(selected_channels)
    & data["county_region"].astype(str).isin(selected_regions)
].copy()

st.plotly_chart(build_cohort_heatmap(filtered), use_container_width=True)

if not filtered.empty:
    summary = (
        filtered.groupby(
            ["cohort_month", "account_tier", "acquisition_channel", "county_region"],
            as_index=False,
        )
        .agg(
            cohort_size=("cohort_size", "max"),
            cohort_net_revenue_kes=("cohort_net_revenue_kes", "sum"),
            month_1=("retention_rate", lambda values: float("nan")),
            month_3=("retention_rate", lambda values: float("nan")),
        )
    )
    retention = filtered.pivot_table(
        index=["cohort_month", "account_tier", "acquisition_channel", "county_region"],
        columns="months_since_signup",
        values="retention_rate",
        aggfunc="max",
    )
    summary_index = ["cohort_month", "account_tier", "acquisition_channel", "county_region"]
    summary = summary.drop(columns=["month_1", "month_3"]).set_index(summary_index)
    summary["Month-1 retention"] = retention.get(1)
    summary["Month-3 retention"] = retention.get(3)
    summary = summary.reset_index().rename(columns={"cohort_month": "Cohort"})
    summary["Cohort"] = summary["Cohort"].astype(str).str[:10]
    summary["Month-1 retention"] = (summary["Month-1 retention"] * 100).round(1)
    summary["Month-3 retention"] = (summary["Month-3 retention"] * 100).round(1)
    summary["cohort_net_revenue_kes"] = summary["cohort_net_revenue_kes"].round(2)
    st.subheader("Cohort summary")
    st.dataframe(
        summary.rename(
            columns={
                "cohort_size": "Cohort size",
                "cohort_net_revenue_kes": "Cohort net revenue (KES)",
            }
        ),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Month-1 retention": st.column_config.NumberColumn(format="%.1f%%"),
            "Month-3 retention": st.column_config.NumberColumn(format="%.1f%%"),
            "Cohort net revenue (KES)": st.column_config.NumberColumn(format="KES %,.2f"),
        },
    )
else:
    st.info("No cohort groups match the selected filters.")
