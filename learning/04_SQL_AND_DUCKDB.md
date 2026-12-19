# Stage 02 · SQL and DuckDB

## Learning objectives

Open the local database, trace a reading to its source line, count hours by coverage, and check a result with both SQL and a hand calculation.

DuckDB stores the project data in a local file. Think of its tables as the original logs placed in labelled trays. SQL lets you select one machine's records, connect them to their sources, and add the durations. DuckDB can also export typed columns as Parquet. [DuckDB CSV ingestion](https://duckdb.org/docs/current/guides/file_formats/csv_import), [DuckDB COPY and Parquet](https://duckdb.org/docs/current/sql/statements/copy)

## Open the actual database in DbGate

1. Open **DbGate Desktop** and use a **DuckDB** connection to the existing [downtime_forecast.duckdb](../data/database/downtime_forecast.duckdb). DbGate also supports opening an existing `.duckdb` file directly. [DbGate DuckDB support](https://www.dbgate.cloud/news/2025-04-30-6-4-0-duckdb/)
2. If you run DbGate on Windows, browse to the WSL file at `\\wsl.localhost\Ubuntu\home\anton\Downtime Forecast\data\database\downtime_forecast.duckdb`. Use read-only mode for inspection if the connection dialog offers it.
3. Open a SQL query tab and run `SHOW TABLES;`. Expect 11 tables and views. Next, select and execute one query from [stage_02_examples.sql](../SQL/stage_02_examples.sql).
4. Start with example 2. Find `previous_po = 59517799`, `po = 59517810`, and `output_delta = 11`.

DbGate desktop interaction was **Not Run** in this WSL session. All eight examples were executed against the actual database with the DuckDB Python client. If DbGate reports a file-lock error, close other connections and open the database again. A copy of the file also works for a separate inspection session.

## What the SQL words mean

| SQL concept | Project example and independent check |
|---|---|
| `SELECT`, `WHERE`, `ORDER BY` | Example 1 selects five timed records for `s_1`. Change the machine ID and check the displayed source lines. |
| `JOIN` | Example 2 matches a counter calculation and validated interval on the same working CSV line. The original line remains available for a separate comparison. |
| `GROUP BY` and `HAVING` | Example 3 groups spans by machine and coverage and then filters groups with positive duration. Expect 448 imputed spans on `s_2`. |
| `CASE WHEN` | Example 4 turns a status into an evidence message. On Day 5, `s_2` shows an Unknown span whose logged state was the earlier idle fill. |
| Common table expression (CTE) | Example 5 names its 20-second practice window, then reuses the two boundary values in a query. |
| Window functions, `LAG`, and `LEAD` | Example 6 adds previous and next states in timestamp order to the existing rows. A window calculation can use neighbours and still return one result for each input row. |
| Counter-quality filtering | Example 7 finds the largest reviewed `s_4` decrease. The mathematical delta is −796,267 and its reliable output is SQL `NULL`. |
| Rolling time aggregation | Example 8 adds deltas with availability timestamps inside a one-hour window and also counts the readings that contribute. The first row has one contributing reading. Move the time window to see which readings enter it. |

## Worked example

At original line 32, `s_1` is in production at 22:08:28.058 SGT. At line 33, it enters performance loss at 22:08:44.847. For the time window **22:08:35 through 22:08:55**, the production part lasts **9.847 seconds**. The performance loss part lasts **10.153 seconds**. Add the two numbers and check that they sum to **20 seconds**. In the revised disruption measure, this window adds 10.153 seconds of operational downtime. [Source lines](../data/raw/raw_data_original.csv#L32), [clipping query](../SQL/stage_02_examples.sql#L35)

## Practice

1. In example 1, change the limit to three and run it for `s_2`. Check that the times are ordered.
2. In example 3, change the grouped threshold to 3,600,000 milliseconds. Predict which uncovered rows will pass.
3. In example 5, move the end from 22:08:55 to 22:08:50 SGT. Check how the performance-loss duration changes.
4. In example 7, subtract the previous `po` from the current `po`. Locate the raw row and explain why the reliable output is missing.

### Suggested answers

1. The query returns three rows if the machine has at least three intervals. The earliest source time appears first.
2. The imputed groups pass. The uncovered groups for `s_1` and `s_3` are each shorter than one hour.
3. Keep the UTC conversion consistent. The new right boundary is 14:08:50 UTC. Production remains 9.847 seconds and performance loss becomes 5.153 seconds.
4. The calculation is \(55{,}115-851{,}382=-796{,}267\). Line 252542 contains the new readings. Both counters fall at that boundary, so the intervening carton quantity is unknown.

### Interview preparation

**Why do you use a window function for counter changes?** Each row needs the last reading from the same machine. A partition keeps the machines separate, ordering gives `LAG` the correct previous row, and the result stays attached to the current record for review.

**Why keep the original machine state in the database?** Analysts need to inspect the source condition and trace cleaning decisions. The views preserve that evidence and derive a coverage-aware state for measurements.
