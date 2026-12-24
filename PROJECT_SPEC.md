# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai for [antonthai.dev](https://antonthai.dev).

## Business problem

Estimate near-term operational disruption risk for five packaging machines, `s_1` through `s_5`. A production, maintenance, or reliability engineer should be able to see which machine needs investigation, inspect recent alarm and state changes, and trace a probability or Copilot finding to the underlying evidence. The replay is a public portfolio demonstration of decision support.

## Input and data quality

| Input | Role |
|---|---|
| `data/raw/raw_data.csv` | Authoritative machine log for data engineering, features, labels, and replay. |
| `data/raw/sequences_1h_data.csv` | Published hourly reference for exploratory comparisons. |
| `SQL/calculate_output.sql` | Existing SQLite calculation of adjacent output-counter changes by machine. |
| `SQL/clean_output_outliers.sql` | Existing SQLite audit and exclusion of reviewed counter discontinuities. |

Use source interval timestamps with their recorded UTC offsets and an SGT calendar for presentation and replay. Preserve the timestamp strings and working CSV line numbers. Use half-open intervals `[start, end)` and millisecond boundaries to count a duration once. Use the state in every row of `raw_data.csv`. The timeline includes the four remaining internal gaps as confirmed idle. An alarm, speed, or counter reading requires a value in the log.

## Forecast definition

**Operational downtime = unscheduled downtime + performance loss.** Calculate the two component durations and the combined measure independently of the stored state names. Performance loss can include production at reduced performance. The combined duration measures time exposed to disruption. Carton loss is a separate quantity.

For a prediction time \(t\) and horizon \(H\), total the portions of the two states inside \([t,t+H)\). For a fully classified window, the target is **1** when the total reaches **600 seconds** and **0** below that threshold. Use **Unknown** when the machine timeline provides only part of the future window. Check the 60- and 120-minute windows independently. The contribution of an ongoing event begins at \(t\).

As a worked example, 360 seconds of unscheduled downtime plus 255 seconds of performance loss gives 615 seconds of operational downtime. In a fully classified window that is a positive label. The earlier downtime-only definition gives 360 seconds for the same window. Rebuild and compare the labels before evaluating models.

## Prediction and validation design

- Run scheduled forecasts at the quarter-hour and event forecasts on a machine state change or a change between recorded alarm values. Publish one forecast per machine and timestamp if triggers coincide.
- Determine eligibility and features from evidence available at the issue time. A complete future window within the assigned partition is required to score an outcome.
- Use separate horizon-specific labels and report model performance by machine, issue state, and trigger. Quantify missing-label selection bias and dependence between overlapping windows.
- Use the verified Stage 05 chronological splits in Singapore time. Training runs through August 2021, model comparison uses September, probability calibration and alert-policy selection use October, and independent testing uses November–December, including the December 1–10 replay. Origins from January 1, 2022 onward are outside the study. A label window can end at its split's exclusive boundary.
- Build historical prevalence and persistence baselines. Compare logistic regression, random forest and one gradient-boosting model. Compare pooled and machine-specific models and alert cutoffs. Freeze the chosen models, preprocessing, calibration and alert cutoffs before independent testing.
- The Stage 06 first comparison fits those benchmarks and logistic regression, random forest, and XGBoost with 12 historical inputs. The saved bundles include pooled, pooled with machine ID, and separate machine candidates for Stage 07. [Training lesson](learning/09_MODEL_TRAINING.md)
- Stage 07 uses September average precision to choose a classifier for each horizon. It fits sigmoid calibration on October 1–15, excluding windows that cross October 16, and compares cutoffs on October 16–31 using F1 and measured alert workload. The frozen policy uses a pooled one-hour random forest with machine ID and individual machine cutoffs, and two-hour XGBoost models fitted separately with a shared cutoff. The independent test reports classification, ranking, probability calibration, forecast availability, alert workload and lead time. [Validation lesson](learning/10_MODEL_VALIDATION.md)
- Keep 10 minutes as the business threshold. Compare alternate durations of 5, 15, 20, and 30 minutes on validation. The alert cutoff is a separate probability setting selected with validation data.
- Start with a compact feature set. Evaluate lookbacks of 15, 30, 60, 120, 180, 360, and 1,440 minutes in subsequent feature comparisons. Document units, time boundaries, source columns, missingness, and availability for each implemented feature.
- The Stage 04 table contains historical inputs at each eligible machine and forecast origin. Choose one Stage 05 horizon and use `equipment_id, origin_ms` to join its outcomes. Pass only historical columns to the model and use the selected horizon's `target` as the outcome. [Feature dictionary](docs/FEATURE_DICTIONARY.md), [target lesson](learning/08_TARGET_ENGINEERING.md)

