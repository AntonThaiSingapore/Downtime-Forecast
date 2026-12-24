# Output file register

Update this register when a stage publishes a new artifact. Paths are relative to the project folder.

## Stage 14 portfolio evidence

Captured **2026-12-24 18:31:09–18:31:11 SGT** with the pinned Playwright Chromium, a 1,440 × 950 viewport, and a browser clock fixed at 10:16:01 SGT on 24 December 2026. The capture used Node's `--input-type=module` and Playwright `page.screenshot({ fullPage: true, animations: "disabled" })` from `web`. Open the public demo, select `s_1` and the two-hour forecast, and open the Copilot's forecast-retrieval card for the second capture. The historical source behind both screenshots is 1 December 2021 SGT. [Demo steps](docs/PORTFOLIO_CASE_STUDY.md#a-three-minute-live-demo)

| File | Format | Bytes | Deployment use |
| --- | --- | ---: | --- |
| [stage_14_fleet_desktop.png](outputs/screenshots/stage_14_fleet_desktop.png) | PNG, 1,440 × 1,161 pixels | 172,927 | README and case-study evidence |
| [stage_14_copilot_evidence.png](outputs/screenshots/stage_14_copilot_evidence.png) | PNG, 1,440 × 1,348 pixels | 206,294 | Case-study evidence |

The independent replay audit regenerated its JSON and reference fixture in a temporary directory using `.venv/bin/python -m src.dashboard.check_integration --output-root "$audit_dir"`. The regenerated 90,808-byte fixture matched the saved fixture. Both temporary feature exercises used `.venv/bin/python -m src.feature_engineering.build_features` with a one-day range, one using the original lookbacks and one using `--lookbacks 15 30 60`. [Runnable checks and results](learning/19_PRACTICAL_EXERCISES.md)

## Local dashboard release snapshot

Captured **2026-12-24 17:03:21 SGT** in `dashboard-versions/ver. 1F.bundle` under the original workspace. A local Git bundle export of `refs/tags/ver-1F` saved the full 189-file dashboard source and Git history in **7,611,425 bytes**. The candidate uses that tag as its starting commit. [Recovery command and fingerprint](docs/VERCEL_PREPARATION.md#recovery)

## Stage 12 generated outputs

Generated **2026-12-23 21:49:01 SGT** by running `.venv/bin/python -m src.dashboard.check_integration` from the project root. The reference snapshot file matched an isolated rebuild byte for byte. [Integration lesson](learning/15_TESTING_AND_DEBUGGING.md)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_12_integration_audit.json](outputs/data_quality/stage_12_integration_audit.json) | JSON, replay counts and two model reload records | 1,056 | Open in VS Code to inspect the independent source checks and measured comparison errors. | Local QA record. |
| [stage_12_replay_expectations.json](web/tests/fixtures/stage_12_replay_expectations.json) | JSON, 20 frames and 100 machine snapshots | 90,808 | Compare the real API results with these independently prepared expectations using `npm run test:integration`. | Test input. The production API traces exclude it. |

## Stage 11 generated outputs

Captured in Chromium at **2026-12-23 21:24 SGT**. Run `npm run build` and `npm run start -- --port 3119` from `web`. Open `/copilot`, jump to Day 1 at 10:16:01 SGT, select `s_1` and the two-hour horizon, then open the cited evidence for the forecast-change or six-hour history question. [Copilot lesson](learning/14_INDUSTRIAL_AI_COPILOT.md)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_11_copilot_desktop.png](outputs/screenshots/stage_11_copilot_desktop.png) | PNG, 1,440 × 1,348 pixels | 227,955 | Forecast-change answer with the cited source event table. Open in an image viewer. | Portfolio and QA evidence. |
| [stage_11_copilot_mobile.png](outputs/screenshots/stage_11_copilot_mobile.png) | PNG, 390 × 1,628 pixels | 127,239 | Six-hour duration answer and underlying state sums at mobile width. Open in an image viewer. | Responsive QA evidence. |

