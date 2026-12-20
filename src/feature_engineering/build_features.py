"""Build and verify the Stage 04 prediction-origin feature table."""

import argparse
from datetime import date, datetime, timezone
from pathlib import Path
import sys
import tempfile

import duckdb
import numpy as np

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs, query_records
from src.feature_engineering.measurement_features import SPEED_HALF_LIFE_MINUTES, counter_features, speed_features
from src.feature_engineering.state_features import prediction_origins, state_features
from src.time_windows import sgt_midnight_ms


LOOKBACKS = (15, 30, 60, 120, 180, 360, 1440)
DETAIL_MINUTES = 60
FEATURE_PATH = Path("data/features/stage_04_features.parquet")
AUDIT_PATH = Path("outputs/data_quality/stage_04_feature_audit.json")
REPLAY_START = date(2021, 12, 1)
REPLAY_END = date(2021, 12, 11)


def build_machine(connection, machine, lookbacks, detail_minutes, start_ms, end_ms):
    """Read one machine and construct aligned NumPy columns at its eligible origins."""
    timeline = connection.execute("""
        SELECT start_ms, end_ms, state, COALESCE(logged_alarm, '') AS alarm
        FROM machine_states
        WHERE equipment_id = ?
        ORDER BY start_ms
    """, [machine]).fetchnumpy()
    if not len(timeline["start_ms"]):
        return {}, 0

    origins, positions, triggers, candidates = prediction_origins(timeline, start_ms, end_ms)
    if not len(origins):
        return {}, candidates

    counters = connection.execute("""
        SELECT previous_start_ms, start_ms, available_at_ms, input_delta, output_delta
        FROM production_counters
        WHERE equipment_id = ? AND counter_quality = 'valid'
        ORDER BY available_at_ms
    """, [machine]).fetchnumpy()
    speed = connection.execute("""
        SELECT end_ms AS available_at_ms, reported_speed
        FROM validated_intervals
        WHERE equipment_id = ? AND reported_speed >= 0
        ORDER BY end_ms
    """, [machine]).fetchnumpy()

    return {
        "equipment_id": np.full(len(origins), machine, dtype=object),
        "origin_ms": origins,
        "trigger_type": triggers.astype(object),
        **state_features(timeline, origins, positions, lookbacks, detail_minutes),
        **counter_features(counters, origins, detail_minutes),
        **speed_features(speed, origins, detail_minutes),
    }, candidates


def audit_features(connection, file, origin_counts, lookbacks, detail_minutes):
    """Verify the published schema and reconcile the forecast-origin keys."""
    summary = query_records(connection, """
        SELECT COUNT(*) AS rows, COUNT(DISTINCT (equipment_id, origin_ms)) AS unique_origins,
               CAST(MIN(origin_sgt) AS VARCHAR) AS first_origin_sgt,
               CAST(MAX(origin_sgt) AS VARCHAR) AS last_origin_sgt,
               COUNT(*) FILTER (WHERE current_state IS NULL OR current_state = 'Unknown'
                   OR trigger_type NOT IN ('scheduled', 'event', 'both')
                   OR trigger_type IS NULL OR state_elapsed_seconds < 0) AS invalid_origin
        FROM stage_04_output
    """)[0]
    if summary["rows"] != sum(row["eligible"] for row in origin_counts):
        raise ValueError("Parquet row count differs from the eligible origin count")
    if summary["rows"] != summary["unique_origins"] or summary["invalid_origin"]:
        raise ValueError("Feature table has duplicate keys or invalid origins")

    trigger_counts = query_records(connection, """
        SELECT equipment_id, trigger_type, COUNT(*) AS rows
        FROM stage_04_output GROUP BY ALL ORDER BY equipment_id, trigger_type
    """)
    replay = connection.execute("""
        SELECT equipment_id, COUNT(*) AS rows
        FROM stage_04_output
        WHERE origin_ms >= ? AND origin_ms < ?
        GROUP BY equipment_id ORDER BY equipment_id
    """, [sgt_midnight_ms(REPLAY_START), sgt_midnight_ms(REPLAY_END)]).fetchall()
    incomplete_columns = ", ".join(
        f"COUNT(*) FILTER (WHERE production_seconds_{minutes}m IS NULL) AS incomplete_{minutes}m"
        for minutes in lookbacks
    )
    missing = query_records(connection, f"""
        SELECT {incomplete_columns},
               COUNT(*) FILTER (WHERE current_alarm IS NULL) AS missing_current_alarm,
               COUNT(*) FILTER (WHERE latest_reported_speed IS NULL) AS missing_latest_speed,
               COUNT(*) FILTER (WHERE output_cartons_per_hour_{detail_minutes}m IS NULL) AS missing_output_rate
        FROM stage_04_output
    """)[0]
    schema = query_records(connection, "DESCRIBE SELECT * FROM stage_04_output")
    return {
        **summary, "column_count": len(schema),
        "columns": [{"name": row["column_name"], "type": row["column_type"]} for row in schema],
        "origin_counts": origin_counts, "trigger_counts": trigger_counts,
        "replay_origins": dict(replay), "missing_features": missing,
        "artifacts": {str(FEATURE_PATH): {"size_bytes": file.stat().st_size, "sha256": file_digest(file)}},
    }


