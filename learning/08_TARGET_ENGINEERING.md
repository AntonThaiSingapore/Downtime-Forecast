# Stage 05 · Forecast target engineering

## 1. What are we building?

A **target** is the outcome the model will learn to predict. For each forecast time from Stage 04, Stage 05 calculates two outcomes from the machine timeline, one for the next 60 minutes and one for the next 120 minutes. The table has **735,530 forecast times and 1,471,060 outcome rows**. Each row has a machine, forecast timestamp, and horizon.

## 2. Why do we need it?

Engineers want to know whether a machine will accumulate at least 10 minutes of operational downtime. A sequence of small interruptions can reach that total just as a single long stop can. Measuring the future window consistently gives the later model a concrete outcome and lets us compare the two forecast horizons.

## 3. What concept should I understand?

At forecast origin \(t\) and horizon \(H\), the future window is \([t,t+H)\). It includes the instant \(t\) and ends before \(t+H\). Each machine interval \([s_i,e_i)\) contributes the following overlap in milliseconds.

\[
w_i=\max(0,\min(e_i,t+H)-\max(s_i,t)).
\]

Sum \(w_i\) for `downtime` and `performance_loss` separately. Their sum is operational downtime. A machine in performance loss may still produce cartons. The target measures time in the two disruption states.

| Condition | Stored outcome |
|---|---|
| The entire window is known, fits the split, and disruption reaches 600,000 ms | `1` |
| The entire window is known, fits the split, and disruption is below 600,000 ms | `0` |
| Time is missing, the horizon extends into the next split, or the origin is outside the study | `NULL`, with an exclusion reason |

Coverage is the sum of milliseconds in all five known states, including idle. Each horizon needs an exact match to its length. Stage 02 rounds timestamps to integer milliseconds. Stage 05 applies **zero additional milliseconds of tolerance**. A 1 ms shortfall makes that horizon's outcome incomplete. The coverage calculation uses the machine-state timeline.

If a downtime interval runs from 10:05 to 10:25, a 10:15 origin counts the 600 seconds after 10:15. Any further unscheduled downtime and performance loss inside the window add to that total. Stage 04 continues to store the history available at issue time.

## 4. Simple worked example

