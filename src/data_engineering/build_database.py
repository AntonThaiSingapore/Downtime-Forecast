"""Build and verify the local Stage 02 database, Parquet file and audit report."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import os
from pathlib import Path
import sys
import tempfile

import duckdb

from src.check_workspace import EXPECTED_INPUTS, MACHINES, PROJECT_ROOT, inspect_csv, write_report


SOURCE_TABLES = {
    "raw_intervals": "data/raw/raw_data.csv",
    "original_intervals": "data/raw/raw_data_original.csv",
    "hourly_reference": "data/raw/sequences_1h_data.csv",
}
SCHEMA_SQL = Path("SQL/build_duckdb_tables.sql")
DATABASE_PATH = Path("data/database/downtime_forecast.duckdb")
PARQUET_PATH = Path("data/processed/validated_intervals.parquet")
REPORT_PATH = Path("outputs/data_quality/stage_02_data_quality.json")
TABLES = (
    "source_files", "raw_intervals", "original_intervals", "hourly_reference",
    "validated_intervals", "observation_coverage", "machine_states", "state_transitions",
    "alarm_events", "production_counters", "machine_summary",
)


def load_sources(connection: duckdb.DuckDBPyConnection, root: Path) -> list[dict]:
    """Match the Stage 01 snapshots and give each CSV record a stable source line."""
    sources = []
    connection.execute("""
        CREATE TABLE source_files (
            table_name VARCHAR PRIMARY KEY, relative_path VARCHAR, sha256 VARCHAR,
            rows BIGINT, columns INTEGER, size_bytes BIGINT
        )
    """)
    for table, relative_path in SOURCE_TABLES.items():
        path = root / relative_path
        details = inspect_csv(path)
        expected = {**EXPECTED_INPUTS[relative_path], "machines": MACHINES}
        for key, value in expected.items():
            if details[key] != value:
                raise ValueError(f"{relative_path}: {key} differs from the Stage 01 baseline")

        # Keep source fields as text. Number records before any join or aggregation.
        connection.execute(f"""
            CREATE TABLE {table} AS
            SELECT ROW_NUMBER() OVER () + 1 AS csv_line, *
            FROM read_csv(?, delim = ',', header = true, all_varchar = true, parallel = false)
        """, [str(path)])
        connection.execute(f"ALTER TABLE {table} ADD PRIMARY KEY (csv_line)")
        if connection.table(table).count("*").fetchone()[0] != details["rows"]:
            raise ValueError(f"{relative_path}: SQL import row count differs from the CSV")
        source = {
            "table_name": table, "relative_path": relative_path, "sha256": details["sha256"],
            "rows": details["rows"], "columns": details["columns"], "size_bytes": details["size_bytes"],
        }
        connection.execute("INSERT INTO source_files VALUES (?, ?, ?, ?, ?, ?)", list(source.values()))
        sources.append(source)
    return sources


def invalid_row_counts(connection: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Return zero for every integrity check that passes."""
    cursor = connection.execute("""
        WITH interval_order AS (
            SELECT start_ms, MAX(end_ms) OVER (
                PARTITION BY equipment_id ORDER BY start_ms
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) AS previous_latest_end_ms
            FROM validated_intervals
        )
        SELECT
            (SELECT COUNT(*) FROM validated_intervals
             WHERE end_ms <= start_ms OR start_ms IS NULL OR end_ms IS NULL
                OR logged_state NOT IN ('production', 'idle', 'scheduled_downtime', 'downtime', 'performance_loss')
                OR logged_state IS NULL) AS invalid_interval,
            (SELECT COUNT(*) FROM validated_intervals
             WHERE epoch_ms(TRY_CAST(source_interval_start AS TIMESTAMPTZ)) IS DISTINCT FROM start_ms
                OR ABS(reported_elapsed_ms - duration_ms) > 1
                OR reported_elapsed_ms IS NULL OR reported_elapsed_ms <= 0) AS timestamp_or_duration_mismatch,
            (SELECT COUNT(*) FROM interval_order WHERE previous_latest_end_ms > start_ms) AS overlap,
            (SELECT COUNT(*) FROM validated_intervals AS v
             JOIN raw_intervals AS r USING (csv_line)
             LEFT JOIN original_intervals AS o ON o.csv_line = v.original_csv_line
             WHERE NOT v.is_imputed AND (
                 o.csv_line IS NULL OR
                 ROW(r.interval_start, r.equipment_ID, r.alarm, r.type, r."start", r."end",
                     r.elapsed, r.pi, r.po, r.speed) IS DISTINCT FROM
                 ROW(o.interval_start, o.equipment_ID, o.alarm, o.type, o."start", o."end",
                     o.elapsed, o.pi, o.po, o.speed)
             )) AS original_row_mismatch,
            (SELECT COUNT(*) FROM machine_states
             WHERE (coverage = 'observed') IS DISTINCT FROM (state <> 'Unknown')) AS inconsistent_state,
            (SELECT COUNT(*) FROM machine_summary
             WHERE exposure_ms <> last_end_ms - first_start_ms
                OR exposure_ms <> observed_ms + imputed_ms + uncovered_ms
                OR observed_ms <> production_ms + idle_ms + scheduled_downtime_ms
                                  + unscheduled_downtime_ms + performance_loss_ms) AS incomplete_partition,
            (SELECT COUNT(*) FROM production_counters
             WHERE stored_output IS DISTINCT FROM (
                 CASE WHEN previous_csv_line IS NULL THEN 0 ELSE raw_output_delta END
             )) AS stored_output_mismatch,
            (SELECT COUNT(*) FROM production_counters
             WHERE counter_quality = 'valid' AND (input_delta < 0 OR output_delta < 0
                OR available_at_ms IS DISTINCT FROM end_ms)) AS invalid_counter_delta
    """)
    return dict(zip((column[0] for column in cursor.description), cursor.fetchone()))


