from __future__ import annotations

from typing import Dict, List, Union


def _percentage(value: float) -> float:
    return max(0.0, min(1.0, float(value) / 100.0))


def simulate_retention_roi(
    baseline_monthly_rev_kes: float,
    churn_rate_pct: float,
    target_pct_at_risk: float,
    fee_waiver_pct: float,
    retention_lift_pct: float,
    outreach_cost_per_user_kes: float,
    targeted_user_count: int,
    months: int = 12,
) -> Dict[str, Union[List[float], float]]:
    baseline = float(baseline_monthly_rev_kes)
    churn_rate = _percentage(churn_rate_pct)
    target = _percentage(target_pct_at_risk)
    waiver = _percentage(fee_waiver_pct)
    lift = _percentage(retention_lift_pct)
    outreach_cost = max(0.0, float(outreach_cost_per_user_kes))
    users = max(0, int(targeted_user_count))
    horizon = max(1, int(months))

    baseline_trajectory: List[float] = []
    simulated_trajectory: List[float] = []
    retained_users_effective = users * target * lift

    for month in range(1, horizon + 1):
        baseline_month = baseline * ((1.0 - churn_rate) ** (month - 1))
        waiver_cost_ratio = waiver * 0.10
        intervention_revenue_retained = (
            retained_users_effective
            * (baseline_month / max(users, 1))
        )
        simulated_month = (
            baseline_month
            + intervention_revenue_retained
            - (baseline_month * waiver_cost_ratio)
        )
        baseline_trajectory.append(round(baseline_month, 2))
        simulated_trajectory.append(round(max(0.0, simulated_month), 2))

    incremental_revenue = sum(simulated_trajectory) - sum(baseline_trajectory)
    intervention_cost = outreach_cost * users
    net_roi = incremental_revenue - intervention_cost
    roi_pct = (net_roi / intervention_cost * 100.0) if intervention_cost > 0 else 0.0

    return {
        "baseline_trajectory": baseline_trajectory,
        "simulated_trajectory": simulated_trajectory,
        "incremental_revenue_kes": round(incremental_revenue, 2),
        "intervention_cost_kes": round(intervention_cost, 2),
        "net_roi_kes": round(net_roi, 2),
        "roi_pct": round(roi_pct, 2),
    }
