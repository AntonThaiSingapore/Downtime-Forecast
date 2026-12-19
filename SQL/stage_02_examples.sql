-- Run each SELECT in the generated DuckDB database.

-- 1. SELECT, WHERE and ORDER BY. Follow s_1 from its first source interval.
SELECT equipment_id, original_csv_line, start_utc, duration_ms, observed_state
FROM validated_intervals
WHERE equipment_id = 's_1'
ORDER BY start_ms
LIMIT 5;

-- 2. JOIN two tables by the working CSV line to reproduce the 11-carton delta.
SELECT v.original_csv_line, c.previous_logged_state, v.logged_state,
       c.previous_po, c.po, c.output_delta, c.counter_quality
FROM validated_intervals AS v
JOIN production_counters AS c USING (csv_line)
WHERE v.equipment_id = 's_1' AND v.original_csv_line = 33;

-- 3. GROUP BY adds hours by machine and coverage. HAVING filters grouped results.
SELECT equipment_id, coverage, COUNT(*) AS intervals,
       ROUND(SUM(duration_ms) / 3600000.0, 3) AS hours
FROM observation_coverage
WHERE coverage <> 'observed'
GROUP BY equipment_id, coverage
HAVING SUM(duration_ms) > 0
ORDER BY equipment_id, coverage;

-- 4. CASE WHEN translates a coverage status into a short investigation message.
SELECT equipment_id, start_sgt, end_sgt, logged_state, state,
       CASE WHEN coverage = 'observed' THEN 'Recorded' ELSE 'Review data coverage' END AS evidence
FROM machine_states
WHERE equipment_id = 's_2'
  AND start_sgt < TIMESTAMP '2021-12-06 00:00:00'
  AND end_sgt > TIMESTAMP '2021-12-05 00:00:00'
ORDER BY start_sgt;

-- 5. A CTE names a 20-second window. Clip the observed durations before summing.
WITH practice_window AS (
    SELECT epoch_ms(TIMESTAMP '2020-01-01 14:08:35') AS left_ms,
           epoch_ms(TIMESTAMP '2020-01-01 14:08:55') AS right_ms
)
SELECT state, SUM(overlap_ms(start_ms, end_ms, left_ms, right_ms)) AS observed_ms
FROM machine_states CROSS JOIN practice_window
WHERE equipment_id = 's_1' AND coverage = 'observed'
  AND start_ms < right_ms AND end_ms > left_ms
GROUP BY state
ORDER BY state;

-- 6. LAG and LEAD display the states on either side of the example.
WITH timeline AS (
    SELECT csv_line, start_sgt, state,
           LAG(state) OVER time_order AS previous_state,
           LEAD(state) OVER time_order AS next_state,
           original_csv_line
    FROM machine_states
    WHERE equipment_id = 's_1'
    WINDOW time_order AS (ORDER BY start_ms)
)
SELECT start_sgt, previous_state, state, next_state, original_csv_line
FROM timeline
WHERE original_csv_line IN (32, 33)
ORDER BY start_sgt;

-- 7. Inspect the largest reviewed s_4 counter decrease and its nullable result.
SELECT csv_line, previous_pi, pi, previous_po, po, raw_output_delta, output_delta, counter_quality
FROM production_counters
WHERE equipment_id = 's_4' AND reviewed_output_exclusion
ORDER BY raw_output_delta
LIMIT 1;

-- 8. A time-based rolling sum of available deltas. The count shows how many contribute.
-- This summarizes visible counter changes. Forecast features receive extra coverage checks in Stage 04.
WITH rolling AS (
    SELECT csv_line, available_at_ms, output_delta,
           SUM(output_delta) OVER preceding_hour AS available_delta_sum,
           COUNT(output_delta) OVER preceding_hour AS available_readings
    FROM production_counters
    WHERE equipment_id = 's_1' AND counter_quality = 'valid'
    WINDOW preceding_hour AS (
        ORDER BY available_at_ms RANGE BETWEEN 3600000 PRECEDING AND CURRENT ROW
    )
)
SELECT csv_line, make_timestamp(available_at_ms * 1000) + INTERVAL '8 hours' AS available_sgt,
       output_delta, available_delta_sum, available_readings
FROM rolling
ORDER BY available_at_ms
LIMIT 5;
