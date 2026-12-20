"""Shared interval boundaries and event rules for EDA and forecast inputs."""

from datetime import date, datetime, time, timedelta, timezone

import numpy as np


MINUTE_MS = 60_000
QUARTER_HOUR_MS = 15 * MINUTE_MS
SGT = timezone(timedelta(hours=8))


def sgt_midnight_ms(day: date) -> int:
    return int(datetime.combine(day, time.min, SGT).timestamp()) * 1000


def scheduled_times(start_ms, end_ms):
    """Return quarter-hour timestamps at or after start and strictly before end."""
    first = ((int(start_ms) + QUARTER_HOUR_MS - 1) // QUARTER_HOUR_MS) * QUARTER_HOUR_MS
    return np.arange(first, end_ms, QUARTER_HOUR_MS, dtype=np.int64)


def duration_before(starts, ends, weights, times):
    """Sum the weighted interval milliseconds strictly before each query time."""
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


def boundary_changes(starts, ends, states, alarms):
    """Return two masks indexed by boundaries between adjacent rows."""
    consecutive = ends[:-1] == starts[1:]
    known_states = (states[:-1] != "Unknown") & (states[1:] != "Unknown")
    valid_boundary = consecutive & known_states
    # Empty means missing. A_000 is a recorded all-clear.
    known_alarms = (alarms[:-1] != "") & (alarms[1:] != "")
    return (
        valid_boundary & (states[:-1] != states[1:]),
        valid_boundary & known_alarms & (alarms[:-1] != alarms[1:]),
    )


def event_times(starts, ends, states, alarms):
    """One timestamp per boundary with a state change or recorded alarm change."""
    state_change, alarm_change = boundary_changes(starts, ends, states, alarms)
    return starts[1:][state_change | alarm_change]


def point_counts(times, left, right):
    """Count sorted timestamped events in (left, right] for each window."""
    return np.searchsorted(times, right, side="right") - np.searchsorted(times, left, side="right")
