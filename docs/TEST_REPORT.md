# Test report

## Stage 03 exploratory data analysis

| Check | Result | Evidence |
|---|---|---|
| Setup and data engineering regressions | Pass | Ten earlier tests. |
| Half-open accumulation, independent horizon coverage, and threshold equality | Pass | Hand calculations in [test_eda.py](../tests/test_eda.py). |
| Event deduplication, missing-value statistics, and protected test cutoff | Pass | Stage 03 fixtures, six new tests total. |
| Real-data daily duration, state coverage, and target totals | Pass | The EDA runner verified conservation of durations and partitioning of candidate windows. |
| Earlier-cutoff regeneration | Pass | The separate run before 2021-10-01 produced 135,832 covered scheduled one-hour windows. |
| Generated charts and data tables | Pass | [Manifest](../outputs/eda/stage_03_manifest.json) records the files and fingerprints. |
| Fitted forecasting models, application, and deployment | Not Run | Later stages. |

Run `.venv/bin/python -m unittest discover -s tests -v`. Six Stage 03 checks and ten earlier tests pass.

## Stage 02 data engineering

| Check | Result | Evidence |
|---|---|---|
| Stage 01 workspace checker regressions | Pass | Four existing unit tests. |
| Timestamp precision, uncovered spans, clipping, and combined downtime | Pass | Fixture checks in [test_data_engineering.py](../tests/test_data_engineering.py). |
| Previous-counter alignment, reset masking, alarm episodes, and transitions | Pass | Fixture checks use both valid and unavailable rows. |
| Real CSV import and source-row provenance | Pass | Eight measured integrity checks have zero invalid rows. [Audit report](../outputs/data_quality/stage_02_data_quality.json) |
| Exported Parquet versus validated interval table | Pass | All 431,106 rows reconciled against the database. |
| Eight project SQL examples | Pass | Read-only DuckDB connection, including the worked 20-second window and reset example. |
| DbGate Desktop interaction | Not Run | Desktop instructions and matching verified SQL are in the [SQL lesson](../learning/04_SQL_AND_DUCKDB.md). |
| Forecast labels, models, replay, and application | Not Run | Scheduled in later stages. |

Run `.venv/bin/python -m unittest discover -s tests -v` from the workspace. The run reports ten passing tests. Record the test name, file, expected result, and actual result when diagnosing a regression. One initial SQL validation attempt used `overlaps` as a CTE name. DuckDB parsed it as a keyword. Renaming it to `interval_order` resolved the parser error, and the real-data build and fixture tests then passed.
