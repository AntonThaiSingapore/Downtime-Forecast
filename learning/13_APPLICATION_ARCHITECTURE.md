# Stage 09 · Desktop dashboard

## 1. What are we building?

Build a local website where an engineer can open Downtime Risk, see all five packaging machines, select a forecast horizon, and investigate the recorded evidence. The Stage 09 preview used Day 1 at 10:15 Singapore time. In the current replay, jump to that moment to reproduce the example with the same saved results. [Historical replay](HISTORICAL_REPLAY.md)

## 2. Why do we need it?

The validation tables measure performance across a period. The dashboard answers what an engineer can see at a specific moment. A production manager can rank machines by probability. An engineer can follow a row into its event log, inspect the source CSV line, and compare the forecast with the alert cutoff.

## 3. What concepts should I understand?

A **snapshot** is a collection of data available by one timestamp. At 10:15 the app can show an interval that began at 09:58 and is still open. Its observed time stops at 10:15, and its closure-time speed and counters remain unavailable. A retrospective outcome can appear once its forecast window ends.

A **route** identifies a view, such as `/investigation/s_1`. Next.js builds these routes with React. Server components read the compact JSON and pass the fields needed for each page. Client components keep interactive choices such as selected horizon in React state. Changing the horizon selects a different saved forecast and reorders the table.

The forecast key is **machine, origin time, and horizon**. The anomaly key is **machine and origin time**. An engineer can review both horizons for one machine without counting its anomaly observation twice. [Data relationships](../docs/DATABASE_SCHEMA.md)

## 4. Simple worked example

