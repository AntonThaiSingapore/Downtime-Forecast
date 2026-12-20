"""Explain the frozen replay forecasts and score unusual historical patterns."""

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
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

from src.anomaly_detection.isolation_forest import anomaly_summary, fit_anomaly_models, score_anomalies
from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.data_engineering.build_database import file_digest, publish_outputs
from src.explainability.attributions import choose_reference, permutation_shap, transformed_groups
from src.explainability.importance import global_shap, permutation_importance
from src.feature_engineering.build_features import FEATURE_PATH, REPLAY_END, REPLAY_START
from src.machine_learning.alert_policy import POLICY_START, calibrate
from src.machine_learning.candidate_models import SEED, score_classifier
from src.machine_learning.training_data import FEATURES, load_development, read_model_rows
from src.machine_learning.validate_models import (
    AUDIT_PATH as TEST_AUDIT, POLICY_PATH, SPLIT_BOUNDARIES, TEST_END, TEST_PREDICTIONS, TEST_START, bundle_path,
    check_fingerprints, file_records, load_frozen, verified_inputs, write_csv,
)
from src.time_windows import sgt_midnight_ms


LOCAL_PATH = Path("outputs/shap/stage_08_replay_shap.parquet")
REFERENCE_PATH = Path("outputs/shap/stage_08_shap_reference.csv")
GLOBAL_PATH = Path("outputs/shap/stage_08_global_shap.csv")
IMPORTANCE_PATH = Path("outputs/evaluation/stage_08_permutation_importance.csv")
ANOMALY_MODEL_PATH = Path("models/stage_08/stage_08_isolation_forests.joblib")
ANOMALY_PATH = Path("outputs/anomaly/stage_08_anomaly_scores.parquet")
ANOMALY_SUMMARY = Path("outputs/evaluation/stage_08_anomaly_summary.csv")
AUDIT_PATH = Path("outputs/data_quality/stage_08_explanation_audit.json")
GLOBAL_FIGURE = Path("outputs/charts/stage_08/global_shap.png")
WATERFALL_FIGURE = Path("outputs/charts/stage_08/shap_waterfall.png")
ANOMALY_FIGURE = Path("outputs/charts/stage_08/anomaly_timeline.png")
PERMUTATION_REPEATS = 5


def stage_inputs(root):
    """Verify the policy, trained pipelines and published test scores against their audits."""
    target_audit, fingerprints = verified_inputs(root)
    frozen = load_frozen(root, fingerprints)
    test_audit = json.loads((root / TEST_AUDIT).read_text(encoding="utf-8"))
    policy_hash = file_digest(root / POLICY_PATH)
    if (test_audit["integrity"] != "Pass" or test_audit["frozen_policy_sha256"] != policy_hash
            or test_audit["frozen_at_utc"] != frozen["frozen_at_utc"]):
        raise ValueError("Stage 08 needs the verified test predictions from the frozen Stage 07 policy")
    fingerprints.update({
        str(POLICY_PATH): policy_hash, str(TEST_AUDIT): file_digest(root / TEST_AUDIT),
        str(TEST_PREDICTIONS): test_audit["artifacts"][str(TEST_PREDICTIONS)]["sha256"],
    })
    check_fingerprints(root, fingerprints)
    return target_audit, frozen, test_audit, fingerprints


def read_replay(connection, root, horizon, expected):
    """Join replay risk to the historical features. Exclude retrospective outcomes."""
    columns = ", ".join(f"f.{name}" for name in FEATURES)
    frame = connection.execute(f"""
        SELECT f.equipment_id, f.origin_ms, f.origin_sgt, f.trigger_type, {columns},
               p.horizon_minutes, p.algorithm, p.scope, p.raw_probability, p.probability, p.threshold, p.alert
        FROM read_parquet(?) AS p JOIN read_parquet(?) AS f USING (equipment_id, origin_ms)
        WHERE p.is_replay AND p.horizon_minutes = ? AND f.origin_ms >= ? AND f.origin_ms < ?
        ORDER BY f.equipment_id, f.origin_ms
    """, [str(root / TEST_PREDICTIONS), str(root / FEATURE_PATH), horizon,
          sgt_midnight_ms(REPLAY_START), sgt_midnight_ms(REPLAY_END)]).fetchdf()
    if len(frame) != expected or frame.duplicated(["equipment_id", "origin_ms"]).any():
        raise ValueError("The replay features and Stage 07 predictions must have matching keys")
    return frame


