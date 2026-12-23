"""Reconcile the replay archive with source intervals, predictions, and a read-only SQL reference."""

import argparse
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import tempfile

import duckdb
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.dashboard.build_replay import ARCHIVE_PATH, AUDIT_PATH as REPLAY_AUDIT, MANIFEST_PATH
from src.data_engineering.build_database import DATABASE_PATH, REPORT_PATH as SOURCE_AUDIT, file_digest, publish_outputs, query_records
from src.explainability.build_explanations import ANOMALY_PATH, LOCAL_PATH
from src.feature_engineering.build_targets import TARGET_PATH
from src.machine_learning.alert_policy import apply_cutoffs, calibrate
from src.machine_learning.candidate_models import score_classifier
from src.machine_learning.training_data import FEATURES
from src.machine_learning.validate_models import POLICY_PATH, TEST_PREDICTIONS, bundle_path, check_fingerprints
from src.time_windows import MINUTE_MS


AUDIT_SQL = Path("SQL/stage_12_integration.sql")
REPORT_PATH = Path("outputs/data_quality/stage_12_integration_audit.json")
SAMPLES_PATH = Path("web/tests/fixtures/stage_12_replay_expectations.json")
DAY_MS = 1440 * MINUTE_MS
HOUR_MS = 60 * MINUTE_MS
FLOAT_TOLERANCE = 1e-12
KEYS = "equipment_id, origin_ms, horizon_minutes"
SHAP_NAMES = tuple(f"shap_{name}" for name in (*FEATURES, "equipment_id"))
LABEL_FIELDS = "window_end_ms, known_future_ms, unscheduled_downtime_ms, performance_loss_ms, operational_downtime_ms, target, outcome_status"


def read_verified_archive(root):
    """Check the active source CSV, upstream artifacts and the saved archive before reading."""
    source = json.loads((root / SOURCE_AUDIT).read_text(encoding="utf-8"))
    raw = next(row for row in source["inputs"] if row["relative_path"] == "data/raw/raw_data.csv")
    replay = json.loads((root / REPLAY_AUDIT).read_text(encoding="utf-8"))
    fingerprints = {raw["relative_path"]: raw["sha256"], **replay["input_sha256"],
                    **{path: item["sha256"] for path, item in replay["artifacts"].items()}}
    check_fingerprints(root, fingerprints)
    manifest = json.loads((root / MANIFEST_PATH).read_text(encoding="utf-8"))
    with gzip.open(root / ARCHIVE_PATH, "rt", encoding="utf-8") as stream:
        archive = json.load(stream)
    if (tuple(manifest["features"]) != FEATURES or manifest["machine_ids"] != MACHINES
        or [row["equipment_id"] for row in archive["machines"]] != MACHINES
        or archive["schema_version"] != manifest["schema_version"]
        or manifest["archive_sha256"] != fingerprints[str(ARCHIVE_PATH)]):
        raise ValueError("The replay data and manifest disagree about their schema or source")
    return manifest, archive, fingerprints


def register_archive(database, archive, manifest):
    """Flatten only the archived fields being audited. Keep key order explicit for comparisons."""
    intervals, alarms, transitions, origins, forecasts, anomalies, outcomes, inputs = [], [], [], [], [], [], [], []
    largest_shap_error = 0.0
    for machine in archive["machines"]:
        identity = {"equipment_id": machine["equipment_id"]}
        intervals.extend({**identity, **row} for row in machine["intervals"])
        alarms.extend({**identity, **row} for row in machine["alarms"])
        transitions.extend({**identity, **row} for row in machine["transitions"])
        for row in machine["forecasts"]:
            origin = {**identity, "origin_ms": row["origin_ms"]}
            origins.append({**origin, "trigger_type": row["trigger_type"]})
            inputs.append({**origin, **dict(zip(FEATURES, row["observations"], strict=True))})
            cutoff = machine["anomaly_cutoff"]
            anomalies.append({**origin, "anomaly_score": row["anomaly_score"], "anomaly_cutoff": cutoff,
                              "is_anomaly": row["anomaly_score"] > cutoff})
            for horizon, saved in zip((60, 120), row["predictions"], strict=True):
                policy = machine["policies"][str(horizon)]
                key = {**origin, "horizon_minutes": horizon}
                forecasts.append({**key, "trigger_type": row["trigger_type"], **policy,
                                  "probability": saved["probability"], "alert": saved["probability"] >= policy["threshold"],
                                  "reference_probability": saved["reference_probability"],
                                  **dict(zip(SHAP_NAMES, saved["shap"], strict=True))})
                reconstructed = math.fsum([saved["reference_probability"], *(v for v in saved["shap"] if v is not None)])
                largest_shap_error = max(largest_shap_error, abs(reconstructed - saved["probability"]))
                window_end = row["origin_ms"] + horizon * MINUTE_MS
                if (saved["outcome"] is not None) != (window_end < manifest["end_ms"]):
                    raise ValueError(f"Archived outcome availability disagrees with the replay end for {key}")
                if saved["outcome"] is not None:
                    outcomes.append({**key, "window_end_ms": window_end, **saved["outcome"]})
    for name, rows in (("intervals", intervals), ("alarms", alarms), ("transitions", transitions),
                       ("origins", origins), ("forecasts", forecasts), ("anomalies", anomalies),
                       ("outcomes", outcomes), ("features", inputs)):
        database.register(f"archive_{name}", pd.DataFrame.from_records(rows))
    if largest_shap_error > FLOAT_TOLERANCE:
        raise ValueError(f"SHAP probability reconstruction differs by {largest_shap_error}")
    return largest_shap_error