Open Downtime Risk and choose **Next 1 hour**, then select `s_1`. Its saved one-hour probability is **39.24%** and its cutoff is **29.43%**, so the dashboard shows Elevated. Change to **Next 2 hours** and the same machine shows **71.37%** against **42.72%**. The cutoff changes with the rule for the selected horizon. [SQL check](../SQL/stage_09_examples.sql#L3)

Open the investigation and expand the most recent event. The interval started at **09:58:30.318 SGT** and is shown through **10:15:00.000 SGT**. The open row shows its recorded state and source line, while the closure-time measurements remain unavailable. Forecasts also offers a separate retrospective view of completed windows.

## 5. What code is in this stage?

| File and section | What it does |
|---|---|
| [build_snapshot.py · verified_sources](../src/dashboard/build_snapshot.py#L35) | Checks the data, model policy, explanations, and validation fingerprints. |
| [build_snapshot.py · readings](../src/dashboard/build_snapshot.py#L54) | Clips events and protects measurements that become available at interval closure. |
| [build_snapshot.py · machine_data](../src/dashboard/build_snapshot.py#L129) | Reads risk, anomaly, production and event evidence for each machine. |
| [build_snapshot.py · verify_snapshot](../src/dashboard/build_snapshot.py#L201) | Checks the exported time boundaries and alert decisions before writing the snapshot. |
| [layout.tsx](../web/app/layout.tsx) | Defines the shared desktop shell and passes the snapshot clock to the navigation. |
| [fleet-monitor.tsx](../web/components/fleet-monitor.tsx#L31) | Ranks and filters machines and updates the selected machine and forecast drivers. |
| [Machine route](../web/app/[section]/[machine]/page.tsx) | Selects the machine and hands relevant fields to the investigation, forecast, or explanation view. |
| [investigation.tsx](../web/components/investigation.tsx#L15) | Shows the timeline, measurements, alarm Pareto, and expandable event rows. |
| [forecasts.tsx](../web/components/forecasts.tsx#L12) | Shows saved probabilities, cutoffs, forecast triggers, and completed outcomes. |
| [explanations.tsx](../web/components/explanations.tsx#L45) | Builds a SHAP waterfall and shows feature importance and the separate anomaly score. |
| [validation.tsx](../web/components/validation.tsx#L20) | Shows measured metrics, confusion counts, curves and comparisons. |

## 6. How does the code work?

The exporter reads DuckDB for states, alarms and verified counter brackets. It reads the Stage 08 Parquet tables for predictions, explanations and anomaly scores. Tests verify that the forecast origin, event evidence, and maturity of an outcome are all at or before the snapshot. A duration bin with incomplete observation time is displayed as unavailable. The exporter keeps the original epoch milliseconds while the app displays Day 1 and Singapore time. [Snapshot builder](../src/dashboard/build_snapshot.py#L219)

On Downtime Risk, React stores the selected horizon, filter and machine. The program derives the ranking from the saved probabilities. The alert reads the frozen decision and cutoff. Changing a selector changes the view of the same data, which is a useful distinction when debugging a forecasting dashboard. The historical chart holds a forecast at its issued value until the next recorded forecast. [Fleet component](../web/components/fleet-monitor.tsx#L28), [chart component](../web/components/plot.tsx#L14)

The validation page uses prepared metric and curve points. Accuracy and confusion counts come from the frozen test outputs. The precision–recall and ROC charts display a small selection of points calculated from the known held-out labels. The exact AP and AUC values are available in the metric tables. Switch between independent test and replay to compare the cohorts. [Validation exporter](../src/dashboard/build_snapshot.py#L172)

## 7. How can I run it myself?

In WSL, run the data export with the project interpreter. Node.js and npm need to be available in the same terminal. The verified build used Node 24.22.3 and Next.js 16.5.3.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.dashboard.build_snapshot
.venv/bin/python -m unittest discover -s tests
cd web
npm ci
npm run typecheck
npm run build
npm run start -- --port 3119
```

Open [the local dashboard](http://127.0.0.1:3119/downtime-risk). Expect `Stage 09 snapshot integrity: Pass`, 63 passing Python tests, a clean TypeScript check, and a successful Next.js build. Use `npm run dev -- --port 3119` instead of `npm run start -- --port 3119` when editing code and testing changes locally.

During build verification, the TypeScript CLI emitted an empty configuration response when Next.js invoked it as a child process in this WSL session. The project configuration uses the pinned TypeScript compiler API to type-check during the Next.js build. The standalone `npm run typecheck` command also passed. For a fingerprint error, check the earlier-stage audits against the workspace. [Next.js configuration](../web/next.config.ts)

## 8. Where are the outputs?

| Artifact | What to inspect |
|---|---|
| [Snapshot](../web/data/stage_09_snapshot.json) | Machine state, forecast, evidence, and validation data for the preview. |
| [Snapshot audit](../outputs/data_quality/stage_09_snapshot_audit.json) | Source fingerprints, event counts, and the snapshot timestamp. |
| [Dashboard preview](../outputs/screenshots/stage_09_fleet_desktop.png) | The verified default desktop view with the two-hour horizon. |
| [Smoke checks](../docs/TEST_REPORT.md) | Production build, route, source evidence and browser test results. |

## 9. How can I verify the results?

Run the practice SQL from the project folder. It compares the default risk and cutoff values against the frozen data and counts outcomes whose windows are complete at 10:15.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect() as db:
    for statement in db.extract_statements(Path("SQL/stage_09_examples.sql").read_text()):
        print(db.execute(statement).fetchdf().to_string(index=False))
PY
```

Expect ten fleet forecast rows, two `s_1` explanation/anomaly rows, and ten machine–horizon retrospective count rows. The snapshot has 382 history forecast rows, 131 event rows, and 170 completed outcome rows across the five machine payloads. The forecast history and retrospective history can have different counts. [Practice SQL](../SQL/stage_09_examples.sql), [snapshot audit](../outputs/data_quality/stage_09_snapshot_audit.json)

## 10. What should I have learned?

You can trace a visible value through the React component, the snapshot JSON, and the historical source artifact. You can also explain why issue-time evidence and completed outcomes have different time rules.

## 11. Practical exercises

1. Switch the fleet ranking from two hours to one hour. Which two machines swap positions?
2. Select `s_1` and check the one-hour alert by subtracting its cutoff from its probability. Then explain why its anomaly flag stays clear.
3. Expand the latest `s_1` source event. Explain why the reported speed is unavailable in that row even though a latest known speed can appear in the forecast explanation.
4. Generate a separate noon snapshot and find the two-hour `s_1` forecast. Use the isolated output so the registered preview remains available for your comparison.

```bash
stage09_practice_dir=$(mktemp -d /tmp/downtime-stage09-practice.XXXXXX)
.venv/bin/python -m src.dashboard.build_snapshot --time 12:00 --output-root "$stage09_practice_dir"
.venv/bin/python -m json.tool "$stage09_practice_dir/web/data/stage_09_snapshot.json" \
  > "$stage09_practice_dir/snapshot_readable.json"
```

### Suggested answers

1. `s_1` and `s_5` swap. The two-hour forecast is 71.37% for `s_1` and 71.05% for `s_5`. The one-hour forecast is 39.24% and 50.16% respectively.
2. The one-hour risk is about 9.81 percentage points above its cutoff. The anomaly score is about 0.404, below its own cutoff of 0.546.
3. The current interval is still open. The feature can use an earlier speed reading from a closed interval.
4. At noon, the `s_1` two-hour risk is **70.66%** and it alerts. Find it under the first machine’s `forecasts` object at key `120`.

## 12. Technical interview preparation

**Why package one compact snapshot?** It lets the dashboard show the real forecasts, source events and explanations through a local build. The Python pipeline verifies the data before the frontend receives it.

**How do you protect the forecast view from future information?** The exporter clips event time at the snapshot. It includes closure-dependent readings only after closure. The retrospective table is built separately and requires the forecast window to have ended.

**How do you verify the user interface?** I compare each selected probability and cutoff with the Stage 08 output. I also test the actual navigation and selectors in a browser and check that each investigation row respects the point-in-time boundary.

## 13. What is the next step?

Stage 10 expands the snapshot into a ten-day replay with an independent session clock, time navigation and playback speeds. [Historical replay lesson](HISTORICAL_REPLAY.md)
