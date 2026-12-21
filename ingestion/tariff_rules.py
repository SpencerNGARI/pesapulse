from pathlib import Path

import pandas as pd
import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARIFF_PATH = PROJECT_ROOT / "dbt_pesapulse" / "seeds" / "mpesa_tariffs_2026.csv"


def _load_tariffs(path: Path = TARIFF_PATH) -> pd.DataFrame:
    tariffs = pd.read_csv(path)
    tariffs["min_amount_kes"] = pd.to_numeric(tariffs["min_amount_kes"], errors="coerce").fillna(0.0)
    tariffs["max_amount_kes"] = pd.to_numeric(tariffs["max_amount_kes"], errors="coerce").fillna(0.0)
    tariffs["fee_value"] = pd.to_numeric(tariffs["fee_value"], errors="coerce").fillna(0.0)
    tariffs["fee_cap_kes"] = pd.to_numeric(tariffs["fee_cap_kes"], errors="coerce").fillna(0.0)
    return tariffs


def apply_kes_tariffs(df: pd.DataFrame) -> pd.DataFrame:
    output = df.copy()
    required = {"txn_type", "amount_kes"}
    missing = required.difference(output.columns)
    if missing:
        raise KeyError(f"Missing required columns: {sorted(missing)}")

    tariffs = _load_tariffs()
    amounts = pd.to_numeric(output["amount_kes"], errors="coerce").fillna(0.0).clip(lower=0.0)
    fees = pd.Series(0.0, index=output.index, dtype="float64")

    amount_values = amounts.to_numpy(dtype="float64")
    fee_values = fees.to_numpy(dtype="float64").copy()
    txn_values = output["txn_type"].astype(str).to_numpy()

    for txn_type, group in tariffs.groupby("txn_type", sort=False):
        type_mask = txn_values == txn_type
        if not type_mask.any():
            continue

        bracket = group.sort_values("min_amount_kes")
        mins = bracket["min_amount_kes"].to_numpy(dtype="float64")
        maxs = bracket["max_amount_kes"].to_numpy(dtype="float64")
        fee_types = bracket["fee_type"].to_numpy(dtype=object)
        fee_rates = bracket["fee_value"].to_numpy(dtype="float64")
        fee_caps = bracket["fee_cap_kes"].to_numpy(dtype="float64")

        type_amounts = amount_values[type_mask]
        bracket_indices = np.searchsorted(mins, type_amounts, side="right") - 1
        type_fees = np.zeros(len(type_amounts), dtype="float64")

        valid = (
            (bracket_indices >= 0)
            & (bracket_indices < len(bracket))
        )
        selected_indices = np.flatnonzero(valid)
        if len(selected_indices):
            bracket_indices_valid = bracket_indices[selected_indices]
            matched_amounts = type_amounts[selected_indices]
            matched_maxs = maxs[bracket_indices_valid]
            in_bracket = matched_amounts <= matched_maxs
            matched_indices = selected_indices[in_bracket]
            matched_brackets = bracket_indices_valid[in_bracket]
            matched_amounts = matched_amounts[in_bracket]

            if len(matched_indices):
                matched_types = fee_types[matched_brackets]
                matched_rates = fee_rates[matched_brackets]
                matched_caps = fee_caps[matched_brackets]
                flat = matched_types == "flat"
                percent = matched_types == "percent"

                calculated = np.zeros(len(matched_indices), dtype="float64")
                calculated[flat] = matched_rates[flat]
                calculated[percent] = matched_amounts[percent] * matched_rates[percent]
                capped = percent & (matched_caps > 0)
                calculated[capped] = np.minimum(
                    calculated[capped],
                    matched_caps[capped],
                )
                type_fees[matched_indices] = calculated

        fee_values[type_mask] = type_fees

    fees = pd.Series(fee_values, index=output.index, dtype="float64")
    output["gross_fee_kes"] = fees.round(2)
    output["net_revenue_kes"] = (output["gross_fee_kes"] / 1.15).round(2)
    output["gross_fee_kes"] = output["gross_fee_kes"].clip(lower=0.0)
    output["net_revenue_kes"] = output["net_revenue_kes"].clip(lower=0.0)
    return output