def explain_pipeline(pipeline, replay, training, sigmoid, reference_size, path_pairs):
    """Explain a fitted classifier and check against the saved replay probabilities."""
    features = list(pipeline.feature_names_in_)
    reference = choose_reference(training, reference_size)
    preprocess = pipeline["preprocess"]
    estimator = pipeline["classifier"]
    groups = transformed_groups(preprocess, features)
    explained = preprocess.transform(replay[features]).astype(np.float32)
    background = preprocess.transform(reference[features]).astype(np.float32)

    def predict(values):
        # Stage 07 calibrates in float64, including native float32 XGBoost scores.
        raw = estimator.predict_proba(values)[:, 1].astype(float, copy=False)
        return calibrate(raw, sigmoid)

    base, reference_scores, probability, values = permutation_shap(
        explained, background, groups, predict, pairs=path_pairs, seed=SEED,
    )
    error = float(np.max(np.abs(probability - replay["probability"].to_numpy())))
    if error > 1e-10:
        raise ValueError("The SHAP endpoints differ from the frozen forecast probabilities")
    contributions = {f"shap_{feature}": values[:, col] for col, feature in enumerate(features)}
    result = replay.assign(reference_probability=base, **contributions)
    return result, reference[["equipment_id", "origin_ms", "origin_sgt"]].assign(probability=reference_scores), error


def explain_horizon(connection, root, target_audit, candidate, horizon, replay, reference_size, path_pairs, threads):
    """Route replay rows to the correct model and measure permutation importance on October."""
    train, _ = load_development(connection, root, horizon, target_audit)
    bundle = joblib.load(root / bundle_path(horizon))
    algorithm, scope = candidate["algorithm"], candidate["scope"]
    fits = bundle["models"][algorithm][scope]
    if scope == "per_machine":
        cohorts = [
            (machine, fits[machine], replay.loc[replay["equipment_id"] == machine],
             train.loc[train["equipment_id"] == machine])
            for machine in MACHINES
        ]
        importance_features = list(FEATURES)
    else:
        cohorts = [("fleet", fits, replay, train)]
        importance_features = list(fits.feature_names_in_)
    frames, references, errors = [], [], []
    for machine, pipeline, machine_replay, machine_training in cohorts:
        print(f"{horizon} min | SHAP | {machine} | {len(machine_replay):,} replay origins", flush=True)
        pipeline["classifier"].set_params(n_jobs=threads)
        explained, ref, error = explain_pipeline(
            pipeline, machine_replay, machine_training, candidate["sigmoid"], reference_size, path_pairs,
        )
        frames.append(explained)
        references.extend(ref.assign(horizon_minutes=horizon, reference_model=machine).to_dict("records"))
        errors.append(error)

    october = read_model_rows(connection, root, horizon, ("calibration",), labeled_only=True)
    later = october.loc[october["origin_ms"] >= sgt_midnight_ms(POLICY_START)].copy()
    if len(later) != candidate["policy_labeled_origins"] or (
        later["window_end_ms"] > sgt_midnight_ms(TEST_START)
    ).any():
        raise ValueError("Permutation importance needs the labeled late-October policy block")

    def predict(frame):
        return calibrate(score_classifier(bundle, frame, algorithm, scope), candidate["sigmoid"])

    importance = permutation_importance(
        later, predict, importance_features, horizon=horizon, repeats=PERMUTATION_REPEATS, seed=SEED,
    )
    frame = pd.concat(frames, ignore_index=True)
    return frame, references, global_shap(frame, horizon, importance_features), importance, max(errors)