def query_records(connection: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    """Turn a query result into named records for the JSON audit."""
    result = connection.execute(sql)
    names = [column[0] for column in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def audit_database(connection: duckdb.DuckDBPyConnection) -> dict:
    """Verify the derived data and record measured counts for independent checks."""
    checks = invalid_row_counts(connection)
    if any(checks.values()):
        failures = ", ".join(f"{name}={count}" for name, count in checks.items() if count)
        raise ValueError(f"Stage 02 integrity checks failed: {failures}")
    return {
        "integrity": "Pass",
        "invalid_row_counts": checks,
        "tables": {
            name: {
                "rows": connection.table(name).count("*").fetchone()[0],
                "columns": len(connection.table(name).columns),
            }
            for name in TABLES
        },
        "coverage": query_records(connection, """
            SELECT coverage, COUNT(*) AS intervals, SUM(duration_ms) AS duration_ms
            FROM observation_coverage GROUP BY coverage ORDER BY coverage
        """),
        "replay_coverage": query_records(connection, """
            WITH replay_window AS (
                SELECT epoch_ms(TIMESTAMP '2021-11-30 16:00:00') AS left_ms,
                       epoch_ms(TIMESTAMP '2021-12-10 16:00:00') AS right_ms
            )
            SELECT equipment_id, coverage, COUNT(*) AS intervals,
                   SUM(overlap_ms(start_ms, end_ms, left_ms, right_ms)) AS duration_ms
            FROM observation_coverage CROSS JOIN replay_window
            WHERE start_ms < right_ms AND end_ms > left_ms
            GROUP BY equipment_id, coverage ORDER BY equipment_id, coverage
        """),
        "counter_quality": query_records(connection, """
            SELECT equipment_id, counter_quality, COUNT(*) AS intervals
            FROM production_counters GROUP BY equipment_id, counter_quality
            ORDER BY equipment_id, counter_quality
        """),
        "reviewed_counter_exclusions": query_records(connection, """
            SELECT equipment_id, COUNT(*) AS rows
            FROM production_counters WHERE reviewed_output_exclusion
            GROUP BY equipment_id ORDER BY equipment_id
        """),
        "elapsed_rounding_differences": connection.execute("""
            SELECT COUNT(*) FROM validated_intervals WHERE duration_ms <> reported_elapsed_ms
        """).fetchone()[0],
        "hourly_reference_reconciliation": query_records(connection, """
            WITH original_start_hours AS (
                SELECT DISTINCT equipment_ID, DATE_TRUNC('hour', CAST(interval_start AS TIMESTAMP)) AS hour_utc
                FROM original_intervals
            )
            SELECT COUNT(*) AS reference_rows,
                   COUNT(h.hour_utc) AS rows_matching_an_original_machine_hour
            FROM hourly_reference AS r
            LEFT JOIN original_start_hours AS h
              ON r.equipment_ID = h.equipment_ID AND CAST(r.interval_start AS TIMESTAMP) = h.hour_utc
        """)[0],
    }


def file_digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def publish_outputs(staging: Path, output_root: Path, paths: tuple[Path, ...]) -> None:
    """Replace the checked artifacts as a group and restore the prior files on a write error."""
    # A directory lock serializes competing builds under the same WSL output root.
    lock = os.open(output_root, os.O_RDONLY)
    backups = {}
    replaced = []
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for index, relative in enumerate(paths):
            destination = output_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                backup = staging / f"previous-{index}"
                os.link(destination, backup)
                backups[destination] = backup
        for relative in paths:
            destination = output_root / relative
            (staging / relative.name).replace(destination)
            replaced.append(destination)
    except OSError:
        for destination in reversed(replaced):
            if destination in backups:
                backups[destination].replace(destination)
            else:
                destination.unlink()
        raise
    finally:
        os.close(lock)


def build_database(root: Path, output_root: Path, threads: int = 4) -> dict:
    """Build the requested outputs from verified input files."""
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-02-build-", dir=output_root) as directory:
        staging = Path(directory)
        db_path = staging / DATABASE_PATH.name
        parquet_path = staging / PARQUET_PATH.name
        config = {"storage_compatibility_version": "v1.0.0", "threads": threads, "preserve_insertion_order": True}
        with duckdb.connect(str(db_path), config=config) as connection:
            connection.execute("SET TimeZone = 'UTC'")
            sources = load_sources(connection, root)
            connection.execute((root / SCHEMA_SQL).read_text(encoding="utf-8"))
            measurements = audit_database(connection)
            connection.execute("""
                COPY (SELECT * FROM validated_intervals ORDER BY equipment_id, start_ms)
                TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
            """, [str(parquet_path)])
            parquet_rows = connection.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(parquet_path)]).fetchone()[0]
            if parquet_rows != measurements["tables"]["validated_intervals"]["rows"]:
                raise ValueError("Parquet row count differs from validated_intervals")

        for source in sources:
            if file_digest(root / source["relative_path"]) != source["sha256"]:
                raise ValueError(f'{source["relative_path"]} changed during the database build')
        report = {
            "project": "Downtime Risk and Performance Loss Forecast",
            "stage": "02",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duckdb_version": duckdb.__version__,
            "storage_compatibility": config["storage_compatibility_version"],
            "timestamp_rule": "Round Unix seconds to the nearest millisecond. Zero gap bridging.",
            "inputs": sources,
            "artifacts": {
                str(path): {"size_bytes": (staging / path.name).stat().st_size,
                            "sha256": file_digest(staging / path.name)}
                for path in (DATABASE_PATH, PARQUET_PATH)
            },
            **measurements,
        }
        write_report(report, staging / REPORT_PATH.name)
        publish_outputs(staging, output_root, (DATABASE_PATH, PARQUET_PATH, REPORT_PATH))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT, help="Root for the three generated artifacts")
    parser.add_argument("--threads", type=int, default=4, help="DuckDB worker threads")
    options = parser.parse_args()
    if options.threads < 1:
        parser.error("--threads must be at least 1")
    output_root = (PROJECT_ROOT / options.output_root).resolve()
    try:
        result = build_database(PROJECT_ROOT, output_root, options.threads)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"Database build failed: {error}", file=sys.stderr)
        return 1
    print(f'Data integrity: {result["integrity"]}')
    print(f'Validated intervals: {result["tables"]["validated_intervals"]["rows"]:,}')
    for path in (DATABASE_PATH, PARQUET_PATH, REPORT_PATH):
        print(output_root / path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
