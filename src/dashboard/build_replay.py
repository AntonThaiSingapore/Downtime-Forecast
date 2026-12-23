"""Package the ten approved replay days from audited local forecast and event data."""

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import gzip
from itertools import groupby
import json
from pathlib import Path
import tempfile

import duckdb

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.dashboard.build_snapshot import verified_sources
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs, query_records
from src.explainability.build_explanations import ANOMALY_PATH, LOCAL_PATH
from src.feature_engineering.build_features import REPLAY_END, REPLAY_START
from src.feature_engineering.build_targets import TARGET_PATH
from src.machine_learning.training_data import FEATURES
from src.machine_learning.validate_models import AUDIT_PATH as TEST_AUDIT, TEST_PREDICTIONS, check_fingerprints
from src.time_windows import MINUTE_MS, SGT, sgt_midnight_ms


ARCHIVE_PATH = Path("web/data/replay/stage_10_replay_v1.json.gz")
MANIFEST_PATH = Path("web/data/replay/stage_10_manifest.json")
AUDIT_PATH = Path("outputs/data_quality/stage_10_replay_audit.json")
INTERVAL_SQL = Path("SQL/stage_10_replay_intervals.sql")
SCHEMA_VERSION = 1
HORIZONS = (60, 120)


def by_machine(rows):
    result = defaultdict(list)
    for row in rows:
        result[row.pop("equipment_id")].append(row)
    return result


def read_forecasts(con, root, start, end):
    """Join replay outputs to their untouched test forecasts and outcome rows."""
    features = ", ".join(f"s.{name}" for name in FEATURES)
    contributions = ", ".join(f"s.shap_{name}" for name in (*FEATURES, "equipment_id"))
    return query_records(con, f"""
        SELECT s.equipment_id, s.origin_ms, s.horizon_minutes, s.trigger_type, s.algorithm, s.scope,
               s.probability, s.threshold, s.reference_probability, {features}, {contributions},
               a.anomaly_score, a.anomaly_cutoff, a.is_anomaly,
               p.window_end_ms, p.probability AS saved_probability, p.threshold AS saved_threshold, p.alert,
               t.target, t.operational_downtime_ms, t.outcome_status
        FROM read_parquet(?) s
        JOIN read_parquet(?) p USING (equipment_id, origin_ms, horizon_minutes)
        JOIN read_parquet(?) t USING (equipment_id, origin_ms, horizon_minutes)
        JOIN read_parquet(?) a USING (equipment_id, origin_ms)
        WHERE p.is_replay AND a.is_replay AND t.split = 'test' AND s.origin_ms >= ? AND s.origin_ms < ?
        ORDER BY s.equipment_id, s.origin_ms, s.horizon_minutes
    """, [str(root / LOCAL_PATH), str(root / TEST_PREDICTIONS), str(root / TARGET_PATH),
          str(root / ANOMALY_PATH), start, end])


def pack_machine_forecasts(rows, end):
    """Share the historical inputs and anomaly value between the two forecast horizons."""
    if not rows:
        raise ValueError("Each replay machine needs eligible forecast rows")
    cutoffs = {}
    anomaly_cutoff = rows[0]["anomaly_cutoff"]
    forecasts = []
    for origin, group in groupby(rows, key=lambda row: row["origin_ms"]):
        pair = list(group)
        if tuple(row["horizon_minutes"] for row in pair) != HORIZONS:
            raise ValueError("A replay origin must have exactly one forecast per approved horizon")
        first, second = pair
        observations = [first[name] for name in FEATURES]
        if observations != [second[name] for name in FEATURES] or (
            first["trigger_type"], first["anomaly_score"]
        ) != (second["trigger_type"], second["anomaly_score"]):
            raise ValueError("Forecasts at the same origin must share observations and the anomaly score")
        predictions = []
        for row in pair:
            horizon = row["horizon_minutes"]
            policy = {key: row[key] for key in ("algorithm", "scope", "threshold")}
            if cutoffs.setdefault(str(horizon), policy) != policy:
                raise ValueError("Replay alert policy changed within a machine and horizon")
            probability, threshold = row["probability"], row["threshold"]
            if probability != row["saved_probability"] or threshold != row["saved_threshold"] or (
                probability >= threshold
            ) != row["alert"]:
                raise ValueError("The replay must reproduce the frozen probability and alert")
            if row["anomaly_cutoff"] != anomaly_cutoff or (row["anomaly_score"] > anomaly_cutoff) != row["is_anomaly"]:
                raise ValueError("The replay must reproduce the saved anomaly rule")
            shap = [row[f"shap_{name}"] for name in (*FEATURES, "equipment_id")]
            if abs(row["reference_probability"] + sum(value for value in shap if value is not None) - probability) > 1e-9:
                raise ValueError("Replay SHAP contributions must reconstruct the calibrated forecast")
            if row["window_end_ms"] != origin + horizon * MINUTE_MS:
                raise ValueError("Outcome window end disagrees with forecast origin and horizon")
            outcome = {key: row[key] for key in ("target", "operational_downtime_ms", "outcome_status")}
            predictions.append({
                "probability": probability, "reference_probability": row["reference_probability"], "shap": shap,
                "outcome": outcome if row["window_end_ms"] < end else None,
            })
        forecasts.append({
            "origin_ms": origin, "trigger_type": first["trigger_type"], "observations": observations,
            "anomaly_score": first["anomaly_score"], "predictions": predictions,
        })
    return cutoffs, anomaly_cutoff, forecasts


