# Stage 03 · Exploratory data analysis and statistics

## Learning objectives

Run the exploratory analysis yourself, explain the denominator behind each percentage, calculate one real window's old and revised targets, and describe what the observed correlations can tell you about the packaging machines.

**Exploratory data analysis (EDA)** means describing and checking the data before fitting a model. We use the Stage 02 DuckDB observations and the SGT calendar before **2021-11-01 00:00**. The independent test and public replay come after that cutoff.

## Read the results in this order

1. Open the [EDA report](../outputs/reports/stage_03_eda_report.md) and [state mix](../outputs/charts/stage_03/state_mix.png). Fleet coverage is **55.16%** of the machine-time in scope. The green bar segments use all exposure as their denominator. The report's production percentages use observed time.
2. Compare [alarm Pareto](../outputs/charts/stage_03/alarm_pareto.png) with [alarm details](../outputs/eda/stage_03/alarm_pareto.csv). `A_065` has **16,777 observed episodes** and **767.74 recorded hours**. Frequency helps prioritize recurring alarms. Duration shows the recorded time burden. Use the activation flag to assess whether the start was observed.
3. Read [throughput](../outputs/eda/stage_03/throughput.csv) alongside [counter quality](../outputs/eda/stage_03/counter_quality.csv). It divides cartons from valid counter pairs by their measured exposure hours. The source records each delta at the current reading, and the preceding state describes the bracket between readings.
4. Compare [target sensitivity](../outputs/charts/stage_03/target_sensitivity.png) and [eligibility and coverage](../outputs/eda/stage_03/target_coverage.csv). On scheduled two-hour origins that could be issued and finish within scope, incomplete future coverage removes **18.78%** of windows starting during scheduled downtime and **4.95%** of those starting during production. A reported model score will need context about which windows had outcomes available for scoring.
5. Open [daily distributions and correlations](../outputs/charts/stage_03/daily_patterns.png). Use the [correlation table](../outputs/eda/stage_03/correlations.csv) to check how many machine-days contribute to each pair and compare the pooled result against the individual machines.

## The statistics with actual project numbers

This table uses fleet machine-days with an observed operational-downtime share. There are **2,043** such days out of **2,893** machine-days with exposure. Each retained machine-day gets equal weight in this descriptive distribution. The exposure-weighted fleet rate uses hours as its weights.

| Term | What to calculate and how to explain it |
|---|---|
| Mean | Add the available percentages and divide by their count. The daily mean is **17.22%**. |
| Median | Order the daily values and find the middle. It is **16.59%**. Check the histogram to see where high values lie. |
| Sample variance and standard deviation | Square the departures from the mean, sum them and divide by \(n-1\). The variance is **106.49 squared percentage points** and its square root is **10.32 percentage points**. |
| Percentiles and interquartile range | Q1 is the 25th percentile and Q3 is the 75th. The middle half spans **9.46% to 23.37%**. Subtracting the unrounded quartiles gives an IQR of **13.92 percentage points**. |
| Empirical distribution | Group the recorded daily percentages into bins and count the days in each one. Dividing a bin's count by 2,043 gives its relative frequency in this set of days. |
| Outlier screen | The IQR rule flags values outside \(Q_1-1.5\,IQR\) and \(Q_3+1.5\,IQR\). Here the upper fence is **44.25%** and **31 days** fall outside the fences. Open the day's coverage and source spans to investigate. |
| Pearson correlation | Centre both sets of paired values on their means, calculate the dot product of the centred values, and divide by their two lengths. Daily operational-downtime share and cartons per measured hour have **\(r=0.25\)** over **2,015** paired days. Performance loss can coexist with output, and coverage and machine mix affect the pooled result. This describes a linear association. |
| Class balance | Divide positives by the number of covered windows. For the 10-minute scheduled one-hour target, the old definition gives **14.18%** positives. The combined target gives **40.80%** on the same windows. The definition changes what counts as a positive. |

Use the [daily statistics table](../outputs/eda/stage_03/daily_statistics.csv) to check the unrounded values. The IQR calculation flags values for review and includes them in the descriptive summaries.

## A forecast-window example to calculate yourself

For `s_1` on **2020-01-02 at 00:45 SGT**, the next hour is fully observed. It contains **76.200 seconds** of unscheduled downtime and **781.710 seconds** of performance loss. The combined duration is **857.910 seconds**. With the 600-second threshold, the old label is **0** and the revised label is **1**.

Use the Stage 02 database in DbGate or DuckDB and run this statement. The timestamps in the query are UTC.

