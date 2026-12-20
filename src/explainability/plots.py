"""Draw standalone Stage 08 charts for the learning walkthrough."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np


FEATURE_LABELS = {
    "current_state": "Current state",
    "state_elapsed_seconds": "Time in current state",
    "unscheduled_downtime_seconds_15m": "Downtime, last 15 min",
    "performance_loss_seconds_15m": "Performance loss, last 15 min",
    "unscheduled_downtime_seconds_60m": "Downtime, last 60 min",
    "performance_loss_seconds_60m": "Performance loss, last 60 min",
    "downtime_start_count_60m": "Downtime starts, last 60 min",
    "alarm_activation_count_60m": "Alarm activations, last 60 min",
    "output_cartons_per_hour_60m": "Measured output rate",
    "counter_measured_seconds_60m": "Valid counter exposure",
    "latest_reported_speed": "Latest recorded speed",
    "latest_speed_age_seconds": "Age of latest speed reading",
    "equipment_id": "Machine ID",
}
INCREASE = "#a34327"
DECREASE = "#1c6b88"


def plot_global(path, global_rows):
    """Draw mean absolute contributions for the two frozen horizons."""
    figure, axes = plt.subplots(2, 1, figsize=(9, 8.5), sharex=True, layout="constrained")
    for axis, horizon in zip(axes, (60, 120)):
        panel = [row for row in global_rows
                 if row["horizon_minutes"] == horizon and row["equipment_id"] == "fleet" and row["rank"] <= 7]
        labels = [FEATURE_LABELS[row["feature"]] for row in panel]
        values = [100 * row["mean_abs_shap"] for row in panel]
        bars = axis.barh(labels, values, color=DECREASE)
        axis.bar_label(bars, fmt="%.1f", padding=4)
        axis.invert_yaxis()
        axis.autoscale(axis="x")
        axis.margins(x=0.16)
        axis.set_title(f"{horizon}-minute forecast")
        axis.grid(axis="x", alpha=0.22)
        axis.set_axisbelow(True)
    axes[-1].set_xlabel("Mean absolute contribution (percentage points)")
    figure.suptitle("Feature contributions across December 1–10 replay forecasts")
    figure.savefig(path, dpi=160)
    plt.close(figure)


def plot_waterfall(path, forecasts):
    """Show how a reference and signed contributions add up to recorded risk."""
    figure, axes = plt.subplots(2, 1, figsize=(10, 9), layout="constrained")
    for axis, (_, example) in zip(axes, forecasts.iterrows()):
        contributions = [(FEATURE_LABELS[name], float(example[f"shap_{name}"]))
                         for name in FEATURE_LABELS if np.isfinite(example[f"shap_{name}"])]
        contributions.sort(key=lambda item: -abs(item[1]))
        labels, effects = zip(*contributions[:6])
        labels = [*labels, "All other inputs"]
        effects = np.array([*effects, sum(value for _, value in contributions[6:])])
        before = example["reference_probability"] + np.r_[0, np.cumsum(effects[:-1])]
        after = before + effects
        axis.barh(labels, np.abs(effects), left=np.minimum(before, after),
                  color=np.where(effects >= 0, INCREASE, DECREASE), height=0.62)
        for row, (end, value) in enumerate(zip(after, effects)):
            axis.annotate(f"{100 * value:+.1f} pp", (end, row), xytext=(5 if value >= 0 else -5, 0),
                          textcoords="offset points", ha="left" if value >= 0 else "right", va="center", fontsize=8)
        axis.axvline(example["reference_probability"], color="#7a7f84", linestyle="--", alpha=0.8)
        axis.axvline(example["probability"], color="#273642", linestyle="-", alpha=0.8)
        axis.set_xlim(min(before.min(), after.min()) - 0.09, max(before.max(), after.max()) + 0.09)
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.set_title(
            f'{example["horizon_minutes"]}-minute forecast   |   Reference {example["reference_probability"]:.1%}'
            f'   |   Forecast {example["probability"]:.1%}'
        )
        axis.invert_yaxis()
        axis.grid(axis="x", alpha=0.16)
        axis.set_axisbelow(True)
    first = forecasts.iloc[0]
    figure.suptitle(f'{first["equipment_id"]} at {first["origin_sgt"]:%H:%M SGT on %d %B %Y}')
    axes[-1].set_xlabel("Calibrated probability")
    figure.savefig(path, dpi=160)
    plt.close(figure)


def plot_anomaly(path, scores, example):
    """Show one replay day's unusual-pattern scores with the machine cutoff."""
    day = example["origin_sgt"].normalize()
    machine = scores.loc[scores["equipment_id"] == example["equipment_id"]]
    subset = machine.loc[machine["origin_sgt"].dt.normalize() == day].sort_values("origin_ms")
    flagged = subset.loc[subset["is_anomaly"]]
    selected = subset.loc[subset["origin_ms"] == example["origin_ms"]]
    figure, axis = plt.subplots(figsize=(10, 4.3), layout="constrained")
    axis.step(subset["origin_sgt"], subset["anomaly_score"], where="post", color=DECREASE, linewidth=1.2,
              label="Isolation Forest score")
    axis.scatter(flagged["origin_sgt"], flagged["anomaly_score"], color=INCREASE, s=12, label="Above cutoff")
    axis.axhline(subset["anomaly_cutoff"].iloc[0], color="#475867", linestyle="--", label="September cutoff")
    axis.scatter(selected["origin_sgt"], selected["anomaly_score"], marker="D", s=42, color="#273642",
                 label=f'{example["origin_sgt"]:%H:%M} worked example')
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    axis.set(xlabel="Singapore time", ylabel="Anomaly score",
             title=f'Unusual operating patterns on {example["equipment_id"]} · {day:%d %B %Y}')
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=4, frameon=False, fontsize=8)
    axis.grid(alpha=0.22)
    figure.savefig(path, dpi=160)
    plt.close(figure)
