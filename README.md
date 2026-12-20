# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai. [Portfolio](https://antonthai.dev)

This project studies the next-hour and next-two-hour risk of operational disruptions on five industrial packaging machines. Its second goal is practical learning. Each approved stage connects the industrial question, mathematical definition, implementation, and independent verification.

## Current milestone

Stage 07 froze the one- and two-hour alert policies on October and verified 167,504 forecasts on the November–December test. The December 1–10 replay is part of that test. All 49 tests pass. [Model validation lesson](learning/10_MODEL_VALIDATION.md), [test metrics](outputs/evaluation/stage_07_test_metrics.csv), [progress tracker](PROJECT_PROGRESS.md)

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
.venv/bin/python -m unittest discover -s tests -v
```

Use Python 3.14.6 with the pinned packages. Stages 04 and 05 build historical inputs and future labels. Stage 06 trains through August and scores September. Stage 07 uses October to freeze a policy and then scores November–December. When rebuilding upstream inputs in an existing workspace, use a fresh Stage 07 output directory to keep the recorded freeze available for reference. [Rebuild instructions](learning/10_MODEL_VALIDATION.md#7-how-can-i-run-it-myself), [output register](OUTPUT_FILE_REGISTER.md)

## Data and architecture

The authoritative log is `data/raw/raw_data.csv`. The published hourly CSV is used for reference. The model target combines unscheduled downtime and performance loss within each future window. [Project specification](PROJECT_SPEC.md), [data quality findings](docs/DATA_QUALITY_REPORT.md)

The local pipeline imports the CSVs into DuckDB, exports features and outcomes to Parquet, and builds candidate model bundles. The frozen November–December forecasts and their evaluation now supply the inputs for explainability and the historical replay. [Database schema](docs/DATABASE_SCHEMA.md), [architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
