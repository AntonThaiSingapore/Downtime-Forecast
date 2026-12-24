# Follow one forecast through the code

The goal is to be able to open a file, explain what enters it, point to its calculation, change one parameter, and check the result independently. This walkthrough starts with a real `s_1` alarm and follows it through the Python pipeline, saved forecast, and dashboard.

Use the **analytical workspace** with the existing local DuckDB database, generated tables, models, and `.venv` for the Python and SQL commands. Use the **dashboard checkout** for the web commands. From your analytical root, check `.venv/bin/python --version` and `ls data/database/downtime_forecast.duckdb`. The verified environment used Python 3.14.6. [Setup and data prerequisites](01_PROJECT_SETUP.md)

## Find the right file

| Open this entry point | Read its input, calculation, and output |
| --- | --- |
| [build_database.py · build_database](../src/data_engineering/build_database.py#L202) | Validates the two CSV inputs and uses [DuckDB SQL](../SQL/build_duckdb_tables.sql) to create typed states, counters, and alarm views. Exports the validated intervals and data audit. |
| [run_eda.py](../src/eda/run_eda.py) | Measures machine-hours and label sensitivity before the November–December independent test period. Summaries and charts are written to `outputs`. |
| [build_features.py · run_build](../src/feature_engineering/build_features.py#L112) | Makes one eligible row per machine and origin from the DuckDB intervals. [state_features.py](../src/feature_engineering/state_features.py#L64) measures durations and point events. [measurement_features.py](../src/feature_engineering/measurement_features.py#L47) limits quantities and speed to records available by the origin. |
| [build_targets.py · run_build](../src/feature_engineering/build_targets.py#L192) | Uses the same machine and origin keys and calls [label_windows](../src/feature_engineering/target_windows.py#L30). Writes two future outcomes per origin plus exclusions. |
| [training_data.py · read_model_rows](../src/machine_learning/training_data.py#L45) | Joins historical features with one horizon's labels. The model input list and supervised target are selected explicitly. |
| [train_models.py · run_training](../src/machine_learning/train_models.py#L85) | Fits the candidates and exports their models and September validation predictions. |
| [validate_models.py · freeze and evaluate_test](../src/machine_learning/validate_models.py#L165) | Uses early and late October to freeze calibration and cutoffs, then scores November–December with the frozen policy. Inspect [fit_sigmoid and apply_cutoffs](../src/machine_learning/alert_policy.py#L28). |
| [build_explanations.py · explain_pipeline](../src/explainability/build_explanations.py#L81) | Computes signed contributions to replay probabilities and generates the separate anomaly scores. |
| [build_replay.py · build](../src/dashboard/build_replay.py#L160) | Packages the ten-day log, saved model outputs, and measured retrospective outcomes into the compressed archive and manifest. |
| [check_integration.py · audit](../src/dashboard/check_integration.py#L229) | Independently reconstructs the replay features and labels, rescores both models, and writes reference frames for the web tests. |
| [Replay GET](../web/app/api/replay/route.ts#L8) and [replayFrame](../web/lib/replay-view.ts#L140) | Select the latest valid evidence for a historical millisecond and pass it to the browser. [ReplayProvider](../web/components/replay-provider.tsx#L32) drives playback. [formatReplayDate](../web/lib/replay-calendar.ts#L14) formats browser-local dates for display. |
| [Copilot POST](../web/app/api/copilot/route.ts#L15) and [copilotContext](../web/lib/copilot/evidence.ts#L14) | Pin the question to a machine, horizon, and time. The [deterministic answer](../web/lib/copilot/answer.ts#L32) selects evidence tools and returns the findings with source links. |

## 1. Start with the event

The example uses the archived time **1 Dec 2021, 10:16:01.000 SGT** (epoch milliseconds **1638324961000**). Machine `s_1` entered unscheduled downtime at **10:15:58.418 SGT**, CSV line **122,415**. That issued a fresh forecast. By the answer time, time in the open interval was $10{:}16{:}01.000 - 10{:}15{:}58.418 = 2.582$ seconds. It lasted 3.900 seconds in total when it eventually closed at **10:16:02.318 SGT**.

Run the existing four SQL exercises from the analytical root. The DuckDB connection has read-only access to the stored source tables.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    script = Path("SQL/stage_11_examples.sql").read_text()
    for statement in duckdb.extract_statements(script):
        print(*db.execute(statement.query).fetchall(), sep="\n")
PY
```

The source row is unavailable at **10:15:58.417**, open with empty `pi`, `po`, and speed at **10:16:01.000**, and closed with `po = 97200988` at **10:16:02.318**. The history query gives **2.582 seconds** of downtime and **28.030 seconds** of performance loss in the hour ending at the answer. [SQL source-row check](../SQL/stage_11_examples.sql#L43)

## 2. Reproduce the origin features

Check the **origin** at 10:15:58.418. At that exact instant the new downtime record has age zero. The start and alarm are countable, and the 2.582 seconds seen later at answer time have yet to accumulate. The feature counts show one downtime start and one alarm activation in the last hour. The previous hour contains **0.000 seconds** of unscheduled downtime and **28.030 seconds** of performance loss. The measured carton rate is **5,784.0717 cartons/hour** over **2,540.010 measured seconds**. Read `state_elapsed_seconds` against the origin time when checking the feature. [Feature engineering](../docs/FEATURE_ENGINEERING.md)

```bash
.venv/bin/python - <<'PY'
import duckdb

with duckdb.connect() as db:
    print(db.execute("""
        SELECT current_state, state_elapsed_seconds,
               unscheduled_downtime_seconds_60m, performance_loss_seconds_60m,
               downtime_start_count_60m, alarm_activation_count_60m,
               ROUND(output_cartons_per_hour_60m, 4), counter_measured_seconds_60m
        FROM read_parquet('data/features/stage_04_features.parquet')
        WHERE equipment_id = 's_1' AND origin_ms = 1638324958418
    """).fetchone())
PY
```

Expected values in column order are `('downtime', 0, 0, 28.03, 1, 1, 5784.0717, 2540.01)`. DuckDB may print trailing decimal zeros.

## 3. Rebuild the future label

The following query reads the original analysis intervals and sums each clipped slice. It recalculates the expected outcome without reading a prepared target column.

```bash
.venv/bin/python - <<'PY'
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    result = db.execute("""
        WITH windows AS (
            SELECT horizon_minutes, 1638324958418 AS origin_ms,
                   1638324958418 + horizon_minutes * 60000 AS window_end_ms
            FROM (VALUES (60), (120)) AS horizons(horizon_minutes)
        ), totals AS (
            SELECT horizon_minutes,
                   SUM(LEAST(end_ms, window_end_ms) - GREATEST(start_ms, origin_ms)) AS covered_ms,
                   SUM(LEAST(end_ms, window_end_ms) - GREATEST(start_ms, origin_ms))
                       FILTER (WHERE state = 'downtime') AS downtime_ms,
                   SUM(LEAST(end_ms, window_end_ms) - GREATEST(start_ms, origin_ms))
                       FILTER (WHERE state = 'performance_loss') AS loss_ms
            FROM windows
            JOIN machine_states ON equipment_id = 's_1'
              AND start_ms < window_end_ms AND end_ms > origin_ms
            GROUP BY horizon_minutes
        )
        SELECT horizon_minutes, covered_ms, downtime_ms, loss_ms,
               CASE WHEN covered_ms = horizon_minutes * 60000
                    THEN (COALESCE(downtime_ms, 0) + COALESCE(loss_ms, 0) >= 600000)::INTEGER
               END AS target
        FROM totals ORDER BY horizon_minutes
    """)
    print(*result.fetchall(), sep="\n")
PY
```

| Horizon | Covered ms | Downtime ms | Performance loss ms | Target |
| --- | ---: | ---: | ---: | ---: |
| 60 | 3,600,000 | 572,100 | 1,495,561 | 1 |
| 120 | 7,200,000 | 572,100 | 1,495,561 | 1 |

Both sums exceed **600,000 ms**. At replay time 10:16:01 the future totals are still unavailable. The window ends at **11:15:58.418** for one hour and **12:15:58.418** for two hours.

## 4. Check the probability, alert, and explanation

At the scheduled origin of **10:15:00.000**, the two-hour probability was **71.3709%**. At the event origin of **10:15:58.418**, it became **79.4695%**. Both exceed the frozen **42.7246%** cutoff. The risk change is **+8.0986 percentage points**. The signed contribution for time in the current state changed by **+4.0919 percentage points**, which accounts for part of the score change. Individual contributions are relative to the training-derived reference and describe how the fitted model scored its inputs. [Forecast reconciliation SQL](../SQL/stage_11_examples.sql#L3) · [SHAP lesson](11_EXPLAINABLE_AI.md)

Repeat the live example using the [three-minute demo](../docs/PORTFOLIO_CASE_STUDY.md#a-three-minute-live-demo). If pausing within the short event is difficult, use the exact saved reference request in the [practice exercises](19_PRACTICAL_EXERCISES.md#4-check-the-live-replay-independently). Compare machine, horizon, origin, probability, and cutoff when switching between the browser and DuckDB.

## 5. Reproduce the full independent check

Generate the audit and reference frames in a temporary directory from the analytical workspace.

```bash
audit_dir=$(mktemp -d)
.venv/bin/python -m src.dashboard.check_integration --output-root "$audit_dir"
cmp web/tests/fixtures/stage_12_replay_expectations.json "$audit_dir/web/tests/fixtures/stage_12_replay_expectations.json"
```

The verified run reports **27,174 forecasts and 20 reference frames**. `cmp` produces no output when the fixture bytes match. If a file is missing, confirm you are in the analytical workspace and have the original generated model, feature, and replay files. If a fingerprint differs, locate which generation stage changed before interpreting score differences. [Integration lesson](15_TESTING_AND_DEBUGGING.md)

For the next exercise, vary a feature lookback without touching the frozen inputs. Then practise explaining why **600 seconds** and **42.72%** are two different thresholds. [Exercises and answers](19_PRACTICAL_EXERCISES.md) · [Technical Q&A](18_TECHNICAL_QA.md)
