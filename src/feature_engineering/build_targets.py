"""Build Stage 05 future outcome labels and audit the chronological splits."""

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

import duckdb
import numpy as np

from src.check_workspace import MACHINES, PROJECT_ROOT, write_report
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs, query_records
from src.eda.window_audit import HORIZONS, THRESHOLDS
from src.feature_engineering.build_features import AUDIT_PATH as FEATURE_AUDIT_PATH, FEATURE_PATH, REPLAY_END, REPLAY_START
from src.feature_engineering.target_windows import SPLIT_ENDS, TARGET_THRESHOLD_MS, label_windows
from src.time_windows import sgt_midnight_ms


TARGET_PATH = Path("data/features/stage_05_targets.parquet")
COUNTS_PATH = Path("outputs/evaluation/stage_05_label_counts.csv")
SENSITIVITY_PATH = Path("outputs/evaluation/stage_05_label_sensitivity.csv")
AUDIT_PATH = Path("outputs/data_quality/stage_05_target_audit.json")
AUDIT_SQL = Path("SQL/stage_05_audit.sql")


def verified_inputs(root):
    """Use the exact Stage 04 features and database that produced those origins."""
    feature_audit = json.loads((root / FEATURE_AUDIT_PATH).read_text(encoding="utf-8"))
    fingerprints = {path: file_digest(root / path) for path in (DATABASE_PATH, FEATURE_PATH)}
    feature_record = feature_audit.get("artifacts", {}).get(str(FEATURE_PATH), {})
    if (feature_audit.get("integrity") != "Pass"
            or fingerprints[DATABASE_PATH] != feature_audit.get("source_sha256")
            or fingerprints[FEATURE_PATH] != feature_record.get("sha256")):
        raise ValueError("Stage 04 features, audit, and source database must match. Rebuild Stage 04 first.")
    return fingerprints


def select_origins(connection, features, start, end):
    """Load only the saved origin keys and issue context needed for the outcomes."""
    start_ms = sgt_midnight_ms(start) if start is not None else None
    end_ms = sgt_midnight_ms(end) if end is not None else None
    connection.execute("""
        CREATE TEMP TABLE stage_05_origins AS
        SELECT equipment_id, origin_ms, origin_sgt, trigger_type, current_state AS issue_state
        FROM read_parquet(?)
        WHERE (?::BIGINT IS NULL OR origin_ms >= ?) AND (?::BIGINT IS NULL OR origin_ms < ?)
    """, [str(features), start_ms, start_ms, end_ms, end_ms])
    return connection.execute("SELECT COUNT(*) FROM stage_05_origins").fetchone()[0]


def write_targets(connection, staging):
    """Build target batches from the raw interval view, one machine and horizon at a time."""
    chunks = []
    for machine in MACHINES:
        keys = connection.execute("""
            SELECT equipment_id, origin_ms, trigger_type, issue_state
            FROM stage_05_origins WHERE equipment_id = ? ORDER BY origin_ms
        """, [machine]).fetchnumpy()
        if not len(keys["origin_ms"]):
            continue
        timeline = connection.execute("""
            SELECT start_ms, end_ms, state FROM machine_states
            WHERE equipment_id = ? ORDER BY start_ms
        """, [machine]).fetchnumpy()
        if not len(timeline["start_ms"]):
            raise ValueError(f"Missing interval timeline for {machine}")

        for batch in label_windows(timeline, keys["origin_ms"]):
            chunk = staging / f"{machine}-{batch['horizon_minutes'][0]}m.parquet"
            connection.register("target_batch", {**keys, **batch})
            try:
                connection.sql("""
                    SELECT equipment_id, origin_ms,
                           make_timestamp(origin_ms * 1000) + INTERVAL '8 hours' AS origin_sgt,
                           trigger_type, issue_state, split, horizon_minutes, window_end_ms,
                           known_future_ms::BIGINT AS known_future_ms,
                           unscheduled_downtime_ms::BIGINT AS unscheduled_downtime_ms,
                           performance_loss_ms::BIGINT AS performance_loss_ms,
                           operational_downtime_ms::BIGINT AS operational_downtime_ms,
                           target::TINYINT AS target, outcome_status
                    FROM target_batch
                """).write_parquet(str(chunk), compression="zstd")
            finally:
                connection.unregister("target_batch")
            chunks.append(str(chunk))

    target_file = staging / TARGET_PATH.name
    connection.read_parquet(chunks).order("equipment_id, origin_ms, horizon_minutes").write_parquet(
        str(target_file), compression="zstd"
    )
    connection.register("stage_05_output", connection.read_parquet(str(target_file)))


