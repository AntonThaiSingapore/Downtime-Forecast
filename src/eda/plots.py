"""Draw the Stage 03 charts from the same aggregate rows exported as CSV."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from src.eda.daily_statistics import DAILY_METRICS


STATE_NAMES = ("production", "idle", "scheduled_downtime", "downtime", "performance_loss")
STATE_LABELS = ("Production", "Idle", "Scheduled", "Unscheduled", "Performance loss")
MACHINE_COLORS = ("#007C78", "#546AA5", "#9B4E24", "#A44461", "#63873D")


def save(fig, directory: Path, filename: str):
    fig.savefig(directory / filename, dpi=160, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def state_mix(rows, directory):
    fig, ax = plt.subplots(figsize=(10, 4.4), layout="constrained")
    fields = ("production_ms", "idle_ms", "scheduled_ms", "unscheduled_ms", "performance_loss_ms", "unknown")
    labels = (*STATE_LABELS, "Unknown")
    colors = ("#007C78", "#A6BED1", "#63728D", "#BD474A", "#CF8B27", "#E1E5E9")
    left = np.zeros(len(rows))
    for field, label, color in zip(fields, labels, colors):
        portions = np.array([
            100 * (r["imputed_ms"] + r["uncovered_ms"] if field == "unknown" else r[field]) / r["exposure_ms"]
            for r in rows
        ])
        ax.barh([r["equipment_id"] for r in rows], portions, left=left, color=color, label=label)
        left += portions
    ax.invert_yaxis()
    ax.set(xlim=(0, 100), xlabel="Share of machine exposure (%)", title="Machine time by observed state and coverage")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.21), ncols=3, frameon=False)
    save(fig, directory, "state_mix.png")


def alarm_pareto(rows, directory):
    top = [r for r in rows if r["equipment_id"] == "fleet"][:12]
    fig, ax = plt.subplots(figsize=(10, 4.4), layout="constrained")
    x = np.arange(len(top))
    ax.bar(x, [r["episodes"] for r in top], color="#007C78")
    ax.set_xticks(x, [r["alarm_code"] for r in top], rotation=35, ha="right")
    ax.set(ylabel="Observed episodes", title="Most frequent alarm codes")
    share = ax.twinx()
    share.plot(x, [r["cumulative_episode_pct"] for r in top], color="#9B4E24", marker="o")
    share.set(ylim=(0, 105), ylabel="Cumulative share of all fleet episodes (%)")
    share.axhline(80, color="#8492A1", linestyle=":", linewidth=1)
    save(fig, directory, "alarm_pareto.png")


def monthly_trends(rows, directory):
    fig, ax = plt.subplots(figsize=(10, 4.4), layout="constrained")
    machines = sorted({r["equipment_id"] for r in rows})
    for machine, color in zip(machines, MACHINE_COLORS):
        series = [r for r in rows if r["equipment_id"] == machine]
        ax.plot(
            [r["month_sgt"] for r in series],
            [r["operational_pct_observed"] for r in series],
            marker=".", color=color, label=machine,
        )
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set(ylabel="Share of observed time (%)", xlabel="Month (SGT)", title="Monthly operational downtime")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, ncols=5)
    save(fig, directory, "monthly_operational_downtime.png")


def transition_matrix(rows, directory):
    lookup = {(r["previous_state"], r["new_state"]): r["transitions"] for r in rows if r["equipment_id"] == "fleet"}
    counts = np.array([[lookup.get((a, b), 0) for b in STATE_NAMES] for a in STATE_NAMES])
    fig, ax = plt.subplots(figsize=(7.6, 5.6), layout="constrained")
    image = ax.imshow(counts, cmap="Blues")
    ax.set_xticks(range(len(STATE_NAMES)), STATE_LABELS, rotation=25, ha="right")
    ax.set_yticks(range(len(STATE_NAMES)), STATE_LABELS)
    ax.set(xlabel="Next observed state", ylabel="Previous observed state", title="Fleet state transitions")
    for i, row in enumerate(counts):
        for j, count in enumerate(row):
            color = "white" if image.norm(count) > 0.6 else "#273849"
            ax.text(j, i, f"{count:,}", ha="center", va="center", color=color)
    fig.colorbar(image, ax=ax, label="Transitions")
    save(fig, directory, "state_transitions.png")


def sensitivity_chart(rows, directory):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True, layout="constrained")
    for ax, horizon in zip(axes, (60, 120)):
        points = [
            r for r in rows if r["equipment_id"] == "fleet" and r["cadence"] == "scheduled"
            and r["horizon_minutes"] == horizon
        ]
        thresholds = [r["threshold_minutes"] for r in points]
        ax.plot(thresholds, [r["downtime_only_positive_pct"] for r in points], marker="o",
                color="#546AA5", label="Unscheduled downtime")
        ax.plot(thresholds, [r["combined_positive_pct"] for r in points], marker="o",
                color="#9B4E24", label="Combined operational downtime")
        ax.set(ylim=(0, 100), xlabel="Duration threshold (minutes)", title=f"{horizon}-minute horizon")
        ax.set_xticks(thresholds)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Positive covered windows (%)")
    fig.suptitle("Target sensitivity on scheduled origins")
    axes[0].legend(frameon=False)
    save(fig, directory, "target_sensitivity.png")


def daily_patterns(days, correlations, directory):
    labels = ("Coverage", "Production", "Operational\n downtime", "Alarms/hour", "Cartons/hour")
    lookup = {(r["metric"], r["other_metric"]): r["pearson_r"] for r in correlations if r["equipment_id"] == "fleet"}
    matrix = np.array([[lookup.get((a, b)) for b in DAILY_METRICS] for a in DAILY_METRICS], dtype=float)
    fig, (hist, ax) = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    distribution = [r["operational_pct_observed"] for r in days if r["operational_pct_observed"] is not None]
    hist.hist(distribution, bins=np.arange(0, 105, 5), color="#007C78", edgecolor="white")
    hist.set(xlabel="Operational downtime (% of observed time)", ylabel="Machine-days", title="Daily distribution")
    image = ax.imshow(matrix, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_title("Pearson correlations across machine-days")
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            label = f"{value:.2f}" if np.isfinite(value) else "—"
            ax.text(j, i, label, ha="center", va="center", color="white" if abs(value) > 0.65 else "#273849")
    fig.colorbar(image, ax=ax, shrink=0.77, label="Pearson r")
    save(fig, directory, "daily_patterns.png")


def draw_charts(tables, directory):
    """Make standalone PNGs for local review and the output register."""
    state_mix(tables["machine_summary"], directory)
    alarm_pareto(tables["alarm_pareto"], directory)
    monthly_trends(tables["monthly_trends"], directory)
    transition_matrix(tables["state_transitions"], directory)
    sensitivity_chart(tables["target_sensitivity"], directory)
    daily_patterns(tables["daily_metrics"], tables["correlations"], directory)
