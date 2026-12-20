# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai. [Portfolio](https://antonthai.dev)

This project studies the next-hour and next-two-hour risk of operational disruptions on five industrial packaging machines. Its second goal is practical learning. Each approved stage connects the industrial question, mathematical definition, implementation, and independent verification.

## Current milestone

Stage 05 generated 1,471,060 one- and two-hour outcome rows from 735,530 forecast times. All 34 tests pass. Start with the [target engineering lesson](learning/08_TARGET_ENGINEERING.md) and [target audit](outputs/data_quality/stage_05_target_audit.json). See the [learning roadmap](learning/00_LEARNING_GUIDE.md), [progress tracker](PROJECT_PROGRESS.md), and [output register](OUTPUT_FILE_REGISTER.md).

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
.venv/bin/python -m unittest discover -s tests -v
```

Use Python 3.14.6 with the versions pinned in the requirements. Stage 03 explores data before 2021-11-01 00:00 SGT. Stage 04 builds as-of inputs from the archive. Stage 05 reads their origin keys and measures outcomes from the Stage 02 timeline inside the chronological splits. [Command walkthrough and expected output](learning/08_TARGET_ENGINEERING.md)

## Data and architecture

The authoritative log is `data/raw/raw_data.csv`. The published hourly CSV is used for reference. The model target combines unscheduled downtime and performance loss within each future window. [Project specification](PROJECT_SPEC.md), [data quality findings](docs/DATA_QUALITY_REPORT.md)

The current pipeline imports the CSVs into DuckDB and exports typed intervals, point-in-time features, and future outcome labels to Parquet. Later stages add validated forecasts and evidence files for the historical replay and Copilot. [Database schema](docs/DATABASE_SCHEMA.md), [architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
