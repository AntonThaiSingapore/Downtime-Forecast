"""Export a verified Day 1 dashboard snapshot from the local analytical artifacts."""

import argparse
from datetime import datetime, time, timezone
import json
from pathlib import Path
import tempfile

import duckdb
import numpy as np
from sklearn.metrics import precision_recall_curve, roc_curve

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs, query_records
from src.explainability.build_explanations import (
    ANOMALY_PATH, AUDIT_PATH as EXPLANATION_AUDIT, GLOBAL_PATH, IMPORTANCE_PATH, LOCAL_PATH,
    stage_inputs,
)
from src.feature_engineering.build_features import REPLAY_START
from src.feature_engineering.build_targets import TARGET_PATH
from src.machine_learning.training_data import FEATURES
from src.machine_learning.validate_models import (
    CALIBRATION_PATH, OCTOBER_PATH, SEPTEMBER_METRICS, TEST_METRICS, TEST_PREDICTIONS, TEST_WORKLOAD,
    check_fingerprints,
)
from src.time_windows import MINUTE_MS, SGT, sgt_midnight_ms


SNAPSHOT_PATH = Path("web/data/stage_09_snapshot.json")
AUDIT_PATH = Path("outputs/data_quality/stage_09_snapshot_audit.json")
HISTORY_MS = 180 * MINUTE_MS
BUCKET_MS = 30 * MINUTE_MS


def verified_sources(root):
    """Check every input used by the snapshot against the earlier build records."""
    _, frozen, test, fingerprints = stage_inputs(root)
    explanation = json.loads((root / EXPLANATION_AUDIT).read_text(encoding="utf-8"))
    if explanation["integrity"] != "Pass" or explanation["input_sha256"] != fingerprints:
        raise ValueError("Build Stage 08 against the current verified Stage 07 outputs first")
    fingerprints.update({
        str(path): explanation["artifacts"][str(path)]["sha256"]
        for path in (LOCAL_PATH, ANOMALY_PATH, GLOBAL_PATH, IMPORTANCE_PATH)
    })
    fingerprints.update({
        str(path): test["artifacts"][str(path)]["sha256"]
        for path in (TEST_METRICS, TEST_WORKLOAD, CALIBRATION_PATH)
    })
    fingerprints[str(OCTOBER_PATH)] = frozen["artifacts"][str(OCTOBER_PATH)]["sha256"]
    check_fingerprints(root, fingerprints)
    return fingerprints


def readings(con, machine, since, at):
    """Read observed state and rows, clipping open intervals at the snapshot."""
    state = query_records(con, """
        WITH history AS (
            SELECT *, LAG(end_ms) OVER chronology AS previous_end,
                      LAG(state) OVER chronology AS previous_state
            FROM machine_states
            WHERE equipment_id = ? AND start_ms <= ?
            WINDOW chronology AS (ORDER BY start_ms)
        ), runs AS (
            SELECT *, MAX(CASE WHEN previous_end IS DISTINCT FROM start_ms OR previous_state IS DISTINCT FROM state
                          THEN start_ms END) OVER (ORDER BY start_ms) AS state_start_ms
            FROM history
        )
        SELECT state, state_start_ms, logged_alarm
        FROM runs WHERE end_ms > ? ORDER BY start_ms DESC LIMIT 1
    """, [machine, at, at])
    events = query_records(con, """
        SELECT s.start_ms, LEAST(s.end_ms, ?) AS observed_end_ms, s.end_ms <= ? AS closed,
               s.state, s.logged_alarm, s.csv_line,
               CASE WHEN s.end_ms <= ? THEN src.reported_speed END AS reported_speed,
               CASE WHEN s.end_ms <= ? THEN src.pi END AS pi,
               CASE WHEN s.end_ms <= ? THEN src.po END AS po,
               CASE WHEN s.end_ms <= ? THEN ctr.output_delta END AS output_delta
        FROM machine_states s
        LEFT JOIN validated_intervals src USING (csv_line)
        LEFT JOIN production_counters ctr USING (csv_line)
        WHERE s.equipment_id = ? AND s.end_ms > ? AND s.start_ms <= ?
        ORDER BY s.start_ms DESC
    """, [at, at, at, at, at, at, machine, since, at])
    transitions = query_records(con, """
        SELECT transition_ms, previous_state, new_state, csv_line FROM state_transitions
        WHERE equipment_id = ? AND transition_ms > ? AND transition_ms <= ?
        ORDER BY transition_ms DESC
    """, [machine, since, at])
    alarms = query_records(con, """
        SELECT alarm_code, COUNT(*) AS activations FROM alarm_events
        WHERE equipment_id = ? AND activation_observed AND start_ms > ? AND start_ms <= ?
        GROUP BY alarm_code ORDER BY activations DESC, alarm_code
    """, [machine, since, at])
    return state[0] if state else None, events, transitions, alarms


