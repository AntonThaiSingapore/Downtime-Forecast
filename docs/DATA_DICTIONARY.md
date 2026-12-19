# Stage 02 data dictionary

## Working CSV fields

The database preserves the values of these fields in `raw_intervals` and types them in `validated_intervals`. The CSV reader numbers the header as line 1. The two original CSV tables keep their archived content for traceability.

| Working CSV field | Typed field | Type and unit | Meaning and missing-value handling |
|---|---|---|---|
| `interval_start` | `source_interval_start` | Text, UTC offset in the source | Original timestamp string. The audit checks it against the numeric start. |
| `equipment_ID` | `equipment_id` | Text | Packaging machine ID, `s_1` through `s_5`. |
| `alarm` | `logged_alarm`, `active_alarm` | Text or `NULL` | Observed active-stop code. `A_000` becomes a missing active code for observed intervals. An imputed row has Unknown alarm status. Equipment-specific code meanings are unavailable. |
| `type` | `logged_state`, `observed_state` | Text or `NULL` | Original state label and eligible observation. Imputed `idle` retains its logged value and has a missing observed state. |
| `start`, `end` | `start_ms`, `end_ms`, `start_utc`, `end_utc` | Integer ms and UTC timestamps | Unix seconds converted to the nearest millisecond, then expressed as typed timestamps. |
| `elapsed` | `reported_elapsed_ms` | Integer ms | Duration field in the source. Use `duration_ms = end_ms - start_ms` for coverage and clipping. |
| `pi`, `po` | `pi`, `po` | Integer packages or `NULL` | Input and output counter readings. Both are blank in imputed rows. |
| `speed` | `reported_speed` | Integer packages per hour or `NULL` | Reported machine speed. Analyse it as its own measurement because the log can report speed during a stop. |
| `is_imputed` | `is_imputed` | Boolean | Identifies a gap-filled row from the earlier cleanup. |
| `output` | `stored_output` | Signed integer packages or `NULL` | Previously calculated output-counter difference. The initial zero on a machine is a stored placeholder. |

## States and coverage

| Analytical state | Source value | Included in combined operational downtime |
|---|---|---|
| Production | Observed `production` | No |
| Idle | Observed `idle` | No |
| Scheduled downtime | Observed `scheduled_downtime` | No |
| Unscheduled downtime | Observed `downtime` | Yes |
| Performance loss | Observed `performance_loss` | Yes |
| Unknown | Imputed row or uncovered span | Future label validity depends on complete observed coverage |

Each coverage span has a duration in milliseconds and a status of `observed`, `imputed`, or `uncovered`. The view shows Unknown for the latter two. Machine exposure runs between its first start and last end. A forecast whose window reaches outside these boundaries still has unobserved time to account for.

## Counter and episode fields

- **`raw_input_delta` and `raw_output_delta`** are signed differences between the immediately preceding and current readings of the same machine. **`input_delta` and `output_delta`** are the differences whose pair passed the checks. The verified interval between the two recorded starts is a measurement bracket. Validate the phase of the source counter sampling before attributing all cartons to a state.
- **`counter_quality`** describes the first applicable condition in the order used by SQL. The values are `first_reading`, `imputed_boundary`, `uncovered_boundary`, `reviewed_discontinuity`, `missing_counter`, `counter_decrease`, and `valid`. Only `valid` produces trusted deltas and an `available_at_ms`. The exact two reviewed `s_2` changes and the `s_4` counter-decrease rule are carried into DuckDB.
- **`previous_logged_state` and `logged_state`** describe the two source rows. A difference first recorded at a change of state can cover time during the preceding state.
- **`activation_observed` and `closure_observed`** mean an alarm episode touches a different, observed condition at that edge. An episode beginning after Unknown time can show the alarm as active from the first observed boundary. The time when it actually activated is unknown.

## Hourly reference

The hourly CSV has the machine and nominal hour, alarm occurrence fields, five state fractions, a count summary, and state-pair counts. Stage 01 verified that state fractions group complete interval lengths by start hour. Stage 02 checks the reference machine-hour keys against the original interval starts. The primary time coverage and target calculations use `validated_intervals` and `observation_coverage`.