## Stage 10 generated outputs

The replay archive was generated **2026-12-23 10:12:36 UTC**, or **18:12:36 SGT**. Run `.venv/bin/python -m src.dashboard.build_replay` from the project folder. The final screenshots were captured about **18:29 SGT**. [Replay exporter](src/dashboard/build_replay.py), [replay lesson](learning/HISTORICAL_REPLAY.md)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_10_replay_v1.json.gz](web/data/replay/stage_10_replay_v1.json.gz) | Gzip JSON, 5 machines, 8,843 intervals, 13,587 two-horizon forecast origins | 4,499,012 | Fixed time-indexed data, including saved explanations and mature outcomes. Read through the replay endpoint or decompress locally. | Private input packaged with the replay route. |
| [stage_10_manifest.json](web/data/replay/stage_10_manifest.json) | JSON, 8 top-level fields | 725 | Epoch bounds, fleet, feature order and archive fingerprint. Open in VS Code. | Replay configuration. |
| [stage_10_replay_audit.json](outputs/data_quality/stage_10_replay_audit.json) | JSON, 8 top-level fields | 4,103 | Source/output fingerprints and actual per-machine coverage. Open in VS Code. | Reproducibility evidence. |
| [stage_10_replay_desktop.png](outputs/screenshots/stage_10_replay_desktop.png) | PNG, 1,440 × 1,136 pixels | 175,604 | Day 1 desktop capture during the `s_1` event. Open in an image viewer. | Portfolio and QA evidence. |
| [stage_10_replay_mobile.png](outputs/screenshots/stage_10_replay_mobile.png) | PNG, 390 × 2,175 pixels | 150,115 | Day 4 capture with working playback and time navigation at mobile width. Open in an image viewer. | Responsive QA evidence. |

## Stage 09 generated outputs

The dashboard snapshot was generated **2026-12-21 12:44:37 UTC**, or **20:44:37 SGT**. Run `.venv/bin/python -m src.dashboard.build_snapshot` from the project folder. The browser screenshots were captured during the final local preview checks at about **20:55 SGT**. [Snapshot builder](src/dashboard/build_snapshot.py), [dashboard lesson](learning/13_APPLICATION_ARCHITECTURE.md)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_09_snapshot.json](web/data/stage_09_snapshot.json) | JSON, five machine records and validation summaries | 290,292 | Verified forecast, explanation, anomaly, timeline, and completed outcome data for Day 1 at 10:15 SGT. Load in Next.js or inspect in VS Code. | Local dashboard input. |
| [stage_09_snapshot_audit.json](outputs/data_quality/stage_09_snapshot_audit.json) | JSON, 7 top-level fields | 3,130 | Snapshot time, 17 input fingerprints, per-machine row counts, and output fingerprint. Open in VS Code. | Local reproducibility evidence. |
| [stage_09_fleet_desktop.png](outputs/screenshots/stage_09_fleet_desktop.png) | PNG, 1,440 × 1,136 pixels | 168,399 | Desktop browser capture with the default two-hour horizon. Open in an image viewer. | Portfolio and QA evidence. |
| [stage_09_fleet_mobile.png](outputs/screenshots/stage_09_fleet_mobile.png) | PNG, 390 × 2,003 pixels | 138,425 | Mobile browser capture after switching to the one-hour horizon. Open in an image viewer. | Responsive QA evidence. |

## Stage 08 generated outputs

