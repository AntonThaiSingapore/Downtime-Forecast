# Test report

## Stage 14 portfolio verification

| Check | Result | Evidence |
| --- | --- | --- |
| Python regression suite | Pass | All 63 tests passed in the analytical Python 3.14.6 environment. |
| Replay, Copilot, and browser suites | Pass | 12 replay, 10 Copilot, 3 Copilot API, and 11 integration tests passed against the dashboard checkout and its local production preview. |
| TypeScript | Pass | `npm run typecheck` completed against the shipped source. |
| Independent replay audit | Pass | Rechecked 27,174 forecasts at 13,587 origins and reproduced 20 reference frames covering 100 machine snapshots. The regenerated fixture matched byte for byte. |
| Worked example and parameter practice | Pass | The SQL measured 2.582 open seconds, event risk 79.4695%, and future disruption of 2,067.661 seconds. The feature exercise produced 1,373 origins in both runs with 146 versus 86 columns, and the cutoff experiment matched the documented results. |
| Public demo and screenshots | Pass | HTTPS redirected to the live Downtime Risk dashboard. Chromium captured the fleet and deterministic Copilot at 10:16:01 SGT and verified the cited probabilities. |
| Technical Q&A terminology and navigation | Pass | Checked the documentation in both working copies. Verified the renamed guide and seven links to the guide or updated section headings. |
| Fresh training and external live AI | Not Run | Stage 14 checks use the frozen models and the deterministic public demo. |

[Independent checks](../learning/17_CODE_WALKTHROUGH.md) · [Practice commands](../learning/19_PRACTICAL_EXERCISES.md) · [Production source](DEPLOYMENT_GUIDE.md)

## Replay controls · 2026-12-24 SGT

| Check | Result | Evidence |
|---|---|---|
| Clock and time parsing | Pass | Ten replay tests cover 24-hour input, midnight, Day 10 bounds and the replay archive fingerprint. |
| Jump and dropdown behavior | Pass | Chromium verified that selecting Day 4 carries `14:25:30` from Day 1 and continues at 10×. The picker accepts typed and selected 24-hour times in a US-English browser, rejects AM/PM input, and returns keyboard focus when closed. |
| Replay and error handling | Pass | Ten integration tests cover the mobile dropdown, retrying a jump, superseding a pending jump, independent clocks and automatic stop at the final tick. Ten Copilot unit tests passed. |
| Build and types | Pass | `npm run typecheck` and `npm run build` completed successfully. |

