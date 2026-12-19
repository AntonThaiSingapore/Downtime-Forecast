"""Hand-calculated checks for the exploratory windows and statistics."""

from datetime import date
from pathlib import Path
import unittest

import numpy as np

from src.eda.daily_statistics import describe, pearson_pair
from src.eda.run_eda import run_analysis, sgt_midnight_ms
from src.eda.window_audit import MINUTE_MS, duration_before, inspect_machine, observed_event_times, positive_counts


def practice_timeline():
    # Seven minutes down and five minutes at performance loss, with a gap after the first hour.
    starts = np.array([0, 3, 10, 15, 60], dtype=np.int64) * MINUTE_MS
    ends = np.array([3, 10, 15, 60, 120], dtype=np.int64) * MINUTE_MS
    states = np.array(["production", "downtime", "performance_loss", "production", "Unknown"])
    alarms = np.array(["", "A_001", "", "", ""])
    return starts, ends, states, alarms


class EdaTests(unittest.TestCase):
    def test_accumulation_clips_the_current_span_and_unknown_time(self):
        starts, ends, states, _ = practice_timeline()
        weights = np.column_stack((states != "Unknown", states == "downtime", states == "performance_loss"))
        times = np.array([-1, 5, 60, 120]) * MINUTE_MS
        result = duration_before(starts, ends, weights, times)
        np.testing.assert_array_equal(result, np.array([[0, 0, 0], [5, 2, 0], [60, 7, 5], [60, 7, 5]]) * MINUTE_MS)

    def test_both_horizons_have_independent_coverage(self):
        coverage, sensitivity = inspect_machine("s_1", *practice_timeline(), 120 * MINUTE_MS)
        rows = {
            row["horizon_minutes"]: row for row in coverage
            if row["cadence"] == "scheduled" and row["issue_state"] == "all"
        }
        self.assertEqual((rows[60]["covered"], rows[60]["unknown_future"]), (1, 3))
        self.assertEqual((rows[120]["covered"], rows[120]["unknown_future"]), (0, 1))
        one_hour = next(row for row in sensitivity if row["cadence"] == "scheduled"
                        and row["horizon_minutes"] == 60 and row["threshold_minutes"] == 10)
        self.assertEqual((one_hour["downtime_only_positive"], one_hour["combined_positive"]), (0, 1))

    def test_exact_threshold_and_unknown_label_exclusion(self):
        durations = np.array([
            [3600000, 419999, 180001],
            [3600000, 600000, 0],
            [3600000, 599999, 0],
            [3300000, 650000, 0],
        ])
        counts = positive_counts(np.array([True, True, True, False]), durations, 600000)
        self.assertEqual(counts, {"covered": 3, "downtime_only_positive": 1, "combined_positive": 2})

    def test_alarm_change_and_simultaneous_trigger_deduplication(self):
        starts = np.array([0, 15, 30, 45]) * MINUTE_MS
        ends = np.array([15, 30, 45, 120]) * MINUTE_MS
        states = np.array(["production", "downtime", "downtime", "Unknown"])
        alarms = np.array(["", "A_001", "A_002", ""])
        np.testing.assert_array_equal(observed_event_times(starts, ends, states, alarms), starts[1:3])
        coverage, _ = inspect_machine("s_1", starts, ends, states, alarms, 120 * MINUTE_MS)
        cohorts = {
            row["cadence"]: row["candidates"] for row in coverage
            if row["horizon_minutes"] == 60 and row["issue_state"] == "all"
        }
        self.assertEqual(cohorts, {"scheduled": 8, "event": 2, "hybrid": 8})

    def test_daily_statistics_and_pairwise_missing_values(self):
        result = describe(np.array([1.0, 2.0, 3.0, np.nan]))
        self.assertEqual((result["mean"], result["median"], result["variance"], result["iqr"]), (2.0, 2.0, 1.0, 1.0))
        coefficient, count = pearson_pair(np.array([1.0, 2.0, 3.0]), np.array([2.0, np.nan, 6.0]))
        self.assertEqual(count, 2)
        self.assertAlmostEqual(coefficient, 1.0)
        self.assertEqual(pearson_pair(np.array([1.0, 1.0]), np.array([2.0, 3.0])), (None, 2))

    def test_sgt_cutoff_protects_the_test_period(self):
        self.assertEqual(sgt_midnight_ms(date(2021, 11, 1)), 1635696000000)
        with self.assertRaisesRegex(ValueError, "exclusive SGT cutoff"):
            run_analysis(Path("."), Path("."), date(2021, 12, 1))
