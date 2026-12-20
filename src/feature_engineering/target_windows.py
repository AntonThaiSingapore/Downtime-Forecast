"""Construct independent future labels for each horizon and chronological split."""

from datetime import date

import numpy as np

from src.eda.run_eda import TEST_START_SGT
from src.eda.window_audit import HORIZONS
from src.feature_engineering.state_features import STATE_NAMES
from src.time_windows import MINUTE_MS, duration_before, sgt_midnight_ms


SPLIT_ENDS = (
    ("train", date(2021, 9, 1)),
    ("validation", date(2021, 10, 1)),
    ("calibration", TEST_START_SGT),
    ("test", date(2022, 1, 1)),
)
TARGET_THRESHOLD_MS = 10 * MINUTE_MS


def assign_splits(origins):
    """Assign each origin to a half-open split and return its exclusive right boundary."""
    names = np.array([name for name, _ in SPLIT_ENDS] + ["outside_study"], dtype=object)
    boundaries = np.array([sgt_midnight_ms(end) for _, end in SPLIT_ENDS], dtype=np.int64)
    indices = np.searchsorted(boundaries, origins, side="right")
    return names[indices], boundaries[np.minimum(indices, len(boundaries) - 1)]


def label_windows(timeline, origins):
    """Yield one batch per horizon, including null outcomes and their exclusion reason."""
    starts, ends, states = timeline["start_ms"], timeline["end_ms"], timeline["state"]
    weights = np.column_stack((np.isin(states, tuple(STATE_NAMES)),
                               states == "downtime", states == "performance_loss"))
    at_origin = duration_before(starts, ends, weights, origins)
    split, split_end = assign_splits(origins)
    outside = split == "outside_study"
    for minutes in HORIZONS:
        horizon_ms = minutes * MINUTE_MS
        window_end = origins + horizon_ms
        crosses = window_end > split_end
        checked = ~outside & ~crosses

        # Do not measure any part of a window outside its assigned split.
        durations = np.zeros_like(at_origin)
        durations[checked] = duration_before(starts, ends, weights, window_end[checked]) - at_origin[checked]
        known, downtime, performance_loss = durations.T
        combined = downtime + performance_loss
        complete = checked & (known == horizon_ms)
        status = np.select(
            (outside, crosses, ~complete),
            ("outside_study", "crosses_partition", "incomplete_future"),
            default="labeled",
        )
        yield {
            "split": split,
            "horizon_minutes": np.full(len(origins), minutes, dtype=np.int16),
            "window_end_ms": window_end,
            "known_future_ms": np.where(checked, known, np.nan),
            "unscheduled_downtime_ms": np.where(complete, downtime, np.nan),
            "performance_loss_ms": np.where(complete, performance_loss, np.nan),
            "operational_downtime_ms": np.where(complete, combined, np.nan),
            "target": np.where(complete, combined >= TARGET_THRESHOLD_MS, np.nan),
            "outcome_status": status.astype(object),
        }
