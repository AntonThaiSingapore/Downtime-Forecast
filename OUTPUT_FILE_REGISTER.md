# Output file register

Update this register when a stage publishes a new artifact. Paths are relative to the project folder.

## Stage 03 generated outputs

Recorded generation **2026-12-19 15:42:22 UTC**. The source is [data/database/downtime_forecast.duckdb](data/database/downtime_forecast.duckdb), queried for the period before 2021-11-01 00:00 SGT. The [EDA runner](src/eda/run_eda.py) uses [aggregation SQL](SQL/stage_03_eda.sql), the [window audit](src/eda/window_audit.py), and [plotting code](src/eda/plots.py). Regenerate with `.venv/bin/python -m src.eda.run_eda`. These are local analytical and learning outputs for the portfolio. Deployment assets are created during the replay stage.

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open |
|---|---|---:|---|
| [machine_summary.csv](outputs/eda/stage_03/machine_summary.csv) | CSV, 5 × 14 | 1,026 | Operating states, coverage and utilization by machine. Open in VS Code or query in DuckDB. |
| [daily_metrics.csv](outputs/eda/stage_03/daily_metrics.csv) | CSV, 2,893 × 22 | 463,244 | Clipped daily exposure, counter and alarm metrics. Query in DuckDB. |
| [monthly_trends.csv](outputs/eda/stage_03/monthly_trends.csv) | CSV, 96 × 11 | 10,712 | Monthly observed state time, disruptions and coverage. Query in DuckDB. |
| [alarm_pareto.csv](outputs/eda/stage_03/alarm_pareto.csv) | CSV, 428 × 10 | 32,608 | Episode frequency, cumulative shares, recurrence and durations. Query in DuckDB. |
| [state_transitions.csv](outputs/eda/stage_03/state_transitions.csv) | CSV, 110 × 5 | 5,748 | Counts and shares by observed state pair. Open in VS Code or DuckDB. |
| [counter_quality.csv](outputs/eda/stage_03/counter_quality.csv) | CSV, 19 × 8 | 817 | Counter quality groups, ranges and measurements available before the cutoff. Open in VS Code. |
| [throughput.csv](outputs/eda/stage_03/throughput.csv) | CSV, 30 × 7 | 2,065 | Valid counter-pair hours and measured carton rates. Open in VS Code. |
| [target_coverage.csv](outputs/eda/stage_03/target_coverage.csv) | CSV, 252 × 11 | 16,951 | Origin eligibility and future coverage by machine, state, cadence and horizon. Query in DuckDB. |
| [target_sensitivity.csv](outputs/eda/stage_03/target_sensitivity.csv) | CSV, 180 × 10 | 14,271 | Covered-window positives across definitions, thresholds and forecast cadences. Query in DuckDB. |
| [daily_statistics.csv](outputs/eda/stage_03/daily_statistics.csv) | CSV, 30 × 16 | 6,831 | Mean, median, sample spread, percentiles and IQR screening by scope and metric. Open in VS Code. |
| [correlations.csv](outputs/eda/stage_03/correlations.csv) | CSV, 150 × 5 | 11,283 | Pearson associations and paired day counts. Query in DuckDB. |
| [alarm_pareto.png](outputs/charts/stage_03/alarm_pareto.png) | PNG | 81,133 | Fleet alarm rank and cumulative share. Open in a browser or VS Code. |
| [daily_patterns.png](outputs/charts/stage_03/daily_patterns.png) | PNG | 131,370 | Daily downtime distribution and indicator correlation matrix. Open in a browser or VS Code. |
| [monthly_operational_downtime.png](outputs/charts/stage_03/monthly_operational_downtime.png) | PNG | 125,343 | Monthly disruption share on observed time. Open in a browser or VS Code. |
| [state_mix.png](outputs/charts/stage_03/state_mix.png) | PNG | 44,579 | Recorded machine states and Unknown exposure. Open in a browser or VS Code. |
| [state_transitions.png](outputs/charts/stage_03/state_transitions.png) | PNG | 93,560 | Fleet transition matrix. Open in a browser or VS Code. |
| [target_sensitivity.png](outputs/charts/stage_03/target_sensitivity.png) | PNG | 96,270 | Comparison of the two target definitions and five thresholds. Open in a browser or VS Code. |
| [stage_03_eda_report.md](outputs/reports/stage_03_eda_report.md) | Markdown | 5,347 | Measured findings and interpretation of the charts. Open in VS Code Markdown Preview. |
| [stage_03_manifest.json](outputs/eda/stage_03_manifest.json) | JSON, 9 fields and 18 artifact entries | 4,321 | Source fingerprint, scope, versions, and generated file metadata. Open in VS Code. |

## Stage 02 generated outputs

All three files were generated on **2026-12-19 at 14:33:43 UTC** from the three CSVs listed below. The [Python builder](src/data_engineering/build_database.py) runs the [SQL schema](SQL/build_duckdb_tables.sql). Regenerate the files from the project root with `.venv/bin/python -m src.data_engineering.build_database`.

