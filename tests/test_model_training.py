"""Checks for development-only inputs, fitted preprocessing and score calculations."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb
import numpy as np
import pandas as pd

from src.check_workspace import MACHINES
from src.feature_engineering.build_features import FEATURE_PATH
from src.feature_engineering.build_targets import TARGET_PATH
from src.machine_learning.candidate_models import fit_baselines, make_pipeline, score_bundle
from src.machine_learning.training_data import FEATURES, NUMERIC_FEATURES, load_development
from src.machine_learning.validation_metrics import probability_metrics, validation_cohorts
from src.time_windows import MINUTE_MS, sgt_midnight_ms


class FixedPipeline:
    def __init__(self, probability):
        self.probability = probability

    def predict_proba(self, frame):
        risk = np.full(len(frame), self.probability)
        return np.column_stack((1 - risk, risk))


class ModelTrainingTests(unittest.TestCase):
    def test_persistence_learns_rates_at_inclusive_duration_threshold(self):
        train = pd.DataFrame({"past_disruption_seconds": [0, 599.999, 600, 900],
                              "target": [0, 1, 1, 1]})
        baselines = fit_baselines(train)
        self.assertEqual(baselines["prevalence"], 0.75)
        frame = pd.DataFrame({"past_disruption_seconds": [599.999, 600, np.nan]})
        scores = list(score_bundle({"baselines": baselines, "models": {}}, frame))
        np.testing.assert_array_equal(scores[0][2], [0.75, 0.75, 0.75])
        np.testing.assert_array_equal(scores[1][2], [0.50, 1.0, 0.75])

    def test_per_machine_scores_keep_the_input_row_order(self):
        frame = pd.DataFrame({"equipment_id": ["s_2", "s_1", "s_2"],
                              "current_state": ["idle", "production", "idle"],
                              "past_disruption_seconds": [0, 0, 0]}, index=[6, 12, 9])
        bundle = {
            "baselines": {"prevalence": 0.4, "persistence": {}},
            "features": ["current_state"],
            "models": {"example": {
                "pooled": FixedPipeline(0.30), "pooled_with_machine": FixedPipeline(0.40),
                "per_machine": {"s_1": FixedPipeline(0.2), "s_2": FixedPipeline(0.8)},
            }},
        }
        scores = list(score_bundle(bundle, frame))
        self.assertEqual(scores[-1][:2], ("example", "per_machine"))
        np.testing.assert_array_equal(scores[-1][2], [0.8, 0.2, 0.8])

    def test_preprocessing_uses_training_median_and_handles_unseen_category(self):
        train = pd.DataFrame({name: [1.0, np.nan, 5.0, 3.0] for name in NUMERIC_FEATURES})
        train["current_state"] = ["production", "idle", "production", "idle"]
        train["equipment_id"] = ["s_1", "s_2", "s_1", "s_2"]
        model = make_pipeline("logistic_regression", include_machine=False, threads=1)
        model.fit(train[list(FEATURES)], [0, 1, 1, 0])
        transform = model.named_steps["preprocess"]
        imputer = transform.named_transformers_["numeric"].named_steps["impute"]
        self.assertEqual(float(imputer.statistics_[0]), 3.0)
        self.assertNotIn("equipment_id", model.feature_names_in_)
        validation = train.loc[[0], list(FEATURES)].copy()
        validation["current_state"] = "performance_loss"
        validation["state_elapsed_seconds"] = 3000
        self.assertTrue(np.isfinite(model.predict_proba(validation)).all())
        self.assertEqual(float(imputer.statistics_[0]), 3.0)

    def test_development_join_projects_historical_columns_and_purges_other_splits(self):
        with TemporaryDirectory() as directory, duckdb.connect() as db:
            root = Path(directory)
            stages = [("train", date(2021, 8, 15)), ("validation", date(2021, 9, 15)),
                      ("calibration", date(2021, 10, 15)), ("test", date(2021, 12, 1))]
            rows = [(
                machine, sgt_midnight_ms(day), pd.Timestamp(day), "scheduled", "production",
                split, sgt_midnight_ms(day) + 60 * MINUTE_MS, index % 2,
            ) for split, day in stages for index, machine in enumerate(MACHINES)]
            table = pd.DataFrame(rows, columns=[
                "equipment_id", "origin_ms", "origin_sgt", "trigger_type", "current_state",
                "split", "window_end_ms", "target",
            ])
            origins = table.iloc[:, :5].assign(
                **dict.fromkeys(NUMERIC_FEATURES, 100.0), operational_seconds_60m=0.0,
                future_decoy=9999,
            )
            targets = table[["equipment_id", "origin_ms", "split", "window_end_ms", "target"]].assign(
                horizon_minutes=60, outcome_status="labeled", operational_downtime_ms=600000,
            )
            for alias, frame, path in (("features", origins, FEATURE_PATH), ("targets", targets, TARGET_PATH)):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                db.register(alias, frame)
                db.table(alias).write_parquet(str(root / path))
            audit = {"counts_by_split_and_horizon": [
                {"horizon_minutes": 60, "split": split, "labeled": 5, "positive": 2}
                for split in ("train", "validation")
            ]}
            train, validation = load_development(db, root, 60, audit)
            self.assertEqual(train["split"].unique().tolist(), ["train"])
            self.assertEqual(validation["split"].unique().tolist(), ["validation"])
            self.assertEqual((len(train), len(validation)), (5, 5))
            self.assertNotIn("future_decoy", train)
            self.assertNotIn("operational_downtime_ms", train)

    def test_metrics_match_hand_calculations(self):
        result = probability_metrics(np.array([0, 1, 1, 0]), np.array([0.1, 0.4, 0.9, 0.6]))
        self.assertAlmostEqual(result["average_precision"], 5 / 6)
        self.assertAlmostEqual(result["roc_auc"], 0.75)
        self.assertAlmostEqual(result["brier_score"], 0.185)
        self.assertIsNone(probability_metrics(np.array([0, 0]), np.array([0.1, 0.8]))["roc_auc"])

    def test_combined_trigger_occurs_in_both_trigger_cohorts(self):
        frame = pd.DataFrame({"equipment_id": ["s_1"] * 3,
                              "current_state": ["idle", "downtime", "performance_loss"],
                              "trigger_type": ["scheduled", "event", "both"]})
        cohorts = {(kind, name): mask.tolist() for kind, name, mask in validation_cohorts(frame)}
        self.assertEqual(cohorts["trigger", "scheduled"], [True, False, True])
        self.assertEqual(cohorts["trigger", "event"], [False, True, True])
        self.assertEqual(cohorts["issue_group", "already_disrupted"], [False, True, True])


if __name__ == "__main__":
    unittest.main()
