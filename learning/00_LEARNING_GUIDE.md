# Learning guide

## The practical goal

By the end of **Downtime Risk and Performance Loss Forecast**, you should be able to open an important Python file in VS Code and answer five questions.

1. What industrial problem does this file solve?
2. What does it read, and what does it produce?
3. What mathematical or data rule does it apply?
4. What parameter can I change, and how do I run it again?
5. How can I check that the result is correct?

Use the same routine for SQL. Locate the input table, trace one calculation by hand, run the query, and reconcile the resulting numbers.

## Where to start

The current lesson follows a forecast from independently verified data through the production API and the browser. The preceding lessons trace a Copilot question, the historical replay, dashboard, explanations, and model validation. [Stage 12 integration testing](15_TESTING_AND_DEBUGGING.md), [Stage 11 Industrial AI Copilot](14_INDUSTRIAL_AI_COPILOT.md), [Stage 10 historical replay](HISTORICAL_REPLAY.md), [Stage 09 dashboard](13_APPLICATION_ARCHITECTURE.md), [Stage 08 explainable AI](11_EXPLAINABLE_AI.md), [Stage 08 anomaly detection](12_ANOMALY_DETECTION.md), [Stage 07 validation](10_MODEL_VALIDATION.md)

The earlier lessons cover workspace setup, building the database, exploring the states, and constructing historical features and future targets. [Stage 01 setup](01_PROJECT_SETUP.md), [Stage 02 data engineering](05_DATA_ENGINEERING.md), [Stage 03 EDA](06_EDA_AND_STATISTICS.md), [Stage 04 features](07_FEATURE_ENGINEERING.md), [Stage 05 targets](08_TARGET_ENGINEERING.md)

| Stage | Skill you should be able to demonstrate independently |
|---|---|
| 01 · Setup | Select the correct Python interpreter, run the data manifest check, read JSON, and interpret a test result. |
| 02 · Data engineering | Explain interval boundaries, load a typed table, and inspect a gap and a counter reset in DBGate. |
| 03 · EDA | Use SQL to reconcile state durations, alarm counts, and machine-level summaries. |
| 04–05 · Features and targets | Calculate one historical lookback, then calculate both forecast labels from future, fully covered intervals. |
| 06–07 · ML and validation | Fit and compare baselines on chronological data. Explain why the selected alert policy reflects the investigation workload. |
| 08 · Explanation and anomaly detection | Interpret a local feature contribution and trace it to the historical inputs. |
| 09–10 · Dashboard and replay | Trace a timestamped record from a local artifact to the visible machine state and forecast. |
| 11–12 · Copilot and verification | Follow one analytical tool call to its evidence, then test whether replay-time rules are respected. |
| 13–14 · Deployment and portfolio | Reproduce a deployment, show measured outcomes, and explain limitations in an interview. |

## How to practise

Make one change at a time. Predict the result, run the command, and compare it to an independent check. For example, copy the workspace report to a practice location by passing `--report`, then verify its input counts against the Stage 01 report. Later you can vary a rolling window and predict which intervals will enter or leave the calculation. Keep your explanation and a worked example alongside the result.

Use the exercises and interview answers at the end of each stage lesson. The [Stage 01 suggested answers](01_PROJECT_SETUP.md#suggested-answers) and [interview preparation](01_PROJECT_SETUP.md#interview-preparation) model how to explain a decision in terms of the industrial task.