def compare_rows(database, name, actual, expected):
    """Compare both directions, retaining duplicate counts, and report the first mismatch."""
    difference = database.execute(f"""
        WITH actual AS ({actual}), expected AS ({expected}), delta AS (
          (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
          UNION ALL (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
        )
        SELECT * FROM delta LIMIT 1
    """).fetchone()
    if difference is not None:
        raise ValueError(f"{name} disagree between archive and reference. Example: {difference[:8]}")
    return database.execute(f"SELECT COUNT(*) FROM ({expected})").fetchone()[0]


def archive_checks(database):
    columns = "equipment_id, start_ms, end_ms, state_start_ms, state, logged_alarm, csv_line, reported_speed, pi, po, output_delta, previous_start_ms"
    shap = ", ".join(SHAP_NAMES)
    features = ", ".join(FEATURES)
    outcome = "window_end_ms, target, operational_downtime_ms, outcome_status"
    return {
        "source_intervals": compare_rows(database, "Source intervals", f"SELECT {columns} FROM archive_intervals",
                                         f"SELECT {columns} FROM replay_source_intervals"),
        "state_transitions": compare_rows(database, "State transitions", "SELECT equipment_id, transition_ms, previous_state, new_state, csv_line FROM archive_transitions",
            """SELECT equipment_id, transition_ms, previous_state, new_state, csv_line FROM state_transitions, audit_bounds
               WHERE transition_ms >= replay_start AND transition_ms < replay_end"""),
        "alarm_activations": compare_rows(database, "Alarm activations", "SELECT equipment_id, start_ms, alarm_code FROM archive_alarms",
            """SELECT equipment_id, start_ms, alarm_code FROM alarm_events, audit_bounds
               WHERE activation_observed AND start_ms >= replay_start AND start_ms < replay_end"""),
        "origins": compare_rows(database, "Prediction origins", "SELECT * FROM archive_origins", "SELECT * FROM replay_source_origins"),
        "feature_vectors": compare_rows(database, "As-of feature vectors", f"SELECT equipment_id, origin_ms, {features} FROM archive_features",
                                        f"SELECT equipment_id, origin_ms, {features} FROM replay_source_features"),
        "frozen_forecasts": compare_rows(database, "Frozen forecast values", f"""SELECT {KEYS}, trigger_type, algorithm, scope,
                         probability, threshold, alert, reference_probability, {shap} FROM archive_forecasts""",
            f"""SELECT {', '.join(f'f.{key}' for key in KEYS.split(', '))}, f.trigger_type, f.algorithm, f.scope,
                       f.probability, f.threshold, f.alert, s.reference_probability, {shap}
                FROM frozen_scores f JOIN frozen_shap s USING (equipment_id, origin_ms, horizon_minutes) WHERE f.is_replay"""),
        "anomaly_scores": compare_rows(database, "Anomaly scores", "SELECT * FROM archive_anomalies",
            "SELECT equipment_id, origin_ms, anomaly_score, anomaly_cutoff, is_anomaly FROM frozen_anomaly WHERE is_replay"),
        "fresh_labels": compare_rows(database, "Recomputed labels", f"SELECT {KEYS}, {LABEL_FIELDS} FROM replay_source_labels",
            f"""SELECT {KEYS}, {LABEL_FIELDS} FROM targets, audit_bounds
                WHERE split = 'test' AND origin_ms >= replay_start AND origin_ms < replay_end AND window_end_ms <= test_end"""),
        "stored_replay_outcomes": compare_rows(database, "Archived outcomes", f"SELECT {KEYS}, {outcome} FROM archive_outcomes",
            f"SELECT {KEYS}, {outcome} FROM replay_source_labels, audit_bounds WHERE window_end_ms < replay_end"),
    }


