# Stage 03 · Exploratory data analysis

The analysis uses the machine timeline derived from raw_data.csv before **2021-11-01 at 00:00 SGT**.

## Operating time by state

The fleet has **69,362.40 machine-hours**, including **39,983.44 idle hours** (57.64%). Recorded unscheduled downtime and performance loss add up to **6,833.73 hours**.

| Machine | Total hours | Production hours | Idle hours | Idle share | Scheduled hours | Unscheduled hours | Performance loss hours | Combined hours |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| s_1 | 16,060.64 | 6,983.86 | 5,038.10 | 31.37% | 1,416.71 | 1,247.92 | 1,374.05 | 2,621.97 |
| s_2 | 12,081.59 | 1,183.43 | 8,888.02 | 73.57% | 1,215.66 | 479.92 | 314.55 | 794.47 |
| s_3 | 9,341.70 | 2,468.72 | 5,670.34 | 60.70% | 592.99 | 360.44 | 249.21 | 609.65 |
| s_4 | 16,071.92 | 2,260.39 | 11,202.58 | 69.70% | 1,002.10 | 290.21 | 1,316.64 | 1,606.84 |
| s_5 | 15,806.55 | 3,916.76 | 9,184.39 | 58.10% | 1,504.61 | 291.99 | 908.80 | 1,200.79 |

State shares divide the duration in each state by total machine time. Alarm and counter calculations use available readings. Performance loss can include continuing production, so combined hours measure time in an operational disruption state.

## Alarms and transitions

| Fleet alarm code | Observed episodes | Extra episodes on the same machine | Duration hours | Cumulative episode share |
|---|---:|---:|---:|---:|
| A_065 | 16,777 | 16,776 | 767.74 | 21.09% |
| A_101 | 15,793 | 15,790 | 428.19 | 40.94% |
| A_005 | 9,957 | 9,952 | 108.59 | 53.45% |
| A_010 | 8,661 | 8,656 | 84.02 | 64.34% |
| A_020 | 4,001 | 3,996 | 85.94 | 69.37% |

An episode combines touching intervals with the same recorded active alarm code. An alarm activation requires a recorded value on both sides of the change. The transition analysis counts changes between touching states, including idle.

## Counter quality and measured throughput

| Machine | Valid pairs | Measured pair hours | Cartons from valid pairs | Cartons per measured hour |
|---|---:|---:|---:|---:|
| s_1 | 115,052 | 12,072.17 | 30,843,183 | 2,554.9 |
| s_2 | 61,823 | 4,717.99 | 7,240,441 | 1,534.6 |
| s_3 | 28,551 | 6,129.19 | 9,674,377 | 1,578.4 |
| s_4 | 79,680 | 5,990.82 | 12,924,856 | 2,157.4 |
| s_5 | 87,535 | 8,883.39 | 24,371,363 | 2,743.5 |

The pair starts and ends bracket the counter change. The state breakdown uses the preceding row as a traceable context for that bracket. The exact sampling phase of the counters is unknown. The throughput denominator is the sum of valid pair spans. Daily rates use pairs within one calendar day. Reset and missing pairs remain visible in the counter-quality table.

## Target comparison at 10 minutes

| Origin | Horizon | Candidates | Unknown at issue | Crosses cutoff | Unknown future | Fully covered | Downtime-only positives | Combined positives |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| event | 60 min | 373,362 | 0 (0.00%) | 4 (0.00%) | 0 (0.00%) | 373,358 | 90,632 (24.27%) | 243,001 (65.09%) |
| event | 120 min | 373,362 | 0 (0.00%) | 12 (0.00%) | 0 (0.00%) | 373,350 | 165,968 (44.45%) | 306,808 (82.18%) |
| hybrid | 60 min | 650,788 | 0 (0.00%) | 19 (0.00%) | 0 (0.00%) | 650,769 | 111,856 (17.19%) | 304,362 (46.77%) |
| hybrid | 120 min | 650,788 | 0 (0.00%) | 47 (0.01%) | 0 (0.00%) | 650,741 | 209,274 (32.16%) | 398,311 (61.21%) |
| scheduled | 60 min | 277,447 | 0 (0.00%) | 15 (0.01%) | 0 (0.00%) | 277,432 | 21,232 (7.65%) | 61,373 (22.12%) |
| scheduled | 120 min | 277,447 | 0 (0.00%) | 35 (0.01%) | 0 (0.00%) | 277,412 | 43,316 (15.61%) | 91,516 (32.99%) |

Eligible windows start within the machine timeline and end by the analysis cutoff. Idle contributes zero disruption time under both definitions. A complete window requires an exact duration match in normalized milliseconds, checked independently for each horizon. The issue and cutoff percentages use all candidates. Unknown future uses eligible windows. Both target definitions use the same fully covered windows.

The scheduled grid runs every 15 minutes. The event cohort uses state changes and changes between recorded alarm values. The hybrid cohort deduplicates their union. Nearby origins share future time, so a large count can include the same disruption repeatedly.

## Read the charts

| Chart | Industrial interpretation |
|---|---|
| [State mix](../charts/stage_03/state_mix.png) | Compare time in production, idle, and disruption states. |
| [Alarm Pareto](../charts/stage_03/alarm_pareto.png) | Rank frequent anonymized stop codes for investigation. The curve shows their cumulative share of all recorded episodes. |
| [Monthly disruption](../charts/stage_03/monthly_operational_downtime.png) | Compare disruption time as a share of machine time. |
| [State changes](../charts/stage_03/state_transitions.png) | Follow which states succeed each other, including transitions into and out of idle. |
| [Target sensitivity](../charts/stage_03/target_sensitivity.png) | See how many fully covered scheduled windows qualify as the duration threshold increases. |
| [Daily patterns](../charts/stage_03/daily_patterns.png) | Inspect the distribution and linear relationships between daily indicators. Pair counts and machine-specific correlations are in the tables. |

## Reproduce and interpret

Run `.venv/bin/python -m src.eda.run_eda` from the project root. See the [learning lesson](../../learning/06_EDA_AND_STATISTICS.md) and [file register](../../OUTPUT_FILE_REGISTER.md). Use the aggregated window audit to review label balance before fitting a model.
