"""Verify the Stage 01 workspace and write a reproducible JSON report."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = Path("outputs/data_quality/stage_01_workspace_check.json")
MACHINES = ["s_1", "s_2", "s_3", "s_4", "s_5"]
EXPECTED_INPUTS = {
    "data/raw/raw_data_original.csv": {
        "rows": 429_394,
        "columns": 10,
        "imputed_rows": 0,
        "sha256": "b52561a399d714aa3b084520d6bf86d66c1d2f010fc8cbe1d85b2332806fcb72",
    },
    "data/raw/raw_data.csv": {
        "rows": 431_106,
        "columns": 12,
        "imputed_rows": 1_716,
        "sha256": "c5936792aba8cd819884b3ebea42838ab68eb683cdfa3900faaf0776bcbfedb2",
    },
    "data/raw/sequences_1h_data.csv": {
        "rows": 23_376,
        "columns": 164,
        "imputed_rows": 0,
        "sha256": "3488092fa9ec552967f8851df25c1d51fefa60be21091d4bfca342ed4c002691",
    },
}
PLANNED_PACKAGES = ("numpy", "pandas", "duckdb", "pyarrow", "scikit-learn", "xgboost", "shap")


def inspect_csv(path: Path) -> dict:
    """Count data rows and collect source facts without changing the input."""
    with path.open("rb") as source:
        fingerprint = hashlib.file_digest(source, "sha256").hexdigest()

    row_count = 0
    imputed_count = 0
    machines = set()
    with path.open(newline="", encoding="utf-8-sig") as source:
        rows = csv.reader(source)
        header = next(rows, [])
        if len(set(header)) != len(header) or "equipment_ID" not in header:
            raise ValueError(f"{path.name}: expected unique columns including equipment_ID")
        machine_index = header.index("equipment_ID")
        imputed_index = header.index("is_imputed") if "is_imputed" in header else None

        # The CSV header occupies line 1. The first data record is on line 2.
        for line, row in enumerate(rows, start=2):
            if len(row) != len(header):
                raise ValueError(f"{path.name} line {line}: expected {len(header)} fields, found {len(row)}")
            machines.add(row[machine_index])
            row_count += 1
            if imputed_index is not None:
                flag = row[imputed_index]
                if flag not in {"true", "false"}:
                    raise ValueError(f"{path.name} line {line}: invalid is_imputed value {flag!r}")
                imputed_count += flag == "true"

    return {
        "rows": row_count,
        "columns": len(header),
        "column_names": header,
        "machines": sorted(machines),
        "imputed_rows": imputed_count,
        "size_bytes": path.stat().st_size,
        "sha256": fingerprint,
    }


def inspect_environment(root: Path) -> dict:
    """Record the interpreter, package availability and read-only Git status."""
    packages = {}
    for package in PLANNED_PACKAGES:
        try:
            packages[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            packages[package] = None

    git_status = {"available": False, "repository_readable": False, "detail": "Git is unavailable"}
    if shutil.which("git") is not None:
        result = subprocess.run(
            ["git", "--no-optional-locks", "status", "--short", "--branch"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        git_status = {
            "available": True,
            "repository_readable": result.returncode == 0,
            "detail": (result.stdout if result.returncode == 0 else result.stderr).strip(),
        }

    return {
        "python": platform.python_version(),
        "virtual_environment": sys.prefix != sys.base_prefix,
        "sqlite": sqlite3.sqlite_version,
        "platform": platform.system(),
        "packages": packages,
        "git": git_status,
    }


def build_report(root: Path) -> dict:
    """Compare the input inventory with the verified Stage 01 baseline."""
    inputs = {}
    for relative_path, expected in EXPECTED_INPUTS.items():
        details = inspect_csv(root / relative_path)
        details["differences"] = {
            key: {"expected": value, "actual": details[key]}
            for key, value in {**expected, "machines": MACHINES}.items()
            if details[key] != value
        }
        details["status"] = "Fail" if details["differences"] else "Pass"
        inputs[relative_path] = details

    return {
        "project": "Downtime Risk and Performance Loss Forecast",
        "stage": "01",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_integrity": "Pass" if all(item["status"] == "Pass" for item in inputs.values()) else "Fail",
        "inputs": inputs,
        "environment": inspect_environment(root),
    }


def write_report(report: dict, destination: Path) -> None:
    """Prepare a complete JSON file before replacing the report at its destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".workspace-check-", dir=destination.parent) as directory:
        temporary = Path(directory) / destination.name
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="JSON output path")
    options = parser.parse_args()
    if options.report.suffix.lower() != ".json":
        parser.error("--report must be a .json file")
    destination = PROJECT_ROOT / options.report

    try:
        report = build_report(PROJECT_ROOT)
        write_report(report, destination)
    except (OSError, ValueError) as error:
        print(f"Workspace check failed: {error}", file=sys.stderr)
        return 1

    for path, details in report["inputs"].items():
        print(f'{details["status"]:4}  {path}  {details["rows"]:,} rows × {details["columns"]} columns')
    print(f'Input integrity: {report["input_integrity"]}')
    print(f"Report: {destination}")
    return 0 if report["input_integrity"] == "Pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
