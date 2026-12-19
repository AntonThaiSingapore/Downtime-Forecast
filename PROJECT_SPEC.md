# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai for [antonthai.dev](https://antonthai.dev).

## Business problem

Estimate near-term operational disruption risk for five packaging machines, `s_1` through `s_5`. A production, maintenance, or reliability engineer should be able to see which machine needs investigation, inspect recent alarm and state changes, and trace a probability or Copilot finding to the underlying evidence. The replay is a public portfolio demonstration of decision support.

## Input and data quality

| Input | Role |
|---|---|
| `data/raw/raw_data.csv` | Primary working snapshot for data engineering, features, labels, and replay. |
| `data/raw/raw_data_original.csv` | Preserved original intervals for comparisons and source traceability. |
| `data/raw/sequences_1h_data.csv` | Published hourly reference for exploratory comparisons. |
| `SQL/calculate_output.sql` | Existing SQLite calculation of adjacent output-counter changes by machine. |
| `SQL/clean_output_outliers.sql` | Existing SQLite audit and exclusion of reviewed counter discontinuities. |

Use source interval timestamps with their recorded UTC offsets and an SGT calendar for presentation and replay. Preserve the original timestamp strings and row provenance. Use half-open intervals `[start, end)` and millisecond boundaries to count a duration once. Uncovered time and gap-filled idle marked `is_imputed=true` are Unknown as observations. Keep the historical flags and previous cleaning decisions traceable in processed results.

## Forecast definition

**Operational downtime = observed unscheduled downtime + observed performance loss.** Calculate the two component durations and the combined measure independently of the stored state names. Performance loss can include production at reduced performance. The combined duration measures time exposed to disruption. Carton loss is a separate quantity.

For a prediction time \(t\) and horizon \(H\), total the portions of the two states inside \([t,t+H)\). The target is **1** when the total reaches **600 seconds**, **0** for a fully observed window below that threshold, and **Unknown** when valid future state coverage is incomplete. Check the 60- and 120-minute windows independently. The contribution of an ongoing event begins at \(t\).

As a worked example, 360 seconds of unscheduled downtime plus 255 seconds of performance loss gives 615 seconds of operational downtime. In a fully observed window that is a positive label. The earlier downtime-only definition gives 360 seconds for the same window. Rebuild and compare the labels before evaluating models.

## Prediction and validation design

- Run scheduled forecasts at the quarter-hour and event forecasts on a machine state change or alarm activation, change, or clearance. Publish one forecast per machine and timestamp if triggers coincide.
- Determine eligibility and features from observations available at the issue time. Future observation coverage decides whether the outcome can be scored.
- Use separate horizon-specific labels and report model performance by machine, issue state, and trigger. Quantify missing-label selection bias and dependence between overlapping windows.
- Use chronological splits with December 1–10, 2021 inside the independent test period. The planning baseline is training through August 2021, model comparison in September, probability calibration and alert-policy selection in October, and independent testing in November–December. Verify split suitability against the rebuilt examples and keep each label window inside its assigned split.
- Build historical prevalence and persistence baselines. Compare logistic regression, random forest and one gradient-boosting model. Compare pooled and machine-specific models and alert cutoffs. Freeze the chosen models, preprocessing, calibration and alert cutoffs before independent testing.
- Keep 10 minutes as the business threshold. Compare alternate durations of 5, 15, 20, and 30 minutes on validation. The alert cutoff is a separate probability setting selected with validation data.
- Start with a compact feature set. Evaluate lookbacks of 15, 30, 60, 120, 180, 360, and 1,440 minutes in subsequent feature comparisons. Document units, time boundaries, source columns, missingness, and availability for each implemented feature.

## Portfolio application

Train locally. Use DuckDB and Parquet for analytical data and versioned, compact assets for the hosted replay. The desktop-first website covers an executive overview, fleet monitoring, machine investigation, forecasting, explanations, the Copilot, model performance, and methodology.

The replay uses December 1–10, 2021. Display Day 1–Day 10 and SGT. Initialize Day 1 at the current SGT time of day and advance an independent clock for each visitor. Provide 1×, 10×, 60×, and 600× playback, play, pause, restart, time navigation, and machine selection. Show Unknown for missing observations. Keep replay evidence within the clock and make completed outcomes available in the retrospective view.

Use feature importance and SHAP to explain model contributions. Use Isolation Forest to score unusual patterns. The Copilot presents recorded facts, calculated statistics, model scores, explanations, and hypotheses for human investigation through structured, read-only tools and a deterministic fallback.

The scope covers near-term operational risk. Specific component diagnosis and remaining useful life require evidence beyond these logs. Hosting, external publication, paid API activation, and DNS changes are separate approval points.

The proposed repository and Vercel project are `downtime-risk-forecast`. The proposed public domain is `forecast.antonthai.dev`. See the [planned architecture](docs/APPLICATION_ARCHITECTURE.md) and [current progress](PROJECT_PROGRESS.md).
