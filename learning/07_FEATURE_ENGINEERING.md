# Stage 04 · Feature engineering

## 1. What are we building?

A **feature** is an input describing what the system knew at a particular forecast time. Stage 04 builds one row of features for each eligible machine and timestamp. That row answers questions such as how long the machine has been in its current state, how much disruption it accumulated in the preceding hour, and what its counters and alarms recently recorded.

## 2. Why do we need it?

A machine may experience several small stops before a longer interruption. An hour of recent activity can explain more about that pattern than the current state alone. State durations, stop counts, and alarm recurrence let us measure different parts of that history. Chronological model validation will establish which inputs improve the forecast.

## 3. What concept should I understand?

**Point-in-time calculation** means rebuilding the input as it was available at the forecast origin \(t\). A **lookback** is a historical window of length \(W\) that ends at \(t\).

| Evidence | Rule at \(t\) |
|---|---|
| Machine state and alarm | Use the log interval at \(t\). The approved replay timeline treats every idle interval as ordinary machine time. A blank alarm stays missing. |
| State and alarm durations | Clip the intervals to \([t-W,t)\) before adding them. |
| State changes and confirmed alarm activations | Count events in \((t-W,t]\). This includes the change that triggers a forecast at \(t\). |
| Counter pair | Keep the whole measurement bracket inside the window and require `available_at_ms <= origin_ms`. Stage 02 marks a valid pair as available at its current row's closure. |
| Reported speed | Use readings from intervals closed by \(t\). The age column helps you assess how recent the latest reading is. |

At 10:15, a machine can enter downtime and trigger a new feature row immediately. The new state is downtime, the stop count includes that entry, and elapsed downtime is zero at that instant. At 10:16, the elapsed time is 60 seconds if the same state continues. This policy keeps the completed length of the stop out of both feature rows.

Scheduled origins occur every 15 minutes. A qualifying state or recorded alarm change adds an event origin for that machine. If both coincide, the table contains one row with trigger type `both`. A known current state is enough to issue a forecast. Early lookbacks can be incomplete, so the row retains `NULL` for affected features.

## 4. Simple worked example

At **00:45 SGT on January 2, 2020**, `s_1` was in production with alarm code `A_000`. This is a scheduled origin. Query the hour before it, from 23:45 SGT on January 1 to 00:45 SGT on January 2.

| State | Seconds in the lookback |
|---|---:|
| Production | 3,103.080 |
| Scheduled downtime | 269.810 |
| Unscheduled downtime | 220.700 |
| Performance loss | 6.410 |
| **Total** | **3,600.000** |

Combined operational downtime is \(220.700+6.410=227.110\) seconds. In the last 15 minutes it is zero, so the activity earlier in the hour explains the difference between the lookbacks.

Three valid counter brackets contribute 2,258 output cartons over 2,244.490 measured seconds. Divide by measured hours to get \(2{,}258\times3{,}600/2{,}244.490=3{,}621.669\) cartons per measured hour. The latest speed sample says 4,650 cartons/hour and was available at 00:24:43.477 SGT. The two measures describe different quantities and both supply historical context. [Verified SQL](../SQL/stage_04_examples.sql)

## 5. What code is in this stage?

