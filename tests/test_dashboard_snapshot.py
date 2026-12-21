"""Dashboard snapshot checks for the issue-time evidence boundary."""

import unittest

from src.dashboard.build_snapshot import verify_snapshot


def example():
    return {
        "clock": {"at_ms": 200},
        "machines": [{
            "forecasts": {"60": {"origin_ms": 200, "probability": 0.5, "threshold": 0.5, "alert": True}},
            "risk_history": [],
            "retrospective": [{"window_end_ms": 200}],
            "anomaly": {"origin_ms": 199},
            "events": [{
                "start_ms": 180, "observed_end_ms": 200, "closed": False,
                "reported_speed": None, "pi": None, "po": None, "output_delta": None,
            }],
        }],
    }


class DashboardSnapshotTests(unittest.TestCase):
    def test_inclusive_origin_cutoff_and_matured_window_are_valid(self):
        verify_snapshot(example())

    def test_future_forecast_is_rejected(self):
        snapshot = example()
        snapshot["machines"][0]["forecasts"]["60"]["origin_ms"] = 201
        with self.assertRaisesRegex(ValueError, "Invalid point-in-time forecast"):
            verify_snapshot(snapshot)

    def test_outcome_requires_window_end_by_snapshot(self):
        snapshot = example()
        snapshot["machines"][0]["retrospective"][0]["window_end_ms"] = 201
        with self.assertRaisesRegex(ValueError, "still open"):
            verify_snapshot(snapshot)

    def test_open_row_must_clip_duration_and_hide_closed_readings(self):
        for column, value, message in (
            ("observed_end_ms", 201, "extends beyond"),
            ("reported_speed", 3000, "closure-time measurement"),
        ):
            with self.subTest(column=column):
                snapshot = example()
                snapshot["machines"][0]["events"][0][column] = value
                with self.assertRaisesRegex(ValueError, message):
                    verify_snapshot(snapshot)

    def test_future_anomaly_is_rejected(self):
        snapshot = example()
        snapshot["machines"][0]["anomaly"]["origin_ms"] = 201
        with self.assertRaisesRegex(ValueError, "anomaly score"):
            verify_snapshot(snapshot)