def rescore_replay(database, root, frozen):
    """Reload the saved finalists and score every replay input without fitting."""
    results = []
    for run in frozen["horizons"]:
        horizon = run["horizon_minutes"]
        winner = run["finalists"][0]
        bundle = joblib.load(root / bundle_path(horizon))
        models = bundle["models"][winner["algorithm"]][winner["scope"]]
        pipelines = models.values() if isinstance(models, dict) else (models,)
        for pipeline in pipelines:
            estimator = pipeline["classifier"]
            if "n_jobs" in estimator.get_params(deep=False):
                estimator.set_params(n_jobs=4)
        rows = database.execute("""
            SELECT o.*, a.probability AS saved_probability, a.threshold AS saved_cutoff, a.alert AS saved_alert
            FROM replay_source_features o JOIN archive_forecasts a USING (equipment_id, origin_ms)
            WHERE a.horizon_minutes = ? ORDER BY o.equipment_id, o.origin_ms
        """, [horizon]).fetchdf()
        with threadpool_limits(limits=4):
            raw = np.asarray(score_classifier(bundle, rows, winner["algorithm"], winner["scope"]), dtype=float)
        probability = calibrate(raw, winner["sigmoid"])
        cutoffs = winner["thresholds"][winner["preferred_policy"]]
        rescored = apply_cutoffs(rows.assign(probability=probability), cutoffs)
        error = float(np.max(np.abs(probability - rows["saved_probability"])))
        if (not math.isfinite(error) or error > FLOAT_TOLERANCE or not np.array_equal(rescored["threshold"], rows["saved_cutoff"])
            or not np.array_equal(rescored["alert"], rows["saved_alert"])):
            raise ValueError(f"{horizon}-minute frozen-model reload disagrees with the archive (error {error})")
        results.append({"horizon_minutes": horizon, "rows": len(rows), "max_probability_error": error})
    return results


