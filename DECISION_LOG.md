# Decision log

| Decision | Rationale | Verification or follow-up |
|---|---|---|
| Use `raw_data.csv` as the primary input and preserve all CSV snapshots. | The working snapshot carries the agreed gap fills, overlap resolution, and output delta. The original rows and hourly summaries provide traceability and reconciliation. | [Input integrity report](outputs/data_quality/stage_01_workspace_check.json) records the verified baseline. |
| Define operational downtime as unscheduled downtime plus performance loss. | Both are relevant to production disruption and maintenance prioritization. State-level durations preserve their distinct meanings. | Build fresh independent 60- and 120-minute targets in Stage 05. |
| Treat imputed idle as Unknown for observation coverage. | The idle designation documents a previous gap-fill assumption. The flag provides provenance for the replay and label calculations. | Verify explicit gap, imputation, and interval-boundary cases in Stage 02. |
| Keep the existing uppercase `SQL/` folder. | This keeps earlier scripts and their project references available for learning and verification. | The SQLite counter and cleanup checks passed in Stage 01. |
| Use a local Python virtual environment and standard library for Stage 01. | A fresh environment can reproduce the initial check with the Python installer and the local data. Add tested package versions when they are first used. | Python 3.14.6, package integrity check, and four unit tests passed. |
| Preserve the test separation in the December replay. | Holding out the replay period measures how a frozen model behaves on later data. | Confirm coverage and origins with the fresh targets before training. |
| Use structured evidence and precomputed replay data on the site. | This makes the walkthrough reproducible, limits hosting cost, and allows every Copilot statement to reference an observed or calculated input. | Review serving limits and hosting details at the deployment stage. |
