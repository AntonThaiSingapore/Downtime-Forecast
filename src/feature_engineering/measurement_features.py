"""Carton and reported-speed features from readings available by the forecast time."""

from collections import deque

import numpy as np

from src.time_windows import MINUTE_MS


HOUR_MS = 60 * MINUTE_MS
SPEED_HALF_LIFE_MINUTES = 30


def window_sum(values, left, right):
    """Sum values between two positions using a running total."""
    prefix = np.r_[0, np.cumsum(values)]
    return prefix[right] - prefix[left]


def counter_window(counters, origins, window_ms):
    """Use whole counter brackets inside the lookback, available by its right edge."""
    previous = counters["previous_start_ms"]
    measured_ms = counters["start_ms"] - previous
    left = np.searchsorted(previous, origins - window_ms, side="left")
    right = np.searchsorted(counters["available_at_ms"], origins, side="right")
    # A long or still-open bracket can leave the left index past the eligible readings.
    right = np.maximum(right, left)
    count = right - left
    exposure = window_sum(measured_ms, left, right)
    in_cartons = window_sum(counters["input_delta"], left, right)
    out_cartons = window_sum(counters["output_delta"], left, right)
    rates = HOUR_MS * counters["output_delta"] / measured_ms
    mean = np.divide(HOUR_MS * out_cartons, exposure, out=np.full(len(origins), np.nan), where=count > 0)
    second_moment = np.divide(window_sum(rates ** 2 * measured_ms, left, right), exposure,
                              out=np.full(len(origins), np.nan), where=count > 1)
    return {
        "valid_counter_pair_count": count,
        "counter_measured_seconds": exposure / 1000.0,
        "input_cartons": np.where(count > 0, in_cartons, np.nan),
        "output_cartons": np.where(count > 0, out_cartons, np.nan),
        "input_minus_output_cartons": np.where(count > 0, in_cartons - out_cartons, np.nan),
        "output_cartons_per_hour": mean,
        "output_rate_std": np.sqrt(np.maximum(second_moment - mean ** 2, 0.0)),
    }


def counter_features(counters, origins, minutes):
    """Compare measured output rates across two successive lookbacks."""
    window_ms = minutes * MINUTE_MS
    current = counter_window(counters, origins, window_ms)
    previous = counter_window(counters, origins - window_ms, window_ms)["output_cartons_per_hour"]
    current["previous_output_cartons_per_hour"] = previous
    current["output_rate_change"] = current["output_cartons_per_hour"] - previous
    return {f"{name}_{minutes}m": value for name, value in current.items()}


def rolling_minimum(values, left, right):
    """Keep the indices of candidates for the minimum in each moving window."""
    candidates = deque()
    next_index = 0
    output = np.full(len(left), np.nan)
    for row, (start, stop) in enumerate(zip(left, right)):
        while next_index < stop:
            while candidates and values[candidates[-1]] >= values[next_index]:
                candidates.pop()
            candidates.append(next_index)
            next_index += 1
        while candidates and candidates[0] < start:
            candidates.popleft()
        if candidates:
            output[row] = values[candidates[0]]
    return output


def speed_ewma(available, values):
    """Smooth speed readings with a time-based half-life between observations."""
    smoothed = np.empty(len(values), dtype=float)
    if not len(values):
        return smoothed
    smoothed[0] = values[0]
    weights = np.exp2(-np.diff(available) / (SPEED_HALF_LIFE_MINUTES * MINUTE_MS))
    for index, previous_weight in enumerate(weights, start=1):
        smoothed[index] = previous_weight * smoothed[index - 1] + (1.0 - previous_weight) * values[index]
    return smoothed


def speed_features(speed, origins, minutes):
    """Summarize nonnegative reported speeds from closed source intervals."""
    values, available = speed["reported_speed"], speed["available_at_ms"]
    left = np.searchsorted(available, origins - minutes * MINUTE_MS, side="right")
    right = np.searchsorted(available, origins, side="right")
    count = right - left
    total = window_sum(values, left, right)
    mean = np.divide(total, count, out=np.full(len(origins), np.nan), where=count > 0)
    squared = window_sum(values.astype(np.int64) ** 2, left, right)
    variance = np.divide(squared - total * mean, count - 1, out=np.full(len(origins), np.nan), where=count > 1)

    # Index zero is the missing value before the first available speed sample.
    samples = np.r_[np.nan, values]
    timestamps = np.r_[np.nan, available]
    latest = samples[right]
    previous = samples[np.maximum(right - 1, 0)]
    elapsed_minutes = (timestamps[right] - timestamps[np.maximum(right - 1, 0)]) / MINUTE_MS
    change = latest - previous
    return {
        "latest_reported_speed": latest,
        "latest_speed_age_seconds": (origins - timestamps[right]) / 1000.0,
        "previous_reported_speed": previous,
        "reported_speed_change": change,
        "reported_speed_change_per_minute": np.divide(change, elapsed_minutes, out=np.full(len(origins), np.nan),
                                                      where=elapsed_minutes > 0),
        "reported_speed_ewma": np.r_[np.nan, speed_ewma(available, values)][right],
        f"reported_speed_count_{minutes}m": count,
        f"reported_speed_mean_{minutes}m": mean,
        f"reported_speed_std_{minutes}m": np.sqrt(np.maximum(variance, 0.0)),
        f"reported_speed_min_{minutes}m": rolling_minimum(values, left, right),
        f"reported_speed_max_{minutes}m": -rolling_minimum(-values, left, right),
    }
