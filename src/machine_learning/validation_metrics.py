"""Measure preliminary ranking and probability scores on September labels."""

import numpy as np
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score


def probability_metrics(target, probabilities):
    """Measure ranking quality and probability error on the same labeled rows."""
    if not np.isfinite(probabilities).all() or not ((probabilities >= 0) & (probabilities <= 1)).all():
        raise ValueError("Every validation score must be a finite probability from 0 to 1")
    positives = int(target.sum())
    both_classes = 0 < positives < len(target)
    return {
        "origins": len(target),
        "positives": positives,
        "positive_rate": positives / len(target),
        "average_precision": float(average_precision_score(target, probabilities)) if positives else None,
        "roc_auc": float(roc_auc_score(target, probabilities)) if both_classes else None,
        "brier_score": float(np.mean((probabilities - target) ** 2)),
        "log_loss": float(log_loss(target, probabilities, labels=[0, 1])),
    }


def validation_cohorts(frame):
    """Keep machine, trigger and issue state available for separate comparisons."""
    yield "fleet", "all", np.ones(len(frame), dtype=bool)
    for machine in sorted(frame["equipment_id"].unique()):
        yield "machine", machine, (frame["equipment_id"] == machine).to_numpy()
    for trigger in ("scheduled", "event"):
        yield "trigger", trigger, frame["trigger_type"].isin([trigger, "both"]).to_numpy()
    for state in sorted(frame["current_state"].unique()):
        yield "issue_state", state, (frame["current_state"] == state).to_numpy()
    disrupted = frame["current_state"].isin(["downtime", "performance_loss"]).to_numpy()
    yield "issue_group", "already_disrupted", disrupted
    yield "issue_group", "other_state", ~disrupted


def compare_candidate(validation, probabilities, horizon, algorithm, scope):
    """Return results for each represented cohort with the same candidate scores."""
    target = validation["target"].to_numpy()
    return [
        {
            "horizon_minutes": horizon, "algorithm": algorithm, "scope": scope,
            "cohort_type": kind, "cohort": name,
            **probability_metrics(target[mask], probabilities[mask]),
        }
        for kind, name, mask in validation_cohorts(validation) if mask.any()
    ]
