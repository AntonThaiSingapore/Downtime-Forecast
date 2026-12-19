"""Aggregate exploratory forecast windows before the independent test period."""

from collections import Counter, defaultdict

import numpy as np

from src.check_workspace import MACHINES


MINUTE_MS = 60_000
QUARTER_HOUR_MS = 15 * MINUTE_MS
HORIZONS = (60, 120)
THRESHOLDS = (5, 10, 15, 20, 30)
CADENCES = ("scheduled", "event", "hybrid")


def duration_before(starts, ends, weights, times):
    """Integrate observed, downtime and performance-loss milliseconds up to each time."""
    # Each prefix row holds the durations from intervals before that row.
    completed = (ends - starts)[:, None] * weights
    prefix = np.vstack((np.zeros((1, weights.shape[1]), dtype=np.int64), np.cumsum(completed, axis=0)))
    positions = np.searchsorted(starts, times, side="right") - 1
    indices = np.maximum(positions, 0)
    partial = np.clip(times - starts[indices], 0, ends[indices] - starts[indices])
    return np.where(
        (positions >= 0)[:, None],
        prefix[indices] + partial[:, None] * weights[indices],
        0,
    )


def observed_event_times(starts, ends, states, alarms):
    """Use observed state and alarm changes, with one origin per timestamp."""
    consecutive = ends[:-1] == starts[1:]
    observed_pair = (states[:-1] != "Unknown") & (states[1:] != "Unknown")
    changes = (states[:-1] != states[1:]) | (alarms[:-1] != alarms[1:])
    return starts[1:][consecutive & observed_pair & changes]


def summarize_mask(mask, known_at_issue, within_time_limit, fully_covered):
    """Count sequential exclusions so eligible windows have one outcome status."""
    eligible = mask & known_at_issue & within_time_limit
    return {
        "candidates": int(mask.sum()),
        "unknown_at_issue": int((mask & ~known_at_issue).sum()),
        "crosses_cutoff": int((mask & known_at_issue & ~within_time_limit).sum()),
        "eligible": int(eligible.sum()),
        "unknown_future": int((eligible & ~fully_covered).sum()),
        "covered": int((eligible & fully_covered).sum()),
    }


def positive_counts(covered_windows, durations, threshold_ms):
    """Use the same covered windows for the old and revised target definitions."""
    unscheduled_ms = durations[:, 1]
    combined_ms = unscheduled_ms + durations[:, 2]
    return {
        "covered": int(covered_windows.sum()),
        "downtime_only_positive": int((covered_windows & (unscheduled_ms >= threshold_ms)).sum()),
        "combined_positive": int((covered_windows & (combined_ms >= threshold_ms)).sum()),
    }


def inspect_machine(machine, starts, ends, states, alarms, cutoff_ms):
    """Compare the scheduled grid, events, and their deduplicated union for one machine."""
    first_tick = ((int(starts[0]) + QUARTER_HOUR_MS - 1) // QUARTER_HOUR_MS) * QUARTER_HOUR_MS
    scheduled = np.arange(first_tick, cutoff_ms, QUARTER_HOUR_MS, dtype=np.int64)
    events = observed_event_times(starts, ends, states, alarms)
    origins = np.union1d(scheduled, events)
    origin_index = np.searchsorted(starts, origins, side="right") - 1
    issue_state = np.where(origins < ends[origin_index], states[origin_index], "Unknown")
    known_at_issue = issue_state != "Unknown"
    masks = (np.isin(origins, scheduled), np.isin(origins, events), np.ones(len(origins), dtype=bool))
    weights = np.column_stack((states != "Unknown", states == "downtime", states == "performance_loss"))
    start_totals = duration_before(starts, ends, weights, origins)
    all_states = np.unique(issue_state)
    coverage_rows = []
    sensitivity_rows = []

    for horizon in HORIZONS:
        duration_ms = horizon * MINUTE_MS
        end_times = origins + duration_ms
        durations = duration_before(starts, ends, weights, end_times) - start_totals
        fully_covered = durations[:, 0] == duration_ms
        within_time_limit = end_times <= cutoff_ms
        for cadence, mask in zip(CADENCES, masks):
            group = {"equipment_id": machine, "cadence": cadence, "horizon_minutes": horizon}
            for state in ("all", *all_states):
                state_mask = mask if state == "all" else mask & (issue_state == state)
                coverage_rows.append({
                    **group, "issue_state": state,
                    **summarize_mask(state_mask, known_at_issue, within_time_limit, fully_covered),
                })
            covered_windows = mask & known_at_issue & within_time_limit & fully_covered
            for threshold in THRESHOLDS:
                sensitivity_rows.append({
                    **group, "threshold_minutes": threshold,
                    **positive_counts(covered_windows, durations, threshold * MINUTE_MS),
                })
    return coverage_rows, sensitivity_rows


def add_fleet_rows(rows, keys, metrics):
    """Add counts across machines before dividing to get fleet percentages."""
    sums = defaultdict(Counter)
    for row in rows:
        sums[tuple(row[key] for key in keys)].update({metric: row[metric] for metric in metrics})
    return rows + [
        {"equipment_id": "fleet", **dict(zip(keys, values)), **counts}
        for values, counts in sorted(sums.items())
    ]


def percent(numerator, denominator):
    return 100.0 * numerator / denominator if denominator else None


def audit_windows(connection, cutoff_ms):
    """Return aggregate learning outputs. Individual forecasting labels live in Stage 05."""
    coverage, sensitivity = [], []
    for machine in MACHINES:
        timeline = connection.execute("""
            SELECT s.start_ms, s.end_ms, s.state, COALESCE(m.active_alarm, '') AS alarm
            FROM eda_spans AS s JOIN machine_states AS m USING (equipment_id, start_ms)
            WHERE s.equipment_id = ? ORDER BY s.start_ms
        """, [machine]).fetchnumpy()
        if not len(timeline["start_ms"]):
            continue
        by_state, by_threshold = inspect_machine(
            machine, timeline["start_ms"], timeline["end_ms"], timeline["state"], timeline["alarm"], cutoff_ms,
        )
        coverage.extend(by_state)
        sensitivity.extend(by_threshold)

    coverage = add_fleet_rows(
        coverage, ("cadence", "horizon_minutes", "issue_state"),
        ("candidates", "unknown_at_issue", "crosses_cutoff", "eligible", "unknown_future", "covered"),
    )
    for row in coverage:
        row["future_loss_pct_of_eligible"] = percent(row["unknown_future"], row["eligible"])
    sensitivity = add_fleet_rows(
        sensitivity, ("cadence", "horizon_minutes", "threshold_minutes"),
        ("covered", "downtime_only_positive", "combined_positive"),
    )
    for row in sensitivity:
        row["additional_positive"] = row["combined_positive"] - row["downtime_only_positive"]
        row["downtime_only_positive_pct"] = percent(row["downtime_only_positive"], row["covered"])
        row["combined_positive_pct"] = percent(row["combined_positive"], row["covered"])
    return coverage, sensitivity
