-- Merge touching downtime and performance-loss intervals into one disrupted run.
-- Keep runs with an observed start and ten minutes of disruption within the study slice.
WITH bounds AS (
    SELECT ?::BIGINT AS left_ms, ?::BIGINT AS right_ms
), timeline AS (
    SELECT equipment_id, start_ms, LEAST(end_ms, right_ms) AS end_ms, state,
           LAG(state) OVER machine_time AS previous_state,
           LAG(end_ms) OVER machine_time AS previous_end
    FROM machine_states CROSS JOIN bounds
    WHERE start_ms < right_ms
    WINDOW machine_time AS (PARTITION BY equipment_id ORDER BY start_ms)
), grouped AS (
    SELECT *,
           COALESCE(previous_end = start_ms AND previous_state IN (
               'production', 'idle', 'scheduled_downtime'
           ), FALSE) AS confirmed_start,
           SUM(CASE WHEN previous_end = start_ms AND previous_state IN ('downtime', 'performance_loss')
                    THEN 0 ELSE 1 END) OVER (
                        PARTITION BY equipment_id ORDER BY start_ms ROWS UNBOUNDED PRECEDING
                    ) AS episode_id
    FROM timeline
    WHERE state IN ('downtime', 'performance_loss')
), episodes AS (
    SELECT equipment_id, MIN(start_ms) AS episode_start_ms, MAX(end_ms) AS episode_end_ms,
           FIRST(confirmed_start ORDER BY start_ms) AS confirmed_start
    FROM grouped GROUP BY equipment_id, episode_id
)
SELECT equipment_id, episode_start_ms, episode_end_ms
FROM episodes CROSS JOIN bounds
WHERE confirmed_start AND episode_start_ms >= left_ms AND episode_end_ms - episode_start_ms >= ?
ORDER BY equipment_id, episode_start_ms;
