# Data quality record

This record carries forward the previous data review and the targeted checks repeated during Stage 01.

| Verified input | Rows | Columns | Use |
|---|---:|---:|---|
| `raw_data.csv` | 431,106 | 12 | Authoritative machine interval log with states, timestamps, alarms, counter readings, and output differences. |
| `sequences_1h_data.csv` | 23,376 | 164 | Reference hourly summaries and alarm counts. |

Both files contain the five expected machine identifiers and match the verified fingerprints. The [workspace report](../outputs/data_quality/stage_01_workspace_check.json) lists each header and file size.

## Findings from the prior cleanup

- The original log analysis found 1,716 internal gaps and 18 spans with disagreeing state records. The working CSV contains 1,716 flagged idle fills, including 35 that intersect the replay. Applying the newer-row overlap rule removed four distinct source rows, which explains the working count of \(429{,}394+1{,}716-4=431{,}106\).
- The CSV timeline has zero overlaps and four internal gaps totalling **65 minutes 18.763 seconds**, all outside the replay. The state view fills those four gaps as confirmed idle from the preceding end to the following start.
- The source uses UTC timestamp offsets and Unix seconds. Earlier audits verified that `elapsed` is in milliseconds. A small set of elapsed values differs by one millisecond from rounded timestamp boundaries. Use interval boundaries for coverage and clipping.
- The earlier audit reproduced the hourly state fractions by summing full intervals grouped by start hour. A row can therefore include time beyond the nominal clock hour. The hourly file is useful for comparison. Forecast features and labels use original interval boundaries.
- The SQLite carton-output query computes the change between consecutive readings on the same machine. Blank counters give Unknown changes. The reviewed cleaning query excludes two large `s_2` scheduled-downtime changes and 76 `s_4` decreases that reach the same counter baseline. Stage 01 reran the queries and verified the cleaned `s_2` and `s_4` totals of 8,292,863 and 15,430,136 net cartons.
- A counter change is recorded on the row where the new reading appears. At a state transition it can include packages counted during the preceding state. Validate counter timestamp alignment and permitted feature availability during Stage 02.

The previously reported label counts use the downtime-only target. Recompute combined operational-downtime labels and the coverage audit on the validated inputs in Stage 05.

## Stage 02 database checks

The verified build loads **431,106** rows from `raw_data.csv` and represents **431,110** intervals in the analysis timeline, including the four idle spans between rows. Each machine has 240 hours of state time for the December replay, giving **1,200 fleet machine-hours**. All 23,376 hourly reference keys match a machine and start hour in the authoritative interval CSV.

The 4,384 reported-duration discrepancies each remain within one millisecond of the normalized boundaries. The checks use the rounded timestamp boundaries for coverage and detect zero overlaps.

The DuckDB counter view carries the 78 reviewed exclusions into the new database. It also marks an `s_4` pair on working line 266736 whose input counter decreased by 8 and output counter stayed flat. The valid delta columns flag unresolved changes across resets, missing readings, imputed spans, and uncovered boundaries. The signed source differences remain available for audit. [Stage 02 audit](../outputs/data_quality/stage_02_data_quality.json), [data dictionary](DATA_DICTIONARY.md)

## Stage 03 state and forecast-window checks

The pre-test timeline has **69,362.397 machine-hours**, including **39,983.437 idle hours**. Idle counts toward total state time. Alarm and counter calculations require recorded values. [EDA SQL](../SQL/stage_03_eda.sql), [machine totals](../outputs/eda/stage_03/machine_summary.csv)

| Scheduled horizon | Complete windows | Crosses analysis cutoff | Combined positive share at 10 minutes |
|---|---:|---:|---:|
| 1 hour | 277,432 | 15 | 22.12% |
| 2 hours | 277,412 | 35 | 32.99% |

All eligible windows in the analysis have a complete machine timeline. The event cohort includes changes into and out of idle and contains 373,362 candidate origins before the horizon-specific cutoff checks. [Window audit](../outputs/eda/stage_03/target_coverage.csv), [sensitivity](../outputs/eda/stage_03/target_sensitivity.csv)
