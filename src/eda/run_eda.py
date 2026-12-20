"""Build Stage 03 aggregate tables, charts and evidence from the local DuckDB."""

import argparse
import csv
from datetime import date, datetime, timezone
from importlib import metadata
import os
from pathlib import Path
import sys
import tempfile

import duckdb

from src.check_workspace import PROJECT_ROOT, write_report
from src.data_engineering.build_database import DATABASE_PATH, file_digest, publish_outputs, query_records
from src.eda.analysis_report import render_report
from src.eda.daily_statistics import summarize_daily
from src.eda.window_audit import audit_windows
from src.time_windows import sgt_midnight_ms


TEST_START_SGT = date(2021, 11, 1)
EDA_SQL = Path("SQL/stage_03_eda.sql")
TABLE_DIR = Path("outputs/eda/stage_03")
CHART_DIR = Path("outputs/charts/stage_03")
REPORT_PATH = Path("outputs/reports/stage_03_eda_report.md")
MANIFEST_PATH = Path("outputs/eda/stage_03_manifest.json")
SQL_OUTPUTS = {
    "machine_summary": "SELECT * FROM eda_machine_summary ORDER BY equipment_id",
    "daily_metrics": "SELECT * FROM eda_daily ORDER BY equipment_id, day_sgt",
    "monthly_trends": "SELECT * FROM eda_monthly_trends ORDER BY equipment_id, month_sgt",
    "alarm_pareto": "SELECT * FROM eda_alarm_pareto ORDER BY equipment_id, frequency_rank",
    "state_transitions": "SELECT * FROM eda_transitions ORDER BY equipment_id, previous_state, new_state",
    "counter_quality": "SELECT * FROM eda_counter_quality ORDER BY equipment_id, counter_quality",
    "throughput": "SELECT * FROM eda_throughput ORDER BY equipment_id, preceding_state",
}


def validate_results(tables):
    """Verify duration and target counts before exporting an analysis."""
    if not tables["machine_summary"]:
        raise ValueError("The selected cutoff leaves no machine exposure to analyze")
    state_columns = ("production_ms", "idle_ms", "scheduled_ms", "unscheduled_ms", "performance_loss_ms")
    daily_totals = {
        column: sum(row[column] for row in tables["daily_metrics"])
        for column in ("exposure_ms", *state_columns, "operational_ms")
    }
    for column, daily_sum in daily_totals.items():
        if daily_sum != sum(row[column] for row in tables["machine_summary"]):
            raise ValueError(f"Daily and machine totals disagree for {column}")
    for row in tables["machine_summary"]:
        if sum(row[column] for column in state_columns) != row["exposure_ms"]:
            raise ValueError(f'State durations do not sum to exposure for {row["equipment_id"]}')
        if row["operational_ms"] != row["unscheduled_ms"] + row["performance_loss_ms"]:
            raise ValueError(f'Combined downtime disagrees for {row["equipment_id"]}')

    denominators = {}
    for row in tables["target_coverage"]:
        if row["unknown_at_issue"] + row["crosses_cutoff"] + row["unknown_future"] + row["covered"] != row["candidates"]:
            raise ValueError("Window exclusion counts fail to partition the candidates")
        if row["issue_state"] == "all":
            denominators[row["equipment_id"], row["cadence"], row["horizon_minutes"]] = row["covered"]

    previous = {}
    for row in sorted(tables["target_sensitivity"], key=lambda r: (
        r["equipment_id"], r["cadence"], r["horizon_minutes"], r["threshold_minutes"],
    )):
        key = row["equipment_id"], row["cadence"], row["horizon_minutes"]
        if row["covered"] != denominators[key]:
            raise ValueError("Sensitivity results use a different coverage denominator")
        old, combined = row["downtime_only_positive"], row["combined_positive"]
        if not 0 <= old <= combined <= row["covered"]:
            raise ValueError("Downtime-only and combined positives violate the subset relationship")
        if key in previous and (old > previous[key][0] or combined > previous[key][1]):
            raise ValueError("Raising the duration threshold increased the positive count")
        previous[key] = old, combined