def history_buckets(con, machine, since, at):
    """Measure complete counter brackets and observed state time in half-hour bins."""
    return query_records(con, """
        WITH bins AS (
            SELECT b AS start_ms, LEAST(b + ?, ?) AS end_ms FROM range(?, ?, ?) AS tick(b)
        ), durations AS (
            SELECT b.start_ms, b.end_ms,
              SUM(overlap_ms(s.start_ms, s.end_ms, b.start_ms, b.end_ms)) AS observed_ms,
              SUM(overlap_ms(s.start_ms, s.end_ms, b.start_ms, b.end_ms))
                  FILTER (WHERE s.state = 'production') AS run_ms,
              SUM(overlap_ms(s.start_ms, s.end_ms, b.start_ms, b.end_ms))
                  FILTER (WHERE s.state = 'downtime') AS downtime_ms,
              SUM(overlap_ms(s.start_ms, s.end_ms, b.start_ms, b.end_ms))
                  FILTER (WHERE s.state = 'performance_loss') AS loss_ms
            FROM bins b LEFT JOIN machine_states s
              ON s.equipment_id = ? AND s.end_ms > b.start_ms AND s.start_ms < b.end_ms
            GROUP BY b.start_ms, b.end_ms
        ), carton_totals AS (
            SELECT b.start_ms, SUM(c.output_delta)::BIGINT AS cartons
            FROM bins b LEFT JOIN production_counters c
              ON c.equipment_id = ? AND c.previous_start_ms >= b.start_ms AND c.available_at_ms <= b.end_ms
            GROUP BY b.start_ms
        )
        SELECT d.start_ms, d.end_ms,
               CASE WHEN observed_ms = d.end_ms - d.start_ms THEN COALESCE(run_ms, 0) / 1000 END AS run_seconds,
               CASE WHEN observed_ms = d.end_ms - d.start_ms THEN COALESCE(downtime_ms, 0) / 1000 END AS downtime_seconds,
               CASE WHEN observed_ms = d.end_ms - d.start_ms THEN COALESCE(loss_ms, 0) / 1000 END AS loss_seconds,
               cartons
        FROM durations d JOIN carton_totals c USING (start_ms) ORDER BY d.start_ms
    """, [BUCKET_MS, at, since, at, BUCKET_MS, machine, machine])


def machine_data(con, machine, since, at):
    state, events, transitions, alarms = readings(con, machine, since, at)
    recent = query_records(con, """
        SELECT origin_ms, horizon_minutes, probability, threshold, alert, trigger_type
        FROM stage_09_risk
        WHERE equipment_id = ? AND origin_ms >= ? AND origin_ms <= ?
        ORDER BY origin_ms, horizon_minutes
    """, [machine, since, at])
    explanation_columns = ", ".join([*FEATURES, *(f"shap_{name}" for name in (*FEATURES, "equipment_id"))])
    latest = query_records(con, f"""
        SELECT origin_ms, horizon_minutes, probability, threshold, alert, trigger_type, algorithm, scope,
               reference_probability, {explanation_columns}
        FROM stage_09_risk WHERE equipment_id = ? AND origin_ms <= ?
        QUALIFY ROW_NUMBER() OVER (PARTITION BY horizon_minutes ORDER BY origin_ms DESC) = 1
        ORDER BY horizon_minutes
    """, [machine, at])
    anomaly = query_records(con, """
        SELECT origin_ms, anomaly_score, anomaly_cutoff, is_anomaly
        FROM stage_09_anomaly WHERE equipment_id = ? AND is_replay AND origin_ms <= ?
        ORDER BY origin_ms DESC LIMIT 1
    """, [machine, at])
    retrospective = query_records(con, """
        SELECT p.origin_ms, p.horizon_minutes, p.window_end_ms, p.probability, p.alert,
               t.target, t.operational_downtime_ms, t.outcome_status
        FROM stage_09_test p JOIN stage_09_outcomes t USING (equipment_id, origin_ms, horizon_minutes)
        WHERE p.equipment_id = ? AND p.window_end_ms <= ? AND p.origin_ms >= ?
        ORDER BY p.origin_ms DESC, p.horizon_minutes
    """, [machine, at, since])
    return {
        "equipment_id": machine, "state": state,
        "forecasts": {str(row["horizon_minutes"]): row for row in latest},
        "anomaly": anomaly[0] if anomaly else None, "risk_history": recent, "retrospective": retrospective,
        "events": events, "transitions": transitions, "alarm_counts": alarms,
        "bins": history_buckets(con, machine, since, at),
    }


def sampled_curve(x, y, limit=120):
    """Keep curve endpoints and evenly spaced measured points for the browser."""
    indices = np.unique(np.linspace(0, len(x) - 1, min(limit, len(x)), dtype=int))
    return [[round(float(x[index]), 6), round(float(y[index]), 6)] for index in indices]


