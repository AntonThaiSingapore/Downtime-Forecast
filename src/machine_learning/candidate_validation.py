"""Select September finalists and check them on earlier expanding folds."""

import csv
from datetime import date

from src.check_workspace import MACHINES
from src.machine_learning.candidate_models import MODEL_SETTINGS, fit_pipeline, score_classifier
from src.machine_learning.training_data import FEATURES
from src.machine_learning.validation_metrics import probability_metrics
from src.time_windows import sgt_midnight_ms


FOLD_DATES = (date(2021, 6, 1), date(2021, 7, 1), date(2021, 8, 1), date(2021, 9, 1))


def september_finalists(metrics_path, horizon):
    """Keep the best pooled and separate candidates by September average precision."""
    with metrics_path.open(newline="", encoding="utf-8") as handle:
        candidates = [
            {"algorithm": row["algorithm"], "scope": row["scope"],
             "september_average_precision": float(row["average_precision"]),
             "september_brier": float(row["brier_score"])}
            for row in csv.DictReader(handle)
            if int(row["horizon_minutes"]) == horizon and row["cohort_type"] == "fleet"
            and row["algorithm"] in MODEL_SETTINGS
        ]
    ranked = sorted(candidates, key=lambda row: (
        -row["september_average_precision"], row["september_brier"], row["algorithm"], row["scope"],
    ))
    if not any(row["scope"] == "per_machine" for row in ranked) or not any(
            row["scope"] != "per_machine" for row in ranked):
        raise ValueError(f"Both pooled and separate September candidates are required at {horizon} minutes")
    winner = ranked[0]
    alternative = next(row for row in ranked if (row["scope"] == "per_machine") != (winner["scope"] == "per_machine"))
    return winner, alternative


def fold_rows(training, start, end):
    """Purge outcome windows crossing either boundary of one validation month."""
    lower, upper = sgt_midnight_ms(start), sgt_midnight_ms(end)
    train = training.loc[training["window_end_ms"] <= lower]
    validation = training.loc[(training["origin_ms"] >= lower) & (training["window_end_ms"] <= upper)]
    return train, validation


def expanding_folds(training, candidates, horizon, threads):
    """Refit the finalist recipes on earlier data as a stability check."""
    results = []
    for start, end in zip(FOLD_DATES, FOLD_DATES[1:]):
        train, validation = fold_rows(training, start, end)
        for candidate in candidates:
            algorithm, scope = candidate["algorithm"], candidate["scope"]
            print(f"{horizon} min | {start:%B} fold | {algorithm} | {scope}", flush=True)
            if scope == "per_machine":
                models = {scope: {
                    machine: fit_pipeline(train.loc[train["equipment_id"] == machine], algorithm, False, threads)[0]
                    for machine in MACHINES
                }}
            else:
                pipeline, _ = fit_pipeline(train, algorithm, scope == "pooled_with_machine", threads)
                models = {scope: pipeline}
            bundle = {"features": list(FEATURES), "models": {algorithm: models}}
            scores = score_classifier(bundle, validation, algorithm, scope)
            results.append({
                "horizon_minutes": horizon, "fold_start_sgt": start.isoformat(), "fold_end_sgt_exclusive": end.isoformat(),
                "algorithm": algorithm, "scope": scope, "train_origins": len(train),
                **probability_metrics(validation["target"].to_numpy(dtype=int), scores),
            })
    return results