Generated **2026-12-20 16:11:55 UTC**, or **2026-12-21 00:11:55 SGT**. Run `.venv/bin/python -m src.explainability.build_explanations` from the project folder. The runner checks the Stage 04 features, approved training and validation artifacts, and frozen Stage 07 prediction file. [Explainability and anomaly runner](src/explainability/build_explanations.py)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_08_replay_shap.parquet](outputs/shap/stage_08_replay_shap.parquet) | Zstandard Parquet, 27,174 × 37 | 3,253,506 | Replay forecast, observed inputs, reference and signed contributions. Query with DuckDB. | Local input for time-indexed replay explanations. |
| [stage_08_shap_reference.csv](outputs/shap/stage_08_shap_reference.csv) | CSV, 96 × 6 | 6,751 | Historical reference keys and their calibrated probabilities. Open in DuckDB or VS Code. | Local explanation provenance. |
| [stage_08_global_shap.csv](outputs/shap/stage_08_global_shap.csv) | CSV, 150 × 7 | 12,506 | Mean absolute and signed contributions by horizon and fleet or machine. Open in DuckDB or VS Code. | Source for global feature displays. |
| [stage_08_permutation_importance.csv](outputs/evaluation/stage_08_permutation_importance.csv) | CSV, 25 × 11 | 4,593 | October shuffle losses and standard deviations for two metrics. Open in DuckDB or VS Code. | Source for validation evidence. |
| [stage_08_isolation_forests.joblib](models/stage_08/stage_08_isolation_forests.joblib) | Joblib, five pipelines and cutoffs | 1,512,728 | Fitted preprocessing and per-machine anomaly models. Inspect using joblib and the anomaly lesson. | Local scoring input. |
| [stage_08_anomaly_scores.parquet](outputs/anomaly/stage_08_anomaly_scores.parquet) | Zstandard Parquet, 83,752 × 9 | 1,118,304 | One independent test score and flag per machine and origin. Query with DuckDB. | Local input for compact replay preparation. |
| [stage_08_anomaly_summary.csv](outputs/evaluation/stage_08_anomaly_summary.csv) | CSV, 50 × 7 | 3,701 | Scores and flag rates by period, trigger and machine. Open in DuckDB or VS Code. | Source for validation summaries. |
| [global_shap.png](outputs/charts/stage_08/global_shap.png) | PNG, 1,440 × 1,360 pixels | 122,195 | Fleet replay contribution magnitudes. Open in an image viewer. | Feature importance figure. |
| [shap_waterfall.png](outputs/charts/stage_08/shap_waterfall.png) | PNG, 1,600 × 1,440 pixels | 154,172 | Two forecast explanations at one actual replay origin. Open in an image viewer. | Worked example figure. |
| [anomaly_timeline.png](outputs/charts/stage_08/anomaly_timeline.png) | PNG, 1,600 × 688 pixels | 70,225 | Scores, cutoff, and flags on the example replay day. Open in an image viewer. | Unusual-pattern figure. |
| [stage_08_explanation_audit.json](outputs/data_quality/stage_08_explanation_audit.json) | JSON, 10 top-level fields | 4,938 | Inputs, approximation settings, save-before-score timing, and output fingerprints. Open in VS Code. | Local reproducibility evidence. |

## Stage 07 generated outputs

