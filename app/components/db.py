from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_URL = "https://github.com/SpencerNGARI/pesapulse/releases/download/v1.0/pesapulse.duckdb"


def warehouse_path() -> Path:
    configured = os.getenv("DUCKDB_PATH", "data/warehouse/pesapulse.duckdb")
    path = Path(configured)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


@st.cache_resource
def get_connection(path: str) -> duckdb.DuckDBPyConnection:
    db_path = Path(path)
    if not db_path.exists():
        db_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(DB_URL, db_path)
    return duckdb.connect(str(db_path), read_only=True)


@st.cache_data(ttl=300, show_spinner=False)
def query_df(sql: str, params: tuple[Any, ...] = ()) -> pd.DataFrame:
    connection = get_connection(str(warehouse_path()))
    return connection.execute(sql, params).fetchdf()


@st.cache_data(ttl=300, show_spinner=False)
def get_command_kpis() -> dict[str, float]:
    result = query_df(
        """
        with anchor as (
            select max(timestamp) as max_ts from marts.fct_transactions
        )
        select
            count(distinct t.customer_id) filter (
                where t.status = 'Success'
                  and t.timestamp >= anchor.max_ts - interval 30 day
            ) as active_users,
            coalesce(sum(t.net_revenue_kes) filter (where t.status = 'Success'), 0) as net_revenue,
            (
                select avg(
                    case when days_since_last_txn >= 30 or txns_last_30d = 0
                        then 1.0 else 0.0 end
                )
                from marts.mart_customer_features
            ) * 100 as dormancy_rate,
            (
                select coalesce(sum(revenue_at_risk_kes), 0)
                from marts.mart_churn_scores
            ) as revenue_at_risk
        from marts.fct_transactions t
        cross join anchor
        """
    )
    row = result.iloc[0]
    return {
        "active_users": int(row["active_users"] or 0),
        "net_revenue": float(row["net_revenue"] or 0),
        "dormancy_rate": float(row["dormancy_rate"] or 0),
        "revenue_at_risk": float(row["revenue_at_risk"] or 0),
    }


@st.cache_data(ttl=300, show_spinner=False)
def get_revenue_by_type() -> pd.DataFrame:
    return query_df(
        """
        select txn_type, sum(net_revenue_kes) as net_revenue_kes,
               sum(amount_kes) as gtv_kes
        from marts.fct_transactions
        where status = 'Success'
        group by txn_type
        """
    )


@st.cache_data(ttl=300, show_spinner=False)
def get_revenue_waterfall_movements() -> pd.DataFrame:
    return query_df(
        """
        with monthly_customer_revenue as (
            select
                customer_id,
                date_trunc('month', timestamp)::date as activity_month,
                sum(net_revenue_kes) as revenue
            from marts.fct_transactions
            where status = 'Success'
            group by 1, 2
        ),
        months as (
            select distinct activity_month
            from monthly_customer_revenue
            order by activity_month desc
            limit 2
        ),
        month_pair as (
            select
                max(activity_month) as current_month,
                min(activity_month) as prior_month
            from months
        ),
        prior_revenue as (
            select r.customer_id, r.revenue
            from monthly_customer_revenue r
            cross join month_pair m
            where r.activity_month = m.prior_month
        ),
        current_revenue as (
            select r.customer_id, r.revenue
            from monthly_customer_revenue r
            cross join month_pair m
            where r.activity_month = m.current_month
        ),
        comparison as (
            select
                coalesce(cur.customer_id, prev.customer_id) as customer_id,
                coalesce(prev.revenue, 0) as prior_revenue,
                coalesce(cur.revenue, 0) as current_revenue
            from prior_revenue prev
            full outer join current_revenue cur
                on cur.customer_id = prev.customer_id
        )
        select
            coalesce((select prior_month from month_pair), date '2026-01-01') as prior_month,
            coalesce((select current_month from month_pair), date '2026-01-01') as current_month,
            coalesce(sum(prior_revenue), 0) as prior_net_revenue,
            coalesce(sum(case when prior_revenue = 0 and current_revenue > 0 then current_revenue else 0 end), 0) as new_revenue,
            coalesce(sum(case when current_revenue > prior_revenue and prior_revenue > 0 then current_revenue - prior_revenue else 0 end), 0) as expansion,
            coalesce(sum(case when current_revenue > 0 and current_revenue < prior_revenue then current_revenue - prior_revenue else 0 end), 0) as contraction,
            coalesce(sum(case when current_revenue = 0 and prior_revenue > 0 then -prior_revenue else 0 end), 0) as churned,
            coalesce(sum(current_revenue), 0) as net_revenue
        from comparison
        """
    )


@st.cache_data(ttl=300, show_spinner=False)
def get_cohort_retention() -> pd.DataFrame:
    return query_df("select * from marts.mart_cohort_retention")


@st.cache_data(ttl=300, show_spinner=False)
def get_churn_scores() -> pd.DataFrame:
    return query_df("select * from marts.mart_churn_scores")


@st.cache_data(ttl=300, show_spinner=False)
def get_monthly_revenue() -> pd.DataFrame:
    return query_df(
        """
        select date_trunc('month', timestamp)::date as activity_month,
               sum(net_revenue_kes) as net_revenue_kes
        from marts.fct_transactions
        where status = 'Success'
        group by 1
        order by 1
        """
    )
