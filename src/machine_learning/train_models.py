"""Fit the Stage 06 candidates and record their September validation scores."""

import argparse
import csv
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import sys
import tempfile
from time import perf_counter

import duckdb
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from src.check_workspace import PROJECT_ROOT, write_report
from src.data_engineering.build_database import file_digest, publish_outputs
from src.feature_engineering.target_windows import HORIZONS, TARGET_THRESHOLD_MS
from src.machine_learning.candidate_models import MODEL_SETTINGS, SEED, score_bundle, train_bundle
from src.machine_learning.training_data import FEATURES, check_inputs, load_development
from src.machine_learning.validation_metrics import compare_candidate


MODEL_DIR = Path("models/stage_06")
PREDICTION_PATH = Path("outputs/predictions/stage_06_validation_predictions.parquet")
METRICS_PATH = Path("outputs/evaluation/stage_06_validation_metrics.csv")
AUDIT_PATH = Path("outputs/data_quality/stage_06_training_audit.json")
PREDICTION_CONTEXT = ("equipment_id", "origin_ms", "origin_sgt", "trigger_type", "current_state", "target")


def save_candidates(staging, bundle, validation, threads):
    """Save the fitted pipelines and check that saved scores reproduce."""
    sample = validation.groupby("equipment_id", sort=False).head(3).reset_index(drop=True)
    path = MODEL_DIR / f"stage_06_models_{bundle['horizon_minutes']}m.joblib"
    file = staging / path.name
    joblib.dump(bundle, file, compress=3)
    reloaded = joblib.load(file)
    with threadpool_limits(limits=threads, user_api="blas"):
        for original, restored in zip(score_bundle(bundle, sample), score_bundle(reloaded, sample), strict=True):
            if original[:2] != restored[:2] or not np.allclose(original[2], restored[2], rtol=0, atol=1e-8):
                raise ValueError(f"Saved pipeline did not reproduce scores for {original[:2]}")
    return path, len(sample)


def score_validation(connection, staging, validation, bundle, threads):
    """Write candidate validation predictions and return the corresponding metrics."""
    horizon = bundle["horizon_minutes"]
    context = validation[list(PREDICTION_CONTEXT)]
    batches, metrics = [], []
    with threadpool_limits(limits=threads, user_api="blas"):
        for algorithm, scope, probabilities in score_bundle(bundle, validation):
            metrics.extend(compare_candidate(validation, probabilities, horizon, algorithm, scope))
            batches.append(context.assign(horizon_minutes=horizon, algorithm=algorithm,
                                          scope=scope, probability=probabilities))
    frame = pd.concat(batches, ignore_index=True)
    path = staging / f"validation_{horizon}m.parquet"
    connection.register("september_batch", frame)
    try:
        connection.table("september_batch").write_parquet(str(path), compression="zstd")
    finally:
        connection.unregister("september_batch")
    return str(path), metrics


def write_predictions(connection, staging, batches, expected_rows):
    """Merge the horizon batches and verify held-out validation keys and scores."""
    file = staging / PREDICTION_PATH.name
    output = connection.read_parquet(batches).order("horizon_minutes, algorithm, scope, equipment_id, origin_ms")
    output.write_parquet(str(file), compression="zstd")
    connection.register("stage_06_validation", connection.read_parquet(str(file)))
    rows, unique, invalid = connection.execute("""
        SELECT COUNT(*), COUNT(DISTINCT (equipment_id, origin_ms, horizon_minutes, algorithm, scope)),
               COUNT(*) FILTER (WHERE origin_sgt < TIMESTAMP '2021-09-01'
                   OR origin_sgt >= TIMESTAMP '2021-10-01'
                   OR probability IS NULL OR probability NOT BETWEEN 0 AND 1 OR target NOT IN (0, 1))
        FROM stage_06_validation
    """).fetchone()
    if rows != expected_rows or unique != rows or invalid:
        raise ValueError(f"Validation artifact has {rows} rows, {unique} unique keys, and {invalid} invalid scores")
    return {"rows": rows, "columns": len(output.columns)}


