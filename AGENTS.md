# Downtime Risk and Performance Loss Forecast

## Development and learning

- Anton Thai is building Showcase 02 and learning to read, modify, run, and independently verify its Python and SQL. Both objectives matter at every stage.
- Follow the stage order in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md). Finish the currently approved major stage, teach it, then wait for Anton's confirmation before starting the next one. Make routine implementation decisions within the current stage.
- Before implementation, explain the practical problem, inputs, outputs, and a small worked example. Use simple English and packaging-machine examples.
- After implementation, give the actual filenames and line references, explain the important functions and calculations, and provide verified WSL commands with expected results and troubleshooting. Include three to five exercises, separate suggested answers, and interview questions.
- Create substantive learning documents as their code is built. Maintain [OUTPUT_FILE_REGISTER.md](OUTPUT_FILE_REGISTER.md) with actual paths, sizes, timestamps, generation commands, and deployment use. Record decisions in [DECISION_LOG.md](DECISION_LOG.md).
- Keep code readable, use real measurements, and report tests as Pass, Fail, or Not Run. Use WSL Ubuntu, the project `.venv`, and project-relative paths for commands.

## Data and forecasts

- Preserve all three CSV snapshots in `data/raw/` and keep the existing `SQL/` directory. Use `raw_data.csv` as the primary input, `raw_data_original.csv` to trace the original rows, and `sequences_1h_data.csv` for reference. Write regenerated data and audit results outside `data/raw/`.
- Preserve each source machine state. For the revised business target, add the observed durations of `downtime` and `performance_loss`. Classify at 600 seconds over each rolling one-hour and two-hour horizon. Apply complete-coverage checks separately to the two horizons. Imputed idle and uncovered intervals are Unknown as observations.
- Train and validate chronologically. Place December 1–10, 2021 SGT in the independent test set. Require prediction-origin features and eligibility to use only information available at that origin and keep labels inside their assigned partition.
- Forecast each eligible machine every 15 minutes and refresh the affected machine at qualifying events. Combine triggers for the same machine and timestamp. Use the historical timestamp and replay clock when presenting evidence.
- Keep source counters for evidence. Use the reviewed SQL cleanup before aggregating carton deltas. Treat cross-reset and missing deltas as unknown.

## Applications and deployment

- Build the Copilot around read-only structured-data tools, traceable evidence, and a deterministic fallback. Ground claims in observed or calculated evidence and label hypotheses. Equipment documents, alarm meanings, root causes, and maintenance procedures require verified sources.
- Keep full data and large ML artifacts local. Use compact precomputed replay assets. Use server-side credentials when an AI integration is approved.
- Get Anton's approval before external publication, paid service activation, production deployment, or DNS changes. Work on this showcase's files and project resources within the approved stage.
- Put dataset attribution in the repository documentation. Use “historical packaging-machine logs” in the public interface and retain the original timestamps for traceability.