Policy and comparison tables frozen **2026-12-20 15:27:44 UTC**. Test outputs generated **2026-12-20 15:29:57 UTC**. Run `.venv/bin/python -m src.machine_learning.validate_models freeze` and then `.venv/bin/python -m src.machine_learning.validate_models test`. The audited inputs are the Stage 04 features, Stage 05 targets, Stage 06 comparison and model bundles, and the Stage 02 timeline. [Runner](src/machine_learning/validate_models.py), [validation lesson](learning/10_MODEL_VALIDATION.md)

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_07_frozen_policy.json](models/stage_07/stage_07_frozen_policy.json) | JSON, 12 top-level fields | 6,204 | Selected models, calibration and cutoffs, plus the alternatives and verified input references. Open in VS Code. | Local scoring and explainability input. |
| [stage_07_expanding_folds.csv](outputs/evaluation/stage_07_expanding_folds.csv) | CSV, 12 × 13 | 2,172 | June–August scores and counts for two finalists per horizon. Open in DuckDB or VS Code. | Local comparison evidence. |
| [stage_07_policy_comparison.csv](outputs/evaluation/stage_07_policy_comparison.csv) | CSV, 48 × 39 | 18,802 | October policy comparison by horizon, candidate, fleet and machine. Open in DuckDB or VS Code. | Local validation evidence. |
| [stage_07_test_predictions.parquet](outputs/predictions/stage_07_test_predictions.parquet) | Zstandard Parquet, 167,504 × 17 | 3,323,621 | Independent forecasts with probabilities, cutoffs, alerts, replay flag and retrospective outcomes. Query with DuckDB. | Local input for compact replay preparation. |
| [stage_07_test_metrics.csv](outputs/evaluation/stage_07_test_metrics.csv) | CSV, 60 × 28 | 19,576 | Test and replay classification, ranking, probability and availability metrics. Open in DuckDB or VS Code. | Source for validation summaries. |
| [stage_07_test_workload.csv](outputs/evaluation/stage_07_test_workload.csv) | CSV, 24 × 17 | 3,071 | Alert runs and new episode warnings by period, horizon, fleet and machine. Open in DuckDB or VS Code. | Source for validation summaries. |
| [stage_07_calibration_bins.csv](outputs/evaluation/stage_07_calibration_bins.csv) | CSV, 80 × 11 | 9,179 | Raw and calibrated probability bands with observed rates. Open in DuckDB or VS Code. | Source for validation charts. |
| [calibration.png](outputs/charts/stage_07/calibration.png) | PNG, 1,530 × 714 pixels | 137,347 | Raw and calibrated probability reliability on the test. Open in an image viewer. | Local validation figure. |
| [stage_07_validation_audit.json](outputs/data_quality/stage_07_validation_audit.json) | JSON, 12 top-level fields | 7,777 | Timing, split settings, fleet summaries and file fingerprints. Open in VS Code. | Local reproducibility evidence. |

## Stage 06 generated outputs

Generated **2026-12-20 14:49:08 UTC** from the Stage 04 feature table and Stage 05 target table. Run `.venv/bin/python -m src.machine_learning.train_models` from the project folder. The [runner](src/machine_learning/train_models.py) fits through August and scores September using the [candidate settings](src/machine_learning/candidate_models.py).

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_06_models_60m.joblib](models/stage_06/stage_06_models_60m.joblib) | Joblib, 21 pipelines and 2 benchmarks | 16,082,256 | Fitted one-hour models, preprocessing and training rates. Inspect with the [Python lesson](learning/09_MODEL_TRAINING.md). | Local candidates for Stage 07. |
| [stage_06_models_120m.joblib](models/stage_06/stage_06_models_120m.joblib) | Joblib, 21 pipelines and 2 benchmarks | 14,791,692 | Fitted two-hour models, preprocessing and training rates. Inspect with the Python lesson. | Local candidates for Stage 07. |
| [stage_06_validation_predictions.parquet](outputs/predictions/stage_06_validation_predictions.parquet) | Zstandard Parquet, 835,186 × 10 | 5,865,818 | September probabilities, outcomes and forecast keys. Query with DuckDB and the [practice SQL](SQL/stage_06_examples.sql). | Local validation input. |
| [stage_06_validation_metrics.csv](outputs/evaluation/stage_06_validation_metrics.csv) | CSV, 330 × 12 | 50,384 | Candidate scores by horizon, fleet, machine, trigger and issue state. Open in VS Code or DuckDB. | Local comparison evidence. |
| [stage_06_training_audit.json](outputs/data_quality/stage_06_training_audit.json) | JSON, 17 top-level fields | 13,339 | Input and output fingerprints, fitted pipeline counts, baselines, package versions and training settings. Open in VS Code. | Local reproducibility evidence. |

## Stage 05 generated outputs

