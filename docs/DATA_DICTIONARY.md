# Stage 02 data dictionary

## Working CSV fields

The database loads `raw_data.csv` into `raw_intervals` and converts the fields used in analysis in `validated_intervals`. The CSV reader numbers the header as line 1.

| Working CSV field | Typed field | Type and unit | Meaning and missing-value handling |
|---|---|---|---|
| `interval_start` | `source_interval_start` | Text, UTC offset in the source | Original timestamp string. The audit checks it against the numeric start. |
| `equipment_ID` | `equipment_id` | Text | Packaging machine ID, `s_1` through `s_5`. |
| `alarm` | `logged_alarm`, `active_alarm` | Text or `NULL` | Recorded alarm code. `A_000` records an interval with no active alarm. A blank means the alarm reading is unavailable. |
| `type` | `logged_state` | Text | State from the authoritative CSV, including every row marked `idle`. |
| `start`, `end` | `start_ms`, `end_ms`, `start_utc`, `end_utc` | Integer ms and UTC timestamps | Unix seconds converted to the nearest millisecond, then expressed as typed timestamps. |
| `elapsed` | `reported_elapsed_ms` | Integer ms | Duration field in the source. Use `duration_ms = end_ms - start_ms` for interval calculations. |
| `pi`, `po` | `pi`, `po` | Integer packages or `NULL` | Input and output counter readings. A blank means the reading is unavailable. |
| `speed` | `reported_speed` | Integer packages per hour or `NULL` | Reported machine speed. Analyse it as its own measurement because the log can report speed during a stop. |
| `is_imputed` | Retained in `raw_intervals` | Source text | Historical cleanup metadata. State calculations use the `type` field. |
| `output` | `stored_output` | Signed integer packages or `NULL` | Previously calculated output-counter difference. The initial zero on a machine is a stored placeholder. |

## Machine states

| Analytical state | Source value | Included in combined operational downtime |
|---|---|---|
| Production | `production` | No |
| Idle | `idle` or a confirmed internal idle span | No |
| Scheduled downtime | `scheduled_downtime` | No |
| Unscheduled downtime | `downtime` | Yes |
| Performance loss | `performance_loss` | Yes |

Machine time runs from the first interval start to the last interval end. The four confirmed gaps between rows are idle in `machine_states`. A forecast that extends beyond the machine's available timeline has an incomplete outcome window. [Timeline SQL](../SQL/build_duckdb_tables.sql)

## Counter and episode fields

- **`raw_input_delta` and `raw_output_delta`** are signed differences between the immediately preceding and current readings of the same machine. **`input_delta` and `output_delta`** are the differences whose pair passed the checks. The verified interval between the two recorded starts is a measurement bracket. Validate the phase of the source counter sampling before attributing all cartons to a state.
- **`counter_quality`** describes the first applicable condition in the order used by SQL. The values are `first_reading`, `gap_between_readings`, `reviewed_discontinuity`, `missing_counter`, `counter_decrease`, and `valid`. Only `valid` produces trusted deltas and an `available_at_ms`. The exact two reviewed `s_2` changes and the `s_4` counter-decrease rule are carried into DuckDB.
- **`previous_logged_state` and `logged_state`** describe the two source rows. A difference first recorded at a change of state can cover time during the preceding state.
- **`activation_observed` and `closure_observed`** mean two adjacent intervals have different recorded alarm values at the episode boundary. A missing neighbouring alarm value leaves that change unconfirmed.

## Hourly reference

The hourly CSV has the machine and nominal hour, alarm occurrence fields, five state fractions, a count summary, and state-pair counts. Stage 01 verified that state fractions group complete interval lengths by start hour. Stage 02 checks the reference machine-hour keys against the starts in `raw_data.csv`. Duration and target calculations use the `machine_states` timeline.
