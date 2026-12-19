# Output file register

Update this register when a stage publishes a new artifact. Paths are relative to the project folder.

## Stage 01 generated output

| Property | Value |
|---|---|
| Filename and location | [stage_01_workspace_check.json](outputs/data_quality/stage_01_workspace_check.json) in `outputs/data_quality/` |
| Format and dimensions | JSON object with 6 top-level fields and 3 input entries |
| Purpose | Checks the expected file fingerprints, row and column counts, imputation counts, and five machine IDs. Records Python, package availability, and Git inspection. |
| Source datasets | `data/raw/raw_data_original.csv`, `data/raw/raw_data.csv`, `data/raw/sequences_1h_data.csv` |
| Generating code | [src/check_workspace.py](src/check_workspace.py) |
| Size at recorded generation | 5,593 bytes |
| Generation timestamp | 2026-12-19 12:39:46 UTC |
| Open and inspect | Open the JSON in VS Code and expand `inputs` and `environment`. |
| Reproduce | Run `.venv/bin/python -m src.check_workspace` from the project root. Regeneration records its new UTC timestamp. |
| Deployment use | Local development and reproducibility evidence. |

## Source files

| Filename and location | Purpose | How to open |
|---|---|---|
| [data/raw/raw_data_original.csv](data/raw/raw_data_original.csv) | Original input, 429,394 rows × 10 columns, 49,342,406 bytes. | Inspect sampled rows in VS Code or query locally. |
| [data/raw/raw_data.csv](data/raw/raw_data.csv) | Primary working snapshot, 431,106 rows × 12 columns, 53,240,370 bytes. | Inspect sampled rows in VS Code or query locally. |
| [data/raw/sequences_1h_data.csv](data/raw/sequences_1h_data.csv) | Reference, 23,376 rows × 164 columns, 11,663,660 bytes. | Inspect headers in VS Code or query locally. |

## Code and learning documents

| Filename and location | Purpose | How to open |
|---|---|---|
| [src/check_workspace.py](src/check_workspace.py) | Workspace inspection and report generation. | VS Code |
| [tests/test_workspace_check.py](tests/test_workspace_check.py) | Independent checks using small CSVs and a temporary report. | VS Code or the WSL test command |
| [SQL/calculate_output.sql](SQL/calculate_output.sql) | Derive signed carton changes from consecutive `po` readings. | VS Code and SQLite |
| [SQL/clean_output_outliers.sql](SQL/clean_output_outliers.sql) | Audit reviewed counter changes and produce the cleaned carton-output view. | VS Code and SQLite |
| [learning/00_LEARNING_GUIDE.md](learning/00_LEARNING_GUIDE.md) | Stage roadmap and independent competency checks. | VS Code Markdown Preview |
| [learning/01_PROJECT_SETUP.md](learning/01_PROJECT_SETUP.md) | Setup commands, walkthrough, exercises, and interview questions. | VS Code Markdown Preview |
| [docs/APPLICATION_ARCHITECTURE.md](docs/APPLICATION_ARCHITECTURE.md) | Planned architecture and folder map. | VS Code Markdown Preview |
| [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md) | Prior measured findings and Stage 01 integrity review. | VS Code Markdown Preview |

Processed datasets, feature tables, model files, replay assets, application files, and deployment files will be added here as they are produced and verified.
