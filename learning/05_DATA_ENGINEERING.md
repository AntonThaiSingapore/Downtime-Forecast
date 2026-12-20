# Stage 02 · Data engineering walkthrough

## Learning objectives

Build the database yourself, explain how the pipeline handles idle intervals and counter changes, and verify a recorded interval before relying on it in feature engineering.

**Data engineering** means turning the source logs into dependable inputs for analysis. The Python program checks the inputs and controls the build. The SQL file expresses the interval, state, and counter rules. The output is a DuckDB database for queries, a typed Parquet export, and a JSON report that records the checks.

## Read the Python in this order

| File location | What happens |
|---|---|
| [load_sources](../src/data_engineering/build_database.py#L32) | `Path` locates the interval CSV and hourly reference. The expected-input dictionary contains the known row count and fingerprint. DuckDB imports each CSV with a source line number. |
| [invalid_row_counts](../src/data_engineering/build_database.py#L67) | SQL checks interval lengths, timestamp agreement, overlaps, timeline continuity, state totals, and counter changes. A zero means the check found no invalid rows. |
| [audit_database](../src/data_engineering/build_database.py#L113) | Collects replay state durations, counter-quality counts, and table dimensions. A failing check stops the staged build with the name and count of the issue. |
| [publish_outputs](../src/data_engineering/build_database.py#L172) | Uses a local filesystem lock and prepares backups before replacing regenerated outputs. A write error restores the prior published files. |
| [build_database](../src/data_engineering/build_database.py#L202) | Creates a temporary work area, loads the inputs, runs the SQL, checks the database and Parquet count, and writes the report. It verifies the source fingerprints again before publishing. |
| [main](../src/data_engineering/build_database.py#L247) | Parses `--threads` and `--output-root`, then prints the result or an actionable error. |

The most important library for this stage is **DuckDB**. Python calls `connect` to open the file and `execute` to run SQL. `fetchone` reads one result and `fetchall` reads a collection. `tempfile`, `Path`, and `fcntl` handle the local files used during a rebuild.

## Check the mathematics

An interval starts at \(s\) and ends at \(e\). Its duration in milliseconds is \(e-s\). For a window with start \(a\) and end \(b\), the portion inside that window is

\[
\max(0,\min(e,b)-\max(s,a)).
\]

If an event ends exactly when the window starts, the overlap is zero. The [SQL macro](../SQL/build_duckdb_tables.sql#L31) implements this expression. The [20-second exercise](04_SQL_AND_DUCKDB.md#worked-example) demonstrates it with an actual transition.

For counters, subtract the previous reading on the same machine from the current reading. In the first `s_1` example in the SQL lesson, \(59{,}517{,}810-59{,}517{,}799=11\). The trustworthy delta is available conservatively at the current row's closure. A counter decrease, reviewed discontinuity, or missing period makes that paired output unknown. [Counter view](../SQL/build_duckdb_tables.sql#L117)

## Run it yourself

Open the Ubuntu WSL terminal in VS Code and change to the project directory.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.data_engineering.build_database
.venv/bin/python -m unittest discover -s tests -v
```

The first command selects your workspace. The next installs the pinned packages in the project's Python environment. The build checks the inputs against the Stage 01 baseline and produces three files. Expect **Data integrity: Pass**, **431,106 validated intervals**, and **18 passing tests** across Stages 01–03.

To practise with a different parameter and keep a separate result, run:

```bash
.venv/bin/python -m src.data_engineering.build_database --threads 2 --output-root /tmp/forecast-stage02-practice
```

The default is four DuckDB worker threads. Two threads change how much work can happen in parallel. The interval rules and counts are the same. Inside the practice directory, follow the same output paths as in the [file register](../OUTPUT_FILE_REGISTER.md).

## Verify independently

```bash
.venv/bin/python - <<'PY'
import duckdb
with duckdb.connect("data/database/downtime_forecast.duckdb", read_only=True) as db:
    print(db.execute("SELECT COUNT(*) FROM validated_intervals").fetchone())
    print(db.execute("""
        SELECT state, COUNT(*), SUM(duration_ms) / 3600000.0 AS hours
        FROM machine_states GROUP BY state ORDER BY state
    """).fetchall())
PY
```

Check for 431,106 typed rows and 431,110 machine state intervals. The state view adds four confirmed idle spans between CSV rows. Performance loss can contribute to operational downtime while the machine is still producing cartons.

| What you see | How to investigate |
|---|---|
| DuckDB import error in Python | Use the project interpreter and install the pinned requirement. |
| A source fingerprint mismatch | Compare the input path and counts with the Stage 01 inventory. A different source snapshot requires a documented decision. |
| A build fails an integrity check | Read the check name and the failing count. Use the responsible SQL function and its fixtures to reproduce a small case. |
| A DbGate file or locking error | Confirm you selected the generated database. Close any other reader that holds a lock before rebuilding. |

## Practical exercises

1. Count the idle spans between CSV rows using `WHERE csv_line IS NULL` in `machine_states`. Reconcile both row counts.
2. Look up the Day 5 `s_2` example. Explain how an idle interval contributes to machine time and what a blank counter field tells you.
3. Change `--threads` and run to a practice output directory. Compare `replay_states` and `counter_quality` with the main audit report.
4. Open the fixture in [the Stage 02 tests](../tests/test_data_engineering.py). Calculate its operational downtime and explain how the test proves the two relevant state durations were included once.

### Suggested answers

1. Four idle intervals have no CSV line. \(431{,}106+4=431{,}110\) state intervals.
2. The state is idle throughout Day 5, so it contributes 24 idle hours that day. A blank counter field means the carton count cannot be inferred from that field.
3. Both reports should return the same grouped counts. Each build has its own timestamps and output files.
4. The fixture has 90 seconds of unscheduled downtime and 30 seconds of performance loss. The test checks for 120 seconds of combined operational downtime.

### Interview preparation

**How do you avoid double-counting an interval at a boundary?** Use half-open intervals. Clip to the requested time window, then sum the durations of the disjoint pieces.

**How do you handle a counter reset?** Show the signed raw change and both source values. Mark the affected delta unavailable when the pair fails the integrity rule. Continue from later valid pairs within the new counter segment.
