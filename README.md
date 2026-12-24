# Downtime Risk and Performance Loss Forecast

Manufacturing AI Showcase 02 by Anton Thai. [Live dashboard](https://downtime-risk-forecast.antonthai.dev) · [Portfolio](https://antonthai.dev)

Production and maintenance engineers need to know which packaging machine to investigate and which observations support the decision. This showcase estimates the risk of **at least ten minutes of combined unscheduled downtime and performance loss in the next one or two hours** for five machines. An engineer can open the event timeline, inspect contributing inputs, and ask the Industrial AI Copilot for timestamped evidence. It is a historical portfolio case study for decision support. [Case study and three-minute demo](docs/PORTFOLIO_CASE_STUDY.md)

![Production dashboard with the fleet ranking and machine s_1 at 79.47 percent two-hour risk](outputs/screenshots/stage_14_fleet_desktop.png)

## Data and model

The working `raw_data.csv` has **431,106** interval rows. The **23,376** hourly summaries in `sequences_1h_data.csv` support comparison. Python and SQL validate and load the log into DuckDB and export typed Parquet data. At each 15-minute tick or qualifying event, the feature builder uses the observed history available to that machine at the forecast origin. Each 60- or 120-minute label separately clips future interruptions to its window and requires complete state coverage. [Data quality and preparation](docs/DATA_QUALITY_REPORT.md) · [Features](docs/FEATURE_ENGINEERING.md) · [Targets](docs/TARGET_DEFINITION.md)

Training runs through August 2021. September compares candidate models, October fits calibration and chooses cutoffs, and November–December is the independent test. The released one-hour random forest pools machines with a machine ID input and uses machine-specific cutoffs. The two-hour XGBoost models are fitted per machine with a shared cutoff. [Methodology](docs/ML_METHODOLOGY.md)

| Independent test horizon | Labeled origins | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
| 60 minutes | 83,696 | 68.48% | 94.51% | 79.42% |
| 120 minutes | 83,605 | 83.71% | 94.59% | 88.81% |

The counts describe forecast origins. Multiple alerts can refer to one continuing disruption. The validation report gives episode warnings, alert runs, and breakouts for machines already in a disruption. The integration audit independently reconstructed the replay features and labels and checked all **27,174 replay forecasts** against the frozen models. [Validation report](docs/MODEL_VALIDATION_REPORT.md) · [Integration audit](outputs/data_quality/stage_12_integration_audit.json) · [Test report](docs/TEST_REPORT.md)

## Architecture

Python, DuckDB, and Parquet handle local data and training. Scikit-learn and XGBoost produce the forecasts. SHAP explains the scores, and Isolation Forest provides a separate anomaly signal. A Next.js and TypeScript app on Vercel reads the fixed replay archive and provides the dashboard and read-only Copilot tools. [Architecture and folder map](docs/APPLICATION_ARCHITECTURE.md)

```mermaid
flowchart LR
    A["Machine interval log"] --> B["DuckDB timeline"]
    B --> C["Historical features and future labels"]
    C --> D["Frozen model and alert policy"]
    D --> E["Forecasts and explanations in replay archive"]
    B --> E
    E --> F["Next.js replay and Copilot evidence"]
```

The original events are from **1–10 December 2021 SGT**. The first display date follows the user's browser date, and the replay clock uses Singapore time. Start at the first listed date at **10:16:01 SGT**, pause, and choose `s_1` and **Next 2 hours**. The Copilot question **Why did the forecast probability change?** shows **71.37% to 79.47%** and cites the underlying forecast and event. [Demo steps and Copilot screenshot](docs/PORTFOLIO_CASE_STUDY.md#a-three-minute-live-demo)

## Run the dashboard

Use Node.js 24 with npm in the dashboard checkout. The compact replay asset is included.

```bash
cd web
npm ci
npm run typecheck
npm run build
COPILOT_ALLOW_LIVE_AI=0 npm run start -- --port 3121
```

Open [the local dashboard](http://127.0.0.1:3121/downtime-risk). The [deployment guide](docs/DEPLOYMENT_GUIDE.md) gives the production commit, local API and browser commands, and ver. 1F recovery steps.

## Rebuild and verify locally

Use WSL Ubuntu, Python 3.14.6, and the approved working CSV snapshots under `data/raw` in a fresh analytical workspace. The files and larger generated datasets are supplied locally. Install the pinned requirements and run the pipeline in this order.

```bash
python3 -m venv .venv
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

For a shorter independent check, use the saved analytical artifacts and run the worked example. It includes a new temporary feature build, a numerical cutoff exercise, and the validated evidence route. [Code walkthrough](learning/17_CODE_WALKTHROUGH.md) · [Exercises](learning/19_PRACTICAL_EXERCISES.md) · [Technical Q&A](learning/18_TECHNICAL_QA.md) · [Progress tracker](PROJECT_PROGRESS.md)

## Limits and future work

These are historical results for five machines at one site. Forecast origins can be correlated, and an alarm code and its timing alone cannot establish equipment cause. The public Copilot uses the saved forecasts and structured evidence. Future evaluation could test transfer to new lines, assess alert workload with engineers, and ground alarm interpretations in approved equipment documents. [Model card](docs/MODEL_CARD.md)

## Dataset credit

Tosato, Diego, Enrico Convento, Chiara Masiero, Gian Antonio Susto, and Alessandro Beghi. 2022. *Packaging Industry Anomaly DEtection (PIADE) Dataset*. DOI 10.5281/zenodo.7071747. The source archive lists the CSVs under CC BY 4.0. The local working snapshot incorporates the project's interval and counter cleanup. [Dataset archive](https://doi.org/10.5281/zenodo.7071747)
