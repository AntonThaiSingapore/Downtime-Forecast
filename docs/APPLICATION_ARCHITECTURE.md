# Application architecture

## Data flow

```mermaid
flowchart LR
    A["Raw machine logs and hourly reference"] --> B["Python and SQL data checks"]
    B --> C["DuckDB tables and Parquet files"]
    C --> D["Past features and future labels"]
    D --> E["Local ML training and validation"]
    E --> F["Forecasts, explanations and anomaly scores"]
    C --> G["Timestamped replay evidence"]
    F --> H["Compact versioned replay assets"]
    G --> H
    H --> I["Next.js dashboard and replay clock"]
    H --> J["Server-side analytical tools"]
    I --> J
    J --> K["Industrial AI Copilot and deterministic fallback"]
```

DuckDB is a database stored in a local file and queried with SQL. The Stage 02 database stores the equipment intervals and derives state, counter, and alarm views. Parquet stores the typed interval export for analysis. DBGate can open the file for independent SQL practice. [Database schema](DATABASE_SCHEMA.md), [SQL lesson](../learning/04_SQL_AND_DUCKDB.md)

Stage 04 produces one historical feature row per eligible machine and forecast timestamp. Stage 05 keeps two separate future outcomes for each key, with split and outcome status. Each model's dataset joins one horizon to its historical inputs. [Feature dictionary](FEATURE_DICTIONARY.md), [target lesson](../learning/08_TARGET_ENGINEERING.md)

The ML pipeline runs locally. Stage 06 writes model bundles fitted through August and September comparison scores. Stage 07 uses October to freeze the calibration and alert cutoffs, then scores November–December, including the replay origins. The dashboard reads compact predictions and evidence prepared for replay. An alarm logged at 10:17 can update its machine before the regular 10:30 forecast. [Stage 07 lesson](../learning/10_MODEL_VALIDATION.md)

Stage 08 adds the reference probability and signed SHAP contributions to each replay forecast. Isolation Forest adds one separate score and cutoff per machine and forecast time. Join forecast explanations by machine, timestamp and horizon. Join the anomaly score by machine and timestamp. A forecast contribution can refer to downtime duration, alarm frequency or a recorded measurement. The state timeline remains the evidence for what occurred. [Stage 08 schema](DATABASE_SCHEMA.md), [explanation lesson](../learning/11_EXPLAINABLE_AI.md)

Stage 09 exports a single verified Day 1 preview. The Python builder reads DuckDB and the audited Parquet and CSV outputs. The original snapshot supplies the static validation data and a reference for the replay tests. Retrospective outcomes mature at the end of their windows and appear in their own view. [Snapshot builder](../src/dashboard/build_snapshot.py), [dashboard lesson](../learning/13_APPLICATION_ARCHITECTURE.md)

Stage 10 delivers that ten-day clock. The exporter packages the original intervals, both saved forecast horizons, explanations and anomaly scores in one versioned compressed file. The local Node.js route reads that fixed archive and returns an as-of frame. Each browser advances its independent clock and sends its selected timestamp. A seek supersedes pending responses. The route gates state, source measurements and outcomes before serialization. [Replay exporter](../src/dashboard/build_replay.py), [server route](../web/app/api/replay/route.ts), [replay lesson](../learning/HISTORICAL_REPLAY.md)

Stage 11 adds the Copilot page and its POST endpoint. The endpoint pins a question to its submitted replay time and calls read-only tools over the same archive. A question submitted at 10:17 sees machine observations through 10:17. The deterministic path selects tools locally. An optional server-side AI integration can choose tools and order verified findings. [Copilot architecture](COPILOT_ARCHITECTURE.md), [Copilot lesson](../learning/14_INDUSTRIAL_AI_COPILOT.md)

The production Next.js app on Vercel reads `web/data/replay/stage_10_replay_v1.json.gz` through the replay and Copilot server routes. Each browser labels the first replay day with its local date and uses SGT for playback time. The full data pipeline and fitted models run in the analytical workspace. [Production source and verification](DEPLOYMENT_GUIDE.md)

## Folder map

Create folders when their stage has a useful file for them.

| Path | What belongs there | Current status |
|---|---|---|
| `data/raw/` | Authoritative machine log and hourly reference. | Present |
| `data/processed/` | Validated and derived data produced from the raw inputs. | Present |
| `data/features/` | Point-in-time features and future forecast labels in reproducible datasets. | Stages 04–05 present |
| `data/database/` | Local DuckDB database for DBGate and SQL inspection. | Present |
| `SQL/` | Readable SQL queries, including the existing SQLite cleanup scripts. | Present |
| `src/` | Python code, starting with the workspace check. | Present |
| `src/data_engineering/` | CSV ingestion, timestamp conversion, state intervals, and counter processing. | Present |
| `src/eda/` | Read-only aggregate SQL, exploratory windows, statistics and chart generation. | Present |
| `src/feature_engineering/` | Historical rolling features and future target construction. | Stages 04–05 present |
| `src/machine_learning/` | Model training, calibration, comparisons, and evaluation. | Stages 06–07 present |
| `src/explainability/` and `src/anomaly_detection/` | Feature contribution and unusual-pattern calculations. | Stage 08 present |
| `src/dashboard/` | Export the verified dashboard preview and replay archive. | Stages 09–10 present |
| `web/lib/copilot/` | Point-in-time evidence tools, deterministic answers and optional AI tool orchestration. | Stage 11 present |
| `notebooks/` | Exploratory exercises and results that reference tested functions. | Stage 03 as needed |
| `models/` | Trained models, preprocessing and frozen forecast and anomaly cutoffs. | Stages 06–08 present |
| `outputs/data_quality/` | Workspace and data integrity reports. | Present |
| `outputs/eda/`, `outputs/charts/`, `outputs/reports/` | Measured analyses, visuals and project reports. | Present from Stage 03 |
| `outputs/evaluation/` | Target availability, duration sensitivity, model metrics, permutation importance and anomaly summaries. | Stages 05–08 tables present |
| `outputs/predictions/` | Fitted model predictions. | September comparison and independent test scores present |
| `outputs/shap/`, `outputs/anomaly/` | Explanations and anomaly outputs. | Stage 08 present |
| `web/` | Next.js dashboard, replay interface, Copilot and API routes. | Stages 09–11 present |
| `web/data/` and `web/data/replay/` | Compact snapshot, validation data and versioned private replay archive. | Stages 09–10 present |
| `tests/` | Automated checks that verify project behaviour. | Present |
| `docs/` | Technical references for the application and data. | Present |
| `learning/` | Stage lessons, code walkthroughs, exercises and interview practice. | Present |
| `.venv/` | Installed packages and the local project interpreter. Rebuild from the requirements file. | Present locally |

Keep original inputs, reproducible transformations, model files, and outputs in these distinct locations so that a changed assumption can be tested without editing its source. Track the locations and generation commands in the [output register](../OUTPUT_FILE_REGISTER.md).
