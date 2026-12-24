# Changelog

## 2026-12-24 SGT · Stages 13 and 14

- Published the dashboard and verified the portfolio link from desktop and mobile. [Production release](docs/DEPLOYMENT_GUIDE.md)
- Documented the measured model results, workload, label construction, and reproducibility steps. Captured the live risk and Copilot views and added a timed demonstration. [Case study](docs/PORTFOLIO_CASE_STUDY.md)
- Reran the frozen replay audit and application tests. Added a file-by-file walkthrough, five verified exercises, and Technical Q&A. [Stage 14 checks](docs/TEST_REPORT.md#stage-14-portfolio-verification)

## 2026-12-24 SGT · Vercel candidate

- Preserved the working dashboard as ver. 1F and built the candidate on the separate `vercel-date-labels` branch.
- Replaced browser-facing replay day numbers with local calendar dates and verified the production build and date rollovers. [Vercel handoff](docs/VERCEL_PREPARATION.md)

## 2026-12-24 SGT · Replay controls

- Day selection captures the displayed Singapore time. The time dropdown accepts 24-hour input or separate hour, minute and second selections.
- Jump continues playback at the selected speed once the chosen frame loads. Added clock and browser checks for carried times, explicit times, keyboard access and retry.

## 2026-12-23 SGT · Stage 12

- Independently checked all replay feature vectors, labels and frozen forecasts, and produced SQL expectations for 100 machine snapshots throughout the ten days.
- Added a repeatable integration suite for production HTTP routes, evidence availability, desktop investigation, browser clock isolation and 390 px mobile playback.
- Preserved the selected forecast horizon on evidence links and verified the fix from the Copilot through Forecasts and Explainable AI.

## 2026-12-23 SGT · Stage 11

- Added the Industrial AI Copilot with ten analytical tools, cited answers pinned to the question timestamp, and links to the corresponding dashboard evidence.
- Added deterministic question routing and an optional live AI integration that selects from verified findings. The local preview uses the deterministic path.
- Reconciled the worked example with four independent DuckDB queries and verified the Copilot in Chromium. Added a learning walkthrough, architecture notes, and ten focused tests.

## 2026-12-23 SGT · Stage 10

- Exported ten approved historical days with 8,843 state intervals and 27,174 frozen forecasts in a compressed replay archive.
- Added independent visitor clocks, four playback speeds, day and time jumps, automatic end pause, and timestamp-gated evidence across the dashboard.
- Verified the original event boundary, forecast and outcome maturity, mobile controls and browser session isolation. Added the replay lesson and eight automated replay tests.
- Simplified the dashboard controls. Pause freezes the clock and data, and Run reloads Day 1 at the browser's current Singapore time with the forecasts and calculations for that instant.

## 2026-12-21 SGT · Stage 09

- Built seven desktop-first dashboard views using a verified historical Day 1 snapshot and the frozen model artifacts.
- Added fleet ranking, interactive machine investigation, forecast and retrospective views, feature attribution, and validation charts.
- Passed the production build and desktop and mobile interaction checks. Added a WSL walkthrough, three SQL queries, and five focused snapshot tests.

## 2026-12-21 SGT · Stage 08

- Published calibrated SHAP contributions for 27,174 frozen replay forecasts, a waterfall for the worked example, and global feature importance.
- Measured permutation importance on October 16–31 and fitted five machine-specific Isolation Forests with separate September cutoffs.
- Verified 83,752 independent test anomaly scores and added two lessons, five practice queries, and nine automated tests.

## 2026-12-20 · Stage 07

- Refit the finalist recipes across three expanding folds, calibrated the September finalists on early October, and compared shared and machine-specific late-October alert cutoffs.
- Froze the horizon-specific classifier, calibration and cutoffs before independent November–December testing. Verified 167,504 forecasts, including 27,174 from the replay.
- Published test metrics, probability calibration, alert workload, and advance warning results. Added a validation lesson, five practice queries, and nine tests.

## 2026-12-20 · Stage 06

- Fitted prevalence and persistence benchmarks, logistic regression, random forests, and XGBoost on the approved training split.
- Compared pooled, machine-aware pooled, and separate machine models on September and saved the fitted pipelines.
- Reconciled all validation keys, model reload checks, and fleet ranking and probability metrics. Added the model training lesson and six tests.

## 2026-12-20 · Stage 05

- Built one- and two-hour labels and partitioned the archived origins chronologically.
- Audited label exclusions, overlap, and September sensitivity. Verified full label availability for the held-out December replay.
- Reconciled all outcome rows with independent SQL and verified 34 tests. Added the target engineering lesson and practice queries.

## 2026-12-20 · Stage 04

- Built scheduled and event-driven feature rows from the authoritative machine timeline.
- Added seven historical lookbacks, detailed stop and alarm patterns, and counter and speed features available at the forecast time.
- Verified 735,530 origins, 210 SQL duration comparisons, and 26 tests. Added a feature dictionary and reproducible walkthrough.

## 2026-12-20 · Authoritative machine log

- Rebuilt workspace checks, DuckDB, Parquet, and EDA from `raw_data.csv` and the hourly reference.
- Counted all idle intervals as machine time. Included idle state changes in the event analysis and used recorded values for alarm and counter calculations.
- Removed the log coverage metric and revised the SQL and Python exercises.

## 2026-12-20 · Stage 03 revision

- Applied Anton's confirmed idle classification to gap-filled idle and uncovered spans. Kept source coverage flags and recorded event evidence.
- Rebuilt state and coverage summaries, target sensitivity, statistics, and charts. The pre-test scope has 31,104.977 newly classified idle hours and zero Unknown hours.
- Added two regression tests for the classification and event origins. Verified 18 tests and revised the independent EDA exercises.

## 2026-12-19 · Stage 03

- Added observed coverage and operating-state analysis, alarm Pareto and transitions, counter summaries, throughput, daily and monthly statistics, and correlations.
- Compared downtime-only and combined operational downtime across both horizons, five thresholds, and three origin cadences before the test cutoff.
- Generated eleven CSVs, six charts, a reproducible report, and an artifact manifest. Verified 16 tests.
- Added the EDA and statistics lesson with actual SQL, a worked window, exercises, and interview questions.

## 2026-12-19 · Stage 02

- Pinned DuckDB 1.5.6. Built the local DuckDB database, validated interval Parquet, and measured data quality report.
- Added interval coverage, machine-state, transition, alarm episode, counter, and machine summary views.
- Verified eight practice queries and ten unit tests. Reconciled the Parquet contents with the validated database rows.
- Documented the schema, coverage decisions, SQL exercises, and code walkthrough.

## 2026-12-19 · Stage 01

- Established the project-local Python environment and verified the three input snapshots.
- Added a workspace check, four tests, a JSON audit report, progress tracking, and an output register.
- Recorded the revised combined operational-downtime target and the staged architecture.
- Reran the existing SQLite carton calculations and recorded the verified exclusions.
- Added the learning roadmap and a practical lesson on reproducing the setup checks.
