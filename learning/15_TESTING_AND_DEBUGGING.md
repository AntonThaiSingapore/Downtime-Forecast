# Stage 12 · Integration testing and debugging

## 1. What are we building?

The integration suite checks that the source intervals, saved models, replay API, Copilot, and browser agree. An independent DuckDB calculation provides the expected data. The browser exercises the same controls and evidence links an engineer uses. [Data audit](../src/dashboard/check_integration.py), [integration tests](../web/tests/integration.test.mjs)

## 2. Why do we need it?

The forecasting model and the Copilot can each pass a test on their own while an engineer still sees the wrong forecast after opening an evidence link. The end-to-end check carries the machine, forecast horizon, and timestamp through the full workflow and verifies the values shown along the way.

## 3. What concept should I understand?

A **unit test** checks one rule, such as whether a forecast outcome becomes visible at the end of its window. An **integration test** checks the handoff between parts of the app. The reference results for the HTTP tests come from DuckDB queries on the authoritative state timeline and saved predictions. Using a second calculation helps detect a bug in the dashboard's own calculation.

```mermaid
flowchart LR
    A["Source CSV timeline and saved model results"] --> B["DuckDB reference"]
    A --> C["Replay archive"]
    C --> D["Replay API and Copilot"]
    D --> E["Browser workflow"]
    B --> F["Compare expected and displayed values"]
    E --> F
```

## 4. Simple worked example

At 1×, jump to **Day 1 at 10:16:01 SGT** and pause at that second. Select `s_1` and ask the Copilot about the **next one hour**. Confirm that the answer shows **57.35%**. Select **Forecast retrieval**, then **Open dashboard evidence**. The Forecasts page should open with **Next 1 hour** selected and show the same probability. Follow **Explain probability** to verify the same horizon and time in the waterfall.

The initial integration check reproduced a one-hour answer opening a Forecasts page with its two-hour default selected. The navigation fix carries the one-hour selection with the evidence link. Opening Forecasts at its regular address uses the two-hour default. [Horizon link function](../web/lib/format.ts), [browser test](../web/tests/integration.test.mjs)

## 5. What code did you implement?

