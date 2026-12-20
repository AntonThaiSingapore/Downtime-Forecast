"""Fit probability calibration and compare alert cutoffs on October data."""

from datetime import date

import numpy as np
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

from src.time_windows import sgt_midnight_ms


POLICY_START = date(2021, 10, 16)
PROBABILITY_EPSILON = 1e-6


def october_blocks(frame):
    """Keep calibration outcome windows wholly before the policy block."""
    boundary = sgt_midnight_ms(POLICY_START)
    early = frame["origin_ms"] < boundary
    before_policy = frame["window_end_ms"] <= boundary
    labeled = frame["target"].notna()
    calibration = frame.loc[early & before_policy & labeled]
    policy = frame.loc[~early]
    crossing = int((early & labeled & ~before_policy).sum())
    return calibration, policy, crossing


def fit_sigmoid(probability, target):
    """Learn an intercept and slope on the candidate's raw log-odds."""
    if set(np.unique(target)) != {0, 1}:
        raise ValueError("Calibration requires examples of both labeled outcomes")
    logits = logit(np.clip(probability, PROBABILITY_EPSILON, 1 - PROBABILITY_EPSILON))
    model = LogisticRegression(C=1e6, max_iter=200, tol=1e-8).fit(logits[:, None], target)
    return {"intercept": float(model.intercept_[0]), "slope": float(model.coef_[0, 0]),
            "epsilon": PROBABILITY_EPSILON}


def calibrate(probability, coefficients):
    """Apply the saved sigmoid mapping to new raw model scores."""
    epsilon = coefficients["epsilon"]
    logits = logit(np.clip(probability, epsilon, 1 - epsilon))
    return expit(coefficients["intercept"] + coefficients["slope"] * logits)


def best_cutoff(probability, target):
    """Maximize F1 on labeled validation rows, favoring fewer alerts on ties."""
    if set(np.unique(target)) != {0, 1}:
        raise ValueError("A cutoff comparison requires both labeled outcomes")
    order = np.argsort(-probability, kind="stable")
    ranked_scores = probability[order]
    # Tied scores enter the alert set together because the rule is score >= cutoff.
    endpoints = np.flatnonzero(np.r_[ranked_scores[:-1] != ranked_scores[1:], True])
    true_positive = np.cumsum(target[order])[endpoints]
    f1 = 2 * true_positive / (endpoints + 1 + target.sum())
    return float(ranked_scores[endpoints[np.argmax(f1)]])


def policy_cutoffs(frame):
    """Fit a fleet cutoff and one cutoff per machine on the same policy block."""
    labeled = frame.loc[frame["target"].notna()]
    shared = best_cutoff(labeled["probability"].to_numpy(), labeled["target"].to_numpy(dtype=int))
    specific = {
        machine: best_cutoff(rows["probability"].to_numpy(), rows["target"].to_numpy(dtype=int))
        for machine, rows in labeled.groupby("equipment_id", sort=True)
    }
    return {"shared": {"fleet": shared}, "machine_specific": specific}


def apply_cutoffs(frame, cutoffs):
    """Attach the applicable threshold and alert without consulting the outcome."""
    if "fleet" in cutoffs:
        threshold = np.full(len(frame), cutoffs["fleet"])
    else:
        threshold = frame["equipment_id"].map(cutoffs).to_numpy(dtype=float)
        if not np.isfinite(threshold).all():
            raise ValueError("The frozen policy needs a cutoff for every machine")
    return frame.assign(threshold=threshold, alert=frame["probability"].to_numpy() >= threshold)
