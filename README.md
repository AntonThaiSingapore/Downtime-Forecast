# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai. [Portfolio](https://antonthai.dev)

This project studies the next-hour and next-two-hour risk of operational disruptions on five industrial packaging machines. Its second goal is practical learning. Each approved stage connects the industrial question, mathematical definition, implementation, and independent verification.

## Current milestone

Stage 12 verifies the historical replay and Industrial AI Copilot together. DuckDB independently checked the model inputs and both labels for all replay forecast origins. The production APIs matched 100 reference machine snapshots, and Chromium checked the evidence workflow on desktop and mobile. [Integration lesson](learning/15_TESTING_AND_DEBUGGING.md), [data audit](outputs/data_quality/stage_12_integration_audit.json), [progress tracker](PROJECT_PROGRESS.md)

## Rebuild the data and explore it

In a WSL Ubuntu terminal, open the project root and use its Python interpreter.

```bash
cd "/home/anton/Downtime Forecast"
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.data_engineering.build_database
.venv/bin/python -m src.eda.run_eda
.venv/bin/python -m src.feature_engineering.build_features
.venv/bin/python -m src.feature_engineering.build_targets
.venv/bin/python -m src.machine_learning.train_models
.venv/bin/python -m src.machine_learning.validate_models freeze
.venv/bin/python -m src.machine_learning.validate_models test
.venv/bin/python -m src.explainability.build_explanations
.venv/bin/python -m src.dashboard.build_snapshot
.venv/bin/python -m src.dashboard.build_replay
.venv/bin/python -m unittest discover -s tests -v
```

Use Python 3.14.6 with the pinned packages. Stages 04 and 05 build historical inputs and future labels. Stage 06 trains through August and scores September. Stage 07 uses October to freeze a policy and then scores November–December. Stage 08 reads those verified forecasts and adds SHAP explanations and anomaly scores. When rebuilding upstream inputs in an existing workspace, use a fresh Stage 07 output directory to keep the recorded freeze available for reference. [Rebuild instructions](learning/10_MODEL_VALIDATION.md#7-how-can-i-run-it-myself), [output register](OUTPUT_FILE_REGISTER.md)

## Open the local dashboard

From the project folder in WSL with Node.js 24 and npm on your path, install the pinned dependencies and run the replay.

```bash
cd web
npm ci
npm run test:replay
npm run test:copilot
npm run typecheck
npm run build
npm run start -- --port 3119
```

The local dashboard opens on Day 1 at the current Singapore time. **Pause** freezes the dashboard, and **Run** returns to the browser's current Singapore time on Day 1. Changing the day captures the time shown on the clock. Open the 24-hour time dropdown to change that time, then press **Jump** to continue playback from the selection. [Downtime Risk dashboard](http://127.0.0.1:3119/downtime-risk), [desktop screenshot](outputs/screenshots/stage_10_replay_desktop.png), [WSL walkthrough](learning/HISTORICAL_REPLAY.md#7-how-can-i-run-it-myself)

To try the Copilot, choose 1×, jump to Day 1 at **10:16:01 SGT**, then pause at that second. Select `s_1` and **Next 2 hours**, then ask why the forecast probability changed. The answer traces the move from **71.37% to 79.47%** to two original forecasts and the transition at CSV line 122,415. With the preview running, run `npm run test:copilot-api` from `web` to verify the endpoint. [Local Copilot](http://127.0.0.1:3119/copilot), [Copilot screenshot](outputs/screenshots/stage_11_copilot_desktop.png), [independent SQL](SQL/stage_11_examples.sql)

To repeat the full verification, run `.venv/bin/python -m src.dashboard.check_integration` from the project root. From `web`, install the matching Chromium headless build with `npm exec -- playwright-core install --only-shell chromium`, then run `npm run test:integration` while the production preview is running. [WSL test commands](learning/15_TESTING_AND_DEBUGGING.md#7-how-can-i-run-it-myself), [test report](docs/TEST_REPORT.md)

## Data and architecture

The authoritative log is `data/raw/raw_data.csv`. The published hourly CSV is used for reference. The model target combines unscheduled downtime and performance loss within each future window. [Project specification](PROJECT_SPEC.md), [data quality findings](docs/DATA_QUALITY_REPORT.md)

The local pipeline imports the CSVs into DuckDB, exports features and outcomes to Parquet, and builds candidate model bundles. The replay route reads a fixed, compressed ten-day archive and returns only the machine evidence available through the requested time. [Database schema](docs/DATABASE_SCHEMA.md), [architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