def build_tables(root: Path, cutoff_ms: int):
    """Run analysis queries in a private read-only database connection."""
    with duckdb.connect(str(root / DATABASE_PATH), read_only=True, config={"threads": 4}) as connection:
        connection.execute("SET TimeZone = 'UTC'")
        connection.execute("CREATE TEMP TABLE eda_settings AS SELECT ?::BIGINT AS end_ms", [cutoff_ms])
        connection.execute((root / EDA_SQL).read_text(encoding="utf-8"))
        tables = {name: query_records(connection, sql) for name, sql in SQL_OUTPUTS.items()}
        clipped_ms = connection.execute("SELECT SUM(end_ms - start_ms) FROM eda_spans").fetchone()[0]
        if clipped_ms != sum(row["exposure_ms"] for row in tables["daily_metrics"]):
            raise ValueError("Daily clipping changed the total duration")
        tables["target_coverage"], tables["target_sensitivity"] = audit_windows(connection, cutoff_ms)
    tables["daily_statistics"], tables["correlations"] = summarize_daily(tables["daily_metrics"])
    validate_results(tables)
    return tables


def export_tables(tables, staging: Path):
    """Write aggregates with a header and register the CSV dimensions."""
    outputs = {}
    for name, rows in tables.items():
        if not rows:
            raise ValueError(f"No rows for {name}. Choose a cutoff with machine history.")
        path = TABLE_DIR / f"{name}.csv"
        with (staging / path.name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        outputs[path] = {"format": "CSV", "rows": len(rows), "columns": len(rows[0])}
    return outputs


def run_analysis(root: Path, output_root: Path, cutoff_date: date):
    """Generate a checked bundle of offline EDA outputs."""
    if cutoff_date > TEST_START_SGT:
        raise ValueError(f"Choose an exclusive SGT cutoff of {TEST_START_SGT} or earlier for development EDA")
    fingerprint = file_digest(root / DATABASE_PATH)
    tables = build_tables(root, sgt_midnight_ms(cutoff_date))

    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-03-", dir=output_root) as directory:
        staging = Path(directory)
        outputs = export_tables(tables, staging)

        # Keep the font cache inside the project interpreter when using the WSL virtual environment.
        if sys.prefix != sys.base_prefix:
            os.environ.setdefault("MPLCONFIGDIR", str(Path(sys.prefix) / ".matplotlib"))
        # Keep the plotting dependency out of imports used by the table tests.
        from src.eda.plots import draw_charts

        draw_charts(tables, staging)
        for chart in sorted(staging.glob("*.png")):
            outputs[CHART_DIR / chart.name] = {"format": "PNG"}
        (staging / REPORT_PATH.name).write_text(render_report(tables, cutoff_date), encoding="utf-8")
        outputs[REPORT_PATH] = {"format": "Markdown"}
        if file_digest(root / DATABASE_PATH) != fingerprint:
            raise ValueError("The source database changed while the analysis was running")

        manifest = {
            "project": "Downtime Risk and Performance Loss Forecast",
            "stage": "03",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "end_sgt_exclusive": cutoff_date.isoformat(),
            "source_database": str(DATABASE_PATH),
            "source_sha256": fingerprint,
            "state_policy": "Use raw_data.csv states and the confirmed idle intervals from machine_states.",
            "integrity": "Pass",
            "packages": {name: metadata.version(name) for name in ("duckdb", "numpy", "matplotlib")},
            "outputs": {
                str(path): {
                    **info, "size_bytes": (staging / path.name).stat().st_size,
                    "sha256": file_digest(staging / path.name),
                }
                for path, info in outputs.items()
            },
        }
        write_report(manifest, staging / MANIFEST_PATH.name)
        publish_outputs(staging, output_root, (*outputs, MANIFEST_PATH))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", type=date.fromisoformat, default=TEST_START_SGT, help="Exclusive SGT date, YYYY-MM-DD")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT, help="Root for generated analysis files")
    args = parser.parse_args()
    output_root = (PROJECT_ROOT / args.output_root).resolve()
    try:
        result = run_analysis(PROJECT_ROOT, output_root, args.end)
    except (OSError, ValueError, duckdb.Error) as error:
        print(f"Stage 03 failed: {error}", file=sys.stderr)
        return 1
    print(f'EDA integrity: {result["integrity"]}')
    print(f'Data scope ends at {result["end_sgt_exclusive"]} 00:00 SGT')
    print(output_root / REPORT_PATH)
    print(output_root / MANIFEST_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
