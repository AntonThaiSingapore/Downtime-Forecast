# Stage 03 · Exploratory data analysis and statistics

## Learning objectives

Run the exploratory analysis yourself, explain the denominator behind each percentage, calculate one real window's old and revised targets, and describe what the observed correlations can tell you about the packaging machines.

**Exploratory data analysis (EDA)** means describing and checking the data before fitting a model. We use the Stage 02 DuckDB observations and the SGT calendar before **2021-11-01 00:00**. The independent test and public replay come after that cutoff.

## Read the results in this order

1. Open the [EDA report](../outputs/reports/stage_03_eda_report.md) and [state mix](../outputs/charts/stage_03/state_mix.png). All idle intervals contribute to **39,983.437 hours**, or **57.64%** of fleet time. A state share divides the hours in the state by total machine hours.
2. Compare [alarm Pareto](../outputs/charts/stage_03/alarm_pareto.png) with [alarm details](../outputs/eda/stage_03/alarm_pareto.csv). `A_065` has **16,777 observed episodes** and **767.74 recorded hours**. Frequency helps prioritize recurring alarms. Duration shows the recorded time burden. Use the activation flag to assess whether the start was observed.
3. Read [throughput](../outputs/eda/stage_03/throughput.csv) alongside [counter quality](../outputs/eda/stage_03/counter_quality.csv). It divides cartons from valid counter pairs by their measured exposure hours. The source records each delta at the current reading, and the preceding state describes the bracket between readings.
4. Compare [target sensitivity](../outputs/charts/stage_03/target_sensitivity.png) and [window eligibility](../outputs/eda/stage_03/target_coverage.csv). There are **277,432** complete scheduled one-hour windows and **277,412** complete two-hour windows. Changes into and out of idle also contribute to the event cohort. [Window checks](../docs/DATA_QUALITY_REPORT.md#stage-03-state-and-forecast-window-checks)
5. Open [daily distributions and correlations](../outputs/charts/stage_03/daily_patterns.png). Use the [correlation table](../outputs/eda/stage_03/correlations.csv) to check how many machine-days contribute to each pair and compare the pooled result against the individual machines.

## The statistics with actual project numbers

This table uses **2,893** machine-days. Days spent entirely in idle have zero operational downtime. Each machine-day gets equal weight in this descriptive distribution. The exposure-weighted fleet rate uses hours as its weights.

| Term | What to calculate and how to explain it |
|---|---|
| Mean | Add the available percentages and divide by their count. The daily mean is **9.85%**. |
| Median | Order the daily values and find the middle. It is **7.61%**. Check the histogram to see where high values lie. |
| Sample variance and standard deviation | Square the departures from the mean, sum them and divide by \(n-1\). The variance is **101.24 squared percentage points** and its square root is **10.06 percentage points**. |
| Percentiles and interquartile range | Q1 is the 25th percentile and Q3 is the 75th. The middle half spans **0.00% to 16.68%**. Subtracting the unrounded quartiles gives an IQR of **16.68 percentage points**. |
| Empirical distribution | Group the daily percentages into bins and count the days in each one. Dividing a bin's count by 2,893 gives its relative frequency in this set of days. |
| Outlier screen | The IQR rule flags values outside \(Q_1-1.5\,IQR\) and \(Q_3+1.5\,IQR\). Here the upper fence is **41.69%** and **13 days** fall outside the fences. Open the day's intervals to investigate. |
| Pearson correlation | Centre both sets of paired values on their means, calculate the dot product of the centred values, and divide by their two lengths. Daily operational-downtime share and cartons per measured hour have **\(r=0.35\)** over **2,015** paired days. Performance loss can coexist with output, and machine mix and available counter readings affect the pooled result. This describes a linear association. |
| Class balance | Divide positives by the number of covered windows. At the 10-minute cutoff, the scheduled one-hour downtime-only target gives **7.65%** positives. The combined target gives **22.12%** on the same windows. |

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
WHERE equipment_id = 's_1'
  AND start_ms < right_ms AND end_ms > left_ms
GROUP BY state ORDER BY state;
```

Add the result rows to check the window contains all 3,600,000 ms. Check the two disruption rows against 76,200 and 781,710 ms. Repeat for each horizon independently.

## Walk through the files

| Location | What to notice |
|---|---|
| [run_eda.py](../src/eda/run_eda.py#L79) | Opens the DB in read-only mode. Python passes the chosen SGT cutoff to SQL, reads the results into lists of named records, and checks duration and window totals. |
| [stage_03_eda.sql](../SQL/stage_03_eda.sql#L3) | Clips the Stage 02 timeline at the analysis cutoff. The daily query splits each span at SGT midnight and sums the milliseconds from `overlap_ms`. |
| [duration_before](../src/time_windows.py#L23) | A NumPy array stores starts and ends in order. A cumulative total records the time up to each boundary. To measure a window, subtract the total at its beginning from the total at its end. |
| [inspect_machine](../src/eda/window_audit.py#L40) | Combines the 15-minute grid with state changes and changes between recorded alarm values. Checks the future window separately for each horizon and compares duration cutoffs of 5, 10, 15, 20, and 30 minutes. |
| [daily_statistics.py](../src/eda/daily_statistics.py#L14) | Calculates descriptive statistics with NumPy. A correlation uses days that have values for both metrics. |
| [plots.py](../src/eda/plots.py#L128) | Uses Matplotlib to write the six PNGs from the same aggregate rows exported as CSV. |

A cumulative total works like the package counter you have already inspected. If there were 40 seconds of downtime before an interval and 55 seconds before the next timestamp, their difference is 15 seconds. The window audit builds separate totals for timeline milliseconds, downtime, and performance loss. Idle adds to the timeline total and contributes zero to the two disruption totals.

## Run it independently

Open the Ubuntu WSL terminal in VS Code.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.eda.run_eda
.venv/bin/python -m unittest discover -s tests -v
```

Expect `EDA integrity: Pass`, the cutoff **2021-11-01 00:00 SGT**, and the passing tests listed in the [test report](../docs/TEST_REPORT.md). The [register](../OUTPUT_FILE_REGISTER.md) lists the CSVs and charts. If the database is missing, rebuild it using the [Stage 02 lesson](05_DATA_ENGINEERING.md). If NumPy or Matplotlib is missing, install the pinned versions with `.venv/bin/python -m pip install -r requirements.txt`.

## Exercises

1. Calculate the two labels for the real window above. Explain why 857.910 seconds of operational downtime can include a period when cartons are still produced.
2. Read `target_sensitivity.csv`. For fleet scheduled one-hour windows at 10 minutes, subtract downtime-only positives from combined positives. Recompute the combined percentage using the covered count.
3. Look up the fleet daily operational-downtime statistics. Subtract Q1 from Q3 and calculate the upper IQR fence.
4. Change the end date and write to a practice folder with `.venv/bin/python -m src.eda.run_eda --end 2021-10-01 --output-root /tmp/forecast-stage03-practice`. Compare the fully covered scheduled one-hour windows with the main result.
5. Open `machine_summary.csv`. For `s_1`, divide `idle_ms` by 3,600,000 to calculate idle hours. Divide `idle_ms` by `exposure_ms` and multiply by 100 for the idle share.

## Suggested answers

1. The old label is 0 because 76.200 is below 600. The combined label is 1 because 857.910 reaches 600. Performance loss can occur while production continues at reduced performance.
2. \(61{,}373-21{,}232=40{,}141\) additional positives. \(61{,}373/277{,}432\) is about **22.12%**.
3. The IQR is about **16.676 percentage points**. The upper fence is about **41.689%**.
4. The practice run has **262,552 covered windows**, compared with **277,432** in the main run.
5. For `s_1`, \(18{,}137{,}175{,}130/3{,}600{,}000\) gives **5,038.104 idle hours**. The idle share is \(100\times18{,}137{,}175{,}130/57{,}818{,}311{,}093=\) **31.37%**.

## Interview preparation

**How does the timeline determine an event forecast?** A change from production to idle is a state event. A change between two recorded alarm values can also trigger a forecast. When both happen at the same timestamp, I count one forecast for that machine.

**How can a target change make a model seem easier to train?** Adding performance loss changes the frequency of positive labels. I compared both definitions on identical covered windows so the balance change is measurable. Future model comparisons must also account for the prediction cadence and test dates.

**What does the Pareto chart show?** It ranks anonymized alarm codes by observed episodes and shows their cumulative share. Engineers can investigate frequent codes alongside durations and source records.
