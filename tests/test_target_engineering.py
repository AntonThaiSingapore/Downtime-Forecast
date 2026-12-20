"""Hand-calculated outcome and date boundary tests for Stage 05."""

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from src.data_engineering.build_database import DATABASE_PATH, file_digest
from src.feature_engineering.build_features import AUDIT_PATH as FEATURE_AUDIT_PATH, FEATURE_PATH
from src.feature_engineering.build_targets import verified_inputs
from src.feature_engineering.target_windows import TARGET_THRESHOLD_MS, assign_splits, label_windows
from src.time_windows import MINUTE_MS, sgt_midnight_ms


def timeline(spans):
    starts, ends, states = zip(*spans)
    return {"start_ms": np.array(starts), "end_ms": np.array(ends), "state": np.array(states)}


class TargetEngineeringTests(unittest.TestCase):
    def labels(self, spans, origins):
        return list(label_windows(timeline(spans), np.array(origins)))

    def test_future_only_counts_remaining_stop_and_accumulates_components(self):
        spans = [(start * MINUTE_MS, end * MINUTE_MS, state) for start, end, state in (
            (0, 5, "production"), (5, 25, "downtime"), (25, 75, "production"),
            (75, 81, "performance_loss"), (81, 100, "production"), (100, 105, "downtime"),
            (105, 150, "idle"),
        )]
        one, two = self.labels(spans, [15 * MINUTE_MS])
        self.assertEqual(one["unscheduled_downtime_ms"][0], 600_000)
        self.assertEqual(one["performance_loss_ms"][0], 0)
        self.assertEqual(two["unscheduled_downtime_ms"][0], 900_000)
        self.assertEqual(two["performance_loss_ms"][0], 360_000)
        self.assertEqual(two["operational_downtime_ms"][0], 1_260_000)
        self.assertEqual((one["target"][0], two["target"][0]), (1, 1))

    def test_threshold_includes_exactly_ten_minutes(self):
        for duration, expected in ((TARGET_THRESHOLD_MS - 1, 0), (TARGET_THRESHOLD_MS, 1)):
            with self.subTest(duration=duration):
                one, _ = self.labels([
                    (0, 420_000, "downtime"),
                    (420_000, duration, "performance_loss"),
                    (duration, 120 * MINUTE_MS, "production"),
                ], [0])
                self.assertEqual(one["operational_downtime_ms"][0], duration)
                self.assertEqual(one["target"][0], expected)

    def test_horizons_have_independent_coverage_with_no_extra_tolerance(self):
        one, two = self.labels([(0, 120 * MINUTE_MS - 1, "idle")], [0])
        self.assertEqual(one["target"][0], 0)
        self.assertEqual(one["known_future_ms"][0], 60 * MINUTE_MS)
        self.assertEqual(two["outcome_status"][0], "incomplete_future")
        self.assertEqual(two["known_future_ms"][0], 120 * MINUTE_MS - 1)
        self.assertTrue(np.isnan(two["target"][0]))

    def test_partial_window_stays_unknown_with_more_than_ten_known_disruption_minutes(self):
        one, _ = self.labels([
            (0, 11 * MINUTE_MS, "downtime"),
            (11 * MINUTE_MS, 20 * MINUTE_MS, "Unknown"),
            (20 * MINUTE_MS, 60 * MINUTE_MS, "production"),
        ], [0])
        self.assertEqual(one["outcome_status"][0], "incomplete_future")
        self.assertEqual(one["known_future_ms"][0], 51 * MINUTE_MS)
        self.assertTrue(np.isnan(one["operational_downtime_ms"][0]))
        self.assertTrue(np.isnan(one["target"][0]))

    def test_split_assignment_switches_at_sgt_midnight(self):
        september = sgt_midnight_ms(date(2021, 9, 1))
        dates = np.array([
            september - 1, september, sgt_midnight_ms(date(2021, 10, 1)),
            sgt_midnight_ms(date(2021, 11, 1)), sgt_midnight_ms(date(2021, 12, 1)),
            sgt_midnight_ms(date(2021, 12, 11)) - 1, sgt_midnight_ms(date(2022, 1, 1)),
        ])
        names, _ = assign_splits(dates)
        self.assertEqual(names.tolist(), ["train", "validation", "calibration", "test", "test", "test", "outside_study"])

    def test_window_ending_at_split_is_valid_but_one_ms_past_is_excluded(self):
        edge = sgt_midnight_ms(date(2021, 10, 1))
        start = edge - 120 * MINUTE_MS
        one, two = self.labels([(start, edge + 120 * MINUTE_MS, "downtime")], [
            start, edge - 60 * MINUTE_MS, edge - 60 * MINUTE_MS + 1,
        ])
        self.assertEqual(one["outcome_status"].tolist(), ["labeled", "labeled", "crosses_partition"])
        self.assertEqual(two["outcome_status"].tolist(), ["labeled", "crosses_partition", "crosses_partition"])
        self.assertEqual(one["target"][1], 1)
        self.assertTrue(np.isnan(one["known_future_ms"][2]))
        self.assertTrue(np.isnan(two["operational_downtime_ms"][1]))
        self.assertTrue(np.isnan(two["target"][1]))

    def test_outside_study_origin_keeps_key_without_outcomes(self):
        end = sgt_midnight_ms(date(2022, 1, 1))
        for outcome in self.labels([(end, end + 180 * MINUTE_MS, "production")], [end]):
            self.assertEqual(outcome["split"][0], "outside_study")
            self.assertEqual(outcome["outcome_status"][0], "outside_study")
            self.assertTrue(np.isnan(outcome["known_future_ms"][0]))
            self.assertTrue(np.isnan(outcome["target"][0]))

    def test_requires_the_database_and_feature_files_recorded_by_stage_04(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for path in (DATABASE_PATH, FEATURE_PATH, FEATURE_AUDIT_PATH):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / DATABASE_PATH).write_bytes(b"database")
            (root / FEATURE_PATH).write_bytes(b"features")
            (root / FEATURE_AUDIT_PATH).write_text(json.dumps({
                "integrity": "Pass",
                "source_sha256": file_digest(root / DATABASE_PATH),
                "artifacts": {str(FEATURE_PATH): {"sha256": file_digest(root / FEATURE_PATH)}},
            }))
            self.assertEqual(set(verified_inputs(root)), {DATABASE_PATH, FEATURE_PATH})
            (root / FEATURE_PATH).write_bytes(b"other features")
            with self.assertRaisesRegex(ValueError, "Rebuild Stage 04"):
                verified_inputs(root)


if __name__ == "__main__":
    unittest.main()