## Portfolio application

Train locally. Use DuckDB and Parquet for analytical data and versioned, compact assets for the hosted replay. The desktop-first website covers an executive overview, fleet monitoring, machine investigation, forecasting, explanations, the Copilot, model performance, and methodology.

The replay uses December 1–10, 2021. The production version labels the first replay day with the browser's local date and advances dates by calendar day. It initializes the first day at the current SGT time of day and advances an independent clock for each visitor. It provides 1×, 10×, 60×, and 600× playback, Run, Pause, time navigation, and machine selection. Missing observations display Unknown. Replay evidence stays within the clock, and completed outcomes appear in the retrospective view.

Use feature importance and SHAP to explain model contributions. Use Isolation Forest to score unusual patterns. The Copilot presents recorded facts, calculated statistics, model scores, explanations, and hypotheses for human investigation through structured, read-only tools and a deterministic fallback.

The Copilot answers each question at its submitted replay time and links findings to their timestamped evidence. Historical statistics use a three-hour default lookback and accept requests between one minute and 24 hours. Live AI is an optional server integration that selects tools and verified findings. Equipment-specific alarm definitions and procedures require verified documents. [Copilot design](docs/COPILOT_ARCHITECTURE.md)

Stage 08 estimates local Shapley contributions on the calibrated probability scale using training references. It aggregates those contributions over replay and measures permutation importance on late October. Per-machine Isolation Forests use scheduled training origins through August and a September anomaly cutoff. The two kinds of scores have separate fields and meanings. [Explanation lesson](learning/11_EXPLAINABLE_AI.md), [anomaly lesson](learning/12_ANOMALY_DETECTION.md)

Stage 09 delivers the local desktop dashboard at a verified Day 1 snapshot. Downtime Risk ranks machines by their saved one- or two-hour risk. Investigation, forecast history, explanations and validation trace the saved data and source rows. Retrospective outcomes are available in a separate view for windows that have ended by the snapshot. [Dashboard lesson](learning/13_APPLICATION_ARCHITECTURE.md)

Stage 10 connects the dashboard to an independent clock in each browser. The clock starts at the current Singapore time on Day 1 at 1×. Pause freezes the displayed data. Selecting a day captures the displayed time, which can be edited through the 24-hour time dropdown. Jump loads the chosen day and time and continues at the selected speed. Run maps the browser's current time to Day 1 in SGT. The browser renders evidence frames from the fixed ten-day archive, with closure-time measurements and completed outcomes gated by their original millisecond timestamps. [Replay lesson](learning/HISTORICAL_REPLAY.md)

The scope covers near-term operational risk. Specific component diagnosis and remaining useful life require evidence beyond these logs. Hosting, external publication, paid API activation, and DNS changes are separate approval points.

The GitHub repository is `AntonThaiSingapore/Downtime-Forecast`. The Vercel project is `anton-thai/downtime-risk-forecast` and the public domain is `downtime-risk-forecast.antonthai.dev`. [Production deployment guide](docs/DEPLOYMENT_GUIDE.md) · [Application architecture](docs/APPLICATION_ARCHITECTURE.md)
