from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd
import shap


def risk_tier(probability: float) -> str:
    if probability >= 0.70:
        return "Critical"
    if probability >= 0.40:
        return "At-Risk"
    return "Healthy"


def recommended_action(risk_tier_value: str, account_tier: str) -> str:
    if risk_tier_value == "Critical":
        if account_tier == "SME Merchant":
            return "RM Call + 50% Till Fee Waiver (30d)"
        return "Targeted SMS + Zero-Fee P2P Promo"
    if risk_tier_value == "At-Risk":
        if account_tier == "SME Merchant":
            return "Automated Health Check + Settlement Audit"
        return "In-App Cashback Nudge (KES 25)"
    return "No intervention required"


def select_watchlist(
    X: pd.DataFrame,
    df_meta: pd.DataFrame,
    probabilities: np.ndarray,
    max_rows: int = 50_000,
    random_seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    candidates = df_meta.copy()
    candidates["churn_prob"] = probabilities
    candidates["_row_index"] = np.arange(len(candidates))

    by_risk = candidates.nlargest(min(15_000, len(candidates)), "churn_prob")
    by_ltv = candidates.nlargest(min(15_000, len(candidates)), "net_rev_total_kes")
    sme = candidates[candidates["account_tier"] == "SME Merchant"].nlargest(
        min(20_000, len(candidates)),
        "churn_prob",
    )
    selected = pd.concat([by_risk, by_ltv, sme]).drop_duplicates("_row_index")

    if len(selected) > max_rows:
        selected["selection_priority"] = (
            selected["churn_prob"] * 0.7
            + pd.to_numeric(selected["net_rev_total_kes"], errors="coerce").fillna(0)
            .rank(pct=True)
            * 0.3
        )
        selected = selected.nlargest(max_rows, "selection_priority")

    indices = selected["_row_index"].to_numpy(dtype=int)
    return X.iloc[indices].copy(), df_meta.iloc[indices].copy()


def _reason_for_feature(feature_name: str, value: object) -> str:
    if feature_name == "txns_prev_30d":
        return "Prior 30-day transaction velocity declined"
    if feature_name == "open_support_tickets":
        count = int(float(value))
        suffix = "ticket" if count == 1 else "tickets"
        return f"{count} unresolved support {suffix}"
    if feature_name == "failed_txn_count":
        count = int(float(value))
        suffix = "transaction" if count == 1 else "transactions"
        return f"{count} failed {suffix} detected"
    if feature_name == "has_defaulted_loan":
        return "Previous loan default flag active"
    if feature_name in {"acquisition_channel", "county_region", "account_tier", "kyc_status"}:
        return f"Segment baseline risk ({value})"
    if feature_name == "failure_rate":
        return "Transaction failure rate is elevated"
    if feature_name == "support_ticket_rate":
        return "Support-ticket burden is elevated"
    if feature_name == "rev_per_txn_kes":
        return "Revenue per transaction is declining"
    if feature_name == "gtv_last_30d_kes":
        return "Recent gross transaction volume declined"
    if feature_name == "net_rev_total_kes":
        return "Customer lifetime net revenue exposure is elevated"
    if feature_name == "total_txns":
        return "Low overall transaction activity"
    return f"{feature_name} is increasing dormancy risk"


def generate_shap_reasons(
    model: object,
    X_watchlist: pd.DataFrame,
    meta_watchlist: pd.DataFrame,
) -> pd.DataFrame:
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_watchlist)
    if isinstance(shap_values, list):
        positive_values = shap_values[1]
    else:
        positive_values = np.asarray(shap_values)
        if positive_values.ndim == 3:
            positive_values = positive_values[:, :, 1]

    feature_names = list(X_watchlist.columns)
    result_rows: list[dict[str, object]] = []
    for row_index, row in enumerate(positive_values):
        positive_indices = np.argsort(row)[::-1]
        positive_indices = [
            int(index)
            for index in positive_indices
            if float(row[index]) > 0
        ][:2]

        if positive_indices:
            reasons = [
                _reason_for_feature(
                    feature_names[index],
                    X_watchlist.iloc[row_index][feature_names[index]],
                )
                for index in positive_indices
            ]
            reason_code = "; ".join(reasons)
        else:
            reason_code = "Recent engagement pattern indicates elevated dormancy risk"

        meta = meta_watchlist.iloc[row_index]
        result_rows.append({
            "customer_id": meta["customer_id"],
            "shap_reason_code": reason_code,
        })
    return pd.DataFrame(result_rows)
