"""Freeze a policy on development data, then evaluate it on the independent test."""

import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

import duckdb
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs
from src.feature_engineering.build_features import REPLAY_END, REPLAY_START
from src.feature_engineering.target_windows import HORIZONS, SPLIT_ENDS, TARGET_THRESHOLD_MS
from src.machine_learning.alert_evaluation import (
    alert_metrics, calibration_bins, cohort_results, save_reliability_figure, workload_results,
)
from src.machine_learning.alert_policy import POLICY_START, apply_cutoffs, calibrate, fit_sigmoid, october_blocks, policy_cutoffs
from src.machine_learning.candidate_models import score_classifier
from src.machine_learning.candidate_validation import expanding_folds, september_finalists
from src.machine_learning.train_models import AUDIT_PATH as TRAINING_AUDIT_PATH, METRICS_PATH as SEPTEMBER_METRICS, MODEL_DIR
from src.machine_learning.training_data import check_inputs, load_development, read_model_rows
from src.time_windows import sgt_midnight_ms


POLICY_PATH = Path("models/stage_07/stage_07_frozen_policy.json")
FOLDS_PATH = Path("outputs/evaluation/stage_07_expanding_folds.csv")
OCTOBER_PATH = Path("outputs/evaluation/stage_07_policy_comparison.csv")
TEST_PREDICTIONS = Path("outputs/predictions/stage_07_test_predictions.parquet")
TEST_METRICS = Path("outputs/evaluation/stage_07_test_metrics.csv")
TEST_WORKLOAD = Path("outputs/evaluation/stage_07_test_workload.csv")
CALIBRATION_PATH = Path("outputs/evaluation/stage_07_calibration_bins.csv")
CHART_PATH = Path("outputs/charts/stage_07/calibration.png")
AUDIT_PATH = Path("outputs/data_quality/stage_07_validation_audit.json")
EPISODE_SQL = Path("SQL/stage_07_episodes.sql")
SPLIT_BOUNDARIES = dict(SPLIT_ENDS)
OCTOBER_START, TEST_START, TEST_END = (SPLIT_BOUNDARIES[name] for name in ("validation", "calibration", "test"))
FORECAST_CONTEXT = ("equipment_id", "origin_ms", "origin_sgt", "trigger_type", "current_state",
                    "window_end_ms", "target", "outcome_status")


@contextmanager
def stage_lock(output_root):
    """Serialize freeze and test operations sharing this output root."""
    directory = (output_root / POLICY_PATH).parent
    directory.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def bundle_path(horizon):
    return MODEL_DIR / f"stage_06_models_{horizon}m.joblib"


def verified_inputs(root):
    """Match the training, source and model artifacts to their audited fingerprints."""
    target_audit, fingerprints = check_inputs(root)
    training = json.loads((root / TRAINING_AUDIT_PATH).read_text(encoding="utf-8"))
    if training["integrity"] != "Pass" or training["input_sha256"] != fingerprints:
        raise ValueError("Stage 06 needs to match the approved features and outcomes")
    for path in (SEPTEMBER_METRICS, *(bundle_path(horizon) for horizon in HORIZONS)):
        fingerprints[str(path)] = training["artifacts"][str(path)]["sha256"]
    fingerprints[str(DATABASE_PATH)] = target_audit["input_sha256"][str(DATABASE_PATH)]
    check_fingerprints(root, fingerprints)
    return target_audit, fingerprints


def check_fingerprints(root, fingerprints):
    for path, expected in fingerprints.items():
        if file_digest(root / path) != expected:
            raise ValueError(f"{path} differs from the audited input")


def read_episodes(connection, root, start, end):
    """Read sustained new disruption runs for this evaluation slice."""
    return connection.execute((root / EPISODE_SQL).read_text(encoding="utf-8"), [
        sgt_midnight_ms(start), sgt_midnight_ms(end), TARGET_THRESHOLD_MS,
    ]).fetchdf()


def read_partition(connection, root, horizon, split, target_audit):
    """Load all eligible origins, including ones without a scorable future outcome."""
    frame = read_model_rows(connection, root, horizon, (split,), labeled_only=False)
    expected = next(row for row in target_audit["counts_by_split_and_horizon"]
                    if row["horizon_minutes"] == horizon and row["split"] == split)
    if len(frame) != expected["origins"] or int(frame["target"].notna().sum()) != expected["labeled"]:
        raise ValueError(f"{split} origins or labels differ from the Stage 05 audit")
    return frame


def raw_scores(bundle, frame, candidate, threads):
    with threadpool_limits(limits=threads, user_api="blas"):
        scores = np.asarray(score_classifier(bundle, frame, candidate["algorithm"], candidate["scope"]), dtype=float)
    if not np.isfinite(scores).all() or not ((scores >= 0) & (scores <= 1)).all():
        raise ValueError("Each eligible forecast needs a finite probability between zero and one")
    return frame[list(FORECAST_CONTEXT)].assign(raw_probability=scores)