def read_reference_frames(database, manifest):
    """Prepare API expectations from raw states and saved model scores, independent of Next.js."""
    start, end = manifest["start_ms"], manifest["end_ms"]
    scheduled = start + (10 * 60 + 15) * MINUTE_MS
    stop = scheduled + 58_418
    clocks = [(f"day_{day + 1}_noon", start + day * DAY_MS + 12 * HOUR_MS) for day in range((end - start) // DAY_MS)]
    clocks.extend([("start", start), ("before_stop", stop - 1), ("stop", stop), ("open_stop", stop + 2582),
                   ("closed_stop", stop + 3900), ("before_one_hour_outcome", scheduled + HOUR_MS - 1),
                   ("one_hour_outcome", scheduled + HOUR_MS), ("before_two_hour_outcome", scheduled + 2 * HOUR_MS - 1),
                   ("two_hour_outcome", scheduled + 2 * HOUR_MS), ("end", end - 1)])
    database.register("sample_clocks", pd.DataFrame(clocks, columns=["name", "at_ms"]))
    active = query_records(database, """
        WITH sample_states AS (
            SELECT c.name, c.at_ms, s.equipment_id, s.state, s.logged_alarm, s.state_start_ms, s.csv_line, h.horizon_minutes
            FROM sample_clocks c JOIN near_replay s ON s.start_ms <= c.at_ms AND s.end_ms > c.at_ms
            CROSS JOIN (VALUES (60), (120)) h(horizon_minutes)
        ), saved AS (
            SELECT f.*, x.reference_probability
            FROM frozen_scores f JOIN frozen_shap x USING (equipment_id, origin_ms, horizon_minutes) WHERE f.is_replay
        )
        SELECT c.name, c.equipment_id, c.state, c.logged_alarm, c.state_start_ms, c.csv_line, f.origin_ms,
               f.trigger_type, f.horizon_minutes, f.probability, f.threshold, f.alert, f.reference_probability
        FROM sample_states c ASOF JOIN saved f ON f.equipment_id = c.equipment_id
          AND f.horizon_minutes = c.horizon_minutes AND c.at_ms >= f.origin_ms
        WHERE f.window_end_ms > c.at_ms ORDER BY c.name, c.equipment_id, c.horizon_minutes
    """)
    historical = query_records(database, """
        SELECT c.name, m.equipment_id,
               (SELECT COUNT(*) FROM replay_source_labels f
                WHERE f.equipment_id = m.equipment_id AND f.origin_ms >= c.at_ms - 10800000
                  AND f.window_end_ms <= c.at_ms) AS mature_outcomes,
               CASE WHEN c.at_ms >= b.replay_start + 3600000 THEN COALESCE((
                 SELECT SUM(LEAST(t.end_ms, c.at_ms) - GREATEST(t.start_ms, c.at_ms - 3600000))
                 FROM near_replay t WHERE t.equipment_id = m.equipment_id AND t.start_ms < c.at_ms
                   AND t.end_ms > c.at_ms - 3600000 AND t.state IN ('downtime', 'performance_loss')
               ), 0)::BIGINT END AS recent_disruption_ms
        FROM sample_clocks c CROSS JOIN audit_bounds b CROSS JOIN (SELECT DISTINCT equipment_id FROM near_replay) m
        ORDER BY c.name, m.equipment_id
    """)
    by_clock = {name: {"name": name, "at_ms": at, "machines": {}} for name, at in clocks}
    for row in historical:
        name, equipment = row.pop("name"), row.pop("equipment_id")
        by_clock[name]["machines"][equipment] = {**row, "forecasts": {}}
    for row in active:
        machine = by_clock[row.pop("name")]["machines"][row.pop("equipment_id")]
        machine.update({field: row.pop(field) for field in ("state", "logged_alarm", "state_start_ms", "csv_line")})
        machine["forecasts"][str(row.pop("horizon_minutes"))] = row
    frames = list(by_clock.values())
    if any(set(frame["machines"]) != set(MACHINES) or any(set(m["forecasts"]) != {"60", "120"}
           for m in frame["machines"].values()) for frame in frames):
        raise ValueError("A reference frame is missing a machine or a tested forecast horizon")
    return {"archive_sha256": manifest["archive_sha256"], "samples": frames}


def audit(root, output_root):
    manifest, archive, fingerprints = read_verified_archive(root)
    frozen = json.loads((root / POLICY_PATH).read_text(encoding="utf-8"))
    test_end = int(datetime.fromisoformat(frozen["test_period_sgt"][1] + "T00:00:00+08:00").timestamp() * 1000)
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": 4}) as database:
        database.execute("CREATE TEMP TABLE audit_bounds AS SELECT ?::BIGINT AS replay_start, ?::BIGINT AS replay_end, ?::BIGINT AS test_end",
                         [manifest["start_ms"], manifest["end_ms"], test_end])
        for name, path in (("frozen_scores", TEST_PREDICTIONS), ("frozen_shap", LOCAL_PATH),
                           ("frozen_anomaly", ANOMALY_PATH), ("targets", TARGET_PATH)):
            database.register(name, database.read_parquet(str(root / path)))
        largest_shap_error = register_archive(database, archive, manifest)
        database.execute((root / AUDIT_SQL).read_text(encoding="utf-8"))
        counts = archive_checks(database)
        triggers = dict(database.execute("SELECT trigger_type, COUNT(*) FROM replay_source_origins GROUP BY trigger_type ORDER BY trigger_type").fetchall())
        rescore = rescore_replay(database, root, frozen)
        frames = read_reference_frames(database, manifest)
    check_fingerprints(root, fingerprints)

    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-12-", dir=output_root) as directory:
        staging = Path(directory)
        write_report(frames, staging / SAMPLES_PATH.name)
        report = {
            "stage": "12", "integrity": "Pass", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_fingerprints_verified": len(fingerprints), "verified_rows": counts, "trigger_counts": triggers,
            "max_shap_reconstruction_error": largest_shap_error, "model_reload": rescore,
            "reference_frames": len(frames["samples"]), "reference_machine_snapshots": sum(len(row["machines"]) for row in frames["samples"]),
            "artifacts": {str(SAMPLES_PATH): {"sha256": file_digest(staging / SAMPLES_PATH.name), "bytes": (staging / SAMPLES_PATH.name).stat().st_size}},
        }
        write_report(report, staging / REPORT_PATH.name)
        publish_outputs(staging, output_root, (REPORT_PATH, SAMPLES_PATH))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    options = parser.parse_args()
    try:
        report = audit(PROJECT_ROOT, options.output_root.resolve())
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(1, f"Stage 12 data integration failed. {error}\n")
    print(f"Stage 12 data integration passed. {report['verified_rows']['frozen_forecasts']:,} forecasts and {report['reference_frames']} reference frames.")
    print(REPORT_PATH)


if __name__ == "__main__":
    main()