| File and function | Role |
|---|---|
| [build_features.py · build_machine](../src/feature_engineering/build_features.py#L27) | Reads one machine's sorted state timeline, valid counter pairs and speed readings using DuckDB. |
| [state_features.py · prediction_origins](../src/feature_engineering/state_features.py#L18) | Merges scheduled and event timestamps, associates the known current state, and records how each row was triggered. |
| [time_windows.py · duration_before](../src/time_windows.py#L23) | Implements the cumulative interval totals used by Stage 03 and Stage 04. |
| [state_features.py · state_features](../src/feature_engineering/state_features.py#L64) | Finds current-state age and calculates rolling durations, transitions, and alarm features. |
| [measurement_features.py · counter_window](../src/feature_engineering/measurement_features.py#L20) | Selects valid counter brackets and calculates quantities and throughput. |
| [measurement_features.py · speed_features](../src/feature_engineering/measurement_features.py#L87) | Calculates availability, recency, rolling summaries, and a smoothed speed. |
| [build_features.py · run_build](../src/feature_engineering/build_features.py#L112) | Exports per-machine batches, reconciles keys, and publishes the verified Parquet and audit. |

## 6. How does the code work?

DuckDB returns a dictionary of NumPy arrays. Each `start_ms` and `end_ms` is an integer timestamp, and each row has a state and an alarm value. `np.searchsorted(starts, origins, side="right") - 1` locates the last state start at or before every origin in one operation. The origin is within the interval if its timestamp is earlier than the interval's end.

The calculation `duration_before(..., t) - duration_before(..., t - W)` works like a difference between readings on a running counter. The first function totals completed interval durations, then adds only the elapsed part of the current interval. That makes the subtraction exact to the millisecond. The same calculation runs for an indicator for each state.

The counter query returns only the valid cleaned pairs. `counter_window` searches the sorted start and availability timestamps to find the eligible index range. If it contains no pairs, the supporting count is zero and the throughput rate is `NULL`. Speed summaries use the timestamp when each reading became available. The [feature dictionary](../docs/FEATURE_DICTIONARY.md) gives each feature's formula, source, units, missing-value rule, and industrial interpretation.

The runner writes a temporary Parquet for each machine, orders the merged table by machine and origin, and checks the total and unique key counts. Before publication it verifies that the source database fingerprint still matches. A failed validation raises an error and the prior published outputs remain available.

## 7. How can I run it myself?

Open the Ubuntu WSL terminal in VS Code. Change to the project folder and use the project interpreter.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.feature_engineering.build_features
.venv/bin/python -m unittest discover -s tests -v
```

The first Python command reads the Stage 02 database and writes both Stage 04 outputs. Expect `Feature integrity: Pass` and `Eligible origins: 735,530. Columns: 146.` The second command runs the repository's 26 tests. If the database is missing, build it from the [Stage 02 lesson](05_DATA_ENGINEERING.md). If a package is missing, run `.venv/bin/python -m pip install -r requirements.txt`. When the chosen dates contain no origin, check the inclusive SGT start and exclusive SGT end.

For a small run using only 15- and 60-minute basic lookbacks, use a separate destination. History before the requested start still contributes to eligible lookbacks.

```bash
.venv/bin/python -m src.feature_engineering.build_features \
  --start 2020-01-02 --end 2020-01-03 --lookbacks 15 60 \
  --output-root /tmp/downtime-stage04-practice
```

This practice run produced **501 rows and 71 columns**. The detailed window still defaults to 60 minutes. Change it with `--detail-minutes`.

## 8. Where are the output files?

| File | What to inspect |
|---|---|
| [stage_04_features.parquet](../data/features/stage_04_features.parquet) | The origin keys, trigger, and 142 feature columns. Query it with DuckDB `read_parquet`. |
| [stage_04_feature_audit.json](../outputs/data_quality/stage_04_feature_audit.json) | Expected shape, source fingerprint, complete column names and types, counts by machine and trigger, replay counts, and missing-value counts. Open it in VS Code. |

The candidate set has 307,073 scheduled-only rows, 428,434 event-only rows, and 23 combined rows. The December 1–10 interval includes 13,587 rows across all five machines. These counts show why validation should compare scheduled and event origins separately. Nearby forecasts can describe the same disruption.

The 24-hour state lookback is incomplete for 920 origins near the start of machine history. The one-hour output rate is missing at 206,828 origins, or 28.12%, because no valid whole counter bracket was available in that window. Each of these rows remains eligible if its current state is known. [Audit](../outputs/data_quality/stage_04_feature_audit.json)

## 9. How can I verify the results?

From the same terminal, run the practice SQL against the local DuckDB database. This code opens the database in read-only mode, reads each statement from the file, and prints the answers.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    for statement in db.extract_statements(Path("SQL/stage_04_examples.sql").read_text()):
        print(db.execute(statement.query).fetchall())
PY
```

Check that the SQL state durations sum to 3,600.000 seconds, their two disruption components sum to 227.110 seconds, and the measured rate is 3,621.669 cartons per hour. The latest speed query returns CSV line 50. If you use DbGate, open the same database and run the four statements in order. Resolve the Parquet path relative to the project folder or use its absolute path.

The independent SQL check reconciled all origin keys and trigger types and matched 210 rolling-window comparisons. The tests also change future state intervals, future speed, and future counter changes, then compare every feature at an earlier origin. [Test report](../docs/TEST_REPORT.md)

## 10. What should I have learned?

You should be able to trace one row to its machine timeline, reconstruct a duration by clipping and subtracting running totals, and explain why state changes and measurement availability use different boundaries. You should also be able to interpret a missing feature at a valid forecast time.

## 11. Practical exercises

1. From the four state totals in the worked example, calculate the share of the last hour in combined operational downtime. Compare it with the last 15 minutes.
2. Recalculate one-hour throughput from the 2,258 cartons and 2,244.490 seconds. Explain what you would enter for the rate if there were zero valid counter pairs.
3. Run SQL example 4. Convert the reported closure time to SGT and calculate the speed reading's age at 00:45.
4. Run the smaller build. Use the two audits to explain why the practice file has 71 columns and the full file has 146 columns.
5. Open `test_future_edits_do_not_change_point_in_time_features`. Find the edits to the state window, counter deltas and reported speeds and explain why the row at 45 minutes has the same values.

### Suggested answers

1. \(100\times227.110/3600=6.31\%\) in the one-hour window and \(0\%\) in the 15-minute window.
2. \(2258\times3600/2244.490=3621.669\) cartons per measured hour. With zero valid pairs, the measured rate is `NULL`.
3. The close is 2020-01-01 at 16:24:43.477 UTC, which becomes 2020-01-02 at 00:24:43.477 SGT. The age is \(20\times60+16.523=1216.523\) seconds.
4. The details, current readings and origin fields are present in both. The smaller file omits five lookbacks with 15 columns each, giving \(146-5\times15=71\).
5. The changed interval end and subsequent state occur after the origin. The counter and speed edits change values only in readings that close after the origin. The prefix calculation and availability filters use only what was known at minute 45.

## 12. Technical interview preparation

**How did you prevent future information leakage?** I clipped historical state time at the forecast origin. I gated valid counter and speed values by their availability at interval closure. I verified that changing later records leaves an earlier row identical.

**Why use both origin types?** Scheduled forecasts sample time regularly and event forecasts respond immediately to changes. Their mix affects class balance, so I preserve the trigger type and will compare both cohorts in chronological validation.

**What limitation matters when deploying this method?** Historical timestamps represent the replay clock. On a live line I would need to record delivery timestamps and check that the stated source availability rules match the PLC or historian feed.

## 13. What is the next step?

Stage 05 joins the features to independently constructed one- and two-hour outcomes by machine and forecast time. It will apply the 600-second target and check each future window against its chronological partition. Review this feature stage before approving that work.
