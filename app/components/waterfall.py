from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def _kes_label(value: float) -> str:
    absolute = abs(value)
    if absolute >= 1_000_000:
        return f"KES {value / 1_000_000:,.1f}M"
    if absolute >= 1_000:
        return f"KES {value / 1_000:,.1f}K"
    return f"KES {value:,.0f}"


def build_revenue_waterfall(movements: pd.DataFrame) -> go.Figure:
    row = movements.iloc[0]
    labels = [
        "Prior Net Revenue",
        "New",
        "Expansion",
        "Contraction",
        "Churned",
        "Net Revenue",
    ]
    values = [
        float(row["prior_net_revenue"]),
        float(row["new_revenue"]),
        float(row["expansion"]),
        float(row["contraction"]),
        float(row["churned"]),
        float(row["net_revenue"]),
    ]
    custom = [_kes_label(value) for value in values]
    figure = go.Figure(
        go.Waterfall(
            name="Revenue movement",
            orientation="v",
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            x=labels,
            y=values,
            text=custom,
            textposition="outside",
            customdata=custom,
            hovertemplate="%{x}<br>%{customdata}<extra></extra>",
            increasing={"marker": {"color": "#0F766E"}},
            decreasing={"marker": {"color": "#DC2626"}},
            totals={"marker": {"color": "#2563EB"}},
            connector={"line": {"color": "#CBD5E1", "width": 1}},
        )
    )
    current_month = pd.to_datetime(row["current_month"]).strftime("%b %Y")
    figure.update_layout(
        title=f"Net revenue bridge · {current_month}",
        showlegend=False,
        height=360,
        margin={"l": 12, "r": 16, "t": 58, "b": 24},
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0F172A"},
        yaxis={"tickprefix": "KES ", "tickformat": ",.0f", "gridcolor": "#E2E8F0"},
    )
    return figure