def validate_targets(connection, origin_count):
    """Check origin keys, split membership, coverage and threshold consistency."""
    connection.execute("CREATE TEMP TABLE stage_05_split_bounds (split VARCHAR, start_ms BIGINT, end_ms BIGINT)")
    starts = [None, *(sgt_midnight_ms(end) for _, end in SPLIT_ENDS[:-1])]
    connection.executemany("INSERT INTO stage_05_split_bounds VALUES (?, ?, ?)", [
        (name, start, sgt_midnight_ms(end)) for (name, end), start in zip(SPLIT_ENDS, starts, strict=True)
    ])
    rows, keys, invalid = connection.execute("""
        WITH checked AS (
            SELECT t.*, s.end_ms AS split_end_ms, COALESCE(s.split, 'outside_study') AS expected_split,
                   t.horizon_minutes * 60000 AS horizon_ms,
                   o.origin_ms IS NULL OR t.origin_sgt IS DISTINCT FROM o.origin_sgt
                       OR t.issue_state IS DISTINCT FROM o.issue_state
                       OR t.trigger_type IS DISTINCT FROM o.trigger_type AS origin_mismatch
            FROM stage_05_output AS t
            LEFT JOIN stage_05_origins AS o USING (equipment_id, origin_ms)
            LEFT JOIN stage_05_split_bounds AS s
                ON (s.start_ms IS NULL OR t.origin_ms >= s.start_ms) AND t.origin_ms < s.end_ms
        ), rules AS (
            SELECT *,
                   CASE WHEN expected_split = 'outside_study' THEN 'outside_study'
                        WHEN window_end_ms > split_end_ms THEN 'crosses_partition'
                        WHEN known_future_ms = horizon_ms THEN 'labeled'
                        ELSE 'incomplete_future' END AS expected_status
            FROM checked
        )
        SELECT COUNT(*), COUNT(DISTINCT (equipment_id, origin_ms, horizon_minutes)),
               COUNT(*) FILTER (WHERE origin_mismatch OR horizon_minutes NOT IN (60, 120)
                   OR window_end_ms IS DISTINCT FROM origin_ms + horizon_ms
                   OR split IS DISTINCT FROM expected_split
                   OR outcome_status IS DISTINCT FROM expected_status
                   OR (expected_status = 'labeled' AND (
                       unscheduled_downtime_ms IS NULL OR performance_loss_ms IS NULL
                       OR unscheduled_downtime_ms < 0 OR performance_loss_ms < 0
                       OR operational_downtime_ms IS DISTINCT FROM unscheduled_downtime_ms + performance_loss_ms
                       OR operational_downtime_ms > horizon_ms
                       OR target IS DISTINCT FROM (operational_downtime_ms >= ?)::TINYINT))
                   OR (expected_status <> 'labeled' AND (
                       target IS NOT NULL OR unscheduled_downtime_ms IS NOT NULL
                       OR performance_loss_ms IS NOT NULL OR operational_downtime_ms IS NOT NULL))
                   OR (expected_status = 'incomplete_future' AND (
                       known_future_ms IS NULL OR known_future_ms < 0 OR known_future_ms >= horizon_ms))
                   OR (expected_status IN ('crosses_partition', 'outside_study') AND known_future_ms IS NOT NULL))
        FROM rules
    """, [TARGET_THRESHOLD_MS]).fetchone()
    if invalid or rows != keys or rows != origin_count * len(HORIZONS):
        raise ValueError(f"Target integrity failed for {rows} rows, {keys} unique keys, and {invalid} invalid rows")
    return {"rows": rows, "unique_keys": keys, "invalid_rows": invalid}


