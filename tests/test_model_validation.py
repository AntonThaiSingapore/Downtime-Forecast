"""Stage 07 checks for the chronological gates, probability math and alert episodes."""

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb
import numpy as np
import pandas as pd

from src.check_workspace import PROJECT_ROOT, write_report
from src.data_engineering.build_database import file_digest
from src.machine_learning.alert_evaluation import alert_metrics, alert_runs, episode_warnings, workload_results
from src.machine_learning.alert_policy import POLICY_START, apply_cutoffs, best_cutoff, calibrate, fit_sigmoid, october_blocks
from src.machine_learning.candidate_validation import fold_rows
from src.machine_learning.validate_models import OCTOBER_PATH, POLICY_PATH, load_frozen, read_episodes
from src.time_windows import MINUTE_MS, sgt_midnight_ms


class ModelValidationTests(unittest.TestCase):
    def test_october_calibration_outcomes_fit_before_policy_period(self):
        boundary = sgt_midnight_ms(POLICY_START)
        issue = [boundary - 60 * MINUTE_MS, boundary - 60 * MINUTE_MS + 1, boundary, boundary + 1]
        frame = pd.DataFrame({"origin_ms": issue, "window_end_ms": np.array(issue) + 60 * MINUTE_MS,
                              "target": [0, 1, 1, None]})
        fit, policy, crossing = october_blocks(frame)
        self.assertEqual(fit.index.tolist(), [0])
        self.assertEqual(policy.index.tolist(), [2, 3])
        self.assertEqual(crossing, 1)

    def test_expanding_folds_exclude_labels_crossing_either_boundary(self):
        start, end = date(2021, 7, 1), date(2021, 8, 1)
        left, right = sgt_midnight_ms(start), sgt_midnight_ms(end)
        issue = [left - MINUTE_MS, left - MINUTE_MS + 1, left, right - MINUTE_MS, right - MINUTE_MS + 1]
        frame = pd.DataFrame({"origin_ms": issue, "window_end_ms": np.array(issue) + MINUTE_MS})
        train, validation = fold_rows(frame, start, end)
        self.assertEqual(train.index.tolist(), [0])
        self.assertEqual(validation.index.tolist(), [2, 3])

    def test_sigmoid_handles_endpoint_probabilities_and_is_monotone(self):
        raw = np.array([0, 0.05, 0.3, 0.5, 0.7, 0.95, 1.0])
        fitted = fit_sigmoid(raw, np.array([0, 0, 1, 0, 1, 1, 1]))
        calibrated = calibrate(raw, fitted)
        self.assertTrue(np.isfinite(calibrated).all())
        self.assertTrue((np.diff(calibrated) > 0).all())
        self.assertTrue(((calibrated > 0) & (calibrated < 1)).all())

    def test_cutoff_counts_tied_scores_together_and_favors_fewer_alerts(self):
        self.assertEqual(best_cutoff(np.array([0.9, 0.8, 0.8, 0.2]), np.array([1, 0, 1, 0])), 0.8)
        self.assertEqual(best_cutoff(np.array([0.9, 0.8, 0.5, 0.4]), np.array([1, 0, 0, 1])), 0.9)
        frame = pd.DataFrame({"equipment_id": ["s_1", "s_2"], "probability": [0.8, 0.8], "target": [None, 0]})
        actual = apply_cutoffs(frame, {"s_1": 0.8, "s_2": 0.85})
        self.assertEqual(actual["alert"].tolist(), [True, False])

    def test_unknown_outcome_is_counted_as_issued_and_skipped_in_accuracy(self):
        frame = pd.DataFrame({
            "target": [1, 0, 1, 0, None], "alert": [True, True, False, False, True],
            "probability": [0.8, 0.7, 0.4, 0.1, 0.9], "raw_probability": [0.8, 0.7, 0.4, 0.1, 0.9],
        })
        result = alert_metrics(frame)
        self.assertEqual(result["prediction_coverage"], 1)
        self.assertEqual(result["outcome_coverage"], 0.8)
        self.assertEqual(result["unknown_outcome_alerts"], 1)
        self.assertEqual(result["false_positive"], 1)
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["f1"], 0.5)
        self.assertAlmostEqual(result["brier_score"], 0.225)

    def test_alert_runs_break_at_clear_forecasts_and_gaps(self):
        rows = pd.DataFrame({
            "origin_ms": np.array([0, 5, 20, 25, 45, 50]) * MINUTE_MS,
            "alert": [True, True, False, True, True, True], "target": [0, 0, None, 1, None, 0],
        })
        self.assertEqual(alert_runs(rows), {
            "alert_rows": 5, "alert_runs": 3, "repeat_alert_rows": 2,
            "positive_runs": 1, "false_alert_runs": 1, "unknown_runs": 1,
        })

    def test_advance_warning_uses_first_eligible_alert_before_new_disruption(self):
        frame = pd.DataFrame({
            "equipment_id": ["s_1"] * 5,
            "origin_ms": np.array([41, 50, 54, 55, 90]) * MINUTE_MS,
            "current_state": ["production", "downtime", "idle", "production", "production"],
            "target": [0, 1, 1, 1, None], "alert": [True, True, False, True, True],
        })
        episodes = pd.DataFrame({"equipment_id": ["s_1", "s_1"],
                                 "episode_start_ms": np.array([100, 200]) * MINUTE_MS})
        self.assertEqual(episode_warnings(frame, episodes, 60), [
            ("s_1", True, 45 * 60.0), ("s_1", False, None),
        ])
        recorded = json.loads(json.dumps(workload_results(frame, episodes, {"horizon_minutes": 60})))
        self.assertEqual(recorded[0]["episodes_with_forecast_opportunity"], 1)
        self.assertEqual(recorded[0]["median_lead_seconds"], 45 * 60)

    def test_episode_query_merges_adjacent_disruption_states(self):
        day = date(2021, 11, 5)
        origin = sgt_midnight_ms(day)
        with duckdb.connect() as connection:
            connection.execute("CREATE TEMP TABLE machine_states (equipment_id VARCHAR, start_ms BIGINT, end_ms BIGINT, state VARCHAR)")
            connection.executemany("INSERT INTO machine_states VALUES ('s_1', ?, ?, ?)", [
                (origin + start * MINUTE_MS, origin + end * MINUTE_MS, state)
                for start, end, state in ((0, 10, "production"), (10, 15, "downtime"), (15, 20, "performance_loss"),
                                          (20, 30, "idle"), (30, 35, "downtime"))
            ])
            result = read_episodes(connection, PROJECT_ROOT, day, date(2021, 11, 6))
        self.assertEqual(result["episode_start_ms"].tolist(), [origin + 10 * MINUTE_MS])
        self.assertEqual(result["episode_end_ms"].tolist(), [origin + 20 * MINUTE_MS])

    def test_frozen_evidence_must_match_prior_to_evaluation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for file in (OCTOBER_PATH, POLICY_PATH):
                (root / file).parent.mkdir(parents=True, exist_ok=True)
            (root / OCTOBER_PATH).write_text("original comparison\n")
            fingerprints = {"feature.parquet": "approved"}
            write_report({
                "integrity": "Pass", "input_sha256": fingerprints,
                "artifacts": {str(OCTOBER_PATH): {"sha256": file_digest(root / OCTOBER_PATH)}},
            }, root / POLICY_PATH)
            self.assertEqual(load_frozen(root, fingerprints)["integrity"], "Pass")
            (root / OCTOBER_PATH).write_text("changed comparison\n")
            with self.assertRaisesRegex(ValueError, "differs from the audited input"):
                load_frozen(root, fingerprints)


if __name__ == "__main__":
    unittest.main()
