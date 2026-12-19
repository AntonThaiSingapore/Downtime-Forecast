# Project progress

Project: **Downtime Risk and Performance Loss Forecast**, Showcase 02 by Anton Thai.

Review point: **Stage 03 complete on 2026-12-19. Stage 04 awaits Anton's confirmation.**

| Stage | Work | Status and evidence |
|---|---|---|
| 01 | Workspace inspection and project setup | **Complete.** Isolated Python environment, 3 verified input files, 4 passing unit tests, verified SQLite counter queries, and initial teaching and project records. |
| 02 | Data engineering and DuckDB | **Complete.** Built the local database, typed Parquet, audit, six new tests, and eight verified SQL examples. |
| 03 | Exploratory data analysis | **Complete.** Eleven tables, six charts, a pre-test comparison of both targets, and six new analytical tests. |
| 04 | Feature engineering | Pending review. The specification defines as-of inputs and the proposed lookbacks. |
| 05 | Forecast target engineering | Pending. Rebuild both horizon labels using combined operational downtime. |
| 06 | Machine Learning training | Pending. Fit baselines and candidate models after feature and target verification. |
| 07 | Model validation and comparison | Pending. Select and freeze the model, calibration, and alert policy before independent testing. |
| 08 | Explainable AI and anomaly detection | Pending. Produce model explanations and separate unusual-pattern scores. |
| 09 | Dashboard development | Pending. Develop the desktop-first site using verified artifacts. |
| 10 | Historical replay | Pending. Use the independent December 1–10 period. |
| 11 | Industrial AI Copilot | Pending. Implement evidence tools and a deterministic fallback. |
| 12 | Integration testing | Pending. Verify replay, data, API, and frontend behaviour together. |
| 13 | GitHub and Vercel deployment | Pending. Git access, published project configuration, and external actions require review at that stage. |
| 14 | Final documentation and portfolio integration | Pending. Record measured results, screenshots, and portfolio status when available. |

## Stage 01 handoff

- **Completed work and files.** Inspected the workspace, created `.venv`, and added [check_workspace.py](src/check_workspace.py), [its tests](tests/test_workspace_check.py), [project specifications](PROJECT_SPEC.md), [architecture](docs/APPLICATION_ARCHITECTURE.md), [data quality notes](docs/DATA_QUALITY_REPORT.md), [persistent instructions](AGENTS.md), requirements, Git ignore rules, and the tracking documents.
- **Generated output.** [Stage 01 workspace check](outputs/data_quality/stage_01_workspace_check.json) records actual input counts, checks, and runtime details. [Output register](OUTPUT_FILE_REGISTER.md)
- **Learning.** Read the [roadmap](learning/00_LEARNING_GUIDE.md), then work through the [setup lesson](learning/01_PROJECT_SETUP.md), its independent exercises, and the interview questions.
- **Decisions.** Preserve the three raw snapshots and the uppercase `SQL/` folder. Use combined unscheduled downtime and performance loss. Treat imputed time as Unknown observation coverage. [Decision log](DECISION_LOG.md)
- **Setup findings.** The project uses Python 3.14.6 in `.venv`. Git 2.53.0 is present. Git reports no usable repository in this session and the visible `.git` directory is read-only. DuckDB installation and DBGate connection verification belong to Stage 02.
- **Next step.** After confirmation, build a DuckDB data-ingestion lesson with verified source, state, counter, and coverage tables. Compare the interval counts and selected real machine rows against the Stage 01 baseline.

| Stage 01 check | Result | Evidence |
|---|---|---|
| Local Python virtual environment and package integrity | Pass | Python 3.14.6, `pip check` |
| CSV fingerprints, field counts, and machine identifiers | Pass | 3 of 3 checks in the workspace report |
| Workspace checker unit tests | Pass | 4 of 4 tests |
| Existing SQLite carton-output and cleaning SQL | Pass | 78 scoped exclusions and the expected `s_2` and `s_4` totals |
| Git repository readability | Fail | Git reports no usable repository in the workspace session |
| DuckDB, feature labels, ML, webpage, replay, and deployment checks during Stage 01 | Not Run | The Stage 02 results are below |

## Stage 02 handoff

