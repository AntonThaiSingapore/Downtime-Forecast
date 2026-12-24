# Stage 11 · Industrial AI Copilot

## 1. What are we building?

The Copilot answers questions about the five packaging machines at a particular dashboard time. You can ask which machine needs attention, which inputs moved a forecast, what the alarm log shows, or how much downtime and performance loss the machine accumulated. A finding opens the evidence used to produce it. [Open the local Copilot](http://127.0.0.1:3119/copilot)

## 2. Why do we need it?

A maintenance engineer often starts with a ranking, then checks the forecast issue time, the alarm activation and the source intervals in different views. The Copilot brings those checks into one answer and links back to the records for verification. The answer keeps its original clock time while the dashboard advances.

## 3. What concept should I understand?

**An analytical tool is a small read-only function.** The forecast tool looks up the frozen probability and cutoff. The history tool calculates accumulated state seconds. The source-row tool checks that a CSV line was visible for the machine at the answer time.

**Point-in-time evidence means using what was observable by the selected instant.** An open event contributes only the time already observed. Its closing readings become available at closure. The latest forecast comes from an issue time at or before the answer time, and the alert uses its original cutoff.

**The language model can choose tools and findings.** In the local deterministic mode, TypeScript rules choose tools from the question. The optional live AI path uses two API requests. The first asks the model which tools to call, and the second asks it to select from the returned finding IDs. The application renders the exact sentences and references supplied by those tools. Both paths use the same stored forecasts and the same calculations. [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)

**Document RAG retrieves relevant passages before the model answers.** A verified OEM alarm table or a dated maintenance record could provide that kind of context. Here the approved sources are structured logs and model results. They can establish an alarm code, count, or time. Equipment-specific meanings and procedures require verified equipment documents. [Copilot architecture](../docs/COPILOT_ARCHITECTURE.md)

## 4. Simple worked example

At 1×, jump to **Day 1 at 10:16:01 SGT** and pause at that second. Choose `s_1` and **Next 2 hours**, and ask **Why did the forecast probability change?**

| Finding | What you can check |
|---|---|
| Forecast changed from **71.3709%** to **79.4695%** | The scheduled issue was at 10:15:00.000. The new issue was at 10:15:58.418, when the state changed. The shared two-hour cutoff was 42.7246%. |
| **+8.0986 percentage points** | Subtract the earlier probability from the later one and multiply by 100. The displayed change is +8.10 pp. |
| Time in current state had the largest SHAP change, **+4.0919 pp** | Compare this feature's contribution between the two saved explanations. Both forecasts use the same 86.1796% reference probability. |
| CSV line **122,415** shows alarm **`A_028`** | The event is still open at 10:16:01. The elapsed stop time is 2.582 seconds. Its full 3.900 seconds and closing readings become available at 10:16:02.318. |

The model explanation accounts for the probability change. The proposed investigation is to compare the alarm activation and the transition with the operator's record. The reason for the physical stop remains unknown. [Independent SQL](../SQL/stage_11_examples.sql)

## 5. What code did you implement?

| File and function | What to look for |
|---|---|
| [copilot.tsx · Copilot](../web/components/copilot.tsx#L21) | The browser sends a snapshot of the machine, horizon and replay time when you ask. The answer keeps that time. |
| [route.ts · POST](../web/app/api/copilot/route.ts#L15) | The server checks the request, opens the verified data and returns an answer. |
| [question.ts · parseQuestion](../web/lib/copilot/question.ts#L14) | Resolves a named machine or horizon, extracts a lookback and checks bounds. |
| [question.ts · selectTools](../web/lib/copilot/question.ts#L57) | Routes a question such as “Which alarms occur most frequently?” to the alarm investigation tool. |
| [evidence.ts · copilotContext](../web/lib/copilot/evidence.ts#L14) | Takes an as-of frame from the immutable archive and locates the selected machine and prior forecast. |
| [evidence.ts · history](../web/lib/copilot/evidence.ts#L93) | Sums the overlap of each observed interval with the requested history window. |
| [evidence.ts · shap](../web/lib/copilot/evidence.ts#L154) | Ranks the current contributions and compares them with the prior issue using the same horizon. |
| [agent.ts · runAgent](../web/lib/copilot/agent.ts#L56) | Validates model tool calls, runs the local tools, and checks every chosen finding ID. |
| [live.ts · answerQuestion](../web/lib/copilot/live.ts#L21) | Applies the live mode opt-in, request limits, timeout and deterministic fallback. |

## 6. How does the code work?

The server resolves the question first. An explicit machine in the question, such as `s_2`, takes precedence over the form selection. The displayed dashboard clock supplies the timestamp. A historical question uses the past three hours by default. A stated lookback can range from one minute to 24 hours. Questions select the saved 60- or 120-minute forecast horizon independently of the historical lookback.

If an interval runs from $s$ to $e$ and the requested history runs from $f$ to the answer time $t$, its contribution in milliseconds is

$$\max(0,\min(e,t)-\max(s,f)).$$

The application sums each state's overlaps in milliseconds and then divides by 1,000 to report seconds. Adding the downtime and performance-loss sums gives **combined observed disruption**. For example, a history question at 00:01 on Day 1 can use the first minute of replay. Earlier requested minutes have unavailable evidence. Use `history()` to trace the aggregation and `overlapMs()` for the shared interval calculation. [History tool](../web/lib/copilot/evidence.ts#L93), [overlap function](../web/lib/replay-view.ts#L46)

Each saved forecast has a reference probability plus signed SHAP contributions. The change between two probabilities equals the change in the reference plus the changes in the feature contributions. A contribution of −0.0805 represents about −8.05 percentage points. The model's alert rule compares the final probability with the saved cutoff. Anomaly scoring uses its own threshold and has a separate evidence table.

For the live path, the first request sends the question, resolved scope and a list of permitted tool names. The model returns a tool call with an identifier. The server runs that function with its own validated context and sends back a short list of findings tied to that identifier. The second response can contain only IDs from the returned list. The UI renders the local evidence after verifying every ID. A token is a unit of text or model output counted by the provider. Short requests, a four-tool limit, two API calls at most, and 800 output tokens per call bound the scope of each live answer. Each new question has its own context, and a provider error returns the deterministic answer. [Responses API reference](https://developers.openai.com/api/reference/resources/responses/methods/create), [live integration and limits](../docs/COPILOT_ARCHITECTURE.md#optional-live-ai)

## 7. How can I run it myself?

In WSL Ubuntu, use Node.js 24 and the project's installed web dependencies. From the project root, `cd web` changes to the Next.js application. The test scripts run the replay and Copilot checks. `build` compiles the production app, and `start` opens the local preview.

```bash
cd "/home/anton/Downtime Forecast/web"
npm run test:replay
npm run test:copilot
npm run typecheck
npm run build
COPILOT_ALLOW_LIVE_AI=0 npm run start -- --port 3119
```

Expect ten replay tests and ten Copilot tests to pass. Open the preview after it reports `Ready`. If this project's preview already occupies port 3119, use that preview or choose a different local port. The full data export is only needed when rebuilding the archive. [Local Copilot](http://127.0.0.1:3119/copilot), [rebuild walkthrough](HISTORICAL_REPLAY.md#7-how-can-i-run-it-myself)

## 8. Where are the output files?

| Output | How to inspect it |
|---|---|
| [Copilot application route](../web/app/copilot/page.tsx) | Open `/copilot` in the local dashboard. |
| [Copilot response API](../web/app/api/copilot/route.ts) | Run the POST below and inspect `context`, `findings`, `tools`, and `evidence`. |
| [Replay archive](../web/data/replay/stage_10_replay_v1.json.gz) | This fixed archive is the source for states, forecasts, SHAP and anomalies. |
| [Independent SQL examples](../SQL/stage_11_examples.sql) | Trace probabilities, historical durations, alarm counts and raw row availability in DuckDB. |
| [Desktop capture](../outputs/screenshots/stage_11_copilot_desktop.png) and [mobile capture](../outputs/screenshots/stage_11_copilot_mobile.png) | Compare the forecast explanation and the six-hour history with the running app. |
| [Test report](../docs/TEST_REPORT.md) | Check which regressions ran locally and which require a provider. |

## 9. How can I verify the results?

With the preview running, use `npm run test:copilot-api` from `web` to run three HTTP checks. To inspect a complete answer, run the POST below in a second WSL terminal from the project root. The epoch timestamp is Day 1 at 10:16:01 SGT. Expect `mode` to be `deterministic`, and expect CSV line 122,415 to show `Open` and unavailable closing readings.

```bash
curl -sS -H 'Content-Type: application/json' \
  --data '{"equipment_id":"s_1","at_ms":1638324961000,"horizon_minutes":120,"question":"Verify CSV line 122415"}' \
  http://127.0.0.1:3119/api/copilot | .venv/bin/python -m json.tool
```

Independently run the four SQL statements. The local Python client opens DuckDB read-only and executes each checked-in query.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    sql = Path("SQL/stage_11_examples.sql").read_text()
    for statement in db.extract_statements(sql):
        print(db.execute(statement).fetchdf().to_string(index=False))
PY
```

Expect two forecast rows, two history windows, five alarm codes and three source-row checkpoints. The last-hour combined disruption is **30.612 seconds**. Over six hours it is **4,323.687 seconds**, including **3,708.434 seconds** of performance loss. `A_066` ranks first with three activations in the three-hour example. If the numbers differ, check the machine, answer time, forecast horizon and historical window first. `Run` returns to the browser's current Singapore time on Day 1, so use `Jump` when reproducing a historical example. [SQL examples](../SQL/stage_11_examples.sql)

## 10. What should I have learned?

You can follow a user question through validation, tool selection, one exact data lookup or calculation, and its source reference. You can reproduce a result independently in DuckDB. You can also explain how an AI model can help choose evidence while the application controls which timestamped facts are eligible for the answer.

## 11. Practical exercises

1. Verify CSV line 122415 just before its start, while open, and at closure. Explain when `po` becomes visible.
2. Ask about the past one hour and past six hours at Day 1 10:16:01. Recalculate each sum and distinguish the lookback from the forward forecast horizon.
3. In `question.ts`, predict which tool will answer “Is `s_3` behaving unusually?” Then run a question and check the evidence title and machine context. Add a local routing synonym and run the tests.
4. Read the two fake responses in the Copilot tests. Predict what will happen if the second response picks an ID outside the first call's findings. Run the validation test and explain the result.

### Suggested answers

1. The row becomes visible at 10:15:58.418. At 10:16:01 it is open and the `po` value is unavailable. At 10:16:02.318 it closes and `po` is 97,200,988. The form accepts seconds. Use the request example or SQL for exact millisecond boundaries.
2. At one hour, 2.582 seconds of unscheduled downtime plus 28.030 seconds of performance loss equals 30.612 seconds. At six hours, 615.253 plus 3,708.434 equals 4,323.687 seconds. Both history questions look backward from the answer time. A two-hour forecast looks forward from its original issue time.
3. The explicit `s_3` selects that machine. “Unusually” matches `anomaly_investigation`. The evidence will show the latest score, cutoff and issue time when a score exists.
4. The server rejects the unknown finding ID. The production handler catches that error and calculates the deterministic answer from the same replay context. The fake provider test exercises the rejection without calling a service.

## 12. Technical interview preparation

**How did you prevent look-ahead?** I pinned each question to its submission time. I selected forecasts issued by that time, clipped open intervals, and released closing measurements at closure. I used pre-replay metrics for model information and no future outcomes in the Copilot.

**How can someone audit a change in risk?** I show both saved origins, both probabilities, the difference in percentage points, and the change in SHAP contributions. I also show the recent state transition and source CSV line so an engineer can check what was actually recorded.

**Why use tool calling here?** Exact values come from typed records and calculations. The AI can decide which of the tools fits the question and order the verified findings. Fixed inputs and evidence IDs let me test every output path independently.

**How would you add manuals later?** I would verify the equipment model and document version, index approved passages, and attach the manual name, revision and section to any answer that used one. I would keep log observations traceable to their original timestamps.

## 13. What is the next step?

Stage 12 verifies the pipeline, browser replay, Copilot requests, and evidence displays together. Its browser tests follow a one-hour answer through Forecasts and Explainable AI. [Integration testing lesson](15_TESTING_AND_DEBUGGING.md), [project progress](../PROJECT_PROGRESS.md)