def validation_data(con, root):
    def csv_rows(path, where="TRUE"):
        return query_records(con, f"SELECT * FROM read_csv_auto(?) WHERE {where}", [str(root / path)])

    curves = {}
    for period in ("independent_test", "replay"):
        curves[period] = {}
        for horizon in (60, 120):
            values = con.execute("""
                SELECT target, probability FROM stage_09_test
                WHERE horizon_minutes = ? AND target IS NOT NULL AND (NOT ? OR is_replay)
            """, [horizon, period == "replay"]).fetchnumpy()
            precision, recall, _ = precision_recall_curve(values["target"], values["probability"])
            fpr, tpr, _ = roc_curve(values["target"], values["probability"])
            curves[period][str(horizon)] = {
                "pr": sampled_curve(recall[::-1], precision[::-1]), "roc": sampled_curve(fpr, tpr),
            }
    return {
        "metrics": csv_rows(TEST_METRICS),
        "workload": csv_rows(TEST_WORKLOAD, "equipment_id = 'fleet'"),
        "candidates": csv_rows(SEPTEMBER_METRICS, "cohort_type = 'fleet'"),
        "policies": csv_rows(OCTOBER_PATH, "equipment_id = 'fleet'"),
        "calibration": csv_rows(CALIBRATION_PATH, "labeled_origins > 0"),
        "curves": curves,
        "global_shap": csv_rows(GLOBAL_PATH),
        "permutation": csv_rows(IMPORTANCE_PATH),
    }


def verify_snapshot(payload):
    """Fail before publishing if any exported page evidence crosses the snapshot."""
    at = payload["clock"]["at_ms"]
    for machine in payload["machines"]:
        recent = [*machine["forecasts"].values(), *machine["risk_history"]]
        if any(row["origin_ms"] > at or row["alert"] != (row["probability"] >= row["threshold"]) for row in recent):
            raise ValueError("Invalid point-in-time forecast or alert")
        if any(row["window_end_ms"] > at for row in machine["retrospective"]):
            raise ValueError("A retrospective outcome uses a forecast window still open at the snapshot")
        if machine["anomaly"] and machine["anomaly"]["origin_ms"] > at:
            raise ValueError("An anomaly score is later than the snapshot")
        for row in machine["events"]:
            if row["start_ms"] > at or row["observed_end_ms"] > at:
                raise ValueError("An event extends beyond the snapshot")
            if not row["closed"] and any(row[key] is not None for key in ("reported_speed", "pi", "po", "output_delta")):
                raise ValueError("An open row exposes a closure-time measurement")


def build(root, output_root, clock):
    # The preview uses a Day 1 point; the replay clock will consume the same timestamp conventions.
    at = int(datetime.combine(REPLAY_START, clock, SGT).timestamp() * 1000)
    since = max(sgt_midnight_ms(REPLAY_START), at - HISTORY_MS)
    fingerprints = verified_sources(root)
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": 4}) as con:
        for name, path in (("risk", LOCAL_PATH), ("anomaly", ANOMALY_PATH),
                           ("test", TEST_PREDICTIONS), ("outcomes", TARGET_PATH)):
            filename = str(root / path).replace("'", "''")
            con.execute(f"CREATE TEMP VIEW stage_09_{name} AS SELECT * FROM read_parquet('{filename}')")
        payload = {
            "schema_version": 1, "clock": {"day": 1, "at_ms": at, "since_ms": since, "timezone": "Asia/Singapore"},
            "machines": [machine_data(con, machine, since, at) for machine in MACHINES],
            "validation": validation_data(con, root),
        }
    verify_snapshot(payload)
    check_fingerprints(root, fingerprints)
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-09-", dir=output_root) as directory:
        staging = Path(directory)
        export = staging / SNAPSHOT_PATH.name
        export.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")
        audit = {
            "stage": "09", "integrity": "Pass", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "clock": payload["clock"], "input_sha256": fingerprints,
            "counts": [{"equipment_id": row["equipment_id"], "history_forecasts": len(row["risk_history"]),
                        "event_rows": len(row["events"]), "matured_outcomes": len(row["retrospective"])}
                       for row in payload["machines"]],
            "artifacts": {str(SNAPSHOT_PATH): {"size_bytes": export.stat().st_size, "sha256": file_digest(export)}},
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (SNAPSHOT_PATH, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time", type=time.fromisoformat, default=time(10, 15), help="Day 1 Singapore wall time")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    if args.time.tzinfo is not None:
        parser.error("Use a Singapore wall time without an offset, such as 10:15")
    try:
        report = build(PROJECT_ROOT, (PROJECT_ROOT / args.output_root).resolve(), args.time)
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        parser.exit(1, f"Stage 09 snapshot failed. {error}\n")
    print(f'Stage 09 snapshot integrity: {report["integrity"]}')
    print(SNAPSHOT_PATH)


if __name__ == "__main__":
    main()
