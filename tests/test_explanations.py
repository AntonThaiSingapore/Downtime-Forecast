"""Verify Stage 08's attribution, perturbation and chronological scoring rules."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

import duckdb
import numpy as np
import pandas as pd

from src.anomaly_detection.isolation_forest import score_anomalies
from src.explainability.attributions import choose_reference, permutation_shap, transformed_groups
from src.explainability.build_explanations import explain_pipeline, read_anomaly_rows, read_replay
from src.explainability.importance import permutation_importance, shuffled_orders
from src.feature_engineering.build_features import FEATURE_PATH
from src.machine_learning.alert_policy import calibrate
from src.machine_learning.training_data import FEATURES
from src.machine_learning.validate_models import TEST_PREDICTIONS


def historical_row(origin, trigger):
    sgt = pd.Timestamp(origin)
    return {
        **dict.fromkeys(FEATURES, 0.0), "current_state": "production",
        "equipment_id": "s_1", "origin_ms": sgt.tz_localize("Asia/Singapore").value // 1_000_000,
        "origin_sgt": sgt, "trigger_type": trigger, "future_decoy": 999.0,
    }


def write_fixture(connection, frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    connection.register("fixture_rows", frame)
    try:
        connection.table("fixture_rows").write_parquet(str(path))
    finally:
        connection.unregister("fixture_rows")


class ExplanationTests(unittest.TestCase):
    def test_reference_uses_midpoints_of_sorted_history(self):
        training = pd.DataFrame({"origin_ms": [40, 10, 60, 20, 50, 30], "equipment_id": ["s_1"] * 6})
        reference = choose_reference(training, 3)
        self.assertEqual(reference["origin_ms"].tolist(), [20, 40, 60])

    def test_encoded_state_and_missing_indicator_stay_in_their_original_feature_groups(self):
        preprocessor = SimpleNamespace(get_feature_names_out=lambda: [
            "numeric__speed", "numeric__missingindicator_speed",
            "category__current_state_idle", "category__current_state_downtime",
        ])
        self.assertEqual(transformed_groups(preprocessor, ["current_state", "speed"]), [[2, 3], [0, 1]])
        with self.assertRaisesRegex(ValueError, "exactly one"):
            transformed_groups(preprocessor, ["speed"])

    def test_two_feature_permutation_shap_matches_exact_interaction(self):
        def predict(values):
            first, second = values.T
            return 0.1 + 0.05 * first + 0.1 * second + 0.05 * first * second

        background = np.array([[0.0, 0.0], [2.0, 1.0]])
        origins = np.array([[1.0, 3.0], [0.0, 0.0]])
        base, reference, scores, contributions = permutation_shap(
            origins, background, [[0], [1]], predict, pairs=1, seed=42, batch_size=1,
        )
        np.testing.assert_allclose(reference, [0.1, 0.4])
        self.assertAlmostEqual(base, 0.25)
        np.testing.assert_allclose(contributions[0], [-0.0125, 0.3625])
        np.testing.assert_allclose(base + contributions.sum(axis=1), scores)

    def test_replay_explanation_calibrates_native_float32_scores_like_stage_07(self):
        sigmoid = {"intercept": -0.1, "slope": 1.1, "epsilon": 1e-6}
        predictor = MagicMock()
        predictor.feature_names_in_ = ["current_state"]
        preprocess = SimpleNamespace(
            get_feature_names_out=lambda: ["category__current_state_production"],
            transform=lambda frame: (frame["current_state"].to_numpy() == "production")[:, None],
        )

        def predict_proba(values):
            raw = (0.3 + 0.5 * values[:, 0]).astype(np.float32)
            return np.column_stack([1 - raw, raw])

        predictor.__getitem__.side_effect = {
            "preprocess": preprocess, "classifier": SimpleNamespace(predict_proba=predict_proba),
        }.__getitem__
        train = pd.DataFrame([historical_row("2021-07-01 11:15", "scheduled")]).assign(current_state="idle")
        expected = calibrate(np.array([np.float32(0.8)], dtype=float), sigmoid)
        replay = pd.DataFrame([historical_row("2021-12-01 11:15", "scheduled")]).assign(probability=expected)
        result, _, error = explain_pipeline(predictor, replay, train, sigmoid, reference_size=1, path_pairs=1)
        self.assertEqual(error, 0)
        np.testing.assert_allclose(result["reference_probability"] + result["shap_current_state"], expected)

    def test_within_machine_permutations_keep_machine_membership(self):
        machines = np.array(["s_1"] * 8 + ["s_2"] * 8)
        for fleet, within_machine in shuffled_orders(machines, repeats=5, seed=42):
            np.testing.assert_array_equal(machines[within_machine], machines)
            np.testing.assert_array_equal(np.sort(fleet), np.arange(len(machines)))
            self.assertTrue((machines[fleet] != machines).any())

    def test_permutation_importance_measures_only_the_shuffled_signal(self):
        labels = np.tile([0, 1], 20)
        frame = pd.DataFrame({"target": labels, "equipment_id": ["s_1"] * 20 + ["s_2"] * 20,
                              "signal": 0.2 + 0.6 * labels, "unused": np.arange(40)})
        rows = permutation_importance(frame, lambda rows: rows["signal"].to_numpy(), ["signal", "unused"],
                                      horizon=60, repeats=5, seed=42)
        self.assertEqual([row["feature"] for row in rows], ["signal", "unused"])
        self.assertGreater(rows[0]["mean_ap_drop"], 0.2)
        self.assertEqual(rows[1]["mean_ap_drop"], 0)
        np.testing.assert_array_equal(frame["signal"].to_numpy(), 0.2 + 0.6 * labels)

    def test_replay_join_uses_verified_keys_without_retrospective_outcomes(self):
        replay = historical_row("2021-12-01 10:15", "scheduled")
        outside = historical_row("2021-11-01 10:15", "scheduled")
        features = pd.DataFrame([replay, outside])
        forecasts = features[["equipment_id", "origin_ms"]].assign(
            horizon_minutes=60, algorithm="random_forest", scope="pooled_with_machine",
            raw_probability=0.55, probability=0.50, threshold=0.40, alert=True,
            is_replay=[True, False], target=1, outcome_status="labeled",
        )
        with TemporaryDirectory() as directory, duckdb.connect() as connection:
            root = Path(directory)
            write_fixture(connection, features, root / FEATURE_PATH)
            write_fixture(connection, forecasts, root / TEST_PREDICTIONS)
            actual = read_replay(connection, root, 60, expected=1)
        self.assertEqual(actual["origin_ms"].tolist(), [replay["origin_ms"]])
        self.assertTrue({"target", "outcome_status", "future_decoy"}.isdisjoint(actual.columns))

    def test_anomaly_training_rows_are_scheduled_and_end_at_the_boundary(self):
        histories = pd.DataFrame([
            historical_row("2021-08-31 23:30", "scheduled"), historical_row("2021-08-31 23:40", "event"),
            historical_row("2021-08-31 23:45", "both"), historical_row("2021-09-01 00:00", "scheduled"),
        ])
        with TemporaryDirectory() as directory, duckdb.connect() as connection:
            root = Path(directory)
            write_fixture(connection, histories, root / FEATURE_PATH)
            rows = read_anomaly_rows(connection, root, None, date(2021, 9, 1), scheduled=True)
        self.assertEqual(rows["trigger_type"].tolist(), ["scheduled", "both"])
        self.assertNotIn("future_decoy", rows.columns)

    def test_anomaly_uses_its_own_strict_cutoff_without_labels(self):
        frame = pd.DataFrame([historical_row(f"2021-12-01 {hour}:15", "scheduled") for hour in (10, 11, 12)])
        frame["state_elapsed_seconds"] = [0.4, 0.5, 0.6]
        estimator = SimpleNamespace(score_samples=lambda rows: -rows["state_elapsed_seconds"].to_numpy())
        bundle = {"models": {"s_1": {"estimator": estimator, "cutoff": 0.5}}}
        result = score_anomalies(bundle, frame)
        np.testing.assert_allclose(result["anomaly_score"], [0.4, 0.5, 0.6])
        self.assertEqual(result["is_anomaly"].tolist(), [False, False, True])
        self.assertNotIn("probability", result.columns)


if __name__ == "__main__":
    unittest.main()