Generated **2026-12-20 09:38:48 UTC** from the Stage 04 origin keys and Stage 02 machine-state timeline. Run `.venv/bin/python -m src.feature_engineering.build_targets` from the project folder. The [runner](src/feature_engineering/build_targets.py) uses the [window and split rules](src/feature_engineering/target_windows.py) and [audit SQL](SQL/stage_05_audit.sql).

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_05_targets.parquet](data/features/stage_05_targets.parquet) | Zstandard Parquet, 1,471,060 × 14 | 16,062,109 | Horizon outcomes, chronological splits, future durations and exclusion reasons. Inspect with DuckDB and the [practice SQL](SQL/stage_05_examples.sql). | Local target input for model development. |
| [stage_05_label_counts.csv](outputs/evaluation/stage_05_label_counts.csv) | CSV, 158 × 19 | 16,890 | Label availability, exclusion reasons and development class counts. Open in VS Code or DuckDB. | Local validation evidence. |
| [stage_05_label_sensitivity.csv](outputs/evaluation/stage_05_label_sensitivity.csv) | CSV, 60 × 8 | 3,858 | Five duration cutoffs, two horizons and both definitions on complete September windows. Open in VS Code or DuckDB. | Local target comparison. |
| [stage_05_target_audit.json](outputs/data_quality/stage_05_target_audit.json) | JSON, 22 top-level fields | 10,358 | Input and output fingerprints, split rules, overlap counts and replay label availability. Open in VS Code. | Local reproducibility evidence. |

## Stage 04 generated outputs

Generated **2026-12-20 05:24:46 UTC** from the Stage 02 DuckDB views, using `raw_data.csv` as the interval source. Run `.venv/bin/python -m src.feature_engineering.build_features` from the project folder. The [runner](src/feature_engineering/build_features.py) applies the [state and alarm calculations](src/feature_engineering/state_features.py) and [counter and speed calculations](src/feature_engineering/measurement_features.py) at each eligible forecast origin.

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [stage_04_features.parquet](data/features/stage_04_features.parquet) | Zstandard Parquet, 735,530 × 146 | 154,581,165 | Prediction-origin keys, triggers and historical features. Query with DuckDB `read_parquet` using the [practice SQL](SQL/stage_04_examples.sql). | Local input for target joins and model development. |
| [stage_04_feature_audit.json](outputs/data_quality/stage_04_feature_audit.json) | JSON, 27 top-level fields and 146 column entries | 15,068 | Source fingerprint, feature parameters and types, row counts, missing feature counts and artifact fingerprint. Open in VS Code. | Local reproducibility and validation evidence. |

## Stage 03 generated outputs

Recorded generation **2026-12-20 04:46:12 UTC**. The source is [data/database/downtime_forecast.duckdb](data/database/downtime_forecast.duckdb), queried for the period before 2021-11-01 00:00 SGT. The [EDA runner](src/eda/run_eda.py) uses [aggregation SQL](SQL/stage_03_eda.sql), the [window audit](src/eda/window_audit.py), and [plotting code](src/eda/plots.py). Regenerate with `.venv/bin/python -m src.eda.run_eda`. These are local analytical and learning outputs for the portfolio. Deployment assets are created during the replay stage.

