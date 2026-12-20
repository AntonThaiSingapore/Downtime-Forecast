"""Build origin-time and recent-history features from the machine timeline."""

import numpy as np

from src.time_windows import MINUTE_MS, boundary_changes, duration_before, event_times, point_counts, scheduled_times


STATE_NAMES = {
    "production": "production",
    "idle": "idle",
    "scheduled_downtime": "scheduled_downtime",
    "downtime": "unscheduled_downtime",
    "performance_loss": "performance_loss",
}
SHORT_STOP_MS = 10 * MINUTE_MS


def prediction_origins(timeline, start_ms, end_ms):
    """Return eligible origins, their current intervals, trigger types, and candidate count."""
    starts, ends = timeline["start_ms"], timeline["end_ms"]
    states, alarms = timeline["state"], timeline["alarm"]
    first = max(starts[0], start_ms) if start_ms is not None else starts[0]
    stop = min(ends[-1], end_ms) if end_ms is not None else ends[-1]
    scheduled = scheduled_times(first, stop)
    events = event_times(starts, ends, states, alarms)
    events = events[(events >= first) & (events < stop)]
    origins = np.union1d(scheduled, events)
    positions = np.searchsorted(starts, origins, side="right") - 1
    known_state = (origins < ends[positions]) & (states[positions] != "Unknown")
    from_schedule, from_event = np.isin(origins, scheduled), np.isin(origins, events)
    triggers = np.select((from_schedule & from_event, from_schedule), ("both", "scheduled"), default="event")
    return origins[known_state], positions[known_state], triggers[known_state], len(origins)


def seconds_since(times, origins):
    """Return age since the latest timestamp available at each origin."""
    if not len(times):
        return np.full(len(origins), np.nan)
    indices = np.searchsorted(times, origins, side="right") - 1
    return np.where(indices >= 0, (origins - times[np.maximum(indices, 0)]) / 1000.0, np.nan)


def alarm_recurrence(times, codes, left, right, available):
    """Measure code diversity and concentration among confirmed activations."""
    unique = np.zeros(len(right), dtype=np.int64)
    repeated = np.zeros_like(unique)
    squared_counts = np.zeros_like(unique)
    for code in np.unique(codes):
        counts = point_counts(times[codes == code], left, right)
        unique += counts > 0
        repeated += counts > 1
        squared_counts += counts ** 2
    total = point_counts(times, left, right)
    concentration = np.divide(squared_counts, total ** 2, out=np.full(len(right), np.nan),
                              where=available & (total > 0))
    return {
        "unique_alarm_codes": np.where(available, unique, np.nan),
        "repeated_alarm_codes": np.where(available, repeated, np.nan),
        "repeat_alarm_activations": np.where(available, total - unique, np.nan),
        "alarm_concentration": concentration,
    }


def state_features(timeline, origins, positions, lookbacks, detail_minutes):
    """Use only the part of each interval before the feature origin."""
    starts, ends = timeline["start_ms"], timeline["end_ms"]
    states, alarms = timeline["state"], timeline["alarm"]
    state_change, alarm_change = boundary_changes(starts, ends, states, alarms)
    transition_times = starts[1:][state_change]
    enters_downtime = state_change & (states[1:] == "downtime")
    stop_starts = starts[1:][enters_downtime]
    activation = alarm_change & (alarms[1:] != "A_000")
    alarm_times, alarm_codes = starts[1:][activation], alarms[1:][activation]

    # An alarm-only change can start a new row while the operating state continues.
    new_run = np.r_[True, (starts[1:] != ends[:-1]) | (states[1:] != states[:-1])]
    run_index = np.maximum.accumulate(np.where(new_run, np.arange(len(starts)), 0))
    elapsed = (origins - starts[run_index[positions]]) / 1000.0
    current_state, current_alarm = states[positions], alarms[positions]
    disruption = (states == "downtime") | (states == "performance_loss")
    features = {
        "current_state": current_state.astype(object),
        "current_alarm": np.where(current_alarm == "", None, current_alarm),
        "state_elapsed_seconds": elapsed,
        "ongoing_downtime_seconds": np.where(current_state == "downtime", elapsed, 0.0),
        "ongoing_performance_loss_seconds": np.where(current_state == "performance_loss", elapsed, 0.0),
        "seconds_since_disruption": np.where(disruption[positions], 0.0, seconds_since(ends[disruption], origins)),
        "seconds_since_alarm_activation": seconds_since(alarm_times, origins),
    }

    alarm_recorded = alarms != ""
    alarm_active = alarm_recorded & (alarms != "A_000")
    weights = np.column_stack([states == name for name in STATE_NAMES] + [alarm_recorded, alarm_active])
    totals_at_origin = duration_before(starts, ends, weights, origins)
    for minutes in sorted(set(lookbacks) | {detail_minutes}):
        window_ms = minutes * MINUTE_MS
        left = origins - window_ms
        durations = totals_at_origin - duration_before(starts, ends, weights, left)
        full = durations[:, :len(STATE_NAMES)].sum(axis=1) == window_ms
        alarm_available = full & (durations[:, -2] > 0)
        suffix = f"{minutes}m"

        if minutes in lookbacks:
            for column, name in enumerate(STATE_NAMES.values()):
                features[f"{name}_seconds_{suffix}"] = np.where(full, durations[:, column] / 1000.0, np.nan)
                features[f"{name}_share_{suffix}"] = np.where(full, durations[:, column] / window_ms, np.nan)
            combined = durations[:, 3] + durations[:, 4]
            features[f"operational_seconds_{suffix}"] = np.where(full, combined / 1000.0, np.nan)
            features[f"state_transition_count_{suffix}"] = np.where(full, point_counts(transition_times, left, origins), np.nan)
            features[f"downtime_start_count_{suffix}"] = np.where(full, point_counts(stop_starts, left, origins), np.nan)
            features[f"alarm_activation_count_{suffix}"] = np.where(alarm_available, point_counts(alarm_times, left, origins), np.nan)
            features[f"active_alarm_seconds_{suffix}"] = np.where(alarm_available, durations[:, -1] / 1000.0, np.nan)

        if minutes == detail_minutes:
            features.update({
                f"{name}_{suffix}": value for name, value in
                alarm_recurrence(alarm_times, alarm_codes, left, origins, alarm_available).items()
            })
            run_duration = starts[1:] - starts[run_index[:-1]]
            entry_confirmed = np.r_[False, state_change][run_index[:-1]]
            completed_short_stop = state_change & (states[:-1] == "downtime") & entry_confirmed & (run_duration < SHORT_STOP_MS)
            changes = {
                "short_stop_count": completed_short_stop,
                "production_to_downtime_count": enters_downtime & (states[:-1] == "production"),
                "production_to_performance_loss_count": state_change & (states[:-1] == "production") & (states[1:] == "performance_loss"),
                "performance_loss_to_downtime_count": enters_downtime & (states[:-1] == "performance_loss"),
                "recovery_to_production_count": state_change & disruption[:-1] & (states[1:] == "production"),
            }
            for name, mask in changes.items():
                features[f"{name}_{suffix}"] = np.where(full, point_counts(starts[1:][mask], left, origins), np.nan)
            repeats = np.maximum(point_counts(stop_starts, left, origins) - 1, 0)
            features[f"repeat_downtime_start_count_{suffix}"] = np.where(full, repeats, np.nan)

    return features