| Filename and location | Format and dimensions | Size at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [data/database/downtime_forecast.duckdb](data/database/downtime_forecast.duckdb) | DuckDB database, 11 tables and views. The validated table has 431,106 rows × 19 columns. | 99,627,008 bytes | Query the source, interval, coverage, alarm, and counter records in DbGate Desktop or WSL. | Local analytical database. Later export compact replay assets from it. |
| [data/processed/validated_intervals.parquet](data/processed/validated_intervals.parquet) | Zstandard-compressed Parquet, 431,106 rows × 19 columns. | 14,437,381 bytes | Query typed intervals with DuckDB `read_parquet` for a portable analytical input. | Local feature and analytical input. |
| [outputs/data_quality/stage_02_data_quality.json](outputs/data_quality/stage_02_data_quality.json) | JSON, 17 top-level fields. It lists three source files, database dimensions, checks and counts. | 6,670 bytes | Inspect integrity checks, coverage, reconciliation results, and artifact fingerprints in VS Code. | Local audit evidence. |

## Stage 01 generated output

| Property | Value |
|---|---|
| Filename and location | [stage_01_workspace_check.json](outputs/data_quality/stage_01_workspace_check.json) in `outputs/data_quality/` |
| Format and dimensions | JSON object with 6 top-level fields and 3 input entries |
| Purpose | Checks the expected file fingerprints, row and column counts, imputation counts, and five machine IDs. Records Python, package availability, and Git inspection. |
| Source datasets | `data/raw/raw_data_original.csv`, `data/raw/raw_data.csv`, `data/raw/sequences_1h_data.csv` |
| Generating code | [src/check_workspace.py](src/check_workspace.py) |
| Size at recorded generation | 5,593 bytes |
| Generation timestamp | 2026-12-19 12:39:46 UTC |
| Open and inspect | Open the JSON in VS Code and expand `inputs` and `environment`. |
| Reproduce | Run `.venv/bin/python -m src.check_workspace` from the project root. Regeneration records its new UTC timestamp. |
| Deployment use | Local development and reproducibility evidence. |

## Source files

| Filename and location | Purpose | How to open |
|---|---|---|
| [data/raw/raw_data_original.csv](data/raw/raw_data_original.csv) | Original input, 429,394 rows × 10 columns, 49,342,406 bytes. | Inspect sampled rows in VS Code or query locally. |
| [data/raw/raw_data.csv](data/raw/raw_data.csv) | Primary working snapshot, 431,106 rows × 12 columns, 53,240,370 bytes. | Inspect sampled rows in VS Code or query locally. |
| [data/raw/sequences_1h_data.csv](data/raw/sequences_1h_data.csv) | Reference, 23,376 rows × 164 columns, 11,663,660 bytes. | Inspect headers in VS Code or query locally. |

## Code and learning documents

| Filename and location | Purpose | How to open |
|---|---|---|
| [src/check_workspace.py](src/check_workspace.py) | Workspace inspection and report generation. | VS Code |
| [tests/test_workspace_check.py](tests/test_workspace_check.py) | Independent checks using small CSVs and a temporary report. | VS Code or the WSL test command |
| [SQL/calculate_output.sql](SQL/calculate_output.sql) | Derive signed carton changes from consecutive `po` readings. | VS Code and SQLite |
| [SQL/clean_output_outliers.sql](SQL/clean_output_outliers.sql) | Audit reviewed counter changes and produce the cleaned carton-output view. | VS Code and SQLite |
| [SQL/build_duckdb_tables.sql](SQL/build_duckdb_tables.sql) | Define the validated data and coverage, state, alarm, and counter views. | VS Code and DuckDB |
| [SQL/stage_02_examples.sql](SQL/stage_02_examples.sql) | Eight checked queries against the generated database. | VS Code and DbGate or DuckDB Python |
| [learning/00_LEARNING_GUIDE.md](learning/00_LEARNING_GUIDE.md) | Stage roadmap and independent competency checks. | VS Code Markdown Preview |
| [learning/01_PROJECT_SETUP.md](learning/01_PROJECT_SETUP.md) | Setup commands, walkthrough, exercises, and interview questions. | VS Code Markdown Preview |
| [docs/APPLICATION_ARCHITECTURE.md](docs/APPLICATION_ARCHITECTURE.md) | Planned architecture and folder map. | VS Code Markdown Preview |
| [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md) | Prior measured findings and Stage 01 integrity review. | VS Code Markdown Preview |
| [learning/04_SQL_AND_DUCKDB.md](learning/04_SQL_AND_DUCKDB.md) | DbGate instructions and independent SQL exercises. | VS Code Markdown Preview |
| [learning/05_DATA_ENGINEERING.md](learning/05_DATA_ENGINEERING.md) | Python build walkthrough, commands, calculations, and exercises. | VS Code Markdown Preview |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) and [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Data relationships, keys, fields, units, and provenance. | VS Code Markdown Preview |
| [docs/TEST_REPORT.md](docs/TEST_REPORT.md) | Verified Stage 02 tests and outstanding GUI check. | VS Code Markdown Preview |

Feature tables, model files, replay assets, application files, and deployment files will be added as they are produced and verified.
