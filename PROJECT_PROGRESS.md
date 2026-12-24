# Project progress

Project: **Downtime Risk and Performance Loss Forecast**, Showcase 02 by Anton Thai.

**Stages 13 and 14 complete on 2026-12-24 SGT.** The production demo is live and the Stage 14 package is on the `stage-14-documentation` branch. [Release guide](docs/DEPLOYMENT_GUIDE.md) · [Case study](docs/PORTFOLIO_CASE_STUDY.md)

| Stage | Work | Status and evidence |
|---|---|---|
| 01 | Workspace inspection and project setup | **Complete.** Isolated Python environment, two verified active inputs, four passing unit tests, and verified SQLite counter queries. |
| 02 | Data engineering and DuckDB | **Complete.** Built the local database, typed Parquet, audit, six new tests, and eight verified SQL examples. |
| 03 | Exploratory data analysis | **Complete.** Rebuilt eleven tables, six charts, and the pre-test target comparison using the authoritative machine timeline. Eight analytical tests pass. |
| 04 | Feature engineering | **Complete.** Verified 735,530 forecast origins, 146 columns, seven basic lookbacks, a feature dictionary, and an independent SQL walkthrough. |
| 05 | Forecast target engineering | **Complete.** Verified 1,471,060 outcome rows, chronological splits, September sensitivity, and complete replay labels for both horizons. |
| 06 | Machine Learning training | **Complete.** Fitted two benchmark rules and 42 classifier pipelines. Verified September predictions and metrics for both horizons. |
| 07 | Model validation and comparison | **Complete.** Compared the finalists and both cutoff policies, froze the choices, and verified 167,504 independent test forecasts. |
| 08 | Explainable AI and anomaly detection | **Complete.** Verified 27,174 replay explanations, global and permutation importance, three charts, and 83,752 test anomaly scores. |
| 09 | Dashboard development | **Complete.** Seven dashboard views, a verified Day 1 preview, and desktop and mobile browser checks. |
| 10 | Historical replay | **Complete.** All five machines, ten historical days, browser-owned clocks, timestamp-gated evidence, and four playback speeds. |
| 11 | Industrial AI Copilot | **Complete.** Ten evidence tools, cited answers at the replay time, and an optional live integration tested with simulated responses. |
| 12 | Integration testing | **Complete.** Verified the replay data and frozen models, tested production APIs against 100 DuckDB machine snapshots, and checked the desktop and mobile workflows. |
| 13 | GitHub and Vercel deployment | **Complete.** Dashboard production and portfolio link verified over HTTPS, including desktop and mobile click-through. |
| 14 | Final documentation and portfolio integration | **Complete.** Case study, verified results, screenshots, README, reproducibility guide, independent exercises, and Technical Q&A on [the Stage 14 branch](https://github.com/AntonThaiSingapore/Downtime-Forecast/tree/stage-14-documentation). |

## Stage 01 handoff

- **Completed work and files.** Inspected the workspace, created `.venv`, and added [check_workspace.py](src/check_workspace.py), [its tests](tests/test_workspace_check.py), [project specifications](PROJECT_SPEC.md), [architecture](docs/APPLICATION_ARCHITECTURE.md), [data quality notes](docs/DATA_QUALITY_REPORT.md), [persistent instructions](AGENTS.md), requirements, Git ignore rules, and the tracking documents.
- **Generated output.** [Stage 01 workspace check](outputs/data_quality/stage_01_workspace_check.json) records actual input counts, checks, and runtime details. [Output register](OUTPUT_FILE_REGISTER.md)
- **Learning.** Read the [roadmap](learning/00_LEARNING_GUIDE.md), then work through the [setup lesson](learning/01_PROJECT_SETUP.md), its independent exercises, and the interview questions.
- **Decisions.** Use `raw_data.csv` as the interval log and the hourly CSV as a reference. Use combined unscheduled downtime and performance loss. [Decision log](DECISION_LOG.md)
- **Setup findings.** The project uses Python 3.14.6 in `.venv`. Git 2.53.0 is present. Git reports no usable repository in this session and the visible `.git` directory is read-only. DuckDB installation and DBGate connection verification belong to Stage 02.

| Stage 01 check | Result | Evidence |
|---|---|---|
| Local Python virtual environment and package integrity | Pass | Python 3.14.6, `pip check` |
| CSV fingerprints, field counts, and machine identifiers | Pass | Both active inputs pass the workspace check |
| Workspace checker unit tests | Pass | 4 of 4 tests |
| Existing SQLite carton-output and cleaning SQL | Pass | 78 scoped exclusions and the expected `s_2` and `s_4` totals |
| Git repository readability | Fail | Git reports no usable repository in the workspace session |
| DuckDB, feature labels, ML, webpage, replay, and deployment checks during Stage 01 | Not Run | The Stage 02 results are below |

## Stage 02 handoff

- **Completed work.** Installed DuckDB 1.5.6 into the project `.venv`. Imported the authoritative log and hourly reference. Built the machine timeline, alarm and counter views, and exported typed records.
- **Code.** [Python builder](src/data_engineering/build_database.py), [DuckDB schema](SQL/build_duckdb_tables.sql), and [practice queries](SQL/stage_02_examples.sql).
- **Outputs.** [DuckDB file](data/database/downtime_forecast.duckdb), [validated interval Parquet](data/processed/validated_intervals.parquet), [data quality audit](outputs/data_quality/stage_02_data_quality.json), and [output register](OUTPUT_FILE_REGISTER.md).
- **Decisions.** Use integer milliseconds and half-open intervals. The machine timeline includes all CSV states plus four confirmed idle spans. Treat known counter discontinuities and unreliable neighbouring readings as unavailable, and use interval closure as the conservative counter availability time. [Decision log](DECISION_LOG.md)
- **Learning.** Run the build and tests from WSL, practise [SQL in DbGate](learning/04_SQL_AND_DUCKDB.md), and verify the [data engineering lesson](learning/05_DATA_ENGINEERING.md) before progressing.
- **Outstanding setup.** DbGate Desktop was unavailable for an interactive connection test in this WSL session. All local query examples passed through the DuckDB Python client. [Test report](docs/TEST_REPORT.md)
- **Next step.** After review, use the verified DuckDB tables to build the Stage 03 state-duration, downtime, performance-loss, alarm, and throughput analyses.

| Stage 02 check | Result | Evidence |
|---|---|---|
| Reproducible CSV loading and timeline | Pass | 431,106 typed intervals plus four confirmed idle spans |
| Stage 01 and Stage 02 automated tests | Pass | Ten tests |
| Real-data integrity checks and Parquet reconciliation | Pass | Seven zero-failure criteria and matching typed interval rows |
| SQL practice queries | Pass | Eight examples executed on the database |
| DbGate Desktop | Not Run | WSL query and desktop inspection instructions are supplied |

## Stage 03 handoff

- **Completed work.** Reran the EDA before 2021-11-01 00:00 SGT. The timeline totals 39,983.437 idle hours. State transitions into and out of idle contribute to the event cohort of 373,362 candidate origins.
- **Target audit.** Compared downtime-only and combined operational downtime across 60- and 120-minute windows at 5, 10, 15, 20 and 30 minutes. The revised classification yields 277,432 covered scheduled one-hour windows and 277,412 two-hour windows. Every eligible window has complete state coverage within the cutoff.
- **Measured finding.** At 10 minutes, scheduled-window positives are 7.65% for downtime only and 22.12% for the combined one-hour target. The two-hour shares are 15.61% and 32.99%. [Data quality report](docs/DATA_QUALITY_REPORT.md)
- **Code.** [EDA runner](src/eda/run_eda.py), [aggregation SQL](SQL/stage_03_eda.sql), [window audit](src/eda/window_audit.py), [statistics](src/eda/daily_statistics.py), and [charts](src/eda/plots.py).
- **Outputs.** [EDA report](outputs/reports/stage_03_eda_report.md), [manifest](outputs/eda/stage_03_manifest.json), and [register](OUTPUT_FILE_REGISTER.md).
- **Learning.** [EDA and statistics lesson](learning/06_EDA_AND_STATISTICS.md) uses actual machine-day statistics, SQL to verify one covered window, and exercises for changing the analysis date.

| Stage 03 check | Result | Evidence |
|---|---|---|
| Daily clipping and machine totals reconcile | Pass | Equal duration totals in integer milliseconds across the five states |
| Horizon coverage, target inclusion and threshold monotonicity | Pass | Actual EDA validation and synthetic boundary checks |
| Idle durations, event origins and statistics | Pass | Eight Stage 03 tests and ten earlier tests |
| Separate earlier-cutoff build | Pass | 262,552 covered scheduled one-hour windows before October, compared with 277,432 in the main run |
| Generated output inventory | Pass | Eleven CSVs, six PNGs, report, and manifest |

## Stage 04 handoff

- **Completed work.** Built one row per eligible machine and forecast origin from the authoritative machine timeline. Origins include 307,073 scheduled-only rows, 428,434 event-only rows, and 23 combined rows. There are 13,587 feature rows in the December 1–10 replay window.
- **Code.** [Runner and export](src/feature_engineering/build_features.py), [state and alarm features](src/feature_engineering/state_features.py), [counter and speed features](src/feature_engineering/measurement_features.py), [shared window calculations](src/time_windows.py), and [SQL exercises](SQL/stage_04_examples.sql).
- **Outputs.** [Feature Parquet](data/features/stage_04_features.parquet), [feature audit](outputs/data_quality/stage_04_feature_audit.json), and [output register](OUTPUT_FILE_REGISTER.md).
- **Decisions.** Aggregate state and event history over 15, 30, 60, 120, 180, 360, and 1,440 minutes. Use a configurable 60-minute detailed window and a 30-minute half-life for speed smoothing. Keep features missing when their required history or measurements are unavailable.
- **Learning.** Recreate the `s_1` 00:45 SGT row and practise reducing the lookback list. [Stage 04 lesson](learning/07_FEATURE_ENGINEERING.md), [feature dictionary](docs/FEATURE_DICTIONARY.md)

| Stage 04 check | Result | Evidence |
|---|---|---|
| Hybrid origins and trigger types | Pass | All 735,530 keys and trigger values matched independent SQL |
| Historical window durations and worked example | Pass | 210 comparisons against overlap SQL and four practice queries |
| Availability, missing values, and future-record edits | Pass | Eight Stage 04 tests and 18 earlier tests |
| Separate build with two lookbacks | Pass | 501 origins and 71 columns for one SGT day |
| Stage 03 window regressions | Pass | Both published EDA target tables reproduced |

## Stage 05 handoff

- **Completed work.** Constructed one- and two-hour targets from the authoritative timeline using accumulated unscheduled downtime and performance loss at the inclusive 600-second cutoff. Kept two outcome rows for each of the 735,530 Stage 04 forecast origins.
- **Splits and exclusions.** Training ends August 31, validation uses September, calibration uses October, and testing uses November–December 2021 SGT. Every December 1–10 replay origin has both labels in test. The in-study exclusions are 165 one-hour and 378 two-hour outcomes. Another 990 January origins have an outside-study status for both horizons.
- **Target comparison.** September positive shares at 10 minutes are 14.94% and 28.71% for downtime only and 50.16% and 66.67% for the combined outcome at one hour and two hours respectively. [Sensitivity CSV](outputs/evaluation/stage_05_label_sensitivity.csv)
- **Code.** [Target runner](src/feature_engineering/build_targets.py), [window and split rules](src/feature_engineering/target_windows.py), [audit SQL](SQL/stage_05_audit.sql), and [practice SQL](SQL/stage_05_examples.sql).
- **Outputs.** [Target Parquet](data/features/stage_05_targets.parquet), [label counts](outputs/evaluation/stage_05_label_counts.csv), [target audit](outputs/data_quality/stage_05_target_audit.json), and [output register](OUTPUT_FILE_REGISTER.md).
- **Learning.** [Stage 05 lesson](learning/08_TARGET_ENGINEERING.md) explains the target math, gives six SQL checks, and includes exercises and interview questions.

| Stage 05 check | Result | Evidence |
|---|---|---|
| Full build and origin join | Pass | All 735,530 keys have one row per horizon |
| Independent SQL outcome reconciliation | Pass | All 1,471,060 rows matched for split, coverage, components, target, and status |
| Target cutoff, incomplete time, split boundaries, source integrity | Pass | Eight Stage 05 tests and 26 earlier tests |
| Separate one-day validation build | Pass | 1,247 origins, 2,494 outcomes, and 49/115 boundary exclusions |
| Replay placement and availability | Pass | All 13,587 origins have both labels in test |

## Stage 06 handoff

- **Completed work.** Fitted historical prevalence and persistence benchmarks and logistic regression, random forest, and XGBoost. Each family was fitted as a fleet model, a fleet model with machine ID, and five separate machine models for each horizon.
- **Data and decisions.** Used 12 historical fields, fitted preprocessing through August, and compared fixed candidates on September's 37,996 one-hour and 37,930 two-hour labeled origins. The project environment uses local scikit-learn and XGBoost installations because the package index was unreachable. The XGBoost fits use CPU.
- **Measured result.** The best September average precision was 0.7766 for the one-hour pooled random forest with machine ID and 0.9001 for the two-hour separate XGBoost models. The lowest one-hour Brier score was 0.1707 for the separate random forests. [Validation metrics](outputs/evaluation/stage_06_validation_metrics.csv)
- **Code.** [Runner](src/machine_learning/train_models.py), [development data](src/machine_learning/training_data.py), [candidate models](src/machine_learning/candidate_models.py), [metrics](src/machine_learning/validation_metrics.py), and [SQL checks](SQL/stage_06_examples.sql).
- **Outputs.** [60-minute bundle](models/stage_06/stage_06_models_60m.joblib), [120-minute bundle](models/stage_06/stage_06_models_120m.joblib), [September probabilities](outputs/predictions/stage_06_validation_predictions.parquet), and [audit](outputs/data_quality/stage_06_training_audit.json).
- **Learning.** The [model training lesson](learning/09_MODEL_TRAINING.md) explains the algorithms, shares a worked logistic prediction and includes practice exercises and interview questions.
- **Next step.** After review, select candidates, use October to calibrate and set the policy, then freeze the models and alert rules for the independent November–December test.

| Stage 06 check | Result | Evidence |
|---|---|---|
| Training input and preprocessing checks | Pass | Six Stage 06 tests and 34 earlier tests |
| Full run and saved pipeline reload | Pass | 42 fitted pipelines and reproduced scores on 15 validation origins per horizon |
| September keys and independent metric calculations | Pass | Every labeled origin has 11 scores. SQL matched average precision and Brier scores for all 22 horizon–candidate pairs |
| Separate 60-minute logistic practice run | Pass | Seven fitted pipelines and 189,980 validation scores |

## Stage 07 handoff

- **Completed work.** Compared the pooled and separate finalists on three expanding folds. Used October 1–15 for calibration and October 16–31 for the shared and machine-specific cutoff comparison. Saved the policy and its source fingerprints before scoring November–December.
- **Frozen choices.** The one-hour pooled random forest uses machine ID and five alert cutoffs. The separate two-hour XGBoost models share a fleet cutoff of 42.72%. The October comparison used F1 to select the cutoff arrangement for each September winner. [Frozen policy](models/stage_07/stage_07_frozen_policy.json)
- **Measured results.** Test precision was 68.48% and 83.71%, with recall of 94.51% and 94.59% for the one- and two-hour outcomes. Calibration slightly increased test Brier error at both horizons. All 13,587 December 1–10 origins have both forecasts and known outcomes. [Test and replay metrics](outputs/evaluation/stage_07_test_metrics.csv)
- **Workload.** The one-hour test alerts formed 2,731 runs, with 1,430 all-negative runs. The two-hour test alerts formed 1,582 runs, with 556 all-negative runs. The frozen forecasts gave advance warning for 1,059 and 1,115 of 1,162 eligible sustained new episodes. [Workload and lead time](outputs/evaluation/stage_07_test_workload.csv)
- **Code and outputs.** [Validation runner](src/machine_learning/validate_models.py), [cutoff and calibration code](src/machine_learning/alert_policy.py), [workload evaluation](src/machine_learning/alert_evaluation.py), [practice SQL](SQL/stage_07_examples.sql), and [output register](OUTPUT_FILE_REGISTER.md).
- **Learning.** The [model validation lesson](learning/10_MODEL_VALIDATION.md) walks through a December replay forecast, reproduces metrics in SQL, and includes four exercises and interview questions.
- **Next stage.** After confirmation, use the frozen forecasts to explain model contributions and evaluate unusual historical patterns.

| Stage 07 check | Result | Evidence |
|---|---|---|
| Chronological gates, thresholds and alert logic | Pass | Nine Stage 07 tests and 40 earlier tests |
| Independent test keys and policy | Pass | All 167,504 forecast rows matched the approved outcomes and frozen rule |
| SQL reconciliation | Pass | Confusion counts, AP, Brier, alert runs, and advance warnings matched independently |
| Practice rebuild | Pass | Reproduced the metrics within numerical tolerance and every alert decision |

## Stage 08 handoff

- Explained both frozen forecasts for each of the 13,587 replay origins using grouped SHAP on the calibrated probability scale. The explanation sum matched the saved risk for every forecast. [Replay explanations](outputs/shap/stage_08_replay_shap.parquet), [waterfall](outputs/charts/stage_08/shap_waterfall.png)
- Used 16 training references per fitted model and 64 feature replacement paths per forecast. Current state had the largest average contribution magnitude for both horizons. Late-October permutation importance independently showed how shuffling a feature changed ranking and probability error. [Global summaries](outputs/shap/stage_08_global_shap.csv), [permutation importance](outputs/evaluation/stage_08_permutation_importance.csv)
- Fitted a separate Isolation Forest per machine on scheduled origins through August. Set each flag at a score above the 95th percentile of its September schedule. The five detectors flagged 1,910 of 13,587 replay origins and 13,567 of 83,752 test origins. [Anomaly summary](outputs/evaluation/stage_08_anomaly_summary.csv)
- Verified the data and source fingerprints, tested the example against exact Shapley values, and loaded all five saved detectors to reproduce their results. [Audit](outputs/data_quality/stage_08_explanation_audit.json), [verification queries](SQL/stage_08_examples.sql), [test report](docs/TEST_REPORT.md)
- Read the two lessons to practise reconstructing a risk, interpreting feature importance, and reproducing an anomaly cutoff. [Explainable AI](learning/11_EXPLAINABLE_AI.md), [anomaly detection](learning/12_ANOMALY_DETECTION.md)

| Stage 08 check | Result | Evidence |
|---|---|---|
| New tests and upstream regression tests | Pass | Nine Stage 08 tests and 49 earlier tests |
| Point-in-time SHAP reconciliation | Pass | 27,174 unique replay keys matched the frozen forecasts and reconstructed within floating-point rounding |
| Global summaries and exact example comparison | Pass | 150 global rows recalculated. The strongest contribution matched for both horizons at the worked example timestamp |
| Detector reload, cutoff and flag checks | Pass | Five September cutoffs reproduced and all 83,752 scores matched |
| Isolated practice run | Pass | A 90th-percentile cutoff increased the number of replay flags to 3,731 with the same scores |

Stage 09 will use these outputs to build the desktop dashboard after confirmation.

## Stage 09 handoff

- Built the Overview, Downtime Risk, Investigation, Forecasts, Explainable AI, Validation, and Methodology views in Next.js. The fleet page ranks machines by the selected horizon and opens timestamped evidence for each machine. [Dashboard source](web/app/downtime-risk/page.tsx), [desktop screenshot](outputs/screenshots/stage_09_fleet_desktop.png)
- The preview uses Day 1 at 10:15 SGT. All five machine states and ten current forecasts are available. For two hours, three machines exceed the frozen cutoff, led by `s_4` at 93.27%. Selecting `s_1` at one hour shows 39.24% against its 29.43% cutoff. [Snapshot audit](outputs/data_quality/stage_09_snapshot_audit.json), [SQL checks](SQL/stage_09_examples.sql)
- Exported 382 history forecasts, 131 source event rows, and 170 retrospectively eligible outcomes. Open intervals are clipped at the snapshot and their closure-time readings stay unavailable. The validation page reads measured metrics and curves from held-out labels. [Exporter](src/dashboard/build_snapshot.py), [output register](OUTPUT_FILE_REGISTER.md)
- Verified the production build, the 15 per-machine browser routes, interactive controls, and a 390-pixel mobile layout. Windows or Linux browsers can use the local loopback preview while it is running. [Test report](docs/TEST_REPORT.md), [mobile screenshot](outputs/screenshots/stage_09_fleet_mobile.png)
- The lesson covers data flow, route files, React controls, independent SQL checks and four exercises. The next confirmed stage will build the rolling clock and playback over all ten days. [Application architecture lesson](learning/13_APPLICATION_ARCHITECTURE.md)

| Stage 09 check | Result | Evidence |
|---|---|---|
| Snapshot boundaries and earlier regressions | Pass | 63 Python checks and independent SQL verification against the frozen forecasts and outcomes |
| Next.js build and type checks | Pass | React and TypeScript compile and prerender the dashboard routes |
| Desktop and mobile interaction | Pass | Tested horizon, machine, alert, event, forecast and validation controls in Chromium |
| Noon practice snapshot | Pass | Isolated export measured 70.66% two-hour risk for `s_1` |

## Stage 10 handoff

- Exported 8,843 state intervals and 27,174 frozen forecasts from the December 1–10 independent test slice. The compressed archive is 4,499,012 bytes and an isolated rebuild reproduced it byte for byte. [Replay audit](outputs/data_quality/stage_10_replay_audit.json), [output register](OUTPUT_FILE_REGISTER.md)
- Playback begins at the current Singapore time on Day 1 at 1×. Pause freezes the frame. Jump continues from the selected day and time, and Run returns to the browser's current Singapore time on Day 1. Both use the selected speed of 1×, 10×, 60× or 600×. The replay pauses at the end of Day 10. [Clock controls](web/components/replay-bar.tsx), [replay lesson](learning/HISTORICAL_REPLAY.md)
- The endpoint returns evidence through the requested timestamp. Open intervals are clipped at the clock, closure-time counter and speed values remain unavailable until closure, and outcomes mature only once their windows have ended. [Replay route](web/app/api/replay/route.ts), [evidence selection](web/lib/replay-view.ts)
- Verified the `s_1` transition at Day 1 10:15:58.418 SGT. It moves from production to unscheduled downtime and the two-hour forecast changes from 71.37% to 79.47% at the same timestamp. [SQL checks](SQL/stage_10_examples.sql), [desktop capture](outputs/screenshots/stage_10_replay_desktop.png)
- Stage 11 reuses the replay time and machine evidence for the Industrial AI Copilot. [Verified tests](docs/TEST_REPORT.md)

| Stage 10 check | Result | Evidence |
|---|---|---|
| Export and chronological data gates | Pass | Four independent SQL queries, verified test counts and identical rebuild |
| Automated replay checks | Pass | Eight replay tests and 63 Python regression tests |
| Production build and archive tracing | Pass | Next.js prerendered the application pages and included the private replay archive for the dynamic route |
| Desktop and mobile playback | Pass | Chromium verified all ten days, event and outcome boundaries, two isolated visitors, four speeds, the end pause, and Run loading the current Singapore time after Pause or Jump |

## Stage 11 handoff

- Added a Copilot page and evidence endpoint. The fleet entry point carries the selected machine and horizon. Each answer holds the original submission time, and replay evidence links restore that time for inspection. [Local Copilot](http://127.0.0.1:3119/copilot), [architecture](docs/COPILOT_ARCHITECTURE.md)
- The ten analytical tools cover state, fleet, forecast, history, alarms, events, SHAP, anomalies, model information and CSV evidence checks. The local baseline uses deterministic tool selection. Optional live AI selects tools and existing finding IDs through server-side orchestration. [Evidence code](web/lib/copilot/evidence.ts), [agent code](web/lib/copilot/agent.ts)
- Independently reproduced the `s_1` risk change of 71.3709% to 79.4695%, the +4.0919 pp change in the time-in-state SHAP contribution, 4,323.687 seconds of combined six-hour disruption and the `A_028` source row. [DuckDB examples](SQL/stage_11_examples.sql)
- The lesson covers how to trace an answer, how tool calling and token limits work, when document retrieval is appropriate, four practice exercises and Technical Q&A. [Learning walkthrough](learning/14_INDUSTRIAL_AI_COPILOT.md), [desktop capture](outputs/screenshots/stage_11_copilot_desktop.png)

| Stage 11 check | Result | Evidence |
|---|---|---|
| Evidence and future-record boundaries | Pass | Four independent DuckDB queries and ten Copilot tests. Mutating future records preserved the earlier answer. |
| Desktop, mobile and API | Pass | Three HTTP tests plus Chromium checks of all five machine contexts, source visibility, citations, answer-time continuity and mobile layout. |
| Existing regressions and production build | Pass | Eight replay tests, 63 Python tests, TypeScript, and archive tracing for `/api/copilot`. |
| Live provider request | Not Run | The local preview uses the deterministic answer. The live orchestration passed tests with simulated provider replies. |

## Stage 12 handoff

- Recalculated all 12 historical model inputs at 13,587 replay origins and both sets of outcome labels. Matched 8,843 source intervals, 1,953 alarm activations, 8,787 transitions, 27,174 frozen forecasts and 26,963 stored outcomes. Reloaded the frozen models and confirmed every alert, with maximum probability difference of `5.55e-16`. [Data audit](outputs/data_quality/stage_12_integration_audit.json), [independent SQL](SQL/stage_12_integration.sql)
- Built a reusable production test suite against 20 reference timestamps over all ten days. It checks 100 machine snapshots, the normal pages and evidence routes, and browser interaction on desktop and mobile. [Integration suite](web/tests/integration.test.mjs), [reference snapshots](web/tests/fixtures/stage_12_replay_expectations.json)
- Corrected the evidence links that opened a page at the default two-hour horizon after a one-hour answer. The `s_1` worked example now carries 57.35%, the selected horizon, and Day 1 10:16:01 SGT through Forecasts and Explainable AI. [Horizon link](web/lib/format.ts#L34), [browser test](web/tests/integration.test.mjs#L257)
- Verified the clean `web`-only production build and its replay asset traces. The tests use pinned Playwright Chromium. GitHub, hosted Vercel checks, and external live AI remain pending their respective approvals. [Test report](docs/TEST_REPORT.md), [WSL walkthrough](learning/15_TESTING_AND_DEBUGGING.md)

| Stage 12 check | Result | Evidence |
|---|---|---|
| Data, time boundaries and saved scores | Pass | 21 source and archive fingerprints, 13,587 input vectors, 27,174 reconstructed labels and re-scored predictions |
| Application and Python regression suites | Pass | 63 Python tests, 8 replay tests, 10 Copilot tests, 3 Copilot API tests, and 7 production integration tests |
| Local release baseline | Pass | Fresh dependency install, production build, both API traces, byte-identical archive and expectation rebuilds |
| Hosted deployment and external live AI | Not Run | Pending the applicable approvals |

On December 24, updated the replay controls to capture the displayed time when selecting a day, accept 24-hour time through a keyboard-accessible dropdown, and continue playback after Jump. Ten replay tests, ten integration tests, and the production build passed. [Replay control test results](docs/TEST_REPORT.md#replay-controls--2026-12-24-sgt)

## Stage 13 handoff

- Verified the ver. 1F recovery bundle. Published the browser-local date version to GitHub and Vercel. A new-project deployment attempt was classified as Production and canceled during initialization. Preview and the subsequent approved production deployment used the verified release source. [Deployment and recovery guide](docs/DEPLOYMENT_GUIDE.md)
- Verified public HTTPS, the live replay clock, the deterministic Copilot, and desktop and mobile click-through from the portfolio. The production dashboard is at `downtime-risk-forecast.antonthai.dev`. [Stage 13 lesson](learning/16_GITHUB_AND_DEPLOYMENT.md)

## Stage 14 handoff

- Prepared the [README](README.md), [case study](docs/PORTFOLIO_CASE_STUDY.md), [model card](docs/MODEL_CARD.md), and [validation report](docs/MODEL_VALIDATION_REPORT.md). The case study includes two screenshots from production and a timed live demo.
- Prepared a [code walkthrough](learning/17_CODE_WALKTHROUGH.md), [five independent exercises](learning/19_PRACTICAL_EXERCISES.md), and [Technical Q&A](learning/18_TECHNICAL_QA.md). The worked example links row 122,415 to its event-origin forecast, later observed duration, and independently reconstructed outcome.
- Generated Stage 14 documents and screenshots on the local `stage-14-documentation` branch from exact production commit `9fc7e31`. Reran the audit and matched the reference fixture covering 100 machine snapshots byte for byte. The two one-day feature runs kept 1,373 origins while reducing the exported columns from 146 to 86. [Verification report](docs/TEST_REPORT.md#stage-14-portfolio-verification) · [Output register](OUTPUT_FILE_REGISTER.md)
- Anton approved publication of the Stage 14 package through a dedicated GitHub branch. [Published documentation](https://github.com/AntonThaiSingapore/Downtime-Forecast/tree/stage-14-documentation)
