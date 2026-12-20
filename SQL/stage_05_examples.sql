-- Run these queries from the project folder with the Stage 02 database open.

-- 1. Inspect both outcomes for the scheduled forecast used in the Stage 04 lesson.
SELECT equipment_id, origin_sgt, split, horizon_minutes, known_future_ms,
       unscheduled_downtime_ms, performance_loss_ms, operational_downtime_ms,
       target, outcome_status
FROM read_parquet('data/features/stage_05_targets.parquet')
WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2020-01-02 00:45:00'
ORDER BY horizon_minutes;

-- 2. Independently clip source intervals in the two forecast windows.
-- The issue time 00:45 SGT on January 2 is 16:45 UTC on January 1.
WITH bounds AS (
    SELECT horizon_minutes,
           epoch_ms(TIMESTAMP '2020-01-01 16:45:00') AS issue_ms,
           epoch_ms(TIMESTAMP '2020-01-01 16:45:00') + horizon_minutes * 60000 AS window_end_ms
    FROM (VALUES (60), (120)) AS horizons(horizon_minutes)
), durations AS (
    SELECT horizon_minutes, state, overlap_ms(start_ms, end_ms, issue_ms, window_end_ms) AS clipped_ms
    FROM machine_states CROSS JOIN bounds
    WHERE equipment_id = 's_1' AND start_ms < window_end_ms AND end_ms > issue_ms
)
SELECT horizon_minutes, SUM(clipped_ms) AS known_future_ms,
       SUM(clipped_ms) FILTER (WHERE state = 'downtime') AS unscheduled_downtime_ms,
       SUM(clipped_ms) FILTER (WHERE state = 'performance_loss') AS performance_loss_ms,
       SUM(clipped_ms) FILTER (WHERE state IN ('downtime', 'performance_loss')) AS operational_downtime_ms
FROM durations GROUP BY horizon_minutes ORDER BY horizon_minutes;

-- 3. At the September boundary the one-hour outcome fits and the two-hour outcome crosses.
SELECT origin_sgt, horizon_minutes,
       make_timestamp(window_end_ms * 1000) + INTERVAL '8 hours' AS window_end_sgt,
       outcome_status
FROM read_parquet('data/features/stage_05_targets.parquet')
WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-09-30 23:00:00'
ORDER BY horizon_minutes;

-- 4. The s_2 archive ends within this two-hour window. Inspect coverage for each horizon.
SELECT origin_sgt, horizon_minutes, known_future_ms, outcome_status
FROM read_parquet('data/features/stage_05_targets.parquet')
WHERE equipment_id = 's_2' AND origin_sgt = TIMESTAMP '2021-12-31 17:00:00'
ORDER BY horizon_minutes;

-- 5. Join one horizon by machine and issue time. Select historical predictors explicitly.
SELECT f.equipment_id, f.origin_sgt, f.current_state, f.operational_seconds_60m AS previous_hour_seconds,
       t.target AS next_hour_target
FROM read_parquet('data/features/stage_04_features.parquet') AS f
JOIN read_parquet('data/features/stage_05_targets.parquet') AS t USING (equipment_id, origin_ms)
WHERE t.horizon_minutes = 60 AND t.split = 'train' AND t.target IS NOT NULL
  AND f.equipment_id = 's_1' AND f.origin_sgt = TIMESTAMP '2020-01-02 00:45:00';

-- 6. Change this duration cutoff to practise sensitivity on September only.
SELECT horizon_minutes, COUNT(*) AS complete_windows,
       COUNT(*) FILTER (WHERE operational_downtime_ms >= 15 * 60000) AS positive_at_15_minutes
FROM read_parquet('data/features/stage_05_targets.parquet')
WHERE split = 'validation' AND target IS NOT NULL
GROUP BY horizon_minutes ORDER BY horizon_minutes;
