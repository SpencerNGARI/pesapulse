from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.generate_loans_support import generate_loans_support
from ingestion.tariff_rules import apply_kes_tariffs


load_dotenv(PROJECT_ROOT / ".env")


def project_path(value: str, fallback: str) -> Path:
    raw = value or fallback
    path = Path(raw)
    return path if path.is_absolute() else PROJECT_ROOT / path


def weighted_choice(rng: np.random.Generator, values: list[str], probabilities: list[float], size: int) -> np.ndarray:
    return rng.choice(np.asarray(values, dtype=object), size=size, p=probabilities)


def main() -> None:
    raw_path = project_path(
        os.getenv("RAW_PAYSIM_PATH", ""),
        "data/raw/paysim dataset.csv",
    )
    warehouse_path = project_path(
        os.getenv("DUCKDB_PATH", ""),
        "data/warehouse/pesapulse.duckdb",
    )
    sample_rows = int(os.getenv("SAMPLE_ROWS", "1000000"))
    random_seed = int(os.getenv("RANDOM_SEED", "42"))
    rng = np.random.default_rng(random_seed)

    if not raw_path.exists():
        raise FileNotFoundError(
            f"PaySim raw data not found at {raw_path}. "
            "Set RAW_PAYSIM_PATH in .env or place data at data/raw/paysim.csv."
        )

    print("Reading sampled PaySim data...")
    frame = pd.read_csv(raw_path)
    if len(frame) > sample_rows:
        frame = frame.sample(n=sample_rows, random_state=random_seed).sort_index()
    print(f"Loaded {len(frame):,} rows")

    type_map = {
        "CASH_IN": "Cash-In",
        "CASH_OUT": "Cash-Out",
        "TRANSFER": "P2P Transfer",
        "PAYMENT": "Merchant Till",
        "DEBIT": "Bill Pay",
    }
    frame["txn_type"] = frame["type"].map(type_map)
    unknown_types = frame["txn_type"].isna().sum()
    if unknown_types:
        frame = frame.loc[frame["txn_type"].notna()].copy()

    frame["customer_id"] = frame["nameOrig"].astype(str)
    frame["amount_kes"] = pd.to_numeric(frame["amount"], errors="coerce").fillna(0.0).clip(lower=0.0)
    frame["txn_id"] = [f"TXN_{index:012d}" for index in range(1, len(frame) + 1)]

    probability = np.full(len(frame), 0.025)
    fraud = frame["isFraud"].fillna(0).astype(int).eq(1).to_numpy()
    probability[fraud] = np.maximum(probability[fraud], 0.35)
    high_risk = (
        frame["txn_type"].isin(["P2P Transfer", "Cash-Out"]).to_numpy()
        & frame["amount_kes"].ge(50_000).to_numpy()
    )
    probability[high_risk] = np.maximum(probability[high_risk], 0.12)
    frame["status"] = np.where(rng.random(len(frame)) < probability, "Failed", "Success")

    customers = sorted(frame["customer_id"].unique())
    cohort_by_customer = {
        customer_id: int(rng.integers(0, 12))
        for customer_id in customers
    }
    month_offsets = frame["customer_id"].map(cohort_by_customer).to_numpy()
    month_dates = [
        pd.Timestamp(year=2026, month=month + 1, day=1)
        for month in month_offsets
    ]
    year_month = pd.DatetimeIndex(month_dates)
    timestamps = year_month + pd.to_timedelta((frame["step"].astype(int) - 1), unit="h")
    frame["timestamp"] = timestamps

    transactions = frame[
        ["txn_id", "customer_id", "timestamp", "txn_type", "amount_kes", "status"]
    ].copy()
    print("Applying tariff rules...")
    transactions = apply_kes_tariffs(transactions)

    dirty_duplicate_count = int(math.ceil(len(transactions) * 0.002))
    dirty_negative_count = int(math.ceil(len(transactions) * 0.0015))
    dirty_orphan_count = int(math.ceil(len(transactions) * 0.0015))

    duplicate_indices = rng.choice(
        np.arange(len(transactions)),
        size=min(dirty_duplicate_count, len(transactions)),
        replace=False,
    )
    duplicates = transactions.iloc[duplicate_indices].copy()
    transactions = pd.concat([transactions, duplicates], ignore_index=True)

    positive_fee_indices = np.flatnonzero(
        transactions["gross_fee_kes"].to_numpy(dtype="float64") > 0
    )
    negative_indices = rng.choice(
        positive_fee_indices,
        size=min(dirty_negative_count, len(positive_fee_indices)),
        replace=False,
    )
    transactions.iloc[negative_indices, transactions.columns.get_loc("gross_fee_kes")] *= -1

    orphan_indices = rng.choice(
        np.arange(len(transactions)),
        size=min(dirty_orphan_count, len(transactions)),
        replace=False,
    )
    for index in orphan_indices:
        transactions.at[index, "customer_id"] = f"CUST_ORPHAN_{index:04d}"

    dest_customers = set(
        frame.loc[frame["nameDest"].astype(str).str.startswith("M"), "customer_id"].astype(str)
    )
    merchant_counts = frame.loc[
        frame["txn_type"].eq("Merchant Till")
    ].groupby("customer_id").size()
    high_frequency_merchants = set(
        merchant_counts.loc[merchant_counts.ge(3)].index.astype(str)
    )

    signup_dates = frame.groupby("customer_id")["timestamp"].min().rename("signup_date")
    customer_array = np.asarray(customers, dtype=object)
    merchant_eligible = np.fromiter(
        (
            customer_id in dest_customers or customer_id in high_frequency_merchants
            for customer_id in customer_array
        ),
        dtype=bool,
        count=len(customer_array),
    )
    is_sme = merchant_eligible | (rng.random(len(customer_array)) < 0.15)

    kyc_status = weighted_choice(
        rng,
        ["Verified", "Basic", "Pending"],
        [0.75, 0.15, 0.10],
        len(customer_array),
    )
    regions = weighted_choice(
        rng,
        ["Nairobi Metro", "Mombasa/Coast", "Kiambu", "Nakuru", "Kisumu", "Other"],
        [0.35, 0.15, 0.12, 0.10, 0.08, 0.20],
        len(customer_array),
    )
    channels = np.empty(len(customer_array), dtype=object)
    sme_indices = np.flatnonzero(is_sme)
    individual_indices = np.flatnonzero(~is_sme)
    channels[sme_indices] = weighted_choice(
        rng, ["Agent", "App", "USSD"], [0.50, 0.20, 0.30], len(sme_indices)
    )
    channels[individual_indices] = weighted_choice(
        rng, ["Agent", "App", "USSD"], [0.25, 0.45, 0.30], len(individual_indices)
    )

    raw_customers = pd.DataFrame({
        "customer_id": customer_array,
        "signup_date": signup_dates.reindex(customer_array).dt.date.to_numpy(),
        "account_tier": np.where(is_sme, "SME Merchant", "Individual"),
        "kyc_status": kyc_status,
        "county_region": regions,
        "acquisition_channel": channels,
    })

    print("Generating loans and support events...")
    clean_customer_transactions = transactions.loc[
        transactions["customer_id"].isin(raw_customers["customer_id"])
    ].copy()
    raw_loans, raw_support = generate_loans_support(
        raw_customers,
        clean_customer_transactions,
        random_seed,
    )

    interim_dir = PROJECT_ROOT / "data" / "interim"
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    interim_dir.mkdir(parents=True, exist_ok=True)
    print("Writing parquet and DuckDB outputs...")
    raw_customers.to_parquet(interim_dir / "raw_customers.parquet", index=False)
    transactions.to_parquet(interim_dir / "raw_transactions.parquet", index=False)
    raw_loans.to_parquet(interim_dir / "raw_loans.parquet", index=False)
    raw_support.to_parquet(interim_dir / "raw_support_events.parquet", index=False)

    with duckdb.connect(str(warehouse_path)) as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS main")
        connection.execute("DROP TABLE IF EXISTS main.raw_support_events")
        connection.execute("DROP TABLE IF EXISTS main.raw_loans")
        connection.execute("DROP TABLE IF EXISTS main.raw_transactions")
        connection.execute("DROP TABLE IF EXISTS main.raw_customers")
        connection.execute("CREATE TABLE main.raw_customers AS SELECT * FROM raw_customers")
        connection.execute("CREATE TABLE main.raw_transactions AS SELECT * FROM transactions")
        connection.execute("CREATE TABLE main.raw_loans AS SELECT * FROM raw_loans")
        connection.execute("CREATE TABLE main.raw_support_events AS SELECT * FROM raw_support")

        counts = {
            "raw_customers": connection.execute("SELECT count(*) FROM main.raw_customers").fetchone()[0],
            "raw_transactions": connection.execute("SELECT count(*) FROM main.raw_transactions").fetchone()[0],
            "raw_loans": connection.execute("SELECT count(*) FROM main.raw_loans").fetchone()[0],
            "raw_support_events": connection.execute("SELECT count(*) FROM main.raw_support_events").fetchone()[0],
        }
        transaction_stats = connection.execute(
            """
            SELECT
                min(timestamp),
                max(timestamp),
                coalesce(sum(amount_kes), 0),
                coalesce(sum(net_revenue_kes), 0)
            FROM main.raw_transactions
            """
        ).fetchone()

    actual_negative_count = int((transactions["gross_fee_kes"] < 0).sum())
    actual_orphan_count = int(transactions["customer_id"].astype(str).str.startswith("CUST_ORPHAN_").sum())
    duplicate_after_load = int(
        transactions["txn_id"].duplicated(keep=False).sum() - transactions["txn_id"].duplicated(keep="first").sum()
    )

    print("PesaPulse ingestion summary")
    print(f"Warehouse: {warehouse_path}")
    for table_name, count in counts.items():
        print(f"{table_name}: {count:,}")
    print(f"Date min/max: {transaction_stats[0]} / {transaction_stats[1]}")
    print(f"Total GTV (KES): {transaction_stats[2]:,.2f}")
    print(f"Total Net Revenue (KES): {transaction_stats[3]:,.2f}")
    print(
        "Injected dirty rows: "
        f"duplicates={dirty_duplicate_count}, "
        f"negative_fees={actual_negative_count}, "
        f"orphans={actual_orphan_count}"
    )


if __name__ == "__main__":
    main()