| Filename and location | Format and dimensions | Bytes at generation | Purpose and how to open |
|---|---|---:|---|
| [machine_summary.csv](outputs/eda/stage_03/machine_summary.csv) | CSV, 5 × 10 | 740 | State durations and shares by machine. Open in VS Code or query in DuckDB. |
| [daily_metrics.csv](outputs/eda/stage_03/daily_metrics.csv) | CSV, 2,893 × 18 | 388,854 | Clipped daily exposure, counter and alarm metrics. Query in DuckDB. |
| [monthly_trends.csv](outputs/eda/stage_03/monthly_trends.csv) | CSV, 96 × 9 | 8,360 | Monthly machine time and disruption share. Query in DuckDB. |
| [alarm_pareto.csv](outputs/eda/stage_03/alarm_pareto.csv) | CSV, 428 × 10 | 32,608 | Episode frequency, cumulative shares, recurrence and durations. Query in DuckDB. |
| [state_transitions.csv](outputs/eda/stage_03/state_transitions.csv) | CSV, 110 × 5 | 5,748 | Counts and shares by state pair. Open in VS Code or DuckDB. |
| [counter_quality.csv](outputs/eda/stage_03/counter_quality.csv) | CSV, 19 × 8 | 814 | Counter quality groups, ranges and measurements available before the cutoff. Open in VS Code. |
| [throughput.csv](outputs/eda/stage_03/throughput.csv) | CSV, 30 × 7 | 2,065 | Valid counter-pair hours and measured carton rates. Open in VS Code. |
| [target_coverage.csv](outputs/eda/stage_03/target_coverage.csv) | CSV, 216 × 11 | 11,768 | Origin eligibility and future coverage by machine, state, cadence and horizon. Query in DuckDB. |
| [target_sensitivity.csv](outputs/eda/stage_03/target_sensitivity.csv) | CSV, 180 × 10 | 14,313 | Covered-window positives across definitions, thresholds and forecast cadences. Query in DuckDB. |
| [daily_statistics.csv](outputs/eda/stage_03/daily_statistics.csv) | CSV, 24 × 16 | 5,185 | Mean, median, sample spread, percentiles and IQR screening by scope and metric. Open in VS Code. |
| [correlations.csv](outputs/eda/stage_03/correlations.csv) | CSV, 96 × 5 | 6,385 | Pearson associations and paired day counts. Query in DuckDB. |
| [alarm_pareto.png](outputs/charts/stage_03/alarm_pareto.png) | PNG | 81,133 | Fleet alarm rank and cumulative share. Open in a browser or VS Code. |
| [daily_patterns.png](outputs/charts/stage_03/daily_patterns.png) | PNG | 111,285 | Daily downtime distribution and indicator correlation matrix. Open in a browser or VS Code. |
| [monthly_operational_downtime.png](outputs/charts/stage_03/monthly_operational_downtime.png) | PNG | 169,074 | Monthly disruption share of machine time. Open in a browser or VS Code. |
| [state_mix.png](outputs/charts/stage_03/state_mix.png) | PNG | 40,297 | Share of machine time by state. Open in a browser or VS Code. |
| [state_transitions.png](outputs/charts/stage_03/state_transitions.png) | PNG | 90,970 | Fleet transition matrix. Open in a browser or VS Code. |
| [target_sensitivity.png](outputs/charts/stage_03/target_sensitivity.png) | PNG | 86,301 | Comparison of the two target definitions and five thresholds. Open in a browser or VS Code. |
| [stage_03_eda_report.md](outputs/reports/stage_03_eda_report.md) | Markdown | 5,560 | Measured findings and interpretation of the charts. Open in VS Code Markdown Preview. |
| [stage_03_manifest.json](outputs/eda/stage_03_manifest.json) | JSON, 10 fields and 18 artifact entries | 4,415 | Source fingerprint, scope, versions, and generated file metadata. Open in VS Code. |

## Stage 02 generated outputs

Generated **2026-12-20 04:45:39 UTC** from the authoritative interval log and the hourly reference. The [Python builder](src/data_engineering/build_database.py) runs the [SQL schema](SQL/build_duckdb_tables.sql). Regenerate the files from the project root with `.venv/bin/python -m src.data_engineering.build_database`.

