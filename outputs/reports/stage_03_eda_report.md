# Stage 03 · Exploratory data analysis

Scope: each machine's recorded timeline before **2021-11-01 at 00:00 SGT**. The analysis uses the Stage 02 DuckDB file.

## Operating time and observation coverage

The fleet has **69,362.40 machine-hours** of exposure within the analysis scope. Recorded observations cover **55.16%** of that exposure. Recorded unscheduled downtime and performance loss add up to **6,833.73 hours**.

| Machine | Observed hours | Unknown hours | Observed coverage | Production share of observed time | Unscheduled hours | Performance loss hours | Combined hours |
|---|---:|---:|---:|---:|---:|---:|---:|
| s_1 | 12,160.43 | 3,900.21 | 75.72% | 57.43% | 1,247.92 | 1,374.05 | 2,621.97 |
| s_2 | 4,826.12 | 7,255.47 | 39.95% | 24.52% | 479.92 | 314.55 | 794.47 |
| s_3 | 6,182.58 | 3,159.12 | 66.18% | 39.93% | 360.44 | 249.21 | 609.65 |
| s_4 | 6,137.02 | 9,934.89 | 38.18% | 36.83% | 290.21 | 1,316.64 | 1,606.84 |
| s_5 | 8,951.26 | 6,855.29 | 56.63% | 43.76% | 291.99 | 908.80 | 1,200.79 |

Production share uses observed time as the denominator. Unknown exposure includes filled idle and uncovered spans. Performance loss can include continuing production, so combined hours measure time in an operational disruption state.

## Alarms and transitions

| Fleet alarm code | Observed episodes | Extra episodes on the same machine | Duration hours | Cumulative episode share |
|---|---:|---:|---:|---:|
| A_065 | 16,777 | 16,776 | 767.74 | 21.09% |
| A_101 | 15,793 | 15,790 | 428.19 | 40.94% |
| A_005 | 9,957 | 9,952 | 108.59 | 53.45% |
| A_010 | 8,661 | 8,656 | 84.02 | 64.34% |
| A_020 | 4,001 | 3,996 | 85.94 | 69.37% |

An episode combines touching observed spans with the same active alarm code. Episodes starting at a coverage gap retain a separate observed-activation flag. The transition analysis counts changes between touching observed states.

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

| Origin | Horizon | Eligible | Fully covered | Unknown future | Downtime-only positives | Combined positives |
|---|---:|---:|---:|---:|---:|---:|
| event | 60 min | 372,139 | 364,247 | 7,892 (2.12%) | 89,877 (24.67%) | 240,825 (66.12%) |
| event | 120 min | 372,131 | 354,454 | 17,677 (4.75%) | 162,567 (45.86%) | 297,785 (84.01%) |
| hybrid | 60 min | 525,101 | 511,348 | 13,753 (2.62%) | 110,732 (21.65%) | 300,848 (58.83%) |
| hybrid | 120 min | 525,077 | 495,744 | 29,333 (5.59%) | 204,377 (41.23%) | 384,709 (77.60%) |
| scheduled | 60 min | 152,963 | 147,102 | 5,861 (3.83%) | 20,855 (14.18%) | 60,023 (40.80%) |
| scheduled | 120 min | 152,947 | 141,291 | 11,656 (7.62%) | 41,810 (29.59%) | 86,924 (61.52%) |

Eligible windows start in observed time and end by the analysis cutoff. The 60- and 120-minute coverage tests are independent. Both target definitions use the same fully covered windows at each horizon. The scheduled grid runs every 15 minutes. The event cohort uses observed state or alarm changes, and the hybrid cohort deduplicates their union. Nearby origins share future time, so a large count can include the same disruption repeatedly.

## Read the charts

| Chart | Industrial interpretation |
|---|---|
| [State mix](../charts/stage_03/state_mix.png) | See which time is observed, unknown, running, or disrupted before comparing the machines' production shares. |
| [Alarm Pareto](../charts/stage_03/alarm_pareto.png) | Rank frequent anonymized stop codes for investigation. The curve shows their cumulative share of all recorded episodes. |
| [Monthly disruption](../charts/stage_03/monthly_operational_downtime.png) | Compare disruption time over the recorded portion of each month. Review observed hours before interpreting a large swing. |
| [State changes](../charts/stage_03/state_transitions.png) | Follow which recorded states succeed each other. The chart includes observed changes, so persistence has its own duration measure. |
| [Target sensitivity](../charts/stage_03/target_sensitivity.png) | See how many fully observed scheduled windows qualify as the duration threshold increases. |
| [Daily patterns](../charts/stage_03/daily_patterns.png) | Inspect the distribution and linear relationships between daily indicators. Pair counts and machine-specific correlations are in the tables. |

## Reproduce and interpret

Run `.venv/bin/python -m src.eda.run_eda` from the project root. See the [learning lesson](../../learning/06_EDA_AND_STATISTICS.md) and [file register](../../OUTPUT_FILE_REGISTER.md). Use the aggregated window audit to review label balance, not to evaluate a fitted model.
