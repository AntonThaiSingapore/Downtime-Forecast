# Independent practice

Use the existing analytical workspace and its `.venv` for exercises that read local data. Make a prediction before each check. Record the input, expected result, actual result, and what explains any difference. Suggested answers are below.

## 1. Reconcile a CSV line at three times

Run the four [saved DuckDB queries](17_CODE_WALKTHROUGH.md#1-start-with-the-event). For line **122,415**, write down the reading status and the output counter at 10:15:58.417, 10:16:01.000, and 10:16:02.318. Explain when a feature can use the counter.

## 2. Change a feature parameter safely

Build one date with the usual lookbacks and with a shorter list. Compare the counts and ask which values should remain common. Both builds read the validated database and write their outputs to temporary directories.

```bash
full_features=$(mktemp -d)
short_features=$(mktemp -d)
.venv/bin/python -m src.feature_engineering.build_features \
  --start 2021-12-01 --end 2021-12-02 --output-root "$full_features"
.venv/bin/python -m src.feature_engineering.build_features \
  --start 2021-12-01 --end 2021-12-02 --lookbacks 15 30 60 --output-root "$short_features"
```

Open [the feature builder](../src/feature_engineering/build_features.py#L180) and find where the command-line lookbacks are passed to the calculation. Inspect the two `stage_04_feature_audit.json` files under the temporary directories.

## 3. Experiment with a different alert cutoff

Calculate what happens to the two-hour classifications when you use 0.60 in a scratch query on the saved test scores. The frozen score and target come from the completed experiment. Use already-held-out test data for retrospective practice and a fresh validation/test design when selecting a new live policy.

```bash
.venv/bin/python - <<'PY'
import duckdb

with duckdb.connect() as db:
    print(db.execute("""
        SELECT COUNT(*) FILTER (WHERE target = 1 AND alert) AS original_tp,
               COUNT(*) FILTER (WHERE target = 0 AND alert) AS original_fp,
               COUNT(*) FILTER (WHERE target = 1 AND probability >= 0.60) AS practice_tp,
               COUNT(*) FILTER (WHERE target = 0 AND probability >= 0.60) AS practice_fp,
               COUNT(*) FILTER (WHERE target = 1) AS positives
        FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
        WHERE horizon_minutes = 120 AND target IS NOT NULL
    """).fetchone())
PY
```

Work out the old and new precision and recall. Explain the investigation trade-off without choosing a new production cutoff.

## 4. Check the live replay independently

Use Node.js 24 and the public API, or set `origin` to the local dashboard URL. Ask for the exact example timestamp. Then verify the selected machine and compare a safe deterministic answer with the replay data.

```bash
node --input-type=module - <<'JS'
import assert from "node:assert/strict";

const origin = "https://downtime-risk-forecast.antonthai.dev";
const at = 1638324961000;
const response = await fetch(`${origin}/api/replay?at=${at}`);
assert.equal(response.status, 200);
const frame = await response.json();
const machine = frame.machines.find(item => item.equipment_id === "s_1");
assert.equal(frame.clock.at_ms, at);
assert.equal(machine.state.state, "downtime");
assert.equal(machine.events[0].csv_line, 122415);
assert.equal(machine.events[0].closed, false);

const answerResponse = await fetch(`${origin}/api/copilot`, {
  method: "POST",
  headers: { "Content-Type": "application/json", Origin: origin },
  body: JSON.stringify({
    equipment_id: "s_1", at_ms: at, horizon_minutes: 120,
    question: "Why did the forecast probability change?", mode: "deterministic",
  }),
});
assert.equal(answerResponse.status, 200);
const answer = await answerResponse.json();
assert.equal(answer.mode, "deterministic");
assert.equal(answer.context.clock.at_ms, at);
console.log(machine.forecasts[120].probability.toFixed(6), machine.events[0].csv_line, answer.mode);
JS
```

## 5. Prove the walkthrough can be rerun

Run the [independent integration audit](17_CODE_WALKTHROUGH.md#5-reproduce-the-full-independent-check). Explain why byte-identical reference fixtures and correct alert decisions are both useful. Inspect one difference you would expect if an open row's final counter were made visible before closure.

## Suggested answers

1. Before the event the row is unavailable. At 10:16:01 it is open and the output counter is empty. At closure it exposes `po = 97200988`. The feature builder can use that reading starting at its closure time.
2. Both runs produce **1,373 origins** on 1 December. The full table has **146 columns** and the shortened lookbacks produce **86**. A 60-minute downtime duration at a specific origin should remain the same.
3. The query returns **55,865**, **10,875**, **51,952**, **7,605**, and **59,062**. Precision rises from **83.71%** to **87.23%**. Recall falls from **94.59%** to **87.96%**. The stricter rule produces fewer false alerts and misses more positive origins.
4. The request prints `0.794695 122415 deterministic`. The forecast and Copilot share the same replay context. The newest event row is open.
5. The run produces **27,174 forecasts** and **20 reference frames**. Matching fixture bytes make the browser test input reproducible. Matching alerts validates the cutoff rule. An early final counter would violate the clock boundary and change the data returned for the open row.

## Technical Q&A

- Why does changing a historical feature lookback leave the future label definition intact?
- If a higher cutoff reduces review workload, what evidence would you need before introducing it on a new line?
- Where would you check first if Python and the dashboard disagreed at the same replay timestamp?

[Technical Q&A](18_TECHNICAL_QA.md)