def summarize_targets(connection, root, staging):
    """Write exclusion and September sensitivity tables and measure replay coverage."""
    connection.execute("CREATE TEMP TABLE stage_05_thresholds AS SELECT UNNEST(?::INTEGER[]) AS threshold_minutes",
                       [list(THRESHOLDS)])
    connection.execute((root / AUDIT_SQL).read_text(encoding="utf-8"))
    outputs = {TARGET_PATH: connection.table("stage_05_output")}
    counts = connection.table("stage_05_label_counts").order(
        "horizon_minutes, split, equipment_id NULLS FIRST, issue_state NULLS FIRST, "
        "issue_group NULLS FIRST, trigger_type NULLS FIRST"
    )
    sensitivity = connection.table("stage_05_sensitivity").order("horizon_minutes, equipment_id, threshold_minutes")
    for path, relation in ((COUNTS_PATH, counts), (SENSITIVITY_PATH, sensitivity)):
        relation.write_csv(str(staging / path.name), header=True)
        outputs[path] = relation

    replay = connection.execute("""
        SELECT horizon_minutes, COUNT(*) AS origins, COUNT(target) AS labeled,
               COUNT(*) FILTER (WHERE split <> 'test') AS outside_test
        FROM stage_05_output
        WHERE origin_ms >= ? AND origin_ms < ?
        GROUP BY horizon_minutes ORDER BY horizon_minutes
    """, [sgt_midnight_ms(REPLAY_START), sgt_midnight_ms(REPLAY_END)])
    replay_columns = [column[0] for column in replay.description]
    replay_rows = [dict(zip(replay_columns, values)) for values in replay.fetchall()]
    if any(row["outside_test"] for row in replay_rows):
        raise ValueError("Replay origins must belong to the test split")

    return {
        "artifacts": {
            str(path): {"rows": relation.count("*").fetchone()[0], "columns": len(relation.columns),
                        "size_bytes": (staging / path.name).stat().st_size,
                        "sha256": file_digest(staging / path.name)}
            for path, relation in outputs.items()
        },
        "counts_by_split_and_horizon": query_records(connection, """
            SELECT * FROM stage_05_label_counts
            WHERE equipment_id IS NULL AND issue_state IS NULL AND issue_group IS NULL AND trigger_type IS NULL
            ORDER BY horizon_minutes, split
        """),
        "overlap_by_split_and_horizon": query_records(connection, """
            SELECT * FROM stage_05_window_overlap ORDER BY horizon_minutes, split
        """),
        "replay_outcomes": replay_rows,
    }


def run_build(root, output_root, *, start=None, end=None):
    """Publish the verified target bundle for the selected origin dates."""
    if start is not None and end is not None and start >= end:
        raise ValueError("Start must be before the exclusive end date")
    fingerprints = verified_inputs(root)
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-05-", dir=output_root) as directory:
        staging = Path(directory)
        config = {"threads": 4, "memory_limit": "1GB", "temp_directory": str(staging / "duckdb-spill")}
        with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config=config) as connection:
            origin_count = select_origins(connection, root / FEATURE_PATH, start, end)
            if not origin_count:
                raise ValueError("The selected dates have no Stage 04 origins")
            write_targets(connection, staging)
            integrity = validate_targets(connection, origin_count)
            measurements = summarize_targets(connection, root, staging)
        for path, fingerprint in fingerprints.items():
            if file_digest(root / path) != fingerprint:
                raise ValueError(f"{path} changed during target generation")

        audit = {
            "project": "Downtime Risk and Performance Loss Forecast",
            "stage": "05", "integrity": "Pass",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "input_sha256": {str(path): fingerprint for path, fingerprint in fingerprints.items()},
            "packages": {"duckdb": duckdb.__version__, "numpy": np.__version__},
            "start_sgt_inclusive": start.isoformat() if start is not None else None,
            "end_sgt_exclusive": end.isoformat() if end is not None else None,
            "split_ends_sgt_exclusive": {name: end.isoformat() for name, end in SPLIT_ENDS},
            "horizon_minutes": list(HORIZONS), "threshold_ms": TARGET_THRESHOLD_MS,
            "coverage_tolerance_ms": 0,
            "sensitivity_split": "validation", "sensitivity_threshold_minutes": list(THRESHOLDS),
            "origins": origin_count,
            **integrity, **measurements,
        }
        write_report(audit, staging / AUDIT_PATH.name)
        publish_outputs(staging, output_root, (TARGET_PATH, COUNTS_PATH, SENSITIVITY_PATH, AUDIT_PATH))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, help="First origin date in SGT, inclusive")
    parser.add_argument("--end", type=date.fromisoformat, help="Last origin date boundary in SGT, exclusive")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT, help="Root for generated labels and audits")
    args = parser.parse_args()
    output_root = (PROJECT_ROOT / args.output_root).resolve()
    try:
        audit = run_build(PROJECT_ROOT, output_root, start=args.start, end=args.end)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"Target build failed: {error}", file=sys.stderr)
        return 1
    print(f'Target integrity: {audit["integrity"]}')
    print(f'Forecast origins: {audit["origins"]:,}. Horizon outcomes: {audit["rows"]:,}.')
    for path in (TARGET_PATH, COUNTS_PATH, SENSITIVITY_PATH, AUDIT_PATH):
        print(output_root / path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
