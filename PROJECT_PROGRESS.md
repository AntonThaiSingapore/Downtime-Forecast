# Project progress

Project: **Downtime Risk and Performance Loss Forecast**, Showcase 02 by Anton Thai.

Review point: **Stage 01 complete on 2026-12-19. Stage 02 awaits Anton's confirmation.**

| Stage | Work | Status and evidence |
|---|---|---|
| 01 | Workspace inspection and project setup | **Complete.** Isolated Python environment, 3 verified input files, 4 passing unit tests, verified SQLite counter queries, and initial teaching and project records. |
| 02 | Data engineering and DuckDB | Pending review. The primary CSV and previous SQLite cleanup are available. Build typed, coverage-aware tables and teach DBGate inspection in this stage. |
| 03 | Exploratory data analysis | Pending Stage 02. Earlier machine-hour, gap, and carton summaries are useful background. Build the traceable analysis on the validated database. |
| 04 | Feature engineering | Pending. The specification defines as-of inputs and the proposed lookbacks. |
| 05 | Forecast target engineering | Pending. Rebuild both horizon labels using combined operational downtime. |
| 06 | Machine Learning training | Pending. Fit baselines and candidate models after feature and target verification. |
| 07 | Model validation and comparison | Pending. Select and freeze the model, calibration, and alert policy before independent testing. |
| 08 | Explainable AI and anomaly detection | Pending. Produce model explanations and separate unusual-pattern scores. |
| 09 | Dashboard development | Pending. Develop the desktop-first site using verified artifacts. |
| 10 | Historical replay | Pending. Use the independent December 1–10 period. |
| 11 | Industrial AI Copilot | Pending. Implement evidence tools and a deterministic fallback. |
| 12 | Integration testing | Pending. Verify replay, data, API, and frontend behaviour together. |
| 13 | GitHub and Vercel deployment | Pending. Git access, published project configuration, and external actions require review at that stage. |
| 14 | Final documentation and portfolio integration | Pending. Record measured results, screenshots, and portfolio status when available. |

## Stage 01 handoff

- **Completed work and files.** Inspected the workspace, created `.venv`, and added [check_workspace.py](src/check_workspace.py), [its tests](tests/test_workspace_check.py), [project specifications](PROJECT_SPEC.md), [architecture](docs/APPLICATION_ARCHITECTURE.md), [data quality notes](docs/DATA_QUALITY_REPORT.md), [persistent instructions](AGENTS.md), requirements, Git ignore rules, and the tracking documents.
- **Generated output.** [Stage 01 workspace check](outputs/data_quality/stage_01_workspace_check.json) records actual input counts, checks, and runtime details. [Output register](OUTPUT_FILE_REGISTER.md)
- **Learning.** Read the [roadmap](learning/00_LEARNING_GUIDE.md), then work through the [setup lesson](learning/01_PROJECT_SETUP.md), its independent exercises, and the interview questions.
- **Decisions.** Preserve the three raw snapshots and the uppercase `SQL/` folder. Use combined unscheduled downtime and performance loss. Treat imputed time as Unknown observation coverage. [Decision log](DECISION_LOG.md)
- **Setup findings.** The project uses Python 3.14.6 in `.venv`. Git 2.53.0 is present. Git reports no usable repository in this session and the visible `.git` directory is read-only. DuckDB installation and DBGate connection verification belong to Stage 02.
- **Next step.** After confirmation, build a DuckDB data-ingestion lesson with verified source, state, counter, and coverage tables. Compare the interval counts and selected real machine rows against the Stage 01 baseline.

| Stage 01 check | Result | Evidence |
|---|---|---|
| Local Python virtual environment and package integrity | Pass | Python 3.14.6, `pip check` |
| CSV fingerprints, field counts, and machine identifiers | Pass | 3 of 3 checks in the workspace report |
| Workspace checker unit tests | Pass | 4 of 4 tests |
| Existing SQLite carton-output and cleaning SQL | Pass | 78 scoped exclusions and the expected `s_2` and `s_4` totals |
| Git repository readability | Fail | Git reports no usable repository in the workspace session |
| DuckDB, feature labels, ML, webpage, replay, and deployment checks | Not Run | Covered by subsequent stages |
