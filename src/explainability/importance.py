"""Summarize signed attribution and measure loss from shuffling one feature."""

import numpy as np
from sklearn.metrics import average_precision_score


def shuffled_orders(machines, repeats, seed):
    """Generate reproducible fleet-wide and within-machine reassignment indices."""
    rng = np.random.default_rng(seed)
    positions = np.arange(len(machines))
    by_machine = [np.flatnonzero(machines == name) for name in np.unique(machines)]
    for _ in range(repeats):
        within_machine = positions.copy()
        for group in by_machine:
            within_machine[group] = rng.permutation(group)
        yield rng.permutation(positions), within_machine


def permutation_importance(frame, predict, features, *, horizon, repeats, seed):
    """Measure how validation AP and Brier error change after shuffling an input."""
    target = frame["target"].to_numpy(dtype=int)
    original = predict(frame)
    baseline_ap = average_precision_score(target, original)
    baseline_brier = np.mean((target - original) ** 2)
    orders = list(shuffled_orders(frame["equipment_id"].to_numpy(), repeats, seed))
    rows = []
    shuffled = frame.copy()
    for feature in features:
        ap_changes, brier_changes = [], []
        values = frame[feature].to_numpy()
        for fleet, within_machine in orders:
            shuffled[feature] = values[fleet if feature == "equipment_id" else within_machine]
            probability = predict(shuffled)
            ap_changes.append(baseline_ap - average_precision_score(target, probability))
            brier_changes.append(np.mean((target - probability) ** 2) - baseline_brier)
        shuffled[feature] = frame[feature]
        rows.append({
            "horizon_minutes": horizon, "feature": feature,
            "shuffle_scope": "fleet" if feature == "equipment_id" else "within_machine",
            "validation_origins": len(frame), "repeats": repeats,
            "baseline_average_precision": float(baseline_ap), "baseline_brier": float(baseline_brier),
            "mean_ap_drop": float(np.mean(ap_changes)), "sd_ap_drop": float(np.std(ap_changes, ddof=1)),
            "mean_brier_increase": float(np.mean(brier_changes)), "sd_brier_increase": float(np.std(brier_changes, ddof=1)),
        })
    return sorted(rows, key=lambda row: (-row["mean_ap_drop"], row["feature"]))


def global_shap(frame, horizon, features):
    """Summarize explanation magnitude across replay rows and machine cohorts."""
    rows = []
    for machine, group in (("fleet", frame), *frame.groupby("equipment_id", sort=True)):
        result = [
            {"horizon_minutes": horizon, "equipment_id": machine, "feature": feature,
             "origins": len(group), "mean_abs_shap": float(group[f"shap_{feature}"].abs().mean()),
             "mean_signed_shap": float(group[f"shap_{feature}"].mean())}
            for feature in features
        ]
        for rank, row in enumerate(sorted(result, key=lambda row: (-row["mean_abs_shap"], row["feature"])), 1):
            rows.append({**row, "rank": rank})
    return rows
