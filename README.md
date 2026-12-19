# Downtime Risk and Performance Loss Forecast

Showcase 02 by Anton Thai. [Portfolio](https://antonthai.dev)

This project studies the next-hour and next-two-hour risk of operational disruptions on five industrial packaging machines. Its second goal is practical learning. Each approved stage connects the industrial question, mathematical definition, implementation, and independent verification.

## Current milestone

Stage 01 established the local environment, input inventory, revised specifications, and learning workflow. The workspace check and its four tests pass. Follow the [learning guide](learning/00_LEARNING_GUIDE.md), [workspace lesson](learning/01_PROJECT_SETUP.md), [progress tracker](PROJECT_PROGRESS.md), and [output register](OUTPUT_FILE_REGISTER.md).

## Run the workspace check

In a WSL Ubuntu terminal, open the project root and use its Python interpreter.

```bash
cd "/home/anton/Downtime Forecast"
python -m venv .venv
.venv/bin/python -m pip --disable-pip-version-check install --no-index -r requirements.txt
.venv/bin/python -m src.check_workspace
.venv/bin/python -m unittest discover -s tests -v
```

Use Python 3.14.6 to reproduce the verified Stage 01 environment. An existing `.venv` can run the last two commands directly. Stage 01 uses Python's standard library. [Command walkthrough and expected output](learning/01_PROJECT_SETUP.md)

## Data and architecture

The primary input is `data/raw/raw_data.csv`. It includes a flag for gap-filled idle rows and a derived carton-output column. The archived original and the published hourly reference are kept alongside it. The model target combines observed unscheduled downtime and performance loss within each future window. [Project specification](PROJECT_SPEC.md), [data quality findings](docs/DATA_QUALITY_REPORT.md)

The planned data flow moves the CSVs into a local DuckDB database and Parquet tables. Point-in-time features and chronological labels feed local ML. Validated forecast and evidence files power a historical replay and an Industrial AI Copilot. [Architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
