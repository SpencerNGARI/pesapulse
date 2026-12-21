from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def build_cohort_heatmap(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        figure = go.Figure()
        figure.update_layout(
            title="No cohort activity matches the selected segments",
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font={"color": "#0F172A"},
        )
        return figure

    frame = data.copy()
    frame["cohort_month"] = pd.to_datetime(frame["cohort_month"])
    frame = (
        frame.groupby(["cohort_month", "months_since_signup"], as_index=False)
        .agg(
            cohort_size=("cohort_size", "sum"),
            active_users=("active_users", "sum"),
            cohort_gtv_kes=("cohort_gtv_kes", "sum"),
        )
    )
    frame["retention_rate"] = (
        frame["active_users"] / frame["cohort_size"].clip(lower=1)
    )
    frame["cohort_label"] = frame["cohort_month"].dt.strftime("%b %Y")
    latest_month = frame["cohort_month"].max()
    frame["max_observed_month"] = (
        (latest_month.year - frame["cohort_month"].dt.year) * 12
        + latest_month.month - frame["cohort_month"].dt.month
    )
    pivot = frame.pivot_table(
        index=["cohort_month", "cohort_label", "max_observed_month"],
        columns="months_since_signup",
        values="retention_rate",
        aggfunc="max",
    ).sort_index(level="cohort_month", ascending=False)

    x_values = list(range(13))
    z_values = []
    hover = []
    y_labels = []
    for index, row in pivot.iterrows():
        cohort_month, cohort_label, max_age = index
        y_labels.append(cohort_label)
        row_values = []
        hover_row = []
        for month_number in x_values:
            cell = row.get(month_number, float("nan"))
            if month_number > max_age:
                cell = float("nan")
            row_values.append(float(cell) * 100 if pd.notna(cell) else float("nan"))

            match = frame.loc[
                frame["cohort_month"].eq(cohort_month)
                & frame["months_since_signup"].eq(month_number)
            ]
            cohort_size = int(match["cohort_size"].sum()) if not match.empty else 0
            gtv = float(match["cohort_gtv_kes"].sum()) if not match.empty else 0.0
            retention = row_values[-1]
            retention_text = f"{retention:.1f}%" if pd.notna(retention) else "Not observed"
            hover_row.append(
                f"Cohort: {cohort_label}<br>Month: {month_number}<br>"
                f"Retention: {retention_text}<br>Cohort size: {int(cohort_size):,}<br>"
                f"GTV: KES {gtv:,.0f}"
            )
        z_values.append(row_values)
        hover.append(hover_row)

    figure = go.Figure(
        go.Heatmap(
            x=[f"Month {month}" for month in x_values],
            y=y_labels,
            z=z_values,
            text=hover,
            hovertemplate="%{text}<extra></extra>",
            colorscale=[
                [0.0, "#F1F5F9"],
                [0.35, "#99F6E4"],
                [0.7, "#2DD4BF"],
                [1.0, "#0F766E"],
            ],
            zmin=0,
            zmax=100,
            colorbar={"title": "Retention", "ticksuffix": "%"},
            xgap=2,
            ygap=2,
        )
    )
    figure.update_layout(
        title="Cohort retention · monthly survival",
        height=max(420, min(780, 34 * len(y_labels) + 120)),
        margin={"l": 10, "r": 20, "t": 58, "b": 35},
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0F172A"},
        xaxis={"side": "top", "title": "Months since signup"},
        yaxis={"title": "Signup cohort"},
    )
    return figure