def compare_october(bundle, frame, candidate, episodes, horizon, threads):
    """Fit the sigmoid on early October and compare cutoffs on later October."""
    scores = raw_scores(bundle, frame, candidate, threads)
    early, late, purged = october_blocks(scores)
    coefficients = fit_sigmoid(early["raw_probability"].to_numpy(), early["target"].to_numpy(dtype=int))
    late = late.assign(probability=calibrate(late["raw_probability"].to_numpy(), coefficients))
    cutoffs = policy_cutoffs(late)
    comparisons, f1 = [], {}
    for policy, choices in cutoffs.items():
        scored = apply_cutoffs(late, choices)
        context = {"horizon_minutes": horizon, "algorithm": candidate["algorithm"],
                   "scope": candidate["scope"], "policy": policy}
        for workload in workload_results(scored, episodes, context):
            machine = workload["equipment_id"]
            subset = scored if machine == "fleet" else scored.loc[scored["equipment_id"] == machine]
            metrics = alert_metrics(subset)
            if machine == "fleet":
                f1[policy] = metrics["f1"]
            comparisons.append({**workload, "threshold": choices.get("fleet", choices.get(machine)), **metrics})
    chosen = max(("shared", "machine_specific"), key=f1.get)
    return {
        **candidate, "sigmoid": coefficients, "calibration_labeled_origins": len(early),
        "calibration_excluded_crossings": purged, "policy_origins": len(late),
        "policy_labeled_origins": int(late["target"].notna().sum()),
        "thresholds": cutoffs, "october_f1": f1, "preferred_policy": chosen,
    }, comparisons


def write_csv(file, rows):
    with file.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"rows": len(rows), "columns": len(rows[0])}


def file_records(staging, paths):
    return {
        str(path): {**info, "size_bytes": (staging / path.name).stat().st_size,
                    "sha256": file_digest(staging / path.name)}
        for path, info in paths.items()
    }


def load_frozen(output_root, fingerprints):
    """Verify the saved policy and the October evidence that produced it."""
    frozen = json.loads((output_root / POLICY_PATH).read_text(encoding="utf-8"))
    if frozen["input_sha256"] != fingerprints or frozen["integrity"] != "Pass":
        raise ValueError("The frozen policy does not match the audited inputs")
    check_fingerprints(output_root, {path: row["sha256"] for path, row in frozen["artifacts"].items()})
    return frozen


def freeze(root, output_root, threads):
    """Publish the fixed policy using earlier data before the test phase can run."""
    target_audit, fingerprints = verified_inputs(root)
    if (output_root / POLICY_PATH).exists():
        return load_frozen(output_root, fingerprints)

    outcomes, folds, comparisons = [], [], []
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": threads}) as connection:
        episodes = read_episodes(connection, root, POLICY_START, TEST_START)
        for horizon in HORIZONS:
            finalists = september_finalists(root / SEPTEMBER_METRICS, horizon)
            train, _ = load_development(connection, root, horizon, target_audit)
            folds.extend(expanding_folds(train, finalists, horizon, threads))
            october = read_partition(connection, root, horizon, "calibration", target_audit)
            bundle = joblib.load(root / bundle_path(horizon))
            candidates = []
            for index, candidate in enumerate(finalists):
                result, rows = compare_october(bundle, october, candidate, episodes, horizon, threads)
                candidates.append(result)
                for row in rows:
                    row["selected"] = index == 0 and row["policy"] == result["preferred_policy"]
                comparisons.extend(rows)
            outcomes.append({"horizon_minutes": horizon, "finalists": candidates})

    check_fingerprints(root, fingerprints)
    with tempfile.TemporaryDirectory(prefix=".stage-07-freeze-", dir=output_root) as directory:
        staging = Path(directory)
        tables = {
            FOLDS_PATH: write_csv(staging / FOLDS_PATH.name, folds),
            OCTOBER_PATH: write_csv(staging / OCTOBER_PATH.name, comparisons),
        }
        frozen = {
            "stage": "07", "integrity": "Pass",
            "frozen_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "input_sha256": fingerprints,
            "target_duration_ms": TARGET_THRESHOLD_MS,
            "selection_rule": "September fleet average precision, with lower Brier score as the tie break.",
            "cutoff_rule": "Maximize labeled October policy-block F1. Equal F1 favors the shared policy.",
            "calibration_period_sgt": [OCTOBER_START.isoformat(), POLICY_START.isoformat()],
            "policy_period_sgt": [POLICY_START.isoformat(), TEST_START.isoformat()],
            "test_period_sgt": [TEST_START.isoformat(), TEST_END.isoformat()],
            "horizons": outcomes,
            "artifacts": file_records(staging, tables),
        }
        write_report(frozen, staging / POLICY_PATH.name)
        publish_outputs(staging, output_root, (*tables, POLICY_PATH))
    return frozen