| Filename and location | Format and dimensions | Size at generation | Purpose and how to open | Deployment use |
|---|---|---:|---|---|
| [data/database/downtime_forecast.duckdb](data/database/downtime_forecast.duckdb) | DuckDB database, 9 tables and views. The validated table has 431,106 rows × 16 columns. | 75,247,616 bytes | Query the source, state intervals, alarm, and counter records in DbGate Desktop or WSL. | Local analytical database. Later export compact replay assets from it. |
| [data/processed/validated_intervals.parquet](data/processed/validated_intervals.parquet) | Zstandard-compressed Parquet, 431,106 rows × 16 columns. | 13,860,462 bytes | Query typed intervals with DuckDB `read_parquet` for a portable analytical input. | Local feature and analytical input. |
| [outputs/data_quality/stage_02_data_quality.json](outputs/data_quality/stage_02_data_quality.json) | JSON, 17 top-level fields. Includes two active inputs, dimensions, checks and counts. | 7,867 bytes | Inspect integrity checks, replay state durations, reconciliation results, and artifact fingerprints in VS Code. | Local audit evidence. |

## Stage 01 generated output

| Property | Value |
|---|---|
| Filename and location | [stage_01_workspace_check.json](outputs/data_quality/stage_01_workspace_check.json) in `outputs/data_quality/` |
| Format and dimensions | JSON object with 6 top-level fields and 2 input entries |
| Purpose | Checks the expected file fingerprints, row and column counts, and five machine IDs. Records Python, package availability, and Git inspection. |
| Source datasets | `data/raw/raw_data.csv`, `data/raw/sequences_1h_data.csv` |
| Generating code | [src/check_workspace.py](src/check_workspace.py) |
| Size at recorded generation | 6,145 bytes |
| Generation timestamp | 2026-12-20 04:45:31 UTC |
| Open and inspect | Open the JSON in VS Code and expand `inputs` and `environment`. |
| Reproduce | Run `.venv/bin/python -m src.check_workspace` from the project root. Regeneration records its new UTC timestamp. |
| Deployment use | Local development and reproducibility evidence. |

## Source files

| Filename and location | Purpose | How to open |
|---|---|---|
| [data/raw/raw_data.csv](data/raw/raw_data.csv) | Authoritative machine log, 431,106 rows × 12 columns, 53,240,370 bytes. | Inspect sampled rows in VS Code or query locally. |
| [data/raw/sequences_1h_data.csv](data/raw/sequences_1h_data.csv) | Reference, 23,376 rows × 164 columns, 11,663,660 bytes. | Inspect headers in VS Code or query locally. |

## Code and learning documents