def run_build(root, output_root, lookbacks=LOOKBACKS, detail_minutes=DETAIL_MINUTES, *, start=None, end=None):
    """Write a checked feature table and audit without altering the source database."""
    lookbacks = tuple(sorted(set(lookbacks)))
    if not lookbacks or min((*lookbacks, detail_minutes)) < 1:
        raise ValueError("Specify positive lookback and detail windows in minutes")
    if start is not None and end is not None and start >= end:
        raise ValueError("Start must be before the exclusive end date")
    start_ms = sgt_midnight_ms(start) if start is not None else None
    end_ms = sgt_midnight_ms(end) if end is not None else None
    fingerprint = file_digest(root / DATABASE_PATH)

    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-04-", dir=output_root) as directory:
        staging = Path(directory)
        file = staging / FEATURE_PATH.name
        config = {"threads": 4, "memory_limit": "1GB", "temp_directory": str(staging / "duckdb-spill")}
        with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config=config) as connection:
            chunks, origin_counts = [], []
            for machine in MACHINES:
                batch, candidates = build_machine(connection, machine, lookbacks, detail_minutes, start_ms, end_ms)
                eligible = len(batch.get("origin_ms", ()))
                origin_counts.append({
                    "equipment_id": machine, "candidates": candidates, "eligible": eligible,
                    "excluded_unknown_state": candidates - eligible,
                })
                if eligible:
                    chunk = staging / f"{machine}.parquet"
                    connection.register("feature_batch", batch)
                    try:
                        connection.sql("""
                            SELECT equipment_id, origin_ms,
                                   make_timestamp(origin_ms * 1000) + INTERVAL '8 hours' AS origin_sgt,
                                   * EXCLUDE (equipment_id, origin_ms)
                            FROM feature_batch
                        """).write_parquet(str(chunk), compression="zstd")
                    finally:
                        connection.unregister("feature_batch")
                    chunks.append(str(chunk))

            if not chunks:
                raise ValueError("The selected dates have no eligible machine origins")
            ordered = connection.read_parquet(chunks).order("equipment_id, origin_ms")
            ordered.write_parquet(str(file), compression="zstd")
            connection.register("stage_04_output", connection.read_parquet(str(file)))
            measurements = audit_features(connection, file, origin_counts, lookbacks, detail_minutes)

        if file_digest(root / DATABASE_PATH) != fingerprint:
            raise ValueError("The source database changed during feature generation")
        audit = {
            "project": "Downtime Risk and Performance Loss Forecast",
            "stage": "04", "integrity": "Pass",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source_database": str(DATABASE_PATH), "source_sha256": fingerprint,
            "packages": {"duckdb": duckdb.__version__, "numpy": np.__version__},
            "start_sgt_inclusive": start.isoformat() if start is not None else None,
            "end_sgt_exclusive": end.isoformat() if end is not None else None,
            "lookback_minutes": list(lookbacks), "detail_minutes": detail_minutes,
            "speed_ewma_half_life_minutes": SPEED_HALF_LIFE_MINUTES,
            "duration_boundary": "[origin - lookback, origin)",
            "point_event_boundary": "(origin - lookback, origin]",
            "measurement_availability": "Reported speed and valid counter pairs are available at the current interval end.",
            **measurements,
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (FEATURE_PATH, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, help="First forecast date in SGT, inclusive")
    parser.add_argument("--end", type=date.fromisoformat, help="Last date boundary in SGT, exclusive")
    parser.add_argument("--lookbacks", type=int, nargs="+", default=LOOKBACKS, help="State lookbacks in minutes")
    parser.add_argument("--detail-minutes", type=int, default=DETAIL_MINUTES, help="Detailed feature window in minutes")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT, help="Root for generated features and audit")
    args = parser.parse_args()
    output_root = (PROJECT_ROOT / args.output_root).resolve()
    try:
        audit = run_build(PROJECT_ROOT, output_root, args.lookbacks, args.detail_minutes, start=args.start, end=args.end)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"Feature build failed: {error}", file=sys.stderr)
        return 1
    print(f'Feature integrity: {audit["integrity"]}')
    print(f'Eligible origins: {audit["rows"]:,}. Columns: {audit["column_count"]}.')
    print(output_root / FEATURE_PATH)
    print(output_root / AUDIT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