- **Completed work.** Installed DuckDB 1.5.6 into the project `.venv`. Imported the working, original and reference CSVs. Validated state and counter rows, built coverage, alarms and transitions, and exported a typed interval dataset.
- **Code.** [Python builder](src/data_engineering/build_database.py), [DuckDB schema](SQL/build_duckdb_tables.sql), and [practice queries](SQL/stage_02_examples.sql).
- **Outputs.** [DuckDB file](data/database/downtime_forecast.duckdb), [validated interval Parquet](data/processed/validated_intervals.parquet), [data quality audit](outputs/data_quality/stage_02_data_quality.json), and [output register](OUTPUT_FILE_REGISTER.md).
- **Decisions.** Use integer milliseconds and the source half-open interval boundaries. Treat imputed and uncovered spans as Unknown. Treat known counter discontinuities and unreliable neighbouring readings as unavailable, and use interval closure as the conservative counter availability time. [Decision log](DECISION_LOG.md)
- **Learning.** Run the build and tests from WSL, practise [SQL in DbGate](learning/04_SQL_AND_DUCKDB.md), and verify the [data engineering lesson](learning/05_DATA_ENGINEERING.md) before progressing.
- **Outstanding setup.** DbGate Desktop was unavailable for an interactive connection test in this WSL session. All local query examples passed through the DuckDB Python client. [Test report](docs/TEST_REPORT.md)
- **Next step.** After review, use the verified DuckDB tables to build the Stage 03 state-duration, downtime, performance-loss, alarm, and throughput analyses.

| Stage 02 check | Result | Evidence |
|---|---|---|
| Reproducible CSV loading and validated coverage | Pass | 431,106 typed intervals and four uncovered spans |
| Stage 01 and Stage 02 automated tests | Pass | Ten tests |
| Real-data integrity checks and Parquet reconciliation | Pass | Eight zero-failure criteria and matching typed interval rows |
| SQL practice queries | Pass | Eight examples executed on the database |
| DbGate Desktop | Not Run | WSL query and desktop inspection instructions are supplied |

## Stage 03 handoff

- **Completed work.** Ran the read-only EDA on the Stage 02 database before 2021-11-01 00:00 SGT. Measured state shares, coverage, combined operational downtime, alarm frequency and duration, recurrence, transitions, counter quality, throughput, calendar trends, daily statistics, and correlations.
- **Target audit.** Compared downtime-only and combined operational downtime across 60- and 120-minute windows at 5, 10, 15, 20 and 30 minutes. The same complete windows support both definitions. Compared scheduled, event, and deduplicated hybrid origins and reported future coverage by issue state.
- **Measured finding.** At 10 minutes, scheduled-window positive shares rose from 14.18% to 40.80% for one hour and from 29.59% to 61.52% for two hours. The test period stays outside this exploratory comparison.
- **Code.** [EDA runner](src/eda/run_eda.py), [aggregation SQL](SQL/stage_03_eda.sql), [window audit](src/eda/window_audit.py), [statistics](src/eda/daily_statistics.py), and [charts](src/eda/plots.py).
- **Outputs.** [EDA report](outputs/reports/stage_03_eda_report.md), [manifest](outputs/eda/stage_03_manifest.json), and [register](OUTPUT_FILE_REGISTER.md).
- **Learning.** [EDA and statistics lesson](learning/06_EDA_AND_STATISTICS.md) uses actual machine-day statistics, SQL to verify one covered window, and exercises for changing the analysis date.
- **Next step.** After review, Stage 04 builds point-in-time historical feature inputs. The Stage 03 aggregates are evidence for planning. Stage 05 builds the formal labels and split rules.

| Stage 03 check | Result | Evidence |
|---|---|---|
| Daily clipping and machine totals reconcile | Pass | Equal duration totals in integer milliseconds |
| Horizon coverage, target inclusion and threshold monotonicity | Pass | Actual EDA validation and synthetic boundary checks |
| Cumulative durations, alarm-only triggers and summary statistics | Pass | Six Stage 03 tests and ten earlier tests |
| Separate earlier-cutoff build | Pass | 135,832 covered scheduled one-hour windows before October, compared with 147,102 in the main run |
| Generated output inventory | Pass | Eleven CSVs, six PNGs, report, and manifest |