For **`s_1` at 00:45 SGT on January 2, 2020**, the Stage 04 row contains 227.110 seconds of disruption in the preceding hour. The next-hour and next-two-hour outcomes are calculated separately from that same timestamp. The source interval intersection query gives these measured durations. [SQL example](../SQL/stage_05_examples.sql#L11)

| Future horizon | Known seconds | Unscheduled seconds | Performance-loss seconds | Combined seconds | Target |
|---|---:|---:|---:|---:|---:|
| 60 minutes | 3,600.000 | 76.200 | 781.710 | 857.910 | 1 |
| 120 minutes | 7,200.000 | 156.290 | 781.710 | 938.000 | 1 |

For the one-hour target, \(76.200+781.710=857.910\) exceeds 600. The downtime-only definition would return 0 on the same hour because 76.200 seconds is below the cutoff.

## 5. What code is in this stage?

| File and function | Role |
|---|---|
| [build_targets.py · verified_inputs](../src/feature_engineering/build_targets.py#L28) | Checks the archived database and feature fingerprints against the Stage 04 audit. |
| [build_targets.py · write_targets](../src/feature_engineering/build_targets.py#L53) | Reads each machine's saved origins and interval states, then writes the two outcome batches. |
| [target_windows.py · assign_splits](../src/feature_engineering/target_windows.py#L22) | Assigns chronological partitions using their Singapore midnight boundaries. |
| [target_windows.py · label_windows](../src/feature_engineering/target_windows.py#L30) | Checks whether each horizon fits, measures its durations, and creates the binary target or reason code. |
| [build_targets.py · validate_targets](../src/feature_engineering/build_targets.py#L96) | Independently checks the output keys, split rules, required time, and target equality. |
| [stage_05_audit.sql](../SQL/stage_05_audit.sql) | Summarizes exclusion counts and rates, September sensitivity, and overlapping windows. |

## 6. How does the code work?

The Python runner reads the Stage 04 origin keys and their recorded issue states. It opens the database in read-only mode. NumPy stores starts, ends, and origins in integer millisecond arrays. For each machine, `duration_before` adds the interval time up to a requested timestamp. Subtracting its value at \(t\) from its value at \(t+H\) gives the time inside the horizon. The code keeps three running totals for known state time, unscheduled downtime, and performance loss. [Shared interval function](../src/time_windows.py#L23)

`np.searchsorted` assigns the origin to a split. The labels for a split use only outcomes ending on or before its exclusive right boundary. If `t+H` is exactly midnight at the next split, the last instant of the current window still belongs to the current split. The code calculates future durations only for windows that fit. It records partial known time when the timeline ends early. Incomplete, crossing, and out-of-study outcomes all keep their origin key and have a `NULL` target.

### Chronological split results

| Split | SGT origin range | Origins | 60-minute labels | 120-minute labels |
|---|---|---:|---:|---:|
| Training | From archive start through August 31, 2021 | 572,248 | 572,207 | 572,179 |
| Validation | September 2021 | 38,045 | 37,996 | 37,930 |
| Calibration | October 2021 | 40,495 | 40,476 | 40,448 |
| Independent test | November–December 2021 | 83,752 | 83,696 | 83,605 |

The September split supports model comparison. October supports probability calibration and alert policy selection. Every training, validation, and calibration machine–horizon group has examples of both target classes. The December 1–10 replay has **13,587 origins** with both outcomes available in the independent test split. The 990 Stage 04 origins on or after January 1, 2022, are recorded as `outside_study`.

### Coverage exclusions and selection

| Horizon | In-study origins | Crosses split | Incomplete future | In-study excluded |
|---|---:|---:|---:|---:|
| 60 minutes | 734,540 | 160 | 5 | 165 (0.0225%) |
| 120 minutes | 734,540 | 366 | 12 | 378 (0.0515%) |

All incomplete windows are at the end of `s_2`'s December 31 archive. They start during idle or scheduled downtime. The other in-study exclusions are at split boundaries. This gives a small overall exclusion rate with a specific machine, state, and time pattern. The [label counts](../outputs/evaluation/stage_05_label_counts.csv) give counts and percentages for each split, machine, issue state, and trigger.

The origin mix has a larger effect on the observed class balance. In September, **80.47%** of labeled two-hour event-only windows and **44.04%** of scheduled-only windows are positive. The rate is **85.36%** when the machine is already in unscheduled downtime or performance loss and **56.39%** in the other states. The `both` trigger has its own row in the audit, and one origin is counted once in the combined fleet result.

Every pair of successive labeled origins within the same machine, split, and horizon overlaps. Two scheduled one-hour windows issued 15 minutes apart share 45 minutes. Treating the rows as independent would overstate the evidence. This is a reason to use chronological folds and account for related alerts during model validation. [Overlap audit](../outputs/data_quality/stage_05_target_audit.json)

### September duration sensitivity

All thresholds use the same complete windows within each horizon. The following fleet percentages include all origin types. The CSV also gives counts for each machine. [Sensitivity table](../outputs/evaluation/stage_05_label_sensitivity.csv)

| Duration cutoff | 60-minute downtime only | 60-minute combined | 120-minute downtime only | 120-minute combined |
|---|---:|---:|---:|---:|
| 5 minutes | 28.46% | 64.12% | 44.76% | 74.49% |
| 10 minutes | 14.94% | 50.16% | 28.71% | 66.67% |
| 15 minutes | 8.00% | 36.08% | 18.97% | 58.62% |
| 20 minutes | 4.60% | 26.06% | 13.37% | 50.84% |
| 30 minutes | 1.67% | 12.39% | 6.36% | 35.73% |

The 10-minute duration defines the business outcome. The later probability cutoff defines when to alert an engineer. The cutoff comparison here measures label prevalence, and the alert policy will use calibrated model probabilities.

## 7. How can I run it myself?

Open the Ubuntu WSL terminal in VS Code and use the project interpreter.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.feature_engineering.build_targets
.venv/bin/python -m unittest discover -s tests -v
```

Expect `Target integrity: Pass`, **735,530** forecast origins, **1,471,060** horizon outcomes, and **34** passing tests. If the fingerprints differ, generate the [Stage 04 features](07_FEATURE_ENGINEERING.md#7-how-can-i-run-it-myself) from the current Stage 02 database first. If the selected dates give no origins, check the SGT date range against the Stage 04 audit.

Limit the output to the last day of validation for practice. The flags filter which origins to write. The forecast horizons and chronological boundaries use the main split dates.

```bash
.venv/bin/python -m src.feature_engineering.build_targets \
  --start 2021-09-30 --end 2021-10-01 \
  --output-root /tmp/downtime-stage05-practice
```

The practice run writes **1,247 origins and 2,494 outcome rows**. Its one-hour and two-hour windows cross the October boundary at 49 and 115 origins respectively.

## 8. Where are the output files?

| Artifact | What to inspect |
|---|---|
| [stage_05_targets.parquet](../data/features/stage_05_targets.parquet) | One record per `equipment_id, origin_ms, horizon_minutes`. Use DuckDB `read_parquet` to inspect it. |
| [stage_05_label_counts.csv](../outputs/evaluation/stage_05_label_counts.csv) | Label and exclusion counts by horizon and cohort. An empty cohort field means the row combines that dimension. Class counts and prevalence describe the three development splits. |
| [stage_05_label_sensitivity.csv](../outputs/evaluation/stage_05_label_sensitivity.csv) | Five duration cutoffs and two definitions on September alone. |
| [stage_05_target_audit.json](../outputs/data_quality/stage_05_target_audit.json) | Fingerprints, split boundaries, coverage tolerance, overlap rates, replay counts, and artifact sizes. |

The Parquet stores `origin_ms` and `window_end_ms` as epoch milliseconds and `origin_sgt` as a display timestamp. `trigger_type` and `issue_state` come from Stage 04. `split` names the chronological partition. The four future duration columns use integer milliseconds. `known_future_ms` is available when the window fits its split. The other duration columns and `target` are available for a labeled window. The `outcome_status` values are `labeled`, `crosses_partition`, `incomplete_future`, and `outside_study`.

## 9. How can I verify the results?

Run the practice SQL against the authoritative timeline and both Parquet files. This command opens DuckDB in read-only mode.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    for statement in db.extract_statements(Path("SQL/stage_05_examples.sql").read_text()):
        print(db.execute(statement.query).fetchall())
PY
```

Check the direct interval sums against the two stored outcomes. Inspect the `s_1` forecast at 23:00 SGT on September 30 to see a one-hour label and a two-hour split exclusion. Inspect `s_2` at 17:00 SGT on December 31 to see a complete one-hour label and incomplete two-hour coverage. Independent DuckDB SQL matched all **1,471,060** outcome rows and the complete Stage 04 key set. [Test report](../docs/TEST_REPORT.md)

## 10. What should I have learned?

You should be able to construct a future target by clipping and summing machine intervals, explain why an ongoing stop contributes only after issue time, and identify why a row can have a label for one horizon and an unknown outcome for the other. To construct a modeling dataset, join on `equipment_id, origin_ms` for a chosen horizon and explicitly select the historical feature columns. [Join example](../SQL/stage_05_examples.sql#L43)

## 11. Practical exercises

1. Calculate the two one-hour labels for the real `s_1` example using downtime alone and combined downtime.
2. Determine which outcomes are valid for an origin at 23:00 SGT on September 30. Move that origin one millisecond forward and repeat.
3. Inspect `s_2`'s two-hour coverage at 17:00 SGT on December 31. Convert 4,585,503 milliseconds to seconds and calculate the share of the window observed.
4. Run SQL example 6 for 15 minutes. Divide the positive count by the complete count for each horizon.
5. Run the September 30 practice build and calculate the percentage of origins excluded from each horizon.

### Suggested answers

1. Downtime alone gives \(76.200<600\), so the label is 0. The combined duration is 857.910 seconds, so the label is 1.
2. At 23:00 the one-hour window ends at midnight and can be labeled. The two-hour window ends in October and is excluded. At 23:00:00.001 both windows cross into October.
3. The known duration is 4,585.503 seconds, about 63.69% of 7,200 seconds. The two-hour target is `NULL`.
4. \(13{,}709/37{,}996=36.08\%\) at one hour and \(22{,}236/37{,}930=58.62\%\) at two hours.
5. \(49/1{,}247=3.93\%\) at one hour and \(115/1{,}247=9.22\%\) at two hours.

## 12. Technical interview preparation

**How did you prevent label leakage between partitions?** I assigned each forecast origin to a chronological split and required the entire half-open future window to fit. For example, September model selection uses outcomes whose last included instant is in September.

**Why did you retain an origin with an unknown outcome?** The forecast was eligible from information available when issued. An incomplete future window makes its accuracy unscorable. Keeping the row and reason lets me quantify the data excluded from evaluation.

**Why can event-driven forecasts have a different class balance?** Machine or alarm changes cluster during a disruption. The 15-minute grid samples elapsed time more uniformly. I measured class balance by trigger and issue state and kept those fields to evaluate the cohorts separately.

**How do overlapping windows affect validity?** Adjacent forecasts can refer to the same stoppage. I keep splits chronological, fit preprocessing on training data, and treat nearby outcomes as related when evaluating performance.

## 13. What is the next step?

Stage 06 fits prevalence and persistence benchmarks and candidate classifiers using the chronological partitions. The [model training lesson](09_MODEL_TRAINING.md) shows how to build them and reproduce the September comparison.
