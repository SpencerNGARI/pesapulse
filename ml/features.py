from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple

import duckdb
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_customer_features(warehouse_path: str | Path | None = None) -> pd.DataFrame:
    if warehouse_path is None:
        configured = os.getenv("DUCKDB_PATH", "data/warehouse/pesapulse.duckdb")
        configured_path = Path(configured)
        warehouse_path = (
            configured_path
            if configured_path.is_absolute()
            else PROJECT_ROOT / configured_path
        )

    with duckdb.connect(str(warehouse_path), read_only=True) as connection:
        return connection.execute(
            "select * from marts.mart_customer_features"
        ).fetchdf()


def prepare_features(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, list[str]]:
    data = df.copy()
    numeric_columns = [
        "txns_prev_30d",
        "total_txns",
        "gtv_last_30d_kes",
        "net_rev_total_kes",
        "failed_txn_count",
        "open_support_tickets",
        "has_defaulted_loan",
    ]
    categorical_columns = [
        "account_tier",
        "kyc_status",
        "county_region",
        "acquisition_channel",
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce").fillna(0.0)

    data["rev_per_txn_kes"] = (
        data["net_rev_total_kes"] / data["total_txns"].clip(lower=1)
    ).fillna(0.0)
    data["failure_rate"] = (
        data["failed_txn_count"] / data["total_txns"].clip(lower=1)
    ).clip(lower=0.0, upper=1.0).fillna(0.0)
    data["support_ticket_rate"] = (
        data["open_support_tickets"] / data["total_txns"].clip(lower=1)
    ).clip(lower=0.0).fillna(0.0)

    for column in categorical_columns:
        data[column] = data[column].fillna("Unknown").astype("category")

    feature_cols = numeric_columns + [
        "rev_per_txn_kes",
        "failure_rate",
        "support_ticket_rate",
    ] + categorical_columns
    X = data[feature_cols].copy()
    y = (
        (pd.to_numeric(data["days_since_last_txn"], errors="coerce").fillna(0) >= 30)
        | (pd.to_numeric(data["txns_last_30d"], errors="coerce").fillna(0) == 0)
    ).astype(int)

    df_meta = data[
        [
            "customer_id",
            "account_tier",
            "county_region",
            "acquisition_channel",
            "net_rev_total_kes",
            "open_support_tickets",
            "failed_txn_count",
        ]
    ].copy()
    return X, y, df_meta, feature_cols
