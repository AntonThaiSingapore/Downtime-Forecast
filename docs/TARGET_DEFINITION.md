# Forecast target

For each machine, prediction time $t$, and horizon $H$ of 60 or 120 minutes, the outcome window is $[t,t+H)$. The target is positive when the combined unscheduled downtime and performance loss in that window is **at least 600 seconds**. Scheduled downtime, idle, and production contribute to observed state coverage. [Target code](../src/feature_engineering/target_windows.py#L30)

For a machine interval $[s,e)$, the intersection in the forecast window is

```text
overlap = max(0, min(e, t + H) − max(s, t))
```

Sum the overlap for both disruption states. For a stop already open, only its portion from $t$ onward enters the target. The elapsed part can be a historical input. Normalize all timestamps to integer milliseconds. A label needs full state coverage for its own horizon with zero additional millisecond tolerance. A window may end exactly at the exclusive split boundary. Unobserved future time, a window crossing a partition, and an origin outside the study have distinct audit statuses.

| Horizon | Total origins | Excluded overall | Crosses partition | Incomplete future | Outside study |
| --- | ---: | ---: | ---: | ---: | ---: |
| 60 minutes | 735,530 | 1,155 (0.157%) | 160 | 5 | 990 |
| 120 minutes | 735,530 | 1,368 (0.186%) | 366 | 12 | 990 |

The independent test excludes 56 of 83,752 one-hour outcomes and 147 of 83,752 two-hour outcomes. The partition boundary accounts for most exclusions. Machine, state, and trigger breakdowns allow a check for disproportionately excluded observations. These counts describe the cleaned timeline and its confirmed idle assumptions. They cannot measure activity that the source never observed. [Exclusions by cohort](../outputs/evaluation/stage_05_label_counts.csv) · [Threshold sensitivity at 5, 10, 15, 20 and 30 minutes](../outputs/evaluation/stage_05_label_sensitivity.csv)

At the worked `s_1` event origin, the one-hour window contained **572.100 seconds** of unscheduled downtime and **1,495.561 seconds** of performance loss. Their sum, **2,067.661 seconds**, yields label **1**. The one-hour and two-hour labels at that origin have the same sum because the additional hour contains zero duration in either disruption state. The replay exposes each outcome after its own window ends. [Reconstruct the label from machine states](../learning/17_CODE_WALKTHROUGH.md#3-rebuild-the-future-label)