| File and function | What it verifies |
|---|---|
| [check_integration.py · read_verified_archive](../src/dashboard/check_integration.py#L40) | The raw CSV, upstream artifacts, and replay archive agree with their recorded fingerprints. |
| [stage_12_integration.sql](../SQL/stage_12_integration.sql) | DuckDB independently computes event triggers, all model inputs, and both future labels from the raw-derived timeline. |
| [check_integration.py · compare_rows](../src/dashboard/check_integration.py#L98) | A two-way comparison detects missing, extra, or differing rows, including duplicates. |
| [check_integration.py · rescore_replay](../src/dashboard/check_integration.py#L144) | Reloads the fitted models and calibration, then checks the saved probabilities and alert decisions for both horizons. |
| [check_integration.py · read_reference_frames](../src/dashboard/check_integration.py#L175) | Prepares the expected states, forecast values, observed duration, and matured counts at 20 selected times. |
| [integration.test.mjs](../web/tests/integration.test.mjs#L38) | Compares the production endpoints with the reference, verifies build packaging, and exercises the desktop and mobile workflows in Chromium. |
| [Copilot answer links](../web/lib/copilot/answer.ts) and [machine views](../web/components/replay-machine.tsx) | Pass the selected horizon when opening the underlying evidence. |

## 6. How does the code work?

The Python audit loads the archive once and flattens the machine intervals, forecast keys and scores into DuckDB tables. `compare_rows()` runs `EXCEPT ALL` in both directions. If the reference contains an interval the archive omitted, the reference-to-archive comparison catches it. Comparing archive-to-reference also catches a spurious or repeated row.

For an interval $[s,e)$ and a window $[a,b)$, the counted milliseconds are $\max(0,\min(e,b)-\max(s,a))$. The history queries set $b$ to the forecast origin. The outcome queries instead start at the origin and end one or two hours later. They add unscheduled downtime and performance loss, require the whole window to be observed, and use the inclusive 600,000 ms threshold. The audit also checks the available speed and counter timestamps against each origin.

The model reload uses the saved classifier, its stored calibration, and its frozen cutoff. Compare the two probabilities with an absolute tolerance of $10^{-12}$ for floating-point arithmetic and require exact agreement for the alert decision. The largest observed error was $5.55\times10^{-16}$. The two-hour results matched exactly in this run.

The browser tests set the clock to known instants and check the UI against the SQL reference. They also delay one replay response, make a newer jump, and check that the clock stays on the newer selection. Two browser contexts show whether different visitors keep independent positions. Playwright's clock control lets the mobile test reach Day 10 without waiting through ten days. [Playwright clock documentation](https://playwright.dev/docs/clock)

## 7. How can I run it myself?

In WSL Ubuntu, run the project virtual environment from the repository root. `check_integration` reads the existing DuckDB database and model artifacts and updates the Stage 12 audit and reference file.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m src.dashboard.check_integration
```

Expect 63 Python tests, 27,174 checked forecasts, and 20 reference frames. To practise a second run in an isolated directory, pass `--output-root` and compare the two reference JSON files with `cmp`. The timestamped audit records a fresh completion time each run.

From `web` with Node.js 24, install the pinned packages and Chromium headless browser if needed. The production build creates the file traces that the integration suite checks. Use the existing preview if it has the current build, or start this build on a free loopback port. [Playwright browser installation](https://playwright.dev/docs/browsers#chromium-headless-shell)

```bash
cd web
npm ci
npm exec -- playwright-core install --only-shell chromium
npm run build
COPILOT_ALLOW_LIVE_AI=0 npm run start -- --port 3119
```

In a second WSL terminal, run the tests against the running preview.

```bash
cd "/home/anton/Downtime Forecast/web"
npm run typecheck
npm run test:replay
npm run test:copilot
npm run test:copilot-api
npm run test:integration
```

Expect ten replay tests, ten Copilot tests, three Copilot API tests, and ten integration tests. For an alternate port, set `DOWNTIME_TEST_URL` for the integration suite and `COPILOT_TEST_URL` for the Copilot API suite. A Chromium executable error means the installed Playwright package needs its matching browser download. A missing shared-library error means Chromium needs the corresponding WSL system libraries. An API connection error means the local build is unavailable at the selected address.

## 8. Where are the output files?

| File | What to look for |
|---|---|
| [Stage 12 data audit](../outputs/data_quality/stage_12_integration_audit.json) | Counts, SHAP reconstruction error, reloaded model comparisons, and the reference file fingerprint. |
| [Replay expectations](../web/tests/fixtures/stage_12_replay_expectations.json) | SQL results for 100 machine snapshots across 20 timestamps. |
| [Test report](../docs/TEST_REPORT.md) | Local test results, the navigation fix, and the checks reserved for an external deployment stage. |

## 9. How can I verify the results?

Open the JSON reference and find `open_stop`, then look at `s_1` and its `60` forecast. Multiply its probability by 100 and round to two decimals. Compare the result to the Copilot, Forecasts and Explainable AI at the same replay time. The same reference contains the earlier frame before CSV line 122,415 exists and the later frame when it has closed.

Use the Stage 11 SQL to inspect the interval and the observed disruption independently. At **10:16:01 SGT**, the stop has lasted **2.582 seconds**, and the rolling last hour contains **30.612 seconds** of combined disruption. The closing `po` reading is available at **10:16:02.318**. [SQL for the worked example](../SQL/stage_11_examples.sql)

## 10. What should I have learned?

You can distinguish a source-data error, a wrong as-of lookup, and a browser handoff error. Start with the expected raw record, check the API response at the same epoch, and then check the value and selected horizon shown by the browser.

## 11. Practical exercises

1. Find the last included millisecond in the fixture. Which day does it display, and what does the API return at the next millisecond?
2. Reproduce the one-hour Copilot-to-Forecasts workflow. Explain why a page showing 79.47% at the correct time could still fail the test.
3. Add the event's elapsed time to the earlier observed disruption at the event start. Check the result against the open-stop sample.
4. Regenerate the data reference into a temporary directory and use `cmp` to verify that it matches the registered file. Explain why you compare the reference instead of the whole audit report.

### Suggested answers

1. `end_ms - 1` is displayed as Day 10 at 23:59:59 SGT. The endpoint returns HTTP 400 at `end_ms`, the exclusive boundary.
2. 79.47% is the two-hour forecast. A one-hour evidence link should show 57.35% for the same machine and time, and the waterfall should use that same horizon.
3. 28.030 earlier seconds plus 2.582 seconds of the open stop equals 30.612 seconds. The input to this addition is limited to the observed portion of the interval.
4. Each run produces the same expected records in a fixed order. The report also has a generation timestamp, which varies across otherwise identical runs.

## 12. Technical interview preparation

**What did integration testing catch that a model metric could miss?** The saved probabilities were correct. The evidence navigation restored the answer time but selected the two-hour view, which disagreed with the one-hour answer. A browser test now checks both parts of the context.

**How did you test for future information?** I recomputed the historical inputs from records observable by each forecast origin, then calculated outcomes separately over the future windows. I also checked that the API keeps open-event closing readings and unfinished outcome windows unavailable.

**What made the deployment check realistic?** I used a fresh, web-only copy, installed from its dependency lockfile, built production output, and tested the resulting local server. Both runtime routes located the compressed replay archive from their production file traces.

## 13. What is the next step?

Stage 13 will review GitHub, Vercel, and the deployment workflow after confirmation. The local build, audited data, and repeatable suite provide the release baseline. [Project progress](../PROJECT_PROGRESS.md)
