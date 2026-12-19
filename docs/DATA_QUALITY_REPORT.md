# Data quality record

This record carries forward the previous data review and the targeted checks repeated during Stage 01.

| Verified input | Rows | Columns | Use |
|---|---:|---:|---|
| `raw_data_original.csv` | 429,394 | 10 | Original state, alarm, timestamps, package counters, and speed. |
| `raw_data.csv` | 431,106 | 12 | Primary working snapshot, with `is_imputed` and `output`. |
| `sequences_1h_data.csv` | 23,376 | 164 | Reference hourly summaries and alarm counts. |

All three files contain the five expected machine identifiers and match the Stage 01 file fingerprints. The [workspace report](../outputs/data_quality/stage_01_workspace_check.json) lists each header and file size.

## Findings from the prior cleanup

- The original log analysis found 1,716 internal gaps and 18 spans with disagreeing state records. The working CSV contains 1,716 flagged idle fills, including 35 that intersect the replay. Applying the newer-row overlap rule removed four distinct source rows, which explains the working count of \(429{,}394+1{,}716-4=431{,}106\).
- The resulting timeline has zero overlaps and four uncovered spans totalling **65 minutes 18.763 seconds** outside the replay. Filled idle represents **227.960 of 1,200** fleet machine-hours in the December 1–10 replay. Under the revised specification, the interval engine treats flagged idle and uncovered time as Unknown.
- The source uses UTC timestamp offsets and Unix seconds. Earlier audits verified that `elapsed` is in milliseconds. A small set of elapsed values differs by one millisecond from rounded timestamp boundaries. Use interval boundaries for coverage and clipping.
- The earlier audit reproduced the hourly state fractions by summing full intervals grouped by start hour. A row can therefore include time beyond the nominal clock hour. The hourly file is useful for comparison. Forecast features and labels use original interval boundaries.
- The SQLite carton-output query computes the change between consecutive readings on the same machine. Blank counters give Unknown changes. The reviewed cleaning query excludes two large `s_2` scheduled-downtime changes and 76 `s_4` decreases that reach the same counter baseline. Stage 01 reran the queries and verified the cleaned `s_2` and `s_4` totals of 8,292,863 and 15,430,136 net cartons.
- A counter change is recorded on the row where the new reading appears. At a state transition it can include packages counted during the preceding state. Validate counter timestamp alignment and permitted feature availability during Stage 02.

The previously reported label counts use the downtime-only target. Recompute combined operational-downtime labels and the coverage audit on the validated inputs in Stage 05.

## Stage 02 database checks

The verified build keeps **429,390 observed intervals**, **1,716 imputed intervals**, and **four explicit uncovered spans**. The revised state view represents the last two groups as Unknown. In the December replay the observed fraction is about **81.0%** of fleet machine-time. All 23,376 reference machine-hour keys matched a machine and start hour in the original CSV archive. That key match verifies the reference join. The raw interval data supplies the state durations.

The 4,384 reported-duration discrepancies each remain within one millisecond of the normalized boundaries. The checks use the rounded timestamp boundaries for coverage and detect zero overlaps.

The DuckDB counter view carries the 78 reviewed exclusions into the new database. It also marks an `s_4` pair on working line 266736 whose input counter decreased by 8 and output counter stayed flat. The valid delta columns flag unresolved changes across resets, missing readings, imputed spans, and uncovered boundaries. The signed source differences remain available for audit. [Stage 02 audit](../outputs/data_quality/stage_02_data_quality.json), [data dictionary](DATA_DICTIONARY.md)
