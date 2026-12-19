"""Summarize daily observations, keeping missing measurements as missing."""

import numpy as np


DAILY_METRICS = (
    "observed_pct",
    "production_pct_observed",
    "operational_pct_observed",
    "confirmed_alarms_per_observed_hour",
    "cartons_per_measured_hour",
)


def describe(values):
    """Measure the centre, spread and quartiles of the available values."""
    observed = values[np.isfinite(values)]
    if not len(observed):
        return dict.fromkeys(("mean", "median", "variance", "std_dev", "q1", "q3", "p95", "iqr",
                              "lower_fence", "upper_fence", "outside_fences"), None)
    q1, median, q3, p95 = np.percentile(observed, [25, 50, 75, 95])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "mean": float(observed.mean()),
        "median": float(median),
        "variance": float(observed.var(ddof=1)) if len(observed) > 1 else None,
        "std_dev": float(observed.std(ddof=1)) if len(observed) > 1 else None,
        "q1": float(q1),
        "q3": float(q3),
        "p95": float(p95),
        "iqr": float(iqr),
        "lower_fence": float(lower),
        "upper_fence": float(upper),
        "outside_fences": int(((observed < lower) | (observed > upper)).sum()),
    }


def pearson_pair(left, right):
    """Return the Pearson correlation and the number of days with both values."""
    valid = np.isfinite(left) & np.isfinite(right)
    x, y = left[valid], right[valid]
    if len(x) < 2:
        return None, len(x)
    x_centered = x - x.mean()
    y_centered = y - y.mean()
    scale = np.linalg.norm(x_centered) * np.linalg.norm(y_centered)
    if scale == 0:
        return None, len(x)
    return float(np.clip(np.dot(x_centered, y_centered) / scale, -1.0, 1.0)), len(x)


def summarize_daily(daily_rows):
    """Produce pooled and per-machine statistics from the same daily table."""
    machines = sorted({row["equipment_id"] for row in daily_rows})
    descriptive, correlations = [], []
    for scope in ("fleet", *machines):
        days = daily_rows if scope == "fleet" else [row for row in daily_rows if row["equipment_id"] == scope]
        values = {
            metric: np.array([np.nan if row[metric] is None else row[metric] for row in days], dtype=float)
            for metric in DAILY_METRICS
        }
        for metric, vector in values.items():
            count = int(np.isfinite(vector).sum())
            descriptive.append({
                "equipment_id": scope, "metric": metric, "days": len(days),
                "days_with_value": count, "missing_days": len(days) - count, **describe(vector),
            })
            for other, other_values in values.items():
                coefficient, pairs = pearson_pair(vector, other_values)
                correlations.append({
                    "equipment_id": scope, "metric": metric, "other_metric": other,
                    "paired_days": pairs, "pearson_r": coefficient,
                })
    return descriptive, correlations