```sql
WITH bounds AS (
    SELECT epoch_ms(TIMESTAMP '2020-01-01 16:45:00') AS left_ms,
           epoch_ms(TIMESTAMP '2020-01-01 17:45:00') AS right_ms
)
SELECT state, SUM(overlap_ms(start_ms, end_ms, left_ms, right_ms)) AS duration_ms
FROM machine_states CROSS JOIN bounds
WHERE equipment_id = 's_1' AND coverage = 'observed'
  AND start_ms < right_ms AND end_ms > left_ms
GROUP BY state ORDER BY state;
```

Add the result rows to check the known coverage is 3,600,000 ms. Check the two disruption rows against 76,200 and 781,710 ms. Repeat for each horizon independently because its future coverage can differ.

## Walk through the files

| Location | What to notice |
|---|---|
| [run_eda.py](../src/eda/run_eda.py#L82) | Opens the DB in read-only mode. Python passes the chosen SGT cutoff to SQL, reads the results into lists of named records, and checks duration and window totals. |
| [stage_03_eda.sql](../SQL/stage_03_eda.sql#L25) | Splits each span at the SGT midnight boundary. `overlap_ms` gives the number of milliseconds inside each day. SQL aggregates the clipped pieces into daily and monthly rows. |
| [window_audit.py](../src/eda/window_audit.py#L17) | A NumPy array stores starts and ends in order. A cumulative total records the time up to each boundary. To measure a window, subtract the total at its beginning from the total at its end. |
| [inspect_machine](../src/eda/window_audit.py#L64) | Combines the 15-minute grid with observed state and alarm changes. Selects issue-time eligibility first and then checks the future coverage of each horizon. Repeats the classification at 5, 10, 15, 20, and 30 minutes. |
| [daily_statistics.py](../src/eda/daily_statistics.py#L15) | Calculates descriptive statistics with NumPy. Uses finite pairs for correlation so an unavailable throughput rate is never counted as zero. |
| [plots.py](../src/eda/plots.py#L132) | Uses Matplotlib to write the six PNGs from the same aggregate rows exported as CSV. |

A cumulative total works like the package counter you have already inspected. If there were 40 seconds of downtime before an interval and 55 seconds before the next timestamp, their difference is 15 seconds. The window audit builds separate totals for observed milliseconds, downtime, and performance loss so it can check coverage and then classify the two definitions independently.

## Run it independently

Open the Ubuntu WSL terminal in VS Code.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.eda.run_eda
.venv/bin/python -m unittest discover -s tests -v
```

Expect `EDA integrity: Pass`, the cutoff **2021-11-01 00:00 SGT**, and **16 passing tests**. The [register](../OUTPUT_FILE_REGISTER.md) lists the CSVs and charts. If the database is missing, rebuild it using the [Stage 02 lesson](05_DATA_ENGINEERING.md). If NumPy or Matplotlib is missing, install the pinned versions with `.venv/bin/python -m pip install -r requirements.txt`.

## Exercises

1. Calculate the two labels for the real window above. Explain why 857.910 seconds of operational downtime can include a period when cartons are still produced.
2. Read `target_sensitivity.csv`. For fleet scheduled one-hour windows at 10 minutes, subtract downtime-only positives from combined positives. Recompute the combined percentage using the covered count.
3. Look up the fleet daily operational-downtime statistics. Subtract Q1 from Q3 and calculate the upper IQR fence.
4. Change the end date and write to a practice folder with `.venv/bin/python -m src.eda.run_eda --end 2021-10-01 --output-root /tmp/forecast-stage03-practice`. Compare the fully covered scheduled one-hour windows with the main result.

## Suggested answers

1. The old label is 0 because 76.200 is below 600. The combined label is 1 because 857.910 reaches 600. Performance loss can occur while production continues at reduced performance.
2. \(60{,}023-20{,}855=39{,}168\) additional positives. \(60{,}023/147{,}102\) is about **40.80%**.
3. The unrounded IQR is about **13.918 percentage points**. The upper fence is about **44.251%**.
4. The practice run has **135,832 covered windows**, compared with **147,102** in the main run.

## Interview preparation

**Why did you report production share and observation coverage separately?** Production share describes what the machine did during recorded time. Coverage shows how much of the machine's timeline was observed, so I can judge how representative a machine comparison might be.

**How can a target change make a model seem easier to train?** Adding performance loss changes the frequency of positive labels. I compared both definitions on identical covered windows so the balance change is measurable. Future model comparisons must also account for the prediction cadence and test dates.

**What does the Pareto chart show?** It ranks anonymized alarm codes by observed episodes and shows their cumulative share. Engineers can investigate frequent codes alongside durations and source records.
