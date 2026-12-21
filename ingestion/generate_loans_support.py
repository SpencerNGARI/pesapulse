from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd


def generate_loans_support(
    dim_customers: pd.DataFrame,
    fct_transactions: pd.DataFrame,
    RANDOM_SEED: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(RANDOM_SEED)
    transactions = fct_transactions.copy()
    transactions["timestamp"] = pd.to_datetime(transactions["timestamp"], errors="coerce")

    velocity = transactions.groupby("customer_id").size().rename("txn_count")
    medians = transactions.groupby("customer_id")["amount_kes"].median().rename("median_amount")
    maxima = transactions.groupby("customer_id")["amount_kes"].max().rename("max_amount")

    customer_features = (
        dim_customers.set_index("customer_id")
        .join(velocity, how="left")
        .join(medians, how="left")
        .join(maxima, how="left")
    )
    customer_features["txn_count"] = customer_features["txn_count"].fillna(0).astype(int)
    customer_features["median_amount"] = customer_features["median_amount"].fillna(0.0)
    customer_features["max_amount"] = customer_features["max_amount"].fillna(0.0)

    horizon_end = transactions["timestamp"].max()
    final_cutoff = horizon_end - pd.Timedelta(days=30)
    prior_cutoff = final_cutoff - pd.Timedelta(days=30)
    final_counts = transactions.loc[
        transactions["timestamp"].ge(final_cutoff)
    ].groupby("customer_id").size().rename("final_30_count")
    prior_counts = transactions.loc[
        transactions["timestamp"].gt(prior_cutoff) & transactions["timestamp"].lt(final_cutoff)
    ].groupby("customer_id").size().rename("prior_30_count")
    customer_features = customer_features.join(final_counts, how="left").join(prior_counts, how="left")
    customer_features["final_30_count"] = customer_features["final_30_count"].fillna(0).astype(int)
    customer_features["prior_30_count"] = customer_features["prior_30_count"].fillna(0).astype(int)

    eligible_mask = (
        customer_features["txn_count"].ge(2)
        | customer_features["account_tier"].eq("SME Merchant")
    )
    eligible = customer_features.loc[eligible_mask]
    selected_count = int(round(len(eligible) * rng.uniform(0.25, 0.35)))
    if selected_count > 0:
        selected_ids = rng.choice(eligible.index.to_numpy(), size=selected_count, replace=False)
    else:
        selected_ids = np.array([], dtype=object)

    loan_rows = []
    for loan_number, customer_id in enumerate(selected_ids, start=1):
        features = eligible.loc[customer_id]
        is_sme = features["account_tier"] == "SME Merchant"
        max_amount = float(features["max_amount"])
        median_amount = float(features["median_amount"])
        if is_sme:
            tenure_days = int(rng.choice([60, 90]))
            principal = median_amount * rng.uniform(3.0, 8.0)
            principal = float(np.clip(principal, 5_000.0, 250_000.0))
            interest_low, interest_high = 0.075, 0.12
        else:
            tenure_days = 30
            principal = max_amount * rng.uniform(0.5, 1.5)
            principal = float(np.clip(principal, 500.0, 50_000.0))
            interest_low, interest_high = 0.075, 0.12

        prior = max(int(features["prior_30_count"]), 1)
        final = int(features["final_30_count"])
        velocity_drop = max(0.0, (prior - final) / prior)
        default_probability = min(0.75, 0.08 + (0.55 * velocity_drop))
        default_flag = int(rng.random() < default_probability)

        disbursed = horizon_end.normalize() - pd.Timedelta(days=int(rng.integers(0, 120)))
        due = disbursed + pd.Timedelta(days=tenure_days)
        repaid = pd.NaT if default_flag == 1 else due - pd.Timedelta(days=int(rng.integers(0, 15)))
        interest_fee = round(principal * rng.uniform(interest_low, interest_high), 2)

        loan_rows.append({
            "loan_id": f"LOAN_{loan_number:08d}",
            "customer_id": customer_id,
            "disbursed_date": disbursed.date(),
            "principal_kes": round(principal, 2),
            "interest_fee_kes": interest_fee,
            "due_date": due.date(),
            "repaid_date": None if pd.isna(repaid) else repaid.date(),
            "default_flag": default_flag,
        })

    raw_loans = pd.DataFrame(
        loan_rows,
        columns=[
            "loan_id", "customer_id", "disbursed_date", "principal_kes",
            "interest_fee_kes", "due_date", "repaid_date", "default_flag",
        ],
    )

    support_rows = []
    ticket_number = 1

    failed = transactions.loc[transactions["status"].eq("Failed")]
    for row in failed.itertuples(index=False):
        support_rows.append({
            "ticket_id": f"SUP_{ticket_number:08d}",
            "customer_id": row.customer_id,
            "created_at": row.timestamp,
            "issue_category": "Failed Reversal",
            "resolution_time_hrs": float(rng.lognormal(mean=2.0, sigma=0.8)),
        })
        ticket_number += 1

    high_value_merchants = transactions.loc[
        transactions["txn_type"].eq("Merchant Till")
        & transactions["amount_kes"].ge(10_000)
    ]
    merchant_mask = rng.random(len(high_value_merchants)) < 0.35
    for row in high_value_merchants.loc[merchant_mask].itertuples(index=False):
        support_rows.append({
            "ticket_id": f"SUP_{ticket_number:08d}",
            "customer_id": row.customer_id,
            "created_at": row.timestamp,
            "issue_category": "Delayed Settlement",
            "resolution_time_hrs": float(rng.lognormal(mean=3.2, sigma=0.9)),
        })
        ticket_number += 1

    individual_ids = dim_customers.loc[
        dim_customers["account_tier"].eq("Individual"), "customer_id"
    ].to_numpy()
    pin_count = int(max(1, round(len(individual_ids) * 0.015)))
    pin_ids = rng.choice(individual_ids, size=min(pin_count, len(individual_ids)), replace=False)
    customer_last_timestamp = transactions.groupby("customer_id")["timestamp"].max()
    for customer_id in pin_ids:
        created_at = customer_last_timestamp.get(customer_id, horizon_end)
        support_rows.append({
            "ticket_id": f"SUP_{ticket_number:08d}",
            "customer_id": customer_id,
            "created_at": created_at,
            "issue_category": "PIN Reset",
            "resolution_time_hrs": float(rng.lognormal(mean=1.5, sigma=0.7)),
        })
        ticket_number += 1

    raw_support = pd.DataFrame(
        support_rows,
        columns=[
            "ticket_id", "customer_id", "created_at",
            "issue_category", "resolution_time_hrs",
        ],
    )
    return raw_loans, raw_support
