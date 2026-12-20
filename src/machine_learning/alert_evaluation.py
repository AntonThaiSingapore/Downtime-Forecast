"""Evaluate calibrated forecasts, maintenance workload, and advance warning."""

import numpy as np

from src.feature_engineering.target_windows import TARGET_THRESHOLD_MS
from src.machine_learning.validation_metrics import probability_metrics, validation_cohorts
from src.time_windows import MINUTE_MS, QUARTER_HOUR_MS


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def alert_metrics(frame):
    """Measure forecast availability and evaluate issued alerts with known outcomes."""
    labeled = frame["target"].notna()
    known = frame.loc[labeled]
    outcome = known["target"].to_numpy(dtype=int)
    alerts = known["alert"].to_numpy()
    positives = outcome == 1
    tp = int((alerts & positives).sum())
    fp = int((alerts & ~positives).sum())
    fn = int((~alerts & positives).sum())
    tn = int((~alerts & ~positives).sum())
    probability = known["probability"].to_numpy(dtype=float)
    raw = known["raw_probability"].to_numpy(dtype=float)
    ranking = probability_metrics(outcome, probability) if len(known) else {
        name: None for name in ("positive_rate", "average_precision", "roc_auc", "brier_score", "log_loss")
    }
    ranking.pop("origins", None)
    ranking.pop("positives", None)
    scored = int(frame["probability"].notna().sum())
    return {
        "eligible_origins": len(frame), "scored_origins": scored, "labeled_origins": len(known),
        "prediction_coverage": ratio(scored, len(frame)), "outcome_coverage": ratio(len(known), len(frame)),
        "alerts": int(frame["alert"].sum()), "unknown_outcome_alerts": int(frame.loc[~labeled, "alert"].sum()),
        "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
        "accuracy": ratio(tp + tn, len(known)), "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn), "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "raw_brier_score": float(np.mean((raw - outcome) ** 2)) if len(known) else None,
        **ranking,
    }


def cohort_results(frame, context):
    """Apply the same metrics to the fleet and the established reporting cohorts."""
    return [
        {**context, "cohort_type": kind, "cohort": name, **alert_metrics(frame.loc[mask])}
        for kind, name, mask in validation_cohorts(frame) if mask.any()
    ]


def calibration_bins(frame, context):
    """Compare mean scores and positive rates in ten fixed probability bins."""
    known = frame.loc[frame["target"].notna()]
    outcome = known["target"].to_numpy(dtype=int)
    result = []
    for label, column in (("raw", "raw_probability"), ("calibrated", "probability")):
        scores = known[column].to_numpy(dtype=float)
        bin_number = np.minimum((scores * 10).astype(int), 9)
        for index in range(10):
            members = bin_number == index
            count = int(members.sum())
            result.append({
                **context, "score_type": label, "bin_low": index / 10, "bin_high": (index + 1) / 10,
                "labeled_origins": count,
                "mean_probability": float(scores[members].mean()) if count else None,
                "observed_positive_rate": float(outcome[members].mean()) if count else None,
            })
    return result


def alert_runs(frame):
    """Count consecutive alert runs for one machine and one horizon."""
    positions = np.flatnonzero(frame["alert"].to_numpy())
    if not len(positions):
        return dict.fromkeys(("alert_rows", "alert_runs", "repeat_alert_rows",
                              "positive_runs", "false_alert_runs", "unknown_runs"), 0)
    times = frame["origin_ms"].to_numpy()[positions]
    starts = np.flatnonzero(np.r_[True, (np.diff(positions) > 1) | (np.diff(times) > QUARTER_HOUR_MS)])
    labels = frame["target"].to_numpy(dtype=np.int8, na_value=-1)[positions]
    has_positive = np.add.reduceat(labels == 1, starts) > 0
    has_unknown = np.add.reduceat(labels == -1, starts) > 0
    return {
        "alert_rows": len(positions), "alert_runs": len(starts), "repeat_alert_rows": len(positions) - len(starts),
        "positive_runs": int(has_positive.sum()),
        "false_alert_runs": int((~has_positive & ~has_unknown).sum()),
        "unknown_runs": int((~has_positive & has_unknown).sum()),
    }


def episode_warnings(frame, episodes, horizon):
    """Find each new episode's first warning from a labeled, non-disrupted origin."""
    candidates = frame.loc[
        frame["target"].notna() & ~frame["current_state"].isin(("downtime", "performance_loss"))
    ]
    results = []
    for machine, events in episodes.groupby("equipment_id", sort=True):
        origins = candidates.loc[candidates["equipment_id"] == machine]
        eligible = origins["origin_ms"].to_numpy()
        warned = origins.loc[origins["alert"], "origin_ms"].to_numpy()
        for start in events["episode_start_ms"]:
            earliest = int(start) + TARGET_THRESHOLD_MS - horizon * MINUTE_MS
            index = np.searchsorted(eligible, earliest, side="left")
            opportunity = index < len(eligible) and eligible[index] < start
            j = np.searchsorted(warned, earliest, side="left")
            lead = float((start - warned[j]) / 1000) if j < len(warned) and warned[j] < start else None
            results.append((machine, opportunity, lead))
    return results


def workload_results(frame, episodes, context):
    """Report alert runs separately from detection of distinct new disruptions."""
    ordered = frame.sort_values(["equipment_id", "origin_ms"])
    by_machine = {machine: alert_runs(rows) for machine, rows in ordered.groupby("equipment_id", sort=True)}
    fleet = {name: sum(row[name] for row in by_machine.values()) for name in next(iter(by_machine.values()))}
    warnings = episode_warnings(ordered, episodes, context["horizon_minutes"])
    rows = []
    for machine, counts in (("fleet", fleet), *by_machine.items()):
        selected = [(opportunity, lead) for entity, opportunity, lead in warnings
                    if entity == machine or machine == "fleet"]
        possible = sum(1 for opportunity, _ in selected if opportunity)
        leads = [lead for _, lead in selected if lead is not None]
        rows.append({
            **context, "equipment_id": machine, **counts,
            "sustained_new_episodes": len(selected), "episodes_with_forecast_opportunity": possible,
            "episodes_warned": len(leads), "episode_recall": ratio(len(leads), possible),
            "median_lead_seconds": float(np.median(leads)) if leads else None,
        })
    return rows


def save_reliability_figure(path, bins):
    """Plot the frozen probabilities against observed test frequencies."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    figure, axes = plt.subplots(1, 2, figsize=(9, 4.2), sharey=True, layout="constrained")
    for axis, horizon in zip(axes, (60, 120)):
        axis.plot([0, 1], [0, 1], color="#747b84", linestyle="--", label="Perfect agreement")
        for label, color in (("raw", "#a65321"), ("calibrated", "#00747d")):
            rows = [row for row in bins if row["period"] == "independent_test" and row["horizon_minutes"] == horizon
                    and row["score_type"] == label and row["labeled_origins"]]
            axis.plot([row["mean_probability"] for row in rows], [row["observed_positive_rate"] for row in rows],
                      marker="o", markersize=4, label=label.capitalize(), color=color)
        axis.set(title=f"{horizon}-minute horizon", xlim=(0, 1), ylim=(0, 1), xlabel="Mean forecast probability")
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.grid(alpha=0.25)
    axes[0].set_ylabel("Observed positive share")
    axes[1].legend(loc="upper left", fontsize=8)
    figure.suptitle("Probability reliability on the independent test")
    figure.savefig(path, dpi=170)
    plt.close(figure)
