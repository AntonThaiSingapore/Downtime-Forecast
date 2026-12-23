# Stage 02 database schema

The local database is [data/database/downtime_forecast.duckdb](../data/database/downtime_forecast.duckdb). The Python build loads the authoritative `raw_data.csv` and the hourly reference, then runs the [DuckDB schema SQL](../SQL/build_duckdb_tables.sql). A **view** is a named query. The views use the stored rows to present states, transitions, counters, alarms and machine summaries.

## Relationships

```mermaid
erDiagram
    SOURCE_FILES ||--o{ RAW_INTERVALS : "working CSV"
    SOURCE_FILES ||--o{ HOURLY_REFERENCE : "reference CSV"
    RAW_INTERVALS ||--|| VALIDATED_INTERVALS : "csv_line"
    VALIDATED_INTERVALS o|--|| MACHINE_STATES : "csv_line when present"
    VALIDATED_INTERVALS ||--|| PRODUCTION_COUNTERS : "csv_line"
    MACHINE_STATES ||--o| STATE_TRANSITIONS : "equipment and start time"
    ALARM_EVENTS o|--|{ MACHINE_STATES : "adjacent intervals with the same active alarm"
    MACHINE_SUMMARY ||--|{ MACHINE_STATES : "equipment_id"
    MACHINE_SUMMARY ||--o{ STAGE_04_FEATURES : "equipment_id"
    STAGE_04_FEATURES ||--|{ STAGE_05_TARGETS : "machine and origin"
    STAGE_05_TARGETS ||--o{ STAGE_06_VALIDATION_PREDICTIONS : "machine, origin, and horizon"
    STAGE_05_TARGETS ||--o| STAGE_07_TEST_PREDICTIONS : "machine, origin, and horizon"
    STAGE_07_TEST_PREDICTIONS ||--o| STAGE_08_REPLAY_SHAP : "machine, origin, and horizon"
    STAGE_04_FEATURES ||--o| STAGE_08_ANOMALY_SCORES : "machine and origin"
```

| Object | Kind | One row represents | Key and relationship |
|---|---|---|---|
| `source_files` | Table | One imported CSV | Primary key `table_name`. Includes the path, fingerprint, original dimensions, and size. |
| `raw_intervals` | Table | One row of the primary working CSV | Primary key `csv_line`. Text fields preserve source formatting. Empty fields become SQL `NULL`. |
| `hourly_reference` | Table | One published machine-hour summary | Primary key `csv_line`. The machine and hour identify the reference bucket. The 164 CSV columns are imported as text for detail and comparison. |
| `validated_intervals` | Table | One typed working interval | Primary key `csv_line`. A unique index covers `equipment_id, start_ms`. |
| `machine_states` | View | One machine state interval | Logical key `equipment_id, start_ms`. Includes SGT display timestamps. Confirmed idle spans between CSV rows have a `NULL` line number. |
| `state_transitions` | View | A change between touching state intervals | Logical key `equipment_id, transition_ms`. Holds the source line where available for each side. |
| `alarm_events` | View | One contiguous observed episode of the same active code | Logical key `equipment_id, start_ms`. The episode identifies its first and last working CSV lines. |
| `production_counters` | View | The current reading and its preceding same-machine reading | Logical key `csv_line`. Includes signed source changes, quality, and reliable deltas. |
| `machine_summary` | View | One machine's exposure and state durations | Logical key `equipment_id`. Sums the disjoint state intervals. |
| `stage_04_features.parquet` | Local Parquet | One eligible forecast origin and its historical inputs | Unique key `equipment_id, origin_ms`. `origin_sgt` is the Singapore-time display value. |
| `stage_05_targets.parquet` | Local Parquet | One future horizon for an eligible forecast origin | Unique key `equipment_id, origin_ms, horizon_minutes`. Each Stage 04 key has one row at each horizon. |
| `stage_06_validation_predictions.parquet` | Local Parquet | One candidate's probability at a labeled September origin | Unique key `equipment_id, origin_ms, horizon_minutes, algorithm, scope`. |
| `stage_07_test_predictions.parquet` | Local Parquet | One frozen forecast at an independent test origin and horizon | Unique key `equipment_id, origin_ms, horizon_minutes`. Includes raw and calibrated probabilities, applicable cutoff, alert, nullable target, and replay flag. |
| `stage_08_replay_shap.parquet` | Local Parquet | One explanation for a frozen replay forecast | Unique key `equipment_id, origin_ms, horizon_minutes`. The reference probability plus all applicable `shap_` columns reconstructs calibrated probability. |
| `stage_08_anomaly_scores.parquet` | Local Parquet | One anomaly score for a machine at an independent test origin | Unique key `equipment_id, origin_ms`. A flag means the anomaly score exceeds the machine's September cutoff. |
| `stage_09_snapshot.json` | Dashboard JSON | One historical clock value with five machine records and measured validation data | `machines` keys by `equipment_id`. Forecasts keep the horizon and original origin. Source events are clipped to `clock.at_ms`, and retrospective outcomes require `window_end_ms <= clock.at_ms`. |
| `stage_10_replay_v1.json.gz` | Compressed dashboard JSON | An immutable ten-day timeline for each machine | State intervals are ordered by `start_ms`. A single `origin_ms` holds the historical features, one anomaly score, and both horizon forecasts. The server returns only evidence available by the request time. |

A **primary key** uniquely identifies a row. For example, working CSV line 38 can appear once in `validated_intervals`, even when it shares a timestamp with a different machine. A **logical key** identifies rows produced by a view. The build checks that the timeline is contiguous and its state durations sum to machine time.

## Time and evidence

- `start_ms` and `end_ms` are integer milliseconds since the Unix epoch. The half-open interval `[start_ms,end_ms)` includes its start and gives its end boundary to the following span. SQL groups all time neighbours by machine.
- The audit uses rounded millisecond epoch timestamps. It reconciles the recorded timestamp and tolerates a one-millisecond difference in the separate elapsed field. Confirmed idle starts at the preceding interval's end and ends at the next interval's start.
- `overlap_ms` returns the duration where an interval and a requested window intersect. Operational downtime sums the overlaps from `downtime` and `performance_loss`.
- The archive spans describe completed records. For a model at timestamp \(t\), use the observed prefix and clip durations to \(t\). The completed alarm-episode end is retrospective. `available_at_ms` for reliable counter changes is the current interval's closure, an explicit conservative assumption because the source has no ingestion timestamps.

The [data dictionary](DATA_DICTIONARY.md) describes source units and missing values. The [feature dictionary](FEATURE_DICTIONARY.md) defines the historical Parquet columns. The [target lesson](../learning/08_TARGET_ENGINEERING.md) describes the future outcome columns and the SQL join.