[Replay tests](../web/tests/replay.test.mjs#L41), [browser checks](../web/tests/integration.test.mjs#L164)

## Stage 12 integration testing

| Check | Result | Evidence |
|---|---|---|
| Raw lineage and timestamps | Pass | Verified 21 fingerprints and matched 8,843 replay state intervals, 8,787 transitions and 1,953 confirmed alarm activations to DuckDB. |
| Historical inputs and forecast schedule | Pass | Independently reconstructed all 12 inputs for 13,587 distinct origins. Counted 4,800 scheduled and 8,787 event-triggered origins within the replay. |
| Target construction and temporal separation | Pass | Recomputed 27,174 future windows from state intervals and matched the selected test labels. 26,963 outcomes can appear by the last replay tick. Browser checks covered both horizon maturity boundaries and open-event counter availability. |
| Model reload and SHAP reconciliation | Pass | Reloaded both frozen model policies. Maximum absolute probability difference was `5.55e-16` at one hour and `0` at two hours. All cutoffs and alert decisions matched. SHAP reconstructed the archived probabilities within `5.55e-16`. |
| Production replay and Copilot APIs | Pass | Compared 100 machine snapshots at 20 SQL reference times across all ten days. Checked same-time risk, observed disruption, and source evidence between the two endpoints. All three existing Copilot HTTP tests passed. |
| Desktop forecast evidence links | Pass | The initial check exposed a one-hour Copilot answer opening a two-hour Forecasts view. The revised links preserve the machine, forecast horizon and answer time through Forecasts, Explainable AI, and Investigation. |
| Browser timing and mobile layout | Pass | Chromium verified a superseded request, separate visitor clocks, a six-hour answer at 390 px, the four speeds and automatic stop at the final tick. |
| Local production package | Pass | Fresh `npm ci`, TypeScript and the production build passed from a web-only copy. Verified both replay asset traces, 23 pages, expected route bounds, and byte-identical rebuilds of the archive and SQL reference. |
| Regression suites | Pass | 63 Python, 8 replay, 10 Copilot, 3 Copilot API, and 7 application integration tests passed. |
| Hosted deployment and external live AI | Not Run | Stage 12 tested the local production build and deterministic Copilot. The provider remains subject to separate approval. |

[Data audit](../outputs/data_quality/stage_12_integration_audit.json), [production integration suite](../web/tests/integration.test.mjs), [learning walkthrough](../learning/15_TESTING_AND_DEBUGGING.md)

## Stage 11 Industrial AI Copilot

| Check | Result | Evidence |
|---|---|---|
| Evidence and SQL reconciliation | Pass | Four [DuckDB queries](../SQL/stage_11_examples.sql) matched the two original forecasts, the SHAP change, one- and six-hour state totals, alarm counts, and CSV line availability. |
| Chronology and calculation regressions | Pass | Ten [Copilot tests](../web/tests/copilot.test.mjs), eight replay tests and 63 Python tests. Altering future predictions, alarms, outcomes and closing readings preserved an earlier answer. |
| API requests and fallback | Pass | Three [HTTP tests](../web/tests/copilot-api.test.mjs) cover same-origin browser requests, source-row boundaries and invalid inputs. The production API handled all five machines. Disabled live mode delivered the deterministic answer. The browser exposed a loopback hostname mismatch in the initial origin check. Validating against the incoming host restored same-origin questions and preserved cross-origin rejection. |
| Browser interaction and layout | Pass | Chromium verified the selected machine and horizon, evidence citations, keeping the answer time during playback, returning to the answer time in Investigation, and the 390 px mobile layout. |
| Production bundle | Pass | TypeScript and the Next.js production build passed. Both evidence routes trace the same private replay archive. |
| Simulated live model responses | Pass | Verified Responses API tool call IDs, bounded context, two-request orchestration and rejection of unknown finding IDs using simulated replies. |
| External provider call | Not Run | The live provider requires separate approval and server configuration. |

[Copilot walkthrough](../learning/14_INDUSTRIAL_AI_COPILOT.md), [architecture and API limits](COPILOT_ARCHITECTURE.md), [desktop capture](../outputs/screenshots/stage_11_copilot_desktop.png), [mobile capture](../outputs/screenshots/stage_11_copilot_mobile.png)

## Stage 10 historical replay

| Check | Result | Evidence |
|---|---|---|
| Replay coverage and provenance | Pass | Independent DuckDB matched 8,843 original state intervals, 27,174 saved probabilities and thresholds, and replay anomaly scores. All five archived timelines have complete state coverage under the approved idle classification. |
| Reproducible archive | Pass | The 4,499,012-byte archive and its manifest matched an isolated rebuild byte for byte. All source and output fingerprints matched. |
| Forecast and observation boundaries | Pass | Day 1 `s_1` changes state at 10:15:58.418 SGT. Two-hour risk moves from 71.37% to 79.47%. The observed last-hour disruption measures 30.612 seconds at 10:16:01. |
| Outcome and API bounds | Pass | Independent SQL counted 26,963 outcomes that can mature in the replay and 211 that extend to or beyond the end boundary. Browser requests verified all ten days, closure-time censoring, and time bounds. The private archive path returned 404. |
| Automated regression checks | Pass | Eight [replay tests](../web/tests/replay.test.mjs) and 63 Python tests. The replay reproduces the Stage 09 example and presents absent state intervals as Unknown. |
| Build and local browser checks | Pass | TypeScript and the Next.js production build passed. The dynamic route trace includes the compressed archive. Chromium verified current-SGT initialization, playback, route transitions, stale-response cancellation, two independent visitors, mobile controls and the Day 10 end pause. |
| Run and Pause controls | Pass | Chromium verified the simplified controls on desktop and mobile. Pause held the displayed frame during a delayed response. Run mapped the browser's time to Day 1 at 10:16:01 SGT, loading 79.47% two-hour risk and 30.612 seconds of last-hour disruption for `s_1`. Run also resumed from the Day 10 end state and mapped Singapore midnight to Day 1. |

[Independent SQL](../SQL/stage_10_examples.sql), [replay audit](../outputs/data_quality/stage_10_replay_audit.json), [desktop capture](../outputs/screenshots/stage_10_replay_desktop.png), [mobile capture](../outputs/screenshots/stage_10_replay_mobile.png)

## Stage 09 desktop dashboard

| Check | Result | Evidence |
|---|---|---|
| Python snapshot and regression checks | Pass | 63 tests, including five [snapshot checks](../tests/test_dashboard_snapshot.py) for horizon issue time, anomaly time, the alert cutoff, and future evidence. |
| Independent SQL verification | Pass | Three [practice queries](../SQL/stage_09_examples.sql) reproduced the ten shown forecasts and their cutoffs, the `s_1` anomaly score, and all retrospective outcome counts. |
| Snapshot generation and practice time change | Pass | Default export includes 382 history forecast rows, 131 events, and 170 matured records. An isolated 12:00 SGT snapshot gives `s_1` a 70.66% two-hour risk. |
| Dependencies, TypeScript and production build | Pass | An isolated `npm ci` installed the lockfile successfully from the populated cache. `npm run typecheck` and `npm run build` passed on Node 24.22.3 and Next.js 16.5.3. The TypeScript compiler API resolved an empty CLI configuration response during the Next.js build. |
| Desktop browser interactions | Pass | Chromium tested all 15 machine routes, the expected unknown-machine 404, and selection, filtering, open event details, mature outcomes, explanation controls and validation charts. |
| Mobile browser layout | Pass | Chromium at 390px showed both risk columns and alerts without page overflow and successfully changed the forecast horizon. |

The preview ran on loopback in WSL. [Desktop screenshot](../outputs/screenshots/stage_09_fleet_desktop.png), [mobile screenshot](../outputs/screenshots/stage_09_fleet_mobile.png), [snapshot audit](../outputs/data_quality/stage_09_snapshot_audit.json), [learning walkthrough](../learning/13_APPLICATION_ARCHITECTURE.md)

## Stage 08 explainability and anomaly detection

| Check | Result | Evidence |
|---|---|---|
| Automated regression checks | Pass | 58 tests, including nine [Stage 08 checks](../tests/test_explanations.py) for chronological inputs, Shapley arithmetic, grouped features, permutation order, and anomaly cutoffs. |
| SHAP origin and probability reconciliation | Pass | All 27,174 keys, probabilities, cutoffs, and alert values match Stage 07. The largest additive error was below `7e-16`. All 96 reference keys match known outcomes in the training partition. |
| Exact explanation example | Pass | Enumerated 8,192 feature subsets per one-hour reference and 4,096 per two-hour reference at `s_1` 10:15 SGT on December 1. The strongest feature matched for both horizons. Maximum sampled-versus-exact differences were 0.257 and 0.559 percentage points. |
| Global and permutation results | Pass | Independent SQL reproduced 150 global summaries. Late-October permutation comparisons used 21,739 and 21,711 labeled origins, five shuffles per feature, and the frozen models. |
| Isolation Forest independence and reload | Pass | The five models and September cutoffs were saved before independent scoring. Reloaded models reproduced all five cutoffs and 83,752 scores. |
| WSL practice and artifact verification | Pass | Five SQL examples returned 2, 25, 10, 5 and 5 rows. The separate 90th-percentile run yielded 3,731 replay flags. Verified 9 input and 10 output fingerprints and inspected all three figures. |
| XGBoost probability precision | Pass | The first run exposed a float32-to-float64 calibration difference at the SHAP endpoint. Calibrating in float64 restored agreement with Stage 07. The regression test now verifies that conversion. |

Run `.venv/bin/python -m unittest discover -s tests -v` and the five Stage 08 queries through the local DuckDB client. [Explanation audit](../outputs/data_quality/stage_08_explanation_audit.json), [SQL practice](../SQL/stage_08_examples.sql)

## Stage 07 model validation

| Check | Result | Evidence |
|---|---|---|
| Stages 01–07 automated checks | Pass | 49 tests, including nine [Stage 07 tests](../tests/test_model_validation.py) for the chronological boundaries, cutoff ties, unknown outcomes, runs, and episode warnings. |
| Independent holdout and policy integrity | Pass | Freeze recorded at 15:27:44 UTC and independent scoring began at 15:29:53 UTC on December 20, 2026. Verified the freeze and 13 input and output fingerprints. |
| Test origins and prediction rules | Pass | 167,504 unique keys, 27,174 replay predictions and matching outcomes. Verified calibration, cutoffs and alert decisions against the saved parameters on every row. |
| Metric and chart reconciliation | Pass | Independent SQL matched the confusion counts, AP, Brier, and reliability-bin counts and means. Inspected the 1,530 × 714 reliability figure. |
| Alert grouping and lead times | Pass | SQL reproduced both horizons' test alert runs and the episode warning counts and lead times for both test slices. |
| Fresh output root | Pass | Rebuilt the freeze and test. All alert decisions matched. Differences in saved probabilities were below `1e-15`. |
| Validation audit serialization | Pass | The first test run encountered a NumPy integer while writing the JSON audit. Counted forecast opportunities as native Python integers, added the serialization check, and reran successfully with the original frozen policy. |

Run `.venv/bin/python -m unittest discover -s tests -v` for the 49 checks and use the lesson to run the five verification queries. [Validation audit](../outputs/data_quality/stage_07_validation_audit.json), [WSL exercises](../learning/10_MODEL_VALIDATION.md)

## Stage 06 model training

| Check | Result | Evidence |
|---|---|---|
| Prior stages and model training fixtures | Pass | 34 earlier tests and six [training tests](../tests/test_model_training.py) for chronological inputs, preprocessing, benchmark calculations, routing and metrics. |
| Model package compatibility | Pass | The WSL project interpreter fitted a small example with scikit-learn and XGBoost. `pip check` passed with the linked local packages. |
| Full fit and model reload | Pass | 42 fitted pipelines. Reloaded bundles reproduced the scores of all candidate arrangements on 15 validation origins per horizon. |
| Development provenance and prediction keys | Pass | Verified upstream fingerprints and matched all 11 scores to each of the 75,926 labeled September origins. |
| Independent probability and ranking checks | Pass | SQL matched Brier score and average precision for all 22 fleet horizon–candidate pairs. |
| Short practice build | Pass | The one-hour logistic run wrote 189,980 validation scores. |
| October calibration, alert thresholds, independent test | Not Run | See the Stage 07 checks above. |

Stage 06 finished with 40 passing tests. [Training audit](../outputs/data_quality/stage_06_training_audit.json), [learning exercises](../learning/09_MODEL_TRAINING.md)

## Stage 05 target engineering

| Check | Result | Evidence |
|---|---|---|
| Prior stages and target boundary fixtures | Pass | 26 earlier tests and eight [target tests](../tests/test_target_engineering.py). |
| Key reconciliation | Pass | An independent SQL set comparison matched every Stage 04 origin with both Stage 05 horizons. |
| Full outcome reconciliation | Pass | Independent DuckDB interval totals matched all 1,471,060 rows for coverage, disruption components, binary outcome, split and status. |
| Coverage and chronological splits | Pass | Integer millisecond coverage, exact threshold equality, partial horizons, ongoing events, exclusive split boundaries, and January origins verified. |
| Replay outcomes | Pass | 13,587 complete test outcomes at each horizon and zero replay origins outside test. |
| Worked verification and practice build | Pass | Six [practice queries](../SQL/stage_05_examples.sql) and a separate build with 1,247 validation origins and 2,494 outcomes. |
| Model training and performance at the Stage 05 checkpoint | Not Run | Assigned to Stages 06 and 07. |

The Stage 05 test run passed 34 tests. [Target audit](../outputs/data_quality/stage_05_target_audit.json), [target engineering lesson](../learning/08_TARGET_ENGINEERING.md)

## Stage 04 feature engineering

| Check | Result | Evidence |
|---|---|---|
| Prior stage regression tests | Pass | All 18 earlier tests pass. Both Stage 03 target tables were reproduced with the shared window calculations. |
| Point-in-time feature fixtures | Pass | Eight tests in [test_feature_engineering.py](../tests/test_feature_engineering.py). They cover hybrid origins, warm-up, half-open intervals, missing alarms, completed stops, counter and speed availability, and invariance under later record edits. |
| Full feature build and origin reconciliation | Pass | Independent SQL matched all 735,530 keys and trigger types. There were zero unknown-state exclusions. |
| Historical window reconciliation | Pass | 210 comparisons across the seven lookbacks agreed with SQL interval intersections. |
| Real-machine worked example | Pass | Four [practice queries](../SQL/stage_04_examples.sql) reconciled 227.110 disruption seconds, 2,258 output cartons over 2,244.490 measured seconds, and the latest speed at the chosen origin. |
| Replay feature origins | Pass | 960 scheduled or combined origins for each machine during December 1–10, with 13,587 total hybrid origins. |
| Separate earlier date-range build | Pass | 501 origins and 71 columns with 15- and 60-minute basic lookbacks. |
| Outcome labels and fitted models at the Stage 04 checkpoint | Not Run | Assigned to Stages 05 and 06. |

The full build records its parameters, source fingerprint, key counts, and artifact hash in the [feature audit](../outputs/data_quality/stage_04_feature_audit.json). The Stage 04 test run passed 26 automated tests.

## Stage 03 exploratory data analysis

| Check | Result | Evidence |
|---|---|---|
| Setup and data engineering regressions | Pass | Ten earlier tests. |
| Half-open accumulation, independent horizon coverage, and threshold equality | Pass | Hand calculations in [test_eda.py](../tests/test_eda.py). |
| Event deduplication, missing-value statistics, and protected test cutoff | Pass | Stage 03 fixtures in [test_eda.py](../tests/test_eda.py). |
| Idle intervals and event origins | Pass | SQL and window fixtures count idle hours and state changes. Blank alarm and counter fields stay missing. |
| Real-data daily duration and target totals | Pass | The EDA runner verified conservation of durations and partitioning of candidate windows. The five state durations reconcile to 69,362.397 machine-hours. |
| Two-input rebuild | Pass | The workspace check, database build, and EDA succeeded in an isolated directory with the authoritative log and hourly reference. |
| Earlier-cutoff regeneration | Pass | The separate run before 2021-10-01 produced 262,552 covered scheduled one-hour windows. |
| Generated charts and data tables | Pass | [Manifest](../outputs/eda/stage_03_manifest.json) records the files and fingerprints. |
| Fitted forecasting models, application, and deployment | Not Run | Later stages. |

Eight Stage 03 tests and ten earlier tests passed at the Stage 03 review.

## Stage 02 data engineering

| Check | Result | Evidence |
|---|---|---|
| Stage 01 workspace checker regressions | Pass | Four existing unit tests. |
| Timestamp precision, confirmed idle spans, clipping, and combined downtime | Pass | Fixture checks in [test_data_engineering.py](../tests/test_data_engineering.py). |
| Previous-counter alignment, reset masking, alarm episodes, and transitions | Pass | Fixture checks use both valid and unavailable rows. |
| Real CSV import and contiguous state timeline | Pass | Seven measured integrity checks have zero invalid rows. [Audit report](../outputs/data_quality/stage_02_data_quality.json) |
| Exported Parquet versus validated interval table | Pass | All 431,106 rows reconciled against the database. |
| Eight project SQL examples | Pass | Read-only DuckDB connection, including the worked 20-second window and reset example. |
| DbGate Desktop interaction | Not Run | Desktop instructions and matching verified SQL are in the [SQL lesson](../learning/04_SQL_AND_DUCKDB.md). |
| Forecast labels, models, replay, and application | Not Run | Scheduled in later stages. |

The Stage 02 run reported ten passing tests. Record the test name, file, expected result, and actual result when diagnosing a regression. One initial SQL validation attempt used `overlaps` as a CTE name. DuckDB parsed it as a keyword. Renaming it to `interval_order` resolved the parser error, and the real-data build and fixture tests then passed.
