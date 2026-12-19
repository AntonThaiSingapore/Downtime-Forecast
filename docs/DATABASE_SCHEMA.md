# Stage 02 database schema

The local database is [data/database/downtime_forecast.duckdb](../data/database/downtime_forecast.duckdb). The Python build creates stored tables from the three CSVs and the [DuckDB schema SQL](../SQL/build_duckdb_tables.sql). A **view** is a named query. The views use the stored rows to present coverage, states, transitions, counters, alarms and machine summaries.

## Relationships

```mermaid
erDiagram
    SOURCE_FILES ||--o{ RAW_INTERVALS : "working CSV"
    SOURCE_FILES ||--o{ ORIGINAL_INTERVALS : "original CSV"
    SOURCE_FILES ||--o{ HOURLY_REFERENCE : "reference CSV"
    RAW_INTERVALS ||--|| VALIDATED_INTERVALS : "csv_line"
    ORIGINAL_INTERVALS o|--o| VALIDATED_INTERVALS : "original_csv_line"
    VALIDATED_INTERVALS o|--|| OBSERVATION_COVERAGE : "csv_line when present"
    OBSERVATION_COVERAGE ||--|| MACHINE_STATES : "machine and start"
    VALIDATED_INTERVALS ||--|| PRODUCTION_COUNTERS : "csv_line"
    VALIDATED_INTERVALS ||--o| STATE_TRANSITIONS : "current csv_line"
    ALARM_EVENTS o|--|{ MACHINE_STATES : "adjacent observed alarm spans"
    MACHINE_SUMMARY ||--|{ MACHINE_STATES : "equipment_id"
```

| Object | Kind | One row represents | Key and relationship |
|---|---|---|---|
| `source_files` | Table | One imported CSV | Primary key `table_name`. Includes the path, fingerprint, original dimensions, and size. |
| `raw_intervals` | Table | One row of the primary working CSV | Primary key `csv_line`. Text fields preserve source formatting. Empty fields become SQL `NULL`. |
| `original_intervals` | Table | One row of the preserved original CSV | Primary key `csv_line`. Includes the original overlap records for traceability. |
| `hourly_reference` | Table | One published machine-hour summary | Primary key `csv_line`. The machine and hour identify the reference bucket. The 164 CSV columns are imported as text for detail and comparison. |
| `validated_intervals` | Table | One typed working interval | Primary key `csv_line`. A unique index covers `equipment_id, start_ms`. `original_csv_line` links recorded rows to the archive. It is `NULL` for imputed rows. |
| `observation_coverage` | View | One observed, imputed, or uncovered span | Logical key `equipment_id, start_ms`. An uncovered span has a `NULL` CSV line. |
| `machine_states` | View | One coverage span with its analytical state | Logical key `equipment_id, start_ms`. Adds the state, alarm, and SGT display timestamps. |
| `state_transitions` | View | A change between touching, observed state intervals | Logical key `equipment_id, transition_ms`. Holds the source line of each side. |
| `alarm_events` | View | One contiguous observed episode of the same active code | Logical key `equipment_id, start_ms`. The episode identifies its first and last working CSV lines. |
| `production_counters` | View | The current reading and its preceding same-machine reading | Logical key `csv_line`. Includes signed source changes, quality, and reliable deltas. |
| `machine_summary` | View | One machine's exposure, coverage, and state durations | Logical key `equipment_id`. Sums the disjoint state spans. |

A **primary key** uniquely identifies a row. For example, working CSV line 38 can appear once in `validated_intervals`, even when it shares a timestamp with a different machine. The original line number is an independent identifier in a different table. A **logical key** identifies rows produced by a view. The checks verify the coverage and source relationships during the build.

## Time and evidence

- `start_ms` and `end_ms` are integer milliseconds since the Unix epoch. The half-open interval `[start_ms,end_ms)` includes its start and gives its end boundary to the following span. SQL groups all time neighbours by machine.
- The audit uses rounded millisecond epoch timestamps. It reconciles the recorded timestamp and tolerates a one-millisecond difference in the separate elapsed field. It applies zero gap tolerance when joining coverage.
- `overlap_ms` returns the duration where an interval and a requested window intersect. For a fully observed two-state slice, operational downtime sums the overlap from `downtime` and `performance_loss`.
- The archive spans describe completed records. For a model at timestamp \(t\), use the observed prefix and clip durations to \(t\). The completed alarm-episode end is retrospective. `available_at_ms` for reliable counter changes is the current interval's closure, an explicit conservative assumption because the source has no ingestion timestamps.

The [data dictionary](DATA_DICTIONARY.md) describes units and missing values. The [SQL lesson](../learning/04_SQL_AND_DUCKDB.md) shows how to inspect actual rows and joins.