def read_anomaly_rows(connection, root, start, end, scheduled):
    """Read all eligible historical rows in a date range without joining labels."""
    columns = ", ".join(FEATURES)
    left = sgt_midnight_ms(start) if start is not None else None
    return connection.execute(f"""
        SELECT equipment_id, origin_ms, origin_sgt, trigger_type, {columns}
        FROM read_parquet(?)
        WHERE (?::BIGINT IS NULL OR origin_ms >= ?) AND origin_ms < ?
          AND (NOT ? OR trigger_type IN ('scheduled', 'both'))
        ORDER BY equipment_id, origin_ms
    """, [str(root / FEATURE_PATH), left, left, sgt_midnight_ms(end), scheduled]).fetchdf()


def build_anomalies(connection, root, staging, quantile, threads):
    """Save the detector and September cutoffs before scoring later operations."""
    train_end = SPLIT_BOUNDARIES["train"]
    train = read_anomaly_rows(connection, root, None, train_end, scheduled=True)
    reference = read_anomaly_rows(connection, root, train_end, SPLIT_BOUNDARIES["validation"], scheduled=True)
    bundle, fitted = fit_anomaly_models(train, reference, quantile, threads)
    destination = staging / ANOMALY_MODEL_PATH.name
    joblib.dump(bundle, destination, compress=3)
    saved_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    saved = joblib.load(destination)

    test_started_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    test = read_anomaly_rows(connection, root, TEST_START, TEST_END, scheduled=False)
    scores = score_anomalies(saved, test)
    replay = scores["origin_ms"].between(sgt_midnight_ms(REPLAY_START), sgt_midnight_ms(REPLAY_END), inclusive="left")
    scores["is_replay"] = replay
    summary = [
        *anomaly_summary(score_anomalies(saved, reference), "september_reference"),
        *anomaly_summary(scores, "independent_test"),
        *anomaly_summary(scores.loc[replay], "replay"),
    ]
    timing = {"saved_at_utc": saved_at, "test_started_at_utc": test_started_at}
    return scores, summary, fitted, timing


def write_artifacts(connection, staging, frames, records, example):
    """Export verified tables and the three Stage 08 figures."""
    os.environ.setdefault("MPLCONFIGDIR", str(Path(sys.prefix) / ".matplotlib"))
    from src.explainability.plots import plot_anomaly, plot_global, plot_waterfall

    tables = {}
    for location, frame in frames.items():
        connection.register("stage_08_output", frame)
        try:
            connection.table("stage_08_output").write_parquet(str(staging / location.name), compression="zstd")
        finally:
            connection.unregister("stage_08_output")
        tables[location] = {"rows": len(frame), "columns": len(frame.columns)}
    tables.update({location: write_csv(staging / location.name, rows) for location, rows in records.items()})
    plot_global(staging / GLOBAL_FIGURE.name, records[GLOBAL_PATH])
    plot_waterfall(staging / WATERFALL_FIGURE.name, example)
    plot_anomaly(staging / ANOMALY_FIGURE.name, frames[ANOMALY_PATH], example.iloc[0])
    tables[ANOMALY_MODEL_PATH] = {"format": "Joblib", "models": len(MACHINES)}
    tables.update({location: {"format": "PNG"} for location in (GLOBAL_FIGURE, WATERFALL_FIGURE, ANOMALY_FIGURE)})
    return tables