def evaluate_test(root, output_root, threads):
    """Score the untouched test period using the already published policy."""
    test_started = datetime.now(timezone.utc)
    target_audit, fingerprints = verified_inputs(root)
    policy_digest = file_digest(output_root / POLICY_PATH)
    frozen = load_frozen(output_root, fingerprints)
    if datetime.fromisoformat(frozen["frozen_at_utc"]) >= test_started:
        raise ValueError("The policy must be frozen before starting independent evaluation")

    predictions, metrics, workload, bins = [], [], [], []
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": threads}) as connection:
        episodes = {
            "independent_test": read_episodes(connection, root, TEST_START, TEST_END),
            "replay": read_episodes(connection, root, REPLAY_START, REPLAY_END),
        }
        for run in frozen["horizons"]:
            horizon = run["horizon_minutes"]
            winner = run["finalists"][0]
            policy = winner["preferred_policy"]
            test = read_partition(connection, root, horizon, "test", target_audit)
            bundle = joblib.load(root / bundle_path(horizon))
            scores = raw_scores(bundle, test, winner, threads)
            scores["probability"] = calibrate(scores["raw_probability"].to_numpy(), winner["sigmoid"])
            scored = apply_cutoffs(scores, winner["thresholds"][policy])
            replay = ((scored["origin_ms"] >= sgt_midnight_ms(REPLAY_START))
                      & (scored["origin_ms"] < sgt_midnight_ms(REPLAY_END)))
            for period, subset in (("independent_test", scored), ("replay", scored.loc[replay])):
                context = {"period": period, "horizon_minutes": horizon, "algorithm": winner["algorithm"],
                           "scope": winner["scope"], "policy": policy}
                metrics.extend(cohort_results(subset, context))
                workload.extend(workload_results(subset, episodes[period], context))
                bins.extend(calibration_bins(subset, context))
            predictions.append(scored.assign(
                horizon_minutes=horizon, algorithm=winner["algorithm"], scope=winner["scope"],
                policy=policy, is_replay=replay,
            ))

    scores = pd.concat(predictions, ignore_index=True).sort_values(["horizon_minutes", "equipment_id", "origin_ms"])
    if scores.duplicated(["equipment_id", "origin_ms", "horizon_minutes"]).any():
        raise ValueError("Duplicate independent-test forecast keys")
    check_fingerprints(root, fingerprints)
    if file_digest(output_root / POLICY_PATH) != policy_digest:
        raise ValueError("Frozen policy changed while evaluating")

    with tempfile.TemporaryDirectory(prefix=".stage-07-test-", dir=output_root) as directory:
        staging = Path(directory)
        with duckdb.connect() as connection:
            connection.register("test_scores", scores)
            connection.table("test_scores").write_parquet(str(staging / TEST_PREDICTIONS.name), compression="zstd")
        os.environ.setdefault("MPLCONFIGDIR", str(Path(sys.prefix) / ".matplotlib"))
        save_reliability_figure(staging / CHART_PATH.name, bins)
        tables = {
            TEST_PREDICTIONS: {"rows": len(scores), "columns": len(scores.columns)},
            TEST_METRICS: write_csv(staging / TEST_METRICS.name, metrics),
            TEST_WORKLOAD: write_csv(staging / TEST_WORKLOAD.name, workload),
            CALIBRATION_PATH: write_csv(staging / CALIBRATION_PATH.name, bins),
            CHART_PATH: {"format": "PNG"},
        }
        audit = {
            "stage": "07", "integrity": "Pass",
            "frozen_policy": str(POLICY_PATH), "frozen_policy_sha256": policy_digest,
            "frozen_at_utc": frozen["frozen_at_utc"], "test_started_at_utc": test_started.isoformat(timespec="microseconds"),
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "test_period_sgt": frozen["test_period_sgt"],
            "replay_period_sgt": [REPLAY_START.isoformat(), REPLAY_END.isoformat()],
            "fleet_metrics": [row for row in metrics if row["cohort_type"] == "fleet"],
            "fleet_workload": [row for row in workload if row["equipment_id"] == "fleet"],
            "artifacts": file_records(staging, tables),
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (*tables, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "test"))
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("use at least one thread")
    output_root = (PROJECT_ROOT / args.output_root).resolve()
    operation = freeze if args.phase == "freeze" else evaluate_test
    try:
        with stage_lock(output_root):
            result = operation(PROJECT_ROOT, output_root, args.threads)
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        print(f"Stage 07 {args.phase} failed: {error}", file=sys.stderr)
        return 1
    print(f'Stage 07 {args.phase} integrity: {result["integrity"]}')
    print(output_root / (POLICY_PATH if args.phase == "freeze" else AUDIT_PATH))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
