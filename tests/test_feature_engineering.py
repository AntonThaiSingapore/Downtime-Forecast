"""Hand calculations for the forecast-time feature boundaries."""

import unittest

import numpy as np

from src.feature_engineering.measurement_features import counter_features, speed_features
from src.feature_engineering.state_features import prediction_origins, state_features
from src.time_windows import MINUTE_MS


def timeline():
    # Two adjacent downtime rows at minutes 10 and 14 have distinct alarm codes.
    return {
        "start_ms": np.array([0, 10, 14, 20, 30, 35, 40, 45, 50, 65, 80]) * MINUTE_MS,
        "end_ms": np.array([10, 14, 20, 30, 35, 40, 45, 50, 65, 80, 90]) * MINUTE_MS,
        "state": np.array(["production", "downtime", "downtime", "performance_loss", "production",
                           "downtime", "production", "downtime", "production", "idle", "idle"]),
        "alarm": np.array(["A_000", "A_001", "A_002", "A_002", "A_000", "A_001", "A_000", "A_001", "A_000", "", ""]),
    }


def counter_readings():
    return {
        "previous_start_ms": np.array([0, 10, 20, 30, 40]) * MINUTE_MS,
        "start_ms": np.array([10, 20, 30, 40, 45]) * MINUTE_MS,
        "available_at_ms": np.array([20, 30, 40, 45, 50]) * MINUTE_MS,
        "input_delta": np.array([12, 24, 36, 110, 1100]),
        "output_delta": np.array([10, 20, 30, 100, 1000]),
    }


def speed_readings():
    return {
        "available_at_ms": np.array([15, 45, 50]) * MINUTE_MS,
        "reported_speed": np.array([1000, 4000, 2000]),
    }


