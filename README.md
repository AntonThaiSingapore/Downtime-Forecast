# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai. [Portfolio](https://antonthai.dev)

This project studies the next-hour and next-two-hour risk of operational disruptions on five industrial packaging machines. Its second goal is practical learning. Each approved stage connects the industrial question, mathematical definition, implementation, and independent verification.

## Current milestone

Stage 02 built the local DuckDB database, validated interval Parquet, and integrity report. The ten setup and data-engineering tests pass. Start with the [data engineering lesson](learning/05_DATA_ENGINEERING.md) or [SQL and DbGate lesson](learning/04_SQL_AND_DUCKDB.md). See the [learning roadmap](learning/00_LEARNING_GUIDE.md), [progress tracker](PROJECT_PROGRESS.md), and [output register](OUTPUT_FILE_REGISTER.md).

## Rebuild the verified data

In a WSL Ubuntu terminal, open the project root and use its Python interpreter.

```bash
cd "/home/anton/Downtime Forecast"
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.data_engineering.build_database
.venv/bin/python -m unittest discover -s tests -v
```

Use Python 3.14.6 to reproduce the verified environment. The requirements pin DuckDB to the version used by Stage 02. An existing environment with that version can run the last two commands directly. [Command walkthrough and expected output](learning/05_DATA_ENGINEERING.md)

## Data and architecture

The primary input is `data/raw/raw_data.csv`. It includes a flag for gap-filled idle rows and a derived carton-output column. The archived original and the published hourly reference are kept alongside it. The model target combines observed unscheduled downtime and performance loss within each future window. [Project specification](PROJECT_SPEC.md), [data quality findings](docs/DATA_QUALITY_REPORT.md)

The current pipeline imports the CSVs into DuckDB and exports typed intervals to Parquet. Later stages add point-in-time features, chronological labels, validated forecasts, and evidence files for the historical replay and Copilot. [Database schema](docs/DATABASE_SCHEMA.md), [architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