def run_stage(root, output_root, reference_size, path_pairs, anomaly_quantile, threads):
    """Build the educational artifacts from immutable upstream forecasts."""
    if reference_size < 1 or path_pairs < 1 or threads < 1 or not 0 < anomaly_quantile < 1:
        raise ValueError("Use positive reference, path and thread counts and an anomaly quantile between zero and one")
    target_audit, frozen, test_audit, fingerprints = stage_inputs(root)
    output_root.mkdir(parents=True, exist_ok=True)
    cohort_counts = {(row["period"], row["horizon_minutes"]): row["scored_origins"]
                     for row in test_audit["fleet_metrics"]}
    explanations, references, global_rows, permutation_rows, errors = [], [], [], [], []
    with tempfile.TemporaryDirectory(prefix=".stage-08-", dir=output_root) as directory:
        staging = Path(directory)
        with duckdb.connect(config={"threads": threads}) as connection, threadpool_limits(limits=threads, user_api="blas"):
            for spec in frozen["horizons"]:
                horizon = spec["horizon_minutes"]
                replay = read_replay(connection, root, horizon, cohort_counts[("replay", horizon)])
                local, ref, global_result, importance, error = explain_horizon(
                    connection, root, target_audit, spec["finalists"][0], horizon, replay,
                    reference_size, path_pairs, threads,
                )
                explanations.append(local)
                references.extend(ref)
                global_rows.extend(global_result)
                permutation_rows.extend(importance)
                errors.append(error)
            print("Isolation Forest | fitting scheduled history per machine", flush=True)
            anomalies, summary, fitted, anomaly_timing = build_anomalies(
                connection, root, staging, anomaly_quantile, threads,
            )
            local = pd.concat(explanations, ignore_index=True)
            replay_keys = anomalies.loc[anomalies["is_replay"], ["equipment_id", "origin_ms"]]
            if (anomalies.duplicated(["equipment_id", "origin_ms"]).any()
                    or len(anomalies) != cohort_counts[("independent_test", 60)]
                    or len(replay_keys) != cohort_counts[("replay", 60)]
                    or len(replay_keys.merge(local, on=["equipment_id", "origin_ms"], how="inner")) != len(local)):
                raise ValueError("Anomaly scores must cover the verified test and replay origins")
            example = local.loc[(local["equipment_id"] == "s_1")
                                & (local["origin_sgt"] == pd.Timestamp(f"{REPLAY_START} 10:15"))]
            if len(example) != len(frozen["horizons"]):
                raise ValueError("The registered Stage 07 worked example must exist for both horizons")
            artifacts = write_artifacts(connection, staging, {LOCAL_PATH: local, ANOMALY_PATH: anomalies}, {
                REFERENCE_PATH: references, GLOBAL_PATH: global_rows, IMPORTANCE_PATH: permutation_rows,
                ANOMALY_SUMMARY: summary,
            }, example.sort_values("horizon_minutes"))
        check_fingerprints(root, fingerprints)
        audit = {
            "stage": "08", "integrity": "Pass",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "input_sha256": fingerprints,
            "packages": {name: version(name) for name in ("numpy", "pandas", "scikit-learn", "xgboost", "matplotlib")},
            "replay_period_sgt": test_audit["replay_period_sgt"],
            "shap": {
                "scale": "calibrated_probability", "reference": "labeled training origins for each model",
                "reference_rows_per_model": reference_size, "forward_reverse_pairs_per_reference": path_pairs,
                "paths_per_origin": 2 * reference_size * path_pairs, "seed": SEED, "max_endpoint_error": max(errors),
            },
            "permutation_importance": {"start_sgt": POLICY_START.isoformat(), "end_sgt_exclusive": TEST_START.isoformat(),
                                       "repeats": PERMUTATION_REPEATS},
            "anomaly": {
                **anomaly_timing, "quantile": anomaly_quantile,
                "reference_period_sgt": [SPLIT_BOUNDARIES["train"].isoformat(), SPLIT_BOUNDARIES["validation"].isoformat()],
                "training_trigger": "scheduled including both", "cutoff_rule": "score > reference quantile",
                "machine_models": fitted,
            },
            "artifacts": file_records(staging, artifacts),
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (*artifacts, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--reference-size", type=int, default=16)
    parser.add_argument("--path-pairs", type=int, default=2)
    parser.add_argument("--anomaly-quantile", type=float, default=0.95)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    try:
        audit = run_stage(
            PROJECT_ROOT, (PROJECT_ROOT / args.output_root).resolve(),
            args.reference_size, args.path_pairs, args.anomaly_quantile, args.threads,
        )
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        print(f"Stage 08 failed: {error}", file=sys.stderr)
        return 1
    artifacts = audit["artifacts"]
    print(f'Stage 08 integrity: {audit["integrity"]}')
    print(f'{artifacts[str(LOCAL_PATH)]["rows"]:,} replay explanations and '
          f'{artifacts[str(ANOMALY_PATH)]["rows"]:,} test anomaly scores.')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
