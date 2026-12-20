-- Open the Stage 02 DuckDB database and run from the project folder.
-- 1. Inspect the feature row before looking at its source intervals.
SELECT equipment_id, origin_sgt, trigger_type, current_state, current_alarm,
       state_elapsed_seconds, operational_seconds_15m, operational_seconds_60m,
       output_cartons_60m, counter_measured_seconds_60m, output_cartons_per_hour_60m
FROM read_parquet('data/features/stage_04_features.parquet')
WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2020-01-02 00:45:00';

-- 2. The UTC timestamps below bound the hour before the 00:45 SGT forecast.
-- Recalculate the state durations directly from the timeline.
WITH bounds AS (
    SELECT epoch_ms(TIMESTAMP '2020-01-01 15:45:00') AS left_ms,
           epoch_ms(TIMESTAMP '2020-01-01 16:45:00') AS issue_ms
)
SELECT state, SUM(overlap_ms(start_ms, end_ms, left_ms, issue_ms)) / 1000.0 AS state_seconds
FROM machine_states CROSS JOIN bounds
WHERE equipment_id = 's_1' AND start_ms < issue_ms AND end_ms > left_ms
GROUP BY state ORDER BY state;

-- 3. Use whole counter brackets that fall in the hour and had closed by issue time.
WITH bounds AS (
    SELECT epoch_ms(TIMESTAMP '2020-01-01 15:45:00') AS left_ms,
           epoch_ms(TIMESTAMP '2020-01-01 16:45:00') AS issue_ms
)
SELECT COUNT(*) AS pairs, SUM(output_delta) AS output_cartons,
       SUM(start_ms - previous_start_ms) / 1000.0 AS measured_seconds,
       SUM(output_delta) * 3600000.0 / NULLIF(SUM(start_ms - previous_start_ms), 0) AS cartons_per_hour
FROM production_counters CROSS JOIN bounds
WHERE equipment_id = 's_1' AND counter_quality = 'valid'
  AND previous_start_ms >= left_ms AND available_at_ms <= issue_ms;

-- 4. Locate the latest speed reading whose interval had closed by 00:45 SGT.
SELECT csv_line, end_utc, reported_speed
FROM validated_intervals
WHERE equipment_id = 's_1' AND reported_speed >= 0
  AND end_ms <= epoch_ms(TIMESTAMP '2020-01-01 16:45:00')
ORDER BY end_ms DESC
LIMIT 1;
