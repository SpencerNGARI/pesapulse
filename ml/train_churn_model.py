from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_score, roc_auc_score
from sklearn.model_selection import train_test_split


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ml.explain_shap import (
    generate_shap_reasons,
    recommended_action,
    risk_tier,
    select_watchlist,
)
from ml.features import load_customer_features, prepare_features


def _precision_at_percentage(
    y_true: pd.Series,
    probabilities: np.ndarray,
    percentage: float = 0.10,
) -> float:
    sample_size = max(1, int(len(probabilities) * percentage))
    top_indices = np.argsort(probabilities)[::-1][:sample_size]
    return float(np.asarray(y_true)[top_indices].mean())


def _fallback_reason(row: pd.Series) -> str:
    reasons = []
    if int(row["failed_txn_count"]) > 0:
        count = int(row["failed_txn_count"])
        reasons.append(f"{count} failed transaction(s) detected")
    if int(row["open_support_tickets"]) > 0:
        count = int(row["open_support_tickets"])
        reasons.append(f"{count} unresolved support ticket(s)")
    if int(row["has_defaulted_loan"]) == 1:
        reasons.append("Previous loan default flag active")
    if row["account_tier"] == "SME Merchant":
        reasons.append("Segment baseline risk (SME Merchant)")
    elif row["acquisition_channel"] != "Unknown":
        reasons.append(f"Segment baseline risk ({row['acquisition_channel']})")
    return "; ".join(reasons[:2]) if reasons else "Recent engagement pattern indicates elevated dormancy risk"


def main() -> None:
    configured = os.getenv("DUCKDB_PATH", "data/warehouse/pesapulse.duckdb")
    warehouse_path = Path(configured)
    if not warehouse_path.is_absolute():
        warehouse_path = PROJECT_ROOT / warehouse_path

    feature_df = load_customer_features(warehouse_path)
    X, y, df_meta, feature_cols = prepare_features(feature_df)

    training_limit = min(200_000, len(X))
    if training_limit < len(X):
        X_train_source, X_unused, y_train_source, y_unused = train_test_split(
            X,
            y,
            train_size=training_limit,
            random_state=42,
            stratify=y,
        )
        del X_unused, y_unused
        X_training = X_train_source
        y_training = y_train_source
    else:
        X_training = X
        y_training = y

    X_train, X_test, y_train, y_test = train_test_split(
        X_training,
        y_training,
        test_size=0.20,
        random_state=42,
        stratify=y_training,
    )

    model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=220,
        learning_rate=0.05,
        num_leaves=31,
        max_depth=-1,
        min_child_samples=100,
        subsample=0.85,
        subsample_freq=1,
        colsample_bytree=0.85,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
        verbosity=-1,
    )
    model.fit(X_train, y_train, categorical_feature="auto")

    test_probabilities = model.predict_proba(X_test)[:, 1]
    roc_auc = roc_auc_score(y_test, test_probabilities)
    pr_auc = average_precision_score(y_test, test_probabilities)
    precision_at_10 = _precision_at_percentage(y_test, test_probabilities, 0.10)

    churn_probabilities = model.predict_proba(X)[:, 1]
    probability_series = pd.Series(churn_probabilities)
    risk_tiers = probability_series.map(risk_tier)

    scored = df_meta.copy()
    scored["churn_prob"] = churn_probabilities
    scored["risk_tier"] = risk_tiers
    scored["revenue_at_risk_kes"] = (
        scored["churn_prob"] * pd.to_numeric(scored["net_rev_total_kes"], errors="coerce").fillna(0)
    ).round(2)
    scored["has_defaulted_loan"] = pd.to_numeric(
        feature_df["has_defaulted_loan"],
        errors="coerce",
    ).fillna(0).astype(int)

    X_watchlist, meta_watchlist = select_watchlist(
        X,
        df_meta,
        churn_probabilities,
        max_rows=50_000,
        random_seed=42,
    )
    reason_rows = generate_shap_reasons(model, X_watchlist, meta_watchlist)
    reason_map = reason_rows.set_index("customer_id")["shap_reason_code"].to_dict()
    scored["shap_reason_code"] = [
        reason_map.get(customer_id, _fallback_reason(row))
        for customer_id, row in scored.join(
            feature_df.set_index("customer_id")[["txns_prev_30d"]],
            on="customer_id",
            how="left",
        ).iterrows()
    ]
    scored["recommended_action"] = [
        recommended_action(risk, account_tier)
        for risk, account_tier in zip(scored["risk_tier"], scored["account_tier"])
    ]

    model_dir = PROJECT_ROOT / "ml" / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / "lgbm_churn.joblib")

    final_columns = [
        "customer_id",
        "account_tier",
        "county_region",
        "acquisition_channel",
        "net_rev_total_kes",
        "open_support_tickets",
        "failed_txn_count",
        "churn_prob",
        "risk_tier",
        "revenue_at_risk_kes",
        "shap_reason_code",
        "recommended_action",
    ]
    scored_table = scored[final_columns].copy()

    with duckdb.connect(str(warehouse_path)) as connection:
        connection.execute("create schema if not exists marts")
        connection.execute("drop table if exists marts.mart_churn_scores")
        connection.execute(
            "create table marts.mart_churn_scores as "
            "select * from scored_table"
        )

    importances = pd.Series(
        model.feature_importances_,
        index=feature_cols,
    ).sort_values(ascending=False)

    print("PesaPulse churn model metrics")
    print(f"ROC-AUC: {roc_auc:.4f}")
    print(f"PR-AUC: {pr_auc:.4f}")
    print(f"Precision@10%: {precision_at_10:.4f}")
    print("\nFeature importances:")
    print(importances.to_string())
    print("\nRisk-tier counts:")
    print(scored["risk_tier"].value_counts().to_string())
    print(
        "\nTotal revenue_at_risk_kes: "
        f"{scored['revenue_at_risk_kes'].sum():,.2f}"
    )
    print("\nSample SME Merchant scores:")
    print(
        scored.loc[
            scored["account_tier"].eq("SME Merchant"),
            [
                "customer_id",
                "churn_prob",
                "risk_tier",
                "shap_reason_code",
                "recommended_action",
            ],
        ].head(5).to_string(index=False)
    )
    print(
        f"\nWrote marts.mart_churn_scores with "
        f"{len(scored_table):,} rows"
    )


if __name__ == "__main__":
    main()