| Filename and location | Purpose | How to open |
|---|---|---|
| [src/check_workspace.py](src/check_workspace.py) | Workspace inspection and report generation. | VS Code |
| [tests/test_workspace_check.py](tests/test_workspace_check.py) | Independent checks using small CSVs and a temporary report. | VS Code or the WSL test command |
| [SQL/calculate_output.sql](SQL/calculate_output.sql) | Derive signed carton changes from consecutive `po` readings. | VS Code and SQLite |
| [SQL/clean_output_outliers.sql](SQL/clean_output_outliers.sql) | Audit reviewed counter changes and produce the cleaned carton-output view. | VS Code and SQLite |
| [SQL/build_duckdb_tables.sql](SQL/build_duckdb_tables.sql) | Define typed intervals and the state, alarm, and counter views. | VS Code and DuckDB |
| [SQL/stage_02_examples.sql](SQL/stage_02_examples.sql) | Eight checked queries against the generated database. | VS Code and DbGate or DuckDB Python |
| [SQL/stage_04_examples.sql](SQL/stage_04_examples.sql) | Inspect a feature row and reconcile its state durations, counter brackets and recent speed. | VS Code and DuckDB |
| [SQL/stage_05_audit.sql](SQL/stage_05_audit.sql) and [SQL/stage_05_examples.sql](SQL/stage_05_examples.sql) | Aggregate outcome counts and check actual labels, split boundaries and the feature join. | VS Code and DuckDB |
| [SQL/stage_06_examples.sql](SQL/stage_06_examples.sql) | Recompute both benchmarks, inspect an actual forecast, and verify probability error. | VS Code and DuckDB |
| [SQL/stage_07_episodes.sql](SQL/stage_07_episodes.sql) and [SQL/stage_07_examples.sql](SQL/stage_07_examples.sql) | Identify sustained disruptions and verify the cutoff comparison, test metrics, and alert grouping. | VS Code and DuckDB |
| [SQL/stage_08_examples.sql](SQL/stage_08_examples.sql) | Reconstruct the worked forecast, inspect the input contributions, and verify anomaly cutoffs. | VS Code and DuckDB |
| [SQL/stage_09_examples.sql](SQL/stage_09_examples.sql) | Verify the displayed fleet probabilities, one machine’s anomaly score, and completed retrospective windows. | VS Code and DuckDB |
| [SQL/stage_10_examples.sql](SQL/stage_10_examples.sql) | Reproduce the daily counts, exact event transition, outcome maturity and rolling disruption totals. | VS Code and DuckDB |
| [learning/00_LEARNING_GUIDE.md](learning/00_LEARNING_GUIDE.md) | Stage roadmap and independent competency checks. | VS Code Markdown Preview |
| [learning/01_PROJECT_SETUP.md](learning/01_PROJECT_SETUP.md) | Setup commands, walkthrough, exercises, and interview questions. | VS Code Markdown Preview |
| [docs/APPLICATION_ARCHITECTURE.md](docs/APPLICATION_ARCHITECTURE.md) | Planned architecture and folder map. | VS Code Markdown Preview |
| [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md) | Prior measured findings and Stage 01 integrity review. | VS Code Markdown Preview |
| [learning/04_SQL_AND_DUCKDB.md](learning/04_SQL_AND_DUCKDB.md) | DbGate instructions and independent SQL exercises. | VS Code Markdown Preview |
| [learning/05_DATA_ENGINEERING.md](learning/05_DATA_ENGINEERING.md) | Python build walkthrough, commands, calculations, and exercises. | VS Code Markdown Preview |
| [learning/07_FEATURE_ENGINEERING.md](learning/07_FEATURE_ENGINEERING.md) and [docs/FEATURE_DICTIONARY.md](docs/FEATURE_DICTIONARY.md) | Feature math, source fields, point-in-time availability, practice commands, and interview exercises. | VS Code Markdown Preview |
| [learning/08_TARGET_ENGINEERING.md](learning/08_TARGET_ENGINEERING.md) | Target math, measured splits, exclusion audit, practice commands, and interview questions. | VS Code Markdown Preview |
| [learning/09_MODEL_TRAINING.md](learning/09_MODEL_TRAINING.md) | Benchmark and classifier math, measured September comparisons, practice commands, and interview questions. | VS Code Markdown Preview |
| [learning/10_MODEL_VALIDATION.md](learning/10_MODEL_VALIDATION.md) | Chronological validation, threshold and calibration math, measured independent results, SQL practice and interview questions. | VS Code Markdown Preview |
| [learning/11_EXPLAINABLE_AI.md](learning/11_EXPLAINABLE_AI.md) and [learning/12_ANOMALY_DETECTION.md](learning/12_ANOMALY_DETECTION.md) | Explanation and anomaly concepts, actual machine examples, parameters, exercises, and Technical Q&A. | VS Code Markdown Preview |
| [learning/13_APPLICATION_ARCHITECTURE.md](learning/13_APPLICATION_ARCHITECTURE.md) | Dashboard data flow, TSX and Python walkthrough, WSL commands, independent verification, exercises and interview questions. | VS Code Markdown Preview |
| [learning/HISTORICAL_REPLAY.md](learning/HISTORICAL_REPLAY.md) | Replay clock, historical evidence boundaries, real machine example and independent practice. | VS Code Markdown Preview |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) and [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Data relationships, keys, fields, units, and provenance. | VS Code Markdown Preview |
| [docs/TEST_REPORT.md](docs/TEST_REPORT.md) | Reproducible checks and results by stage. | VS Code Markdown Preview |

Replay assets, application files, and deployment files will be added as they are produced and verified.
