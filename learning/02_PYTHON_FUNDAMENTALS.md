# Python fundamentals used in this project

Start with a single interval before reading the vectorized code. A function receives named values and returns a result. Here the integers are epoch milliseconds. `min` and `max` clip each interval to the requested window. The same rule underlies the DuckDB overlap macro and the rolling calculations. [SQL schema](../SQL/build_duckdb_tables.sql) · [Time window utilities](../src/time_windows.py)

```bash
.venv/bin/python - <<'PY'
def overlap_ms(start_ms, end_ms, window_start_ms, window_end_ms):
    return max(0, min(end_ms, window_end_ms) - max(start_ms, window_start_ms))

start = 1638324958418
end = 1638324962318
answer_time = 1638324961000
print(overlap_ms(start, end, start, answer_time))
PY
```

The expected result is **2582**. Divide by 1,000 to express it in seconds. `Path` objects help the builders resolve input and output locations. The CLI uses `argparse` to parse dates and options, invokes the calculation function, and reports a failing exit code when an expected input is unavailable. Open [build_features.py](../src/feature_engineering/build_features.py#L180) to split that entry point into argument parsing, calculation, and output reporting.

**Practice.** Change `answer_time` to the event close timestamp, then to one millisecond before the event begins while keeping the same start bound.

**Suggested answers.** The two results are 3900 and 0. Ask yourself which of the two elapsed durations was observable when the forecast was issued at the event start.

**Technical Q&A.** Why keep time calculations in integer milliseconds? They let the project compare exact half-open boundaries and apply a 600,000 ms threshold consistently. [Target definition](../docs/TARGET_DEFINITION.md)
