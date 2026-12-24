# Stage 10 · Historical replay

## 1. What are we building?

Replay all five packaging machines over ten days of the verified December 2021 test period. The dashboard opens on Day 1 at the current Singapore time and starts at 1×. Pause freezes the frame. Run returns to Day 1 at the browser's current Singapore time. Jump continues from the selected day and time at the chosen speed.

## 2. Why do we need it?

A fixed dashboard tells an engineer what was visible at one moment. A replay shows how a running machine changes state, when an alarm appears, and how a scheduled or event-triggered forecast changes the investigation priority. Both the event evidence and the risk must follow the same clock.

## 3. What concepts should I understand?

### A clock in Singapore time

The manifest stores the original start and end in epoch milliseconds. On startup and when you press Run, the browser reads `Date.now()`. The function `currentTimeOnDayOne` adds the Singapore offset, takes the remainder within a 24-hour day, and adds that time of day to the start of Day 1. The dashboard displays Day 1 through Day 10 and SGT. [Clock conversion](../web/lib/replay-clock.ts#L11)

When playing, multiply elapsed real time by the selected speed. Suppose you start at 10:15:00 and wait two seconds at 60×. The replay clock advances to 10:17:00. The calculation uses elapsed time from a monotonic timer, so a slow request does not make the clock advance by an incorrect number of ticks.

| Speed | Simulated time per real second |
|---|---:|
| 1× | 1 second |
| 10× | 10 seconds |
| 60× | 1 minute |
| 600× | 10 minutes |

### Evidence available at time $t$

A state interval is active when its start is at or before $t$ and its end is after $t$. An open source row reports only the duration observed by $t$. Its speed, counters, and valid carton delta enter at closure. A forecast can appear once its origin is at or before $t$, and a completed outcome can appear once its forecast window ends.

These rules are applied by the local replay endpoint. It reads a fixed precomputed archive and returns the evidence for the requested clock time. The server stores no playback position. Each browser controls its own replay session.

## 4. Simple worked example

Open Downtime Risk, select `s_1`, leave the horizon at two hours, and jump to **Day 1 at 10:15:58 SGT**. The machine is still in production and the latest two-hour forecast is **71.37%** from 10:15:00. The source transition happens 418 milliseconds later.

| Day 1 clock in SGT | State for `s_1` | Two-hour forecast | Forecast trigger |
|---|---|---:|---|
| 10:15:58.417 | Production | 71.37% | Scheduled |
| 10:15:58.418 | Unscheduled downtime | 79.47% | New event |

The new alarm code is `A_028`. The stop ends at **10:16:02.318 SGT**, 3.900 seconds after it starts. At **10:16:01** the dashboard shows two complete seconds in the current state. The observed disruption in the last hour has increased from **28.030** to **30.612 seconds**. The forecast stays at its recorded issue-time value until another forecast is issued. [Source checks](../SQL/stage_10_examples.sql), [desktop capture](../outputs/screenshots/stage_10_replay_desktop.png)

## 5. What code is in this stage?

| File and section | What it does |
|---|---|
| [build_replay.py · read_forecasts](../src/dashboard/build_replay.py#L40) | Joins the saved forecasts, SHAP values, anomaly scores and test outcomes. |
| [build_replay.py · pack_machine_forecasts](../src/dashboard/build_replay.py#L60) | Shares the historical inputs between both forecast horizons and verifies the saved policy. |
| [stage_10_replay_intervals.sql](../SQL/stage_10_replay_intervals.sql) | Preserves the original event start, closure and source CSV row for the replay. |
| [replay-clock.ts](../web/lib/replay-clock.ts#L11) | Calculates Day 1 at the browser's current Singapore time, applies playback speed, and converts jump times. |
| [replay-provider.tsx](../web/components/replay-provider.tsx) | Loads the first frame for a Jump or Run and starts the clock when it arrives. |
| [replay-bar.tsx](../web/components/replay-bar.tsx#L12) | Provides Run, Pause, Jump and the speed controls. |
| [replay-time-picker.tsx](../web/components/replay-time-picker.tsx) | Edits a 24-hour jump time using typed entry or hour, minute and second selectors. |
| [Replay API route](../web/app/api/replay/route.ts#L8) | Checks the requested epoch and serves the corresponding historical evidence. |
| [replay-view.ts · replayFrame](../web/lib/replay-view.ts#L127) | Selects the current state and forecast for every machine and gates events and outcomes by time. |

## 6. How does the code work?

The Python export reads the Stage 07 test rows and Stage 08 model outputs along with the machine timeline. It checks the probabilities and thresholds against the frozen validation results. Each forecast origin stores a shared input array and two horizon records. The archive is compressed deterministically, and the manifest stores its fingerprint.

The route loads that immutable archive and uses binary search to find the last event or forecast at or before the requested time. Binary search finds the boundary without scanning all ten days for every refresh. A rolling three-hour history supplies the detail views. The last-hour disruption in the fleet card uses observed downtime and performance loss up to the current clock. The waterfall keeps the feature values from the forecast's original issue time. [Evidence selection](../web/lib/replay-view.ts)

Changing the day captures the displayed Singapore time unless you have selected a time in the dropdown. The dropdown accepts `HH:MM:SS` and `HH:MM`, with omitted seconds set to zero. Enter applies the typed time. Escape closes the dropdown. Jump substitutes the chosen day and time, loads that frame, and starts the clock at the current speed when the frame arrives.

While running, the browser requests an updated frame at most twice per real second and displays the time of the frame it received. Pause cancels any pending update and holds the last displayed frame. Forecasts come from their saved issue times, while the route calculates observed durations relative to the requested time. At high speeds, short intervals can pass between two screen updates. The event log and forecast history preserve their original timestamps. The last valid instant is one millisecond before the end boundary, which appears as **Day 10 · 23:59:59 SGT** and pauses automatically.

## 7. How can I run it myself?

Use the project virtual environment and Node.js 24 in WSL. Run the export from the project folder. Then run the application from `web`.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.dashboard.build_replay
.venv/bin/python -m unittest discover -s tests
cd web
npm ci
npm run test:replay
npm run typecheck
npm run build
npm run start -- --port 3119
```

The export reports 13,587 origins and 27,174 frozen forecasts. Expect ten replay tests and 63 Python tests to pass. Open the preview in your browser. If port 3119 is already occupied by this project, use the running preview or choose a different local port. A fingerprint mismatch means an upstream artifact needs to be checked before exporting. [Local replay](http://127.0.0.1:3119/downtime-risk), [test report](../docs/TEST_REPORT.md)

## 8. Where are the outputs?

| Artifact | How to inspect it |
|---|---|
| [Compressed replay archive](../web/data/replay/stage_10_replay_v1.json.gz) | The route reads this 4,499,012-byte fixed data file. |
| [Replay manifest](../web/data/replay/stage_10_manifest.json) | Read the time range, machine IDs, input order and archive fingerprint. |
| [Replay audit](../outputs/data_quality/stage_10_replay_audit.json) | Check per-machine counts, coverage, and audited inputs. |
| [Desktop capture](../outputs/screenshots/stage_10_replay_desktop.png) | Inspect the event-triggered warning during the short `s_1` stop. |
| [Mobile capture](../outputs/screenshots/stage_10_replay_mobile.png) | Inspect the day and time controls on a narrow screen. |

The archive has **8,843 state intervals** and **27,174 forecasts**. All five archived timelines have complete state coverage under the approved idle classification. The fallback still shows Unknown when a state observation is unavailable. **26,963** forecast windows can mature by the final replay tick. The other **211** windows extend to or beyond the end boundary.

## 9. How can I verify the results?

Run the independent SQL checks from the project folder.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    queries = Path("SQL/stage_10_examples.sql").read_text()
    for statement in db.extract_statements(queries):
        print(db.execute(statement).fetchdf().to_string(index=False))
PY
```

Expect ten per-day counts, the four rows around the `s_1` event, the two maturity totals, and observed disruption of 28.030 and 30.612 seconds. As a browser check, jump two tabs to different days and pause each to check their independent positions. At 1×, check **Retrospective outcomes** on `s_1` at Day 1 11:14:59 and 11:15:00 with the one-hour horizon to see when the 10:15 target becomes available. [SQL examples](../SQL/stage_10_examples.sql), [replay tests](../web/tests/replay.test.mjs)

## 10. What should I have learned?

You can trace the replay clock from wall time through the appropriate forecast and source interval. You can explain why the original forecast features stay fixed while observed downtime grows, and how an outcome becomes available only after its window has matured.

## 11. Practical exercises

1. Calculate how much simulated time passes in seven real seconds at 10× and at 600×.
2. Jump to Day 1 at 10:16:01, select `s_1`, and explain why its alarm is visible while the open event's speed is unavailable.
3. Press Pause and record the clock time. Select Day 4 and check the time field. Press Jump and observe the clock at the selected speed. Repeat using the dropdown to set `21:07:05` before jumping.
4. Build a second archive in a temporary directory and verify that it matches the registered archive.

```bash
stage10_practice=$(mktemp -d /tmp/downtime-stage10-practice.XXXXXX)
.venv/bin/python -m src.dashboard.build_replay --output-root "$stage10_practice"
cmp web/data/replay/stage_10_replay_v1.json.gz \
  "$stage10_practice/web/data/replay/stage_10_replay_v1.json.gz"
```

### Suggested answers

1. The clock advances 70 seconds at 10× and 70 minutes at 600×, subject to the Day 10 boundary.
2. Alarm `A_028` is recorded at the start of the interval. The interval's speed becomes available at closure, at 10:16:02.318.
3. The first jump starts on Day 4 at the time selected from the displayed clock. The second starts at `21:07:05` SGT. Both continue playing from the chosen moment.
4. On the verified WSL build, `cmp` produces no output and exits successfully. Both archives have the same bytes. The new audit records a different generation time.

## 12. Technical interview preparation

**Why precompute model results?** The models and thresholds were frozen before evaluating the test period. Reading their saved results reproduces the independent test forecasts and lets the local site avoid fitting or scoring models during playback.

**How do you prevent evidence from appearing early?** The endpoint selects states and forecasts using the requested time. It clips open event durations, gates measurements on closure, and releases an outcome only once the forecast window ends.

**What happens at high playback speeds?** The clock still uses elapsed real time multiplied by the selected speed. Several source events can occur between two displayed frames. The current card shows the last valid evidence at the displayed time and the history retains the intervening events.

## 13. What is the next step?

Stage 11 uses the clock and timestamped machine evidence to answer questions in the Industrial AI Copilot. [Copilot lesson](14_INDUSTRIAL_AI_COPILOT.md)