def run_training(root, output_root, horizons=HORIZONS, algorithms=tuple(MODEL_SETTINGS), threads=4):
    """Complete all selected fits and publish their verified files as one bundle."""
    if not horizons or not set(horizons) <= set(HORIZONS) or not algorithms or not set(algorithms) <= set(MODEL_SETTINGS):
        raise ValueError("Choose supported horizons and classifiers")
    if threads < 1:
        raise ValueError("Use at least one training thread")
    horizon_list = sorted(set(horizons))
    algorithms = tuple(dict.fromkeys(algorithms))
    started = perf_counter()
    target_audit, fingerprints = check_inputs(root)
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-06-", dir=output_root) as directory:
        staging = Path(directory)
        config = {"threads": threads, "memory_limit": "1GB", "temp_directory": str(staging / "duckdb-spill")}
        paths, runs, batches, metrics = {}, [], [], []
        with duckdb.connect(config=config) as connection:
            for horizon in horizon_list:
                train, validation = load_development(connection, root, horizon, target_audit)
                bundle, fits = train_bundle(train, horizon, algorithms, threads)
                model_path, sample_rows = save_candidates(staging, bundle, validation, threads)
                paths[model_path] = {"fitted_pipelines": len(fits)}
                batch, comparisons = score_validation(connection, staging, validation, bundle, threads)
                batches.append(batch)
                metrics.extend(comparisons)
                runs.append({
                    "horizon_minutes": horizon,
                    "train_origins": len(train), "train_positive": int(train["target"].sum()),
                    "validation_origins": len(validation), "validation_positive": int(validation["target"].sum()),
                    "baselines": bundle["baselines"], "reload_check_origins": sample_rows, "fits": fits,
                })
            expected_rows = sum(row["validation_origins"] for row in runs) * (2 + 3 * len(algorithms))
            paths[PREDICTION_PATH] = write_predictions(connection, staging, batches, expected_rows)

        with (staging / METRICS_PATH.name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(metrics[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(metrics)
        paths[METRICS_PATH] = {"rows": len(metrics), "columns": len(metrics[0])}
        for source, digest in fingerprints.items():
            if file_digest(root / source) != digest:
                raise ValueError(f"{source} changed during training")
        audit = {
            "project": "Downtime Risk and Performance Loss Forecast",
            "stage": "06", "integrity": "Pass",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "elapsed_seconds": round(perf_counter() - started, 3),
            "input_sha256": fingerprints,
            "packages": {name: version(name) for name in
                         ("duckdb", "numpy", "pandas", "scipy", "scikit-learn", "joblib", "threadpoolctl", "xgboost")},
            "train_split": "train", "comparison_split": "validation",
            "horizon_minutes": horizon_list, "duration_threshold_ms": TARGET_THRESHOLD_MS,
            "historical_features": list(FEATURES),
            "seed": SEED, "threads": threads,
            "settings": {algorithm: MODEL_SETTINGS[algorithm] for algorithm in algorithms},
            "runs": runs,
            "artifacts": {
                str(path): {**info, "size_bytes": (staging / path.name).stat().st_size,
                            "sha256": file_digest(staging / path.name)}
                for path, info in paths.items()
            },
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (*paths, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--horizons", nargs="+", type=int, choices=HORIZONS, default=HORIZONS)
    parser.add_argument("--algorithms", nargs="+", choices=tuple(MODEL_SETTINGS), default=tuple(MODEL_SETTINGS))
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    output_root = (PROJECT_ROOT / args.output_root).resolve()
    try:
        audit = run_training(PROJECT_ROOT, output_root, args.horizons, args.algorithms, args.threads)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"Training failed: {error}", file=sys.stderr)
        return 1
    print(f'Training integrity: {audit["integrity"]}')
    print(f'Validation scores: {audit["artifacts"][str(PREDICTION_PATH)]["rows"]:,}.')
    print(output_root / METRICS_PATH)
    print(output_root / AUDIT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