class FeatureEngineeringTests(unittest.TestCase):
    def states_at(self, data, minutes, lookbacks=(15, 60), detail=15):
        times = np.array(minutes) * MINUTE_MS
        positions = np.searchsorted(data["start_ms"], times, side="right") - 1
        return state_features(data, times, positions, lookbacks, detail)

    def test_hybrid_triggers_include_alarm_changes_and_deduplicate(self):
        origins, positions, triggers, candidates = prediction_origins(timeline(), None, None)
        self.assertEqual(candidates, len(origins))
        by_minute = dict(zip(origins // MINUTE_MS, triggers))
        self.assertEqual(by_minute[14], "event")
        self.assertEqual(by_minute[15], "scheduled")
        self.assertEqual(by_minute[45], "both")
        self.assertEqual(by_minute[75], "scheduled")
        self.assertNotIn(80, by_minute)
        self.assertNotIn(90, by_minute)
        self.assertEqual(timeline()["state"][positions[origins == 45 * MINUTE_MS]].item(), "downtime")

    def test_eligibility_uses_current_state_even_near_archive_end(self):
        data = {
            "start_ms": np.array([0, 20, 35]) * MINUTE_MS,
            "end_ms": np.array([10, 30, 46]) * MINUTE_MS,
            "state": np.array(["production", "Unknown", "idle"]),
            "alarm": np.array(["A_000", "", ""]),
        }
        origins, _, _, candidates = prediction_origins(data, None, None)
        self.assertEqual(candidates, 4)
        np.testing.assert_array_equal(origins // MINUTE_MS, [0, 45])

    def test_state_elapsed_continues_across_alarm_only_change(self):
        features = self.states_at(timeline(), [15])
        self.assertEqual(features["current_state"][0], "downtime")
        self.assertEqual(features["current_alarm"][0], "A_002")
        self.assertEqual(features["state_elapsed_seconds"][0], 300)
        self.assertEqual(features["ongoing_downtime_seconds"][0], 300)
        self.assertEqual(features["production_seconds_15m"][0], 600)
        self.assertEqual(features["unscheduled_downtime_seconds_15m"][0], 300)
        self.assertEqual(features["operational_seconds_15m"][0], 300)
        self.assertAlmostEqual(features["unscheduled_downtime_share_15m"][0], 1 / 3)

    def test_window_boundary_short_stops_and_alarm_recurrence(self):
        features = self.states_at(timeline(), [20, 45])
        self.assertEqual(features["short_stop_count_15m"][0], 0)
        self.assertEqual(features["ongoing_performance_loss_seconds"][0], 0)
        self.assertEqual(features["ongoing_downtime_seconds"][1], 0)
        self.assertEqual(features["state_transition_count_15m"][1], 3)
        self.assertEqual(features["downtime_start_count_15m"][1], 2)
        self.assertEqual(features["repeat_downtime_start_count_15m"][1], 1)
        self.assertEqual(features["short_stop_count_15m"][1], 1)
        self.assertEqual(features["recovery_to_production_count_15m"][1], 1)
        self.assertEqual(features["alarm_activation_count_15m"][1], 2)
        self.assertEqual(features["unique_alarm_codes_15m"][1], 1)
        self.assertEqual(features["repeated_alarm_codes_15m"][1], 1)
        self.assertEqual(features["alarm_concentration_15m"][1], 1)

    def test_warmup_and_missing_alarm_distinguish_unknown_from_zero(self):
        features = self.states_at(timeline(), [5, 33, 80])
        self.assertTrue(np.isnan(features["operational_seconds_15m"][0]))
        self.assertTrue(np.isnan(features["seconds_since_disruption"][0]))
        self.assertEqual(features["seconds_since_disruption"][1], 180)
        self.assertEqual(features["operational_seconds_15m"][2], 0)
        self.assertEqual(features["idle_seconds_15m"][2], 900)
        self.assertIsNone(features["current_alarm"][2])
        self.assertTrue(np.isnan(features["alarm_activation_count_15m"][2]))
        self.assertTrue(np.isnan(features["active_alarm_seconds_15m"][2]))

    def test_counter_uses_whole_brackets_closed_by_origin(self):
        result = counter_features(counter_readings(), np.array([15, 45, 50]) * MINUTE_MS, 20)
        np.testing.assert_array_equal(result["valid_counter_pair_count_20m"], [0, 1, 2])
        np.testing.assert_array_equal(result["output_cartons_20m"], [np.nan, 100, 1100])
        np.testing.assert_array_equal(result["counter_measured_seconds_20m"], [0, 600, 900])
        self.assertAlmostEqual(result["output_cartons_per_hour_20m"][2], 4400)
        self.assertTrue(np.isnan(result["output_rate_std_20m"][1]))
        expected_variance = (10 * 600 ** 2 + 5 * 12000 ** 2) / 15 - 4400 ** 2
        self.assertAlmostEqual(result["output_rate_std_20m"][2], np.sqrt(expected_variance))

    def test_speed_availability_range_and_time_based_smoothing(self):
        result = speed_features(speed_readings(), np.array([14, 45, 50]) * MINUTE_MS, 60)
        np.testing.assert_array_equal(result["latest_reported_speed"], [np.nan, 4000, 2000])
        np.testing.assert_array_equal(result["reported_speed_min_60m"], [np.nan, 1000, 1000])
        np.testing.assert_array_equal(result["reported_speed_max_60m"], [np.nan, 4000, 4000])
        self.assertEqual(result["reported_speed_change_per_minute"][1], 100)
        self.assertAlmostEqual(result["reported_speed_ewma"][1], 2500)
        self.assertAlmostEqual(result["reported_speed_std_60m"][1], np.sqrt(4_500_000))

    def test_future_edits_do_not_change_point_in_time_features(self):
        original = timeline()
        revised = {field: values[:9].copy() for field, values in original.items()}
        revised["end_ms"][7] = 70 * MINUTE_MS
        revised["start_ms"][8] = 70 * MINUTE_MS
        revised["end_ms"][8] = 90 * MINUTE_MS
        revised["state"][8] = "idle"
        counter_original, counter_revised = counter_readings(), counter_readings()
        counter_revised["output_delta"][-1] = 900_000
        speed_original, speed_revised = speed_readings(), speed_readings()
        speed_revised["reported_speed"][-1] = 20_000
        origin = np.array([45 * MINUTE_MS])
        features = {
            **self.states_at(original, [45]),
            **counter_features(counter_original, origin, 15),
            **speed_features(speed_original, origin, 15),
        }
        after_edit = {
            **self.states_at(revised, [45]),
            **counter_features(counter_revised, origin, 15),
            **speed_features(speed_revised, origin, 15),
        }
        self.assertEqual(features.keys(), after_edit.keys())
        for name, values in features.items():
            np.testing.assert_array_equal(values, after_edit[name], err_msg=name)


if __name__ == "__main__":
    unittest.main()