def replay_data(con, root, start, end):
    intervals = by_machine(query_records(con, (root / INTERVAL_SQL).read_text(encoding="utf-8"), [end, start, end]))
    transitions = by_machine(query_records(con, """
        SELECT equipment_id, transition_ms, previous_state, new_state, csv_line
        FROM state_transitions WHERE transition_ms >= ? AND transition_ms < ?
        ORDER BY equipment_id, transition_ms
    """, [start, end]))
    alarms = by_machine(query_records(con, """
        SELECT equipment_id, start_ms, alarm_code FROM alarm_events
        WHERE activation_observed AND start_ms >= ? AND start_ms < ?
        ORDER BY equipment_id, start_ms, alarm_code
    """, [start, end]))
    predictions = by_machine(read_forecasts(con, root, start, end))
    machines = []
    for machine in MACHINES:
        policies, anomaly_cutoff, forecasts = pack_machine_forecasts(predictions[machine], end)
        machines.append({
            "equipment_id": machine, "intervals": intervals[machine], "transitions": transitions[machine],
            "alarms": alarms[machine], "policies": policies, "anomaly_cutoff": anomaly_cutoff, "forecasts": forecasts,
        })
    return machines


def check_replay(machines, expected, start, end):
    """Verify chronology and summarize actual replay coverage and mature outcomes."""
    counts = []
    for machine in machines:
        intervals, forecasts = machine["intervals"], machine["forecasts"]
        if any(row["start_ms"] >= row["end_ms"] or row["end_ms"] > end for row in intervals) or any(
            current["start_ms"] < previous["end_ms"] for previous, current in zip(intervals, intervals[1:])
        ):
            raise ValueError("Replay intervals must be sorted and disjoint")
        if any(not start <= row["origin_ms"] < end for row in forecasts) or any(
            current["origin_ms"] <= previous["origin_ms"] for previous, current in zip(forecasts, forecasts[1:])
        ):
            raise ValueError("Replay forecast origins must be unique and inside the playback dates")
        outcomes = [
            sum(row["predictions"][pos]["outcome"] is not None for row in forecasts)
            for pos in range(len(HORIZONS))
        ]
        coverage = sum(row["end_ms"] - max(start, row["start_ms"]) for row in intervals)
        counts.append({
            "equipment_id": machine["equipment_id"], "intervals": len(intervals),
            "forecast_origins": len(forecasts), "outcomes_by_horizon": dict(zip(("60", "120"), outcomes)),
            "state_transitions": len(machine["transitions"]), "alarm_activations": len(machine["alarms"]),
            "unknown_state_ms": end - start - coverage,
        })
    actual = sum(row["forecast_origins"] for row in counts)
    if expected != [actual, actual]:
        raise ValueError("Replay forecast counts must match the audited independent test slice")
    return counts


def build(root, output_root):
    start, end = (sgt_midnight_ms(date) for date in (REPLAY_START, REPLAY_END))
    fingerprints = verified_sources(root)
    fingerprints[str(INTERVAL_SQL)] = file_digest(root / INTERVAL_SQL)
    audit = json.loads((root / TEST_AUDIT).read_text(encoding="utf-8"))
    expected = [row["scored_origins"] for row in sorted(audit["fleet_metrics"], key=lambda row: row["horizon_minutes"])
                if row["period"] == "replay"]
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": 4}) as con:
        machines = replay_data(con, root, start, end)
    counts = check_replay(machines, expected, start, end)
    check_fingerprints(root, fingerprints)
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-10-", dir=output_root) as directory:
        staging = Path(directory)
        archive = staging / ARCHIVE_PATH.name
        encoded = json.dumps({"schema_version": SCHEMA_VERSION, "machines": machines},
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
        archive.write_bytes(gzip.compress(encoded, mtime=0))
        manifest = {
            "schema_version": SCHEMA_VERSION, "start_ms": start, "end_ms": end,
            "timezone": "Asia/Singapore", "offset_ms": SGT.utcoffset(None) // timedelta(milliseconds=1),
            "machine_ids": list(MACHINES), "features": list(FEATURES), "archive_sha256": file_digest(archive),
        }
        write_report(manifest, staging / MANIFEST_PATH.name)
        report = {
            "stage": "10", "integrity": "Pass", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "window_sgt": [REPLAY_START.isoformat(), REPLAY_END.isoformat()],
            "input_sha256": fingerprints, "counts": counts, "uncompressed_bytes": len(encoded),
            "artifacts": {
                str(path): {"bytes": (staging / path.name).stat().st_size, "sha256": file_digest(staging / path.name)}
                for path in (ARCHIVE_PATH, MANIFEST_PATH)
            },
        }
        write_report(report, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (ARCHIVE_PATH, MANIFEST_PATH, AUDIT_PATH))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    options = parser.parse_args()
    try:
        audit = build(PROJECT_ROOT, (PROJECT_ROOT / options.output_root).resolve())
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        parser.exit(1, f"Stage 10 replay export failed. {error}\n")
    origins = sum(machine["forecast_origins"] for machine in audit["counts"])
    print(f"Stage 10 replay integrity: Pass. {origins:,} origins, {origins * len(HORIZONS):,} frozen forecasts.")
    print(ARCHIVE_PATH)


if __name__ == "__main__":
    main()
