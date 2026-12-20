"""Fit per-machine Isolation Forests on historical features without outcome labels."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline

from src.check_workspace import MACHINES
from src.machine_learning.candidate_models import SEED, make_preprocessor
from src.machine_learning.training_data import FEATURES


ANOMALY_SETTINGS = {"n_estimators": 100, "max_samples": 256, "contamination": "auto", "random_state": SEED}
ANOMALY_METADATA = ["equipment_id", "origin_ms", "origin_sgt", "trigger_type", "current_state"]
SCHEDULED_TRIGGERS = ("scheduled", "both")


def anomaly_score(model, frame):
    """Use the positive Isolation Forest score so larger means more unusual."""
    result = -model.score_samples(frame[list(FEATURES)])
    if not np.isfinite(result).all() or not ((result >= 0) & (result <= 1)).all():
        raise ValueError("Each Isolation Forest score must lie between zero and one")
    return result


def fit_anomaly_models(training, reference, quantile, threads):
    """Fit on scheduled training origins, then set cutoffs on a later scheduled block."""
    models, records = {}, {}
    for machine in MACHINES:
        train = training.loc[training["equipment_id"] == machine]
        later = reference.loc[reference["equipment_id"] == machine]
        if len(train) < ANOMALY_SETTINGS["max_samples"] or not len(later):
            raise ValueError(f"{machine} needs training and reference history for Isolation Forest")
        estimator = Pipeline([
            ("preprocess", make_preprocessor(include_machine=False)),
            ("forest", IsolationForest(**ANOMALY_SETTINGS, n_jobs=threads)),
        ])
        estimator.fit(train[list(FEATURES)])
        cutoff = float(np.quantile(anomaly_score(estimator, later), quantile, method="higher"))
        models[machine] = {"estimator": estimator, "cutoff": cutoff}
        records[machine] = {"training_origins": len(train), "reference_origins": len(later), "cutoff": cutoff}
    bundle = {"features": list(FEATURES), "quantile": quantile, "settings": ANOMALY_SETTINGS, "models": models}
    return bundle, records


def score_anomalies(bundle, frame):
    """Score each origin against its machine's fixed historical reference."""
    results = []
    for machine, rows in frame.groupby("equipment_id", sort=True):
        config = bundle["models"][machine]
        scores = anomaly_score(config["estimator"], rows)
        cutoff = config["cutoff"]
        results.append(rows[ANOMALY_METADATA].assign(
            anomaly_score=scores, anomaly_cutoff=cutoff, is_anomaly=scores > cutoff,
        ))
    return pd.concat(results, ignore_index=True)


def anomaly_summary(frame, period):
    """Show flag rates by machine and forecast trigger without future labels."""
    rows = []
    for machine, group in (("fleet", frame), *frame.groupby("equipment_id", sort=True)):
        cohorts = (("all", group), ("scheduled", group.loc[group["trigger_type"].isin(SCHEDULED_TRIGGERS)]),
                   ("event", group.loc[group["trigger_type"].isin(("event", "both"))]))
        for trigger, subset in cohorts:
            if len(subset):
                flagged = int(subset["is_anomaly"].sum())
                rows.append({
                    "period": period, "equipment_id": machine, "trigger": trigger, "origins": len(subset),
                    "flagged_origins": flagged, "flag_rate": flagged / len(subset),
                    "median_score": float(subset["anomaly_score"].median()),
                })
    return rows
